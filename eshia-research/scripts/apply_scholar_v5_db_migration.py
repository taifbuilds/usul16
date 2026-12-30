"""Deterministic, atomic, backed-up Scholar v5 SQLite migration & shadow-swapped FTS5 rebuild.

Guarantees & Release Gates:
1. Single bound SQLite target: both SQLite backup/restore and SQLAlchemy `Session`
   bind strictly to the exact same verified `db_path.resolve()`, eliminating any
   `ESHIA_RESEARCH_DB_PATH` vs `DATABASE_URL` mismatch.
2. Timestamped, current 10-table overlay backup (`scratch_audit/v5_pre_migration_backup_<UTC>.sqlite`
   + `scratch_audit/v5_pre_migration_latest.json`): always snapshots the live current state
   of all 10 mutated overlay tables (`hadith_split_reviews`, `chains`, `chain_nodes`,
   `chain_node_candidates`, `mention_resolutions`, `person_resolution_decisions`,
   `person_resolution_external_reviews`, `mashyakha_expansions`, `person_relations`,
   `person_generations`) with verified row counts before mutating, and supports `--restore`
   for atomic rollback.
3. Pre-commit cryptographic raw-source SHA-256 & FK verification: executes relational steps
   1–4 with `commit=False` in one transaction, verifies `PRAGMA foreign_key_check == []`,
   `dropped_surviving_token_decisions == 0`, AND streaming row-ordered cryptographic SHA-256
   over `pages(id, text_raw)` and `hadiths(id, full_text_raw)` on the live uncommitted
   transaction connection BEFORE calling `db.commit()` — rolling back immediately on any
   violation!
4. Shadow-swapped FTS5 rebuild (`fts.py`): builds `hadiths_fts__building` first and renames
   only after `count > 0` succeeds, then re-verifies cryptographic SHA-256 + FK integrity.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
from typing import Any

PKG_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG_ROOT / "src"))

from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker

from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.effective_reports import (
    CONTINUATION_SPLIT_VERSION,
    reconcile_four_books_page_continuations,
)
from eshia_research.fts import FTS_HADITHS_TABLE, rebuild_fts_indexes
from eshia_research.isnad.indexer import rebuild_chain_index_preserving_resolutions
from eshia_research.mcp.server import resolve_database_path
from eshia_research.models import Book, Chain, ChainNode, Hadith, MentionResolution
from eshia_research.rijal.person_resolver import (
    MAX_CANDIDATES,
    PERSON_RESOLVER_VERSION,
    build_person_lookup,
)
from eshia_research.rijal.tabaqat import (
    build_tabaqat,
    reconcile_external_companion_identities,
)

OVERLAY_BACKUP_TABLES: tuple[str, ...] = (
    "hadith_split_reviews",
    "chains",
    "chain_nodes",
    "chain_node_candidates",
    "mention_resolutions",
    "person_resolution_decisions",
    "person_resolution_external_reviews",
    "mashyakha_expansions",
    "person_relations",
    "person_generations",
)


def _make_bound_session_factory(db_path: Path) -> sessionmaker[Session]:
    resolved = db_path.resolve()
    engine = create_engine(f"sqlite:///{resolved.as_posix()}", future=True)

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _conn_record) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON")
        cur.execute("PRAGMA busy_timeout = 60000")
        cur.close()

    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def _hash_raw_tables_from_cursor(cur) -> dict[str, int | str]:
    """Compute streaming row-ordered SHA-256 digests over `pages(id, text_raw)` and `hadiths(id, full_text_raw)`."""
    p_hasher = hashlib.sha256()
    p_count = 0
    cur.execute("SELECT id, text_raw FROM pages ORDER BY id")
    for pid, txt in cur:
        p_count += 1
        raw_b = txt.encode("utf-8") if txt is not None else b"<NULL>"
        p_hasher.update(f"{pid}:{len(raw_b)}:".encode("ascii"))
        p_hasher.update(raw_b)

    h_hasher = hashlib.sha256()
    h_count = 0
    cur.execute("SELECT id, full_text_raw FROM hadiths ORDER BY id")
    for hid, txt in cur:
        h_count += 1
        raw_b = txt.encode("utf-8") if txt is not None else b"<NULL>"
        h_hasher.update(f"{hid}:{len(raw_b)}:".encode("ascii"))
        h_hasher.update(raw_b)

    return {
        "pages_count": p_count,
        "pages_text_raw_sha256": p_hasher.hexdigest(),
        "hadiths_count": h_count,
        "hadiths_full_text_raw_sha256": h_hasher.hexdigest(),
    }


def _capture_cryptographic_immutability_fingerprint(db_path: Path) -> dict[str, int | str]:
    uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        conn.execute("PRAGMA query_only = ON")
        cur = conn.cursor()
        try:
            return _hash_raw_tables_from_cursor(cur)
        finally:
            cur.close()
    finally:
        conn.close()


def _capture_in_transaction_fingerprint(db: Session) -> dict[str, int | str]:
    """Compute streaming SHA-256 on the active uncommitted SQLAlchemy transaction connection."""
    raw_conn = db.connection().connection
    cur = raw_conn.cursor()
    try:
        return _hash_raw_tables_from_cursor(cur)
    finally:
        cur.close()


def _create_timestamped_10_table_backup(
    db_path: Path,
    backup_dir: Path,
    pre_fp: dict[str, int | str],
    *,
    explicit_backup_path: Path | None = None,
) -> Path:
    """Snapshot the live current state of all 10 overlay tables into a fresh verified SQLite backup."""
    resolved_db = str(db_path.resolve())
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = (
        explicit_backup_path.resolve()
        if explicit_backup_path is not None
        else (backup_dir / f"v5_pre_migration_backup_{ts}.sqlite").resolve()
    )
    tmp_backup = backup_path.with_suffix(".sqlite.tmp")
    if tmp_backup.exists():
        tmp_backup.unlink()

    print(f"[0/6] Creating fresh 10-table verified overlay backup from {resolved_db} -> {backup_path} ...")
    bconn = sqlite3.connect(str(tmp_backup))
    try:
        bconn.execute("ATTACH DATABASE ? AS main_db", (resolved_db,))
        row_counts: dict[str, int] = {}
        for tbl in OVERLAY_BACKUP_TABLES:
            bconn.execute(f"CREATE TABLE {tbl} AS SELECT * FROM main_db.{tbl}")
            cnt = int(bconn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            src_cnt = int(bconn.execute(f"SELECT COUNT(*) FROM main_db.{tbl}").fetchone()[0])
            if cnt != src_cnt:
                raise RuntimeError(f"Backup row count mismatch on {tbl}: {cnt} != {src_cnt}")
            row_counts[tbl] = cnt
        bconn.execute("CREATE TABLE _backup_manifest (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        bconn.executemany(
            "INSERT INTO _backup_manifest (key, value) VALUES (?, ?)",
            [
                ("source_db_path", resolved_db),
                ("created_at_utc", ts),
                ("raw_fingerprint_json", json.dumps(pre_fp, sort_keys=True)),
                ("table_row_counts_json", json.dumps(row_counts, sort_keys=True)),
            ],
        )
        bconn.commit()
        bconn.execute("DETACH DATABASE main_db")
    finally:
        bconn.close()

    if backup_path.exists():
        backup_path.unlink()
    tmp_backup.replace(backup_path)
    pointer_path = backup_dir / "v5_pre_migration_latest.json"
    pointer_path.write_text(
        json.dumps(
            {
                "latest_backup_path": str(backup_path),
                "source_db_path": resolved_db,
                "created_at_utc": ts,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"      Backed up all {len(OVERLAY_BACKUP_TABLES)} overlay tables cleanly ({row_counts}).")
    return backup_path


def _restore_from_backup(db_path: Path, backup_path: Path) -> None:
    resolved_db = str(db_path.resolve())
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")
    bconn = sqlite3.connect(f"file:{backup_path.resolve().as_posix()}?mode=ro", uri=True)
    try:
        tables = {
            r[0]
            for r in bconn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        missing = set(OVERLAY_BACKUP_TABLES) - tables
        if missing or "_backup_manifest" not in tables:
            raise RuntimeError(f"Incomplete backup {backup_path}: missing tables {sorted(missing)}")
        manifest = dict(bconn.execute("SELECT key, value FROM _backup_manifest").fetchall())
        if manifest.get("source_db_path") != resolved_db:
            raise RuntimeError(
                f"Refusing restore: backup belongs to {manifest.get('source_db_path')}, target is {resolved_db}"
            )
    finally:
        bconn.close()

    conn = sqlite3.connect(resolved_db)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("ATTACH DATABASE ? AS bkp_db", (str(backup_path.resolve()),))
        conn.execute("BEGIN IMMEDIATE")
        delete_order = (
            "person_resolution_external_reviews",
            "person_resolution_decisions",
            "mention_resolutions",
            "chain_node_candidates",
            "mashyakha_expansions",
            "chain_nodes",
            "chains",
            "hadith_split_reviews",
            "person_relations",
            "person_generations",
        )
        for tbl in delete_order:
            conn.execute(f"DELETE FROM {tbl}")
        for tbl in reversed(delete_order):
            conn.execute(f"INSERT INTO {tbl} SELECT * FROM bkp_db.{tbl}")
        fk_err = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_err:
            conn.rollback()
            raise RuntimeError(f"Restore aborted due to FK errors: {fk_err[:10]}")
        conn.commit()
        conn.execute("DETACH DATABASE bkp_db")
    finally:
        conn.close()

    SessionBound = _make_bound_session_factory(db_path)
    try:
        with SessionBound() as db:
            rebuild_fts_indexes(db, tables=[FTS_HADITHS_TABLE], commit=True)
    finally:
        SessionBound.kw["bind"].dispose()
    print(f"[RESTORED] All 10 overlay tables and hadiths_fts restored cleanly from {backup_path}.")


def _reset_overlays_from_snapshot(db_path: Path, snapshot_path: Path) -> None:
    """Reset the 8 pre-v5 chain/split-review tables from an authoritative pre-migration snapshot DB."""
    resolved_db = str(db_path.resolve())
    resolved_snap = str(snapshot_path.resolve())
    if not snapshot_path.exists():
        raise FileNotFoundError(f"Snapshot DB not found: {snapshot_path}")
    print(f"[RESET] Resetting pre-v5 chain & split-review tables on {resolved_db} from {resolved_snap} ...")
    conn = sqlite3.connect(resolved_db)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("ATTACH DATABASE ? AS snap_db", (resolved_snap,))
        conn.execute("BEGIN IMMEDIATE")
        tables_to_copy = (
            "person_resolution_external_reviews",
            "person_resolution_decisions",
            "mention_resolutions",
            "chain_node_candidates",
            "mashyakha_expansions",
            "chain_nodes",
            "chains",
            "hadith_split_reviews",
        )
        for tbl in tables_to_copy:
            conn.execute(f"DELETE FROM {tbl}")
        for tbl in reversed(tables_to_copy):
            conn.execute(f"INSERT INTO {tbl} SELECT * FROM snap_db.{tbl}")
        conn.execute(
            "DELETE FROM person_relations WHERE source_note LIKE 'external_mujam_nisba_reconciler_v5:%'"
        )
        fk_err = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_err:
            conn.rollback()
            raise RuntimeError(f"Snapshot reset aborted due to FK errors: {fk_err[:10]}")
        conn.commit()
        conn.execute("DETACH DATABASE snap_db")
    finally:
        conn.close()
    print("[RESET] Pre-v5 snapshot tables restored with 0 FK errors.")


def _resolve_unmapped_named_nodes(
    db: Session,
    *,
    changed_hadith_ids: list[int],
    quarantined_node_ids: set[int] | None = None,
    commit: bool = False,
) -> dict[str, int]:
    """Attach deterministic `MentionResolution` rows strictly to newly split `NAMED` nodes on `changed_hadith_ids`."""
    if not changed_hadith_ids:
        return {"unmapped_seen": 0, "resolved": 0, "ambiguous": 0}
    quarantined_set = quarantined_node_ids or set()
    existing_subq = select(MentionResolution.chain_node_id).where(
        MentionResolution.resolver_version == PERSON_RESOLVER_VERSION
    )
    unmapped: list[ChainNode] = []
    for i in range(0, len(changed_hadith_ids), 500):
        chunk = changed_hadith_ids[i : i + 500]
        unmapped.extend(
            db.scalars(
                select(ChainNode)
                .join(Chain, Chain.id == ChainNode.chain_id)
                .join(Hadith, Hadith.id == Chain.hadith_id)
                .join(Book, Book.id == Hadith.book_id)
                .where(
                    Hadith.id.in_(chunk),
                    Book.source_book_id.in_(CANONICAL_FOUR_BOOK_SOURCE_IDS),
                    ChainNode.node_type == "named_narrator",
                    ~ChainNode.id.in_(existing_subq),
                )
            )
        )
    if not unmapped:
        return {"unmapped_seen": 0, "resolved": 0, "ambiguous": 0}

    lookup = build_person_lookup(db)
    resolved_cnt = 0
    ambig_cnt = 0
    for nd in unmapped:
        tnorm = (nd.token_normalised or "").strip()
        if not tnorm:
            continue
        ranked, matched_form, is_shared = lookup.isnad_candidates(tnorm)
        if not ranked:
            continue
        # Fail closed on quarantined conflicting duplicate-chain nodes (`keep_ambiguous` vs `override`)
        is_quarantined = nd.id is not None and int(nd.id) in quarantined_set
        winner = None if (is_shared or is_quarantined) else lookup.decisive(ranked, matched_form)
        if winner is not None:
            db.add(
                MentionResolution(
                    chain_node_id=nd.id,
                    person_id=winner,
                    rank=1,
                    status="resolved",
                    method="surface_unique_v5_post_split",
                    evidence_summary=(
                        f"Resolved newly split token «{tnorm}» to "
                        f"{lookup.person_name_ar.get(winner)} (matched form «{matched_form}»)."
                    ),
                    evidence_json={"matched_form": matched_form},
                    resolver_version=PERSON_RESOLVER_VERSION,
                )
            )
            resolved_cnt += 1
        else:
            for rank_idx, (pid, deriv, shared) in enumerate(ranked[:MAX_CANDIDATES], start=1):
                db.add(
                    MentionResolution(
                        chain_node_id=nd.id,
                        person_id=pid,
                        rank=rank_idx,
                        status="ambiguous",
                        method=f"surface_shared_{deriv}",
                        evidence_summary=(
                            f"Shared token «{tnorm}» candidate {rank_idx}: "
                            f"{lookup.person_name_ar.get(pid)} (shared={shared})."
                        ),
                        evidence_json={"matched_form": matched_form, "shared": shared},
                        resolver_version=PERSON_RESOLVER_VERSION,
                    )
                )
            ambig_cnt += 1
    db.flush()
    if commit:
        db.commit()
    return {
        "unmapped_seen": len(unmapped),
        "resolved": resolved_cnt,
        "ambiguous": ambig_cnt,
    }


def run_migration(
    db_path: Path,
    *,
    backup_dir: Path | None = None,
    explicit_backup_path: Path | None = None,
    reset_from_snapshot: Path | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    db_path = db_path.resolve()
    b_dir = (backup_dir or (PKG_ROOT / "scratch_audit")).resolve()

    print(f"[INIT] Bound exclusively to SQLite file: {db_path}")
    pre_fp = _capture_cryptographic_immutability_fingerprint(db_path)
    print(f"       Pre-migration cryptographic raw SHA-256: {pre_fp}")

    backup_path = _create_timestamped_10_table_backup(
        db_path, b_dir, pre_fp, explicit_backup_path=explicit_backup_path
    )

    need_full_restore_on_exit = False
    bound_engine = None
    try:
        if reset_from_snapshot is not None:
            need_full_restore_on_exit = True
            _reset_overlays_from_snapshot(db_path, reset_from_snapshot)

        SessionBound = _make_bound_session_factory(db_path)
        bound_engine = SessionBound.kw["bind"]

        with SessionBound() as db:
            try:
                pre_rank1_collective_hids = {
                    int(r[0])
                    for r in db.execute(
                        text(
                            "SELECT DISTINCT c.hadith_id "
                            "FROM chains c "
                            "JOIN chain_nodes cn ON cn.chain_id = c.id "
                            "JOIN mention_resolutions m ON m.chain_node_id = cn.id "
                            "WHERE m.rank = 1 AND m.status = 'via_collective'"
                        )
                    ).fetchall()
                }
                db.execute(
                    text("DELETE FROM hadith_split_reviews WHERE split_version = :sv"),
                    {"sv": CONTINUATION_SPLIT_VERSION},
                )
                db.flush()

                print("[1/6] Reconciling Four Books cross-page continuations (preserving all prior reviews) ...")
                cont_stats, _ = reconcile_four_books_page_continuations(
                    db, apply=True, commit=False
                )
                print(f"      Continuation stats: {cont_stats}")

                print("[2/6] Re-tokenizing changed Four Books chains (5-tier claim preservation + multi-reviewer union) ...")
                ch_stats = rebuild_chain_index_preserving_resolutions(
                    db, only_changed=True, commit=False
                )
                print(f"      Chain rebuild stats: {ch_stats}")
                if ch_stats.dropped_surviving_token_decisions > 0:
                    raise RuntimeError(
                        f"ABORTING & ROLLING BACK: {ch_stats.dropped_surviving_token_decisions} reviewed decisions on surviving tokens would be dropped!"
                    )

                print("[3/6] Resolving newly exposed clean narrator nodes on re-tokenized hadiths only ...")
                res_stats = _resolve_unmapped_named_nodes(
                    db,
                    changed_hadith_ids=ch_stats.changed_hadith_ids,
                    quarantined_node_ids=set(ch_stats.quarantined_node_ids),
                    commit=False,
                )
                print(f"      Post-split resolution stats: {res_stats}")

                print("[4/6] Reconciling external Companion identities & rebuilding tabaqat lattice ...")
                ext_added = reconcile_external_companion_identities(db, commit=False)
                tab_stats = build_tabaqat(db, commit=False)
                print(f"      External companion links added={ext_added}; tabaqat={tab_stats}")

                print("[5/6] Pre-commit foreign-key, single-rank-1 mention, collective-rank, & cryptographic raw-source SHA-256 verification ...")
                fk_violations = db.execute(text("PRAGMA foreign_key_check")).fetchall()
                if fk_violations:
                    raise RuntimeError(f"Foreign key violations before commit: {fk_violations[:10]}")
                dup_rank1 = db.execute(
                    text(
                        "SELECT chain_node_id, resolver_version, COUNT(*) "
                        "FROM mention_resolutions WHERE rank = 1 "
                        "GROUP BY chain_node_id, resolver_version HAVING COUNT(*) > 1 LIMIT 10"
                    )
                ).fetchall()
                if dup_rank1:
                    raise RuntimeError(
                        f"Pre-commit invariant violation: duplicate rank=1 mention_resolutions rows: {dup_rank1}"
                    )
                dup_resolved = db.execute(
                    text(
                        "SELECT chain_node_id, resolver_version, COUNT(*) "
                        "FROM mention_resolutions WHERE status = 'resolved' "
                        "GROUP BY chain_node_id, resolver_version HAVING COUNT(*) > 1 LIMIT 10"
                    )
                ).fetchall()
                if dup_resolved:
                    raise RuntimeError(
                        f"Pre-commit invariant violation: multiple resolved mention_resolutions rows on one node: {dup_resolved}"
                    )
                post_rank1_collective_hids = {
                    int(r[0])
                    for r in db.execute(
                        text(
                            "SELECT DISTINCT c.hadith_id "
                            "FROM chains c "
                            "JOIN chain_nodes cn ON cn.chain_id = c.id "
                            "JOIN mention_resolutions m ON m.chain_node_id = cn.id "
                            "WHERE m.rank = 1 AND m.status = 'via_collective'"
                        )
                    ).fetchall()
                }
                gained_rank1_collective = sorted(post_rank1_collective_hids - pre_rank1_collective_hids)
                if gained_rank1_collective:
                    raise RuntimeError(
                        f"Pre-commit invariant violation: reports gained rank=1 via_collective rows: {gained_rank1_collective[:15]}"
                    )
                in_tx_fp = _capture_in_transaction_fingerprint(db)
                if in_tx_fp != pre_fp:
                    raise RuntimeError(
                        f"PRE-COMMIT CRYPTOGRAPHIC IMMUTABILITY VIOLATION! Rolling back! pre={pre_fp} vs in_tx={in_tx_fp}"
                    )

                db.commit()
                need_full_restore_on_exit = True
                print("      Atomic relational transaction committed cleanly (0 FK violations, 0 dup rank=1 mentions, 0 new rank=1 collectives, 0 surviving-token dropped decisions, identical raw SHA-256).")
            except BaseException:
                db.rollback()
                raise

        with SessionBound() as db:
            print("[6/6] Rebuilding hadiths_fts via atomic shadow-table swap & verifying post-FTS SHA-256 ...")
            fts_stats = rebuild_fts_indexes(db, tables=[FTS_HADITHS_TABLE], commit=True)
            print(f"      FTS stats: {fts_stats}")
            fk_after_fts = db.execute(text("PRAGMA foreign_key_check")).fetchall()
            if fk_after_fts:
                raise RuntimeError(f"Foreign key violations after FTS rebuild: {fk_after_fts[:10]}")

        post_fp = _capture_cryptographic_immutability_fingerprint(db_path)
        if post_fp != pre_fp:
            raise RuntimeError(
                f"POST-FTS CRYPTOGRAPHIC IMMUTABILITY VIOLATION! pre={pre_fp} vs post={post_fp}"
            )
        need_full_restore_on_exit = False
    except BaseException:
        if bound_engine is not None:
            bound_engine.dispose()
            bound_engine = None
        if need_full_restore_on_exit:
            print(
                f"[ROLLBACK] Unsuccessful exit after overlay mutation; restoring original pre-migration live state from {backup_path} ..."
            )
            _restore_from_backup(db_path, backup_path)
        raise
    finally:
        if bound_engine is not None:
            bound_engine.dispose()

    elapsed = time.perf_counter() - t0
    print(f"[DONE] Scholar v5 migration completed cleanly in {elapsed:.1f}s (backup={backup_path}).")
    return {
        "backup_path": str(backup_path),
        "raw_fingerprint": post_fp,
        "continuations_applied": cont_stats.applied_count,
        "chains_rebuilt_hadiths": len(ch_stats.changed_hadith_ids),
        "preserved_nodes": ch_stats.preserved_nodes,
        "dropped_surviving_token_decisions": ch_stats.dropped_surviving_token_decisions,
        "quarantined_conflicting_decisions": ch_stats.quarantined_conflicting_decisions,
        "retired_obsolete_token_decisions": ch_stats.retired_obsolete_token_decisions,
        "retired_unknown_node_decisions": ch_stats.retired_unknown_node_decisions,
        "fts_hadiths_indexed": fts_stats.hadiths_indexed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Atomic Scholar v5 SQLite migration.")
    parser.add_argument("--db-path", type=Path, default=None, help="Explicit path to eshia_research.db")
    parser.add_argument("--backup-path", type=Path, default=None, help="Explicit backup file path")
    parser.add_argument("--restore", action="store_true", help="Atomically restore all 10 overlay tables from backup")
    parser.add_argument("--reset-from-snapshot", type=Path, default=None, help="Reset pre-v5 chain/review tables from snapshot before migrating")
    args = parser.parse_args()

    raw_db_path = args.db_path or resolve_database_path()
    if raw_db_path is None or not Path(raw_db_path).exists():
        raise FileNotFoundError(f"Database not found: {raw_db_path}")
    db_path = Path(raw_db_path).resolve()
    b_dir = PKG_ROOT / "scratch_audit"

    if args.restore:
        b_path = args.backup_path
        if b_path is None:
            ptr = b_dir / "v5_pre_migration_latest.json"
            if not ptr.exists():
                raise FileNotFoundError(f"No --backup-path given and {ptr} not found.")
            b_path = Path(json.loads(ptr.read_text(encoding="utf-8"))["latest_backup_path"])
        _restore_from_backup(db_path, b_path)
        return

    run_migration(
        db_path,
        backup_dir=b_dir,
        explicit_backup_path=args.backup_path,
        reset_from_snapshot=args.reset_from_snapshot,
    )


if __name__ == "__main__":
    main()
