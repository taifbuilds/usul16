"""Atomic, backed-up Usul16 v6 Full-Library SQLite Migration, 107-Book Chainer & 351k Lineage Builder.

Executes the complete Usul16 v6 database upgrade in one recoverable, SHA-256-verified pipeline:
0. Verifies cryptographic SHA-256 immutability of `pages(id, text_raw)`, `hadiths(id, full_text_raw)`,
   and `staged_reports(id, matn_raw)` count (`351,596` total segmented reports) and creates a verified
   14-table pre-migration overlay backup (`scratch_audit/v6_pre_migration_backup_<UTC>.sqlite`).
1. Creates additive v6 schema tables & indexes (`report_registry`, `report_context_assertions`,
   `report_lineage_links`, `staged_chain_provenance`) via `Base.metadata.create_all`.
2. Reconciles Four Books cross-page continuations, re-tokenizes Four Books chains with Tokenizer v6
   (Y-junction convergence + edge-spill repairs + preserving Indexer v6 with `0` surviving-token
   decision drops), resolves newly exposed Y-junction & kinship nodes, and recovers deterministic
   *Mir'at al-'Uqul* / *Sharh al-Mazandarani* commentary alignments.
3. Rechains *Bihar al-Anwar* (`71860`, 49,629 reports) and all 102 Stage-2 collections (`261,189`
   `staged_reports`, including *Wasa'il*, *al-Wafi*, *Jami'*, *Mustadrak*, and all 45 Tier 1B/1C works)
   in place (preserving every primary key & public ID) and populates `report_registry` (`351,596` rows).
4. Populates `report_context_assertions` across all 107 books (`matn_raw`-opening Ma'sum attributions,
   cross-report `عنه` / `بهذا الإسناد` ta'liq antecedents, and *Bihar* `ومنه` inherited source sigla).
5. Builds the corpus-wide `report_lineage_links` quotation, primary-parallel, and internal-repeat graph
   across all `351,555` non-retired reports.
6. Rebuilds `hadiths_fts` via atomic shadow swap, runs `ANALYZE`, and enforces pre/post-commit foreign-key,
   rank-1 uniqueness, collective-rank, and cryptographic raw-source SHA-256 gates (auto-restoring from
   backup on any failure or `KeyboardInterrupt`).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import time
from typing import Any


def _peak_rss_mb() -> float:
    """Zero-overhead OS peak RSS query (Linux /proc/self/status or Windows GetProcessMemoryInfo)."""
    try:
        status_p = Path("/proc/self/status")
        if status_p.exists():
            for line in status_p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("VmHWM:"):
                    return round(int(line.split()[1]) / 1024.0, 1)
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            hproc = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(hproc, ctypes.byref(pmc), pmc.cb):
                return round(pmc.PeakWorkingSetSize / (1024.0 * 1024.0), 1)
    except Exception:
        pass
    return 0.0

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
from eshia_research.models import (
    Base,
    Book,
    Chain,
    ChainNode,
    Hadith,
    HadithCommentary,
    MentionResolution,
)
from eshia_research.rijal.person_resolver import (
    MAX_CANDIDATES,
    PERSON_RESOLVER_VERSION,
    build_person_lookup,
)
from eshia_research.rijal.tabaqat import (
    build_tabaqat,
    reconcile_external_companion_identities,
)

V6_OVERLAY_BACKUP_TABLES: tuple[str, ...] = (
    "hadith_split_reviews",
    "hadith_commentaries",
    "chains",
    "chain_nodes",
    "chain_node_candidates",
    "mention_resolutions",
    "person_resolution_decisions",
    "person_resolution_external_reviews",
    "mashyakha_expansions",
    "person_relations",
    "person_generations",
    "staged_chains",
    "staged_chain_nodes",
)

V6_ADDITIVE_TABLES: tuple[str, ...] = (
    "staged_chain_provenance",
    "report_registry",
    "report_context_assertions",
    "report_lineage_links",
)


def _make_bound_session_factory(db_path: Path, *, cache_mb: int = 128) -> sessionmaker[Session]:
    resolved = db_path.resolve()
    engine = create_engine(f"sqlite:///{resolved.as_posix()}", future=True)
    cache_kib = -max(16, int(cache_mb)) * 1024

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _conn_record) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON")
        cur.execute("PRAGMA busy_timeout = 60000")
        cur.execute("PRAGMA synchronous = NORMAL")
        cur.execute("PRAGMA temp_store = MEMORY")
        cur.execute(f"PRAGMA cache_size = {cache_kib}")
        cur.close()

    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def _verify_exclusive_write_access(db_path: Path) -> None:
    conn = sqlite3.connect(str(db_path.resolve()), timeout=5.0)
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("ROLLBACK")
    except sqlite3.OperationalError as exc:
        raise RuntimeError(
            f"Database {db_path} is currently locked by another process (stop usul16-api before running migration): {exc}"
        ) from exc
    finally:
        conn.close()


def _hash_raw_tables_from_cursor(cur) -> dict[str, int | str]:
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

    sr_hasher = hashlib.sha256()
    sr_count = 0
    cur.execute("SELECT id, isnad_raw, matn_raw FROM staged_reports ORDER BY id")
    for sid, iraw, mraw in cur:
        sr_count += 1
        ib = iraw.encode("utf-8") if iraw is not None else b"<NULL>"
        mb = mraw.encode("utf-8") if mraw is not None else b"<NULL>"
        sr_hasher.update(f"{sid}:{len(ib)}:".encode("ascii"))
        sr_hasher.update(ib)
        sr_hasher.update(f":{len(mb)}:".encode("ascii"))
        sr_hasher.update(mb)

    return {
        "pages_count": p_count,
        "pages_text_raw_sha256": p_hasher.hexdigest(),
        "hadiths_count": h_count,
        "hadiths_full_text_raw_sha256": h_hasher.hexdigest(),
        "staged_reports_count": sr_count,
        "staged_reports_raw_sha256": sr_hasher.hexdigest(),
    }


def _capture_cryptographic_immutability_fingerprint(db_path: Path) -> dict[str, int | str]:
    uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        cur = conn.cursor()
        return _hash_raw_tables_from_cursor(cur)
    finally:
        conn.close()


def _capture_in_transaction_fingerprint(db: Session) -> dict[str, int | str]:
    raw_conn = db.connection().connection
    cur = raw_conn.cursor()
    try:
        return _hash_raw_tables_from_cursor(cur)
    finally:
        cur.close()


def _create_timestamped_backup(
    db_path: Path,
    backup_dir: Path,
    pre_fp: dict[str, int | str],
    *,
    explicit_backup_path: Path | None = None,
) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = (
        explicit_backup_path.resolve()
        if explicit_backup_path is not None
        else (backup_dir / f"v6_pre_migration_backup_{ts}.sqlite").resolve()
    )
    if backup_path.exists():
        backup_path.unlink()

    print(f"[0/7] Creating fresh verified overlay backup from {db_path} -> {backup_path} ...")
    src_uri = f"{db_path.resolve().as_uri()}?mode=ro"
    bkp = sqlite3.connect(str(backup_path), uri=True)
    try:
        bkp.execute("ATTACH DATABASE ? AS src_db", (src_uri,))
        bkp.execute("BEGIN")
        bkp.execute("CREATE TABLE _backup_meta (key TEXT PRIMARY KEY, value_json TEXT NOT NULL)")
        counts: dict[str, int] = {}
        backed_up_v6: list[str] = []
        for tbl in V6_OVERLAY_BACKUP_TABLES:
            ddl_row = bkp.execute(
                "SELECT sql FROM src_db.sqlite_master WHERE type='table' AND name=?",
                (tbl,),
            ).fetchone()
            if not ddl_row or not ddl_row[0]:
                raise RuntimeError(f"Missing required table {tbl} in {db_path}")
            bkp.execute(ddl_row[0])
            bkp.execute(f"INSERT INTO main.{tbl} SELECT * FROM src_db.{tbl}")
            src_c = int(bkp.execute(f"SELECT COUNT(*) FROM src_db.{tbl}").fetchone()[0])
            dst_c = int(bkp.execute(f"SELECT COUNT(*) FROM main.{tbl}").fetchone()[0])
            if src_c != dst_c:
                raise RuntimeError(f"Backup count mismatch on {tbl}: {src_c} != {dst_c}")
            counts[tbl] = dst_c
        for v6_tbl in V6_ADDITIVE_TABLES:
            ddl_row = bkp.execute(
                "SELECT sql FROM src_db.sqlite_master WHERE type='table' AND name=?",
                (v6_tbl,),
            ).fetchone()
            if ddl_row and ddl_row[0]:
                bkp.execute(ddl_row[0])
                bkp.execute(f"INSERT INTO main.{v6_tbl} SELECT * FROM src_db.{v6_tbl}")
                src_c = int(bkp.execute(f"SELECT COUNT(*) FROM src_db.{v6_tbl}").fetchone()[0])
                dst_c = int(bkp.execute(f"SELECT COUNT(*) FROM main.{v6_tbl}").fetchone()[0])
                if src_c != dst_c:
                    raise RuntimeError(f"Backup count mismatch on {v6_tbl}: {src_c} != {dst_c}")
                counts[v6_tbl] = dst_c
                backed_up_v6.append(v6_tbl)
        meta = {
            "created_at_utc": ts,
            "source_db_path": str(db_path.resolve()),
            "raw_fingerprint": pre_fp,
            "table_counts": counts,
            "backed_up_v6_tables": backed_up_v6,
        }
        bkp.execute(
            "INSERT INTO _backup_meta(key, value_json) VALUES ('manifest', ?)",
            (json.dumps(meta, ensure_ascii=False),),
        )
        bkp.commit()
        bkp.execute("DETACH DATABASE src_db")
    finally:
        bkp.close()

    latest_ptr = backup_dir / "v6_pre_migration_latest.json"
    latest_ptr.write_text(
        json.dumps({"backup_path": str(backup_path), **meta}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"      Backed up all {len(V6_OVERLAY_BACKUP_TABLES)} overlay tables cleanly ({counts}).")
    return backup_path


def _restore_from_backup(db_path: Path, backup_path: Path) -> None:
    resolved_db = str(db_path.resolve())
    resolved_bkp = str(backup_path.resolve())
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup SQLite file not found: {backup_path}")

    print(f"[RESTORE] Restoring overlay tables on {resolved_db} from {resolved_bkp} ...")
    conn = sqlite3.connect(resolved_db)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("ATTACH DATABASE ? AS bkp_db", (resolved_bkp,))
        conn.execute("BEGIN IMMEDIATE")
        bkp_v6_tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM bkp_db.sqlite_master WHERE type='table'"
            ).fetchall()
        }
        for v6_tbl in reversed(V6_ADDITIVE_TABLES):
            exists_row = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (v6_tbl,)
            ).fetchone()
            if exists_row:
                conn.execute(f"DELETE FROM {v6_tbl}")
        delete_order = (
            "person_resolution_external_reviews",
            "person_resolution_decisions",
            "mention_resolutions",
            "chain_node_candidates",
            "mashyakha_expansions",
            "chain_nodes",
            "chains",
            "hadith_commentaries",
            "hadith_split_reviews",
            "person_generations",
            "person_relations",
            "staged_chain_nodes",
            "staged_chains",
        )
        for tbl in delete_order:
            conn.execute(f"DELETE FROM {tbl}")
        for tbl in reversed(delete_order):
            conn.execute(f"INSERT INTO {tbl} SELECT * FROM bkp_db.{tbl}")
        for v6_tbl in V6_ADDITIVE_TABLES:
            if v6_tbl in bkp_v6_tables:
                exists_main = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (v6_tbl,)
                ).fetchone()
                if not exists_main:
                    ddl = conn.execute(
                        "SELECT sql FROM bkp_db.sqlite_master WHERE type='table' AND name=?",
                        (v6_tbl,),
                    ).fetchone()[0]
                    conn.execute(ddl)
                conn.execute(f"INSERT INTO {v6_tbl} SELECT * FROM bkp_db.{v6_tbl}")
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
    print(f"[RESTORED] All overlay tables and hadiths_fts restored cleanly from {backup_path}.")


def reconcile_kafi_commentary_alignments(db: Session) -> dict[str, int]:
    """Deterministically promote verified `needs_review` commentary rows & repair chapter-boundary inversions."""
    promoted = 0
    swapped = 0
    rows = db.scalars(
        select(HadithCommentary).where(
            HadithCommentary.match_status == "needs_review",
            HadithCommentary.hadith_id.is_(None),
            HadithCommentary.match_evidence_json.isnot(None),
        )
    ).all()
    for hc in rows:
        ev = hc.match_evidence_json if isinstance(hc.match_evidence_json, dict) else {}
        cand_uid = ev.get("candidate_public_id")
        if not cand_uid or not isinstance(cand_uid, str):
            continue
        hadith = db.scalar(select(Hadith).where(Hadith.public_id == cand_uid))
        if hadith is None:
            continue
        score = float(hc.match_score if hc.match_score is not None else (ev.get("report_match_score") or 0.0))
        existing = db.scalar(
            select(HadithCommentary).where(
                HadithCommentary.hadith_id == hadith.id,
                HadithCommentary.source_key == hc.source_key,
            )
        )
        if existing is None:
            if score >= 0.68:
                hc.hadith_id = hadith.id
                hc.match_status = "matched"
                if hc.match_score is None:
                    hc.match_score = score
                db.flush()
                promoted += 1
        elif existing.match_status == "matched":
            prev_seq = db.scalar(
                select(HadithCommentary.source_sequence).where(
                    HadithCommentary.hadith_id == hadith.id - 1,
                    HadithCommentary.source_key == hc.source_key,
                    HadithCommentary.match_status == "matched",
                )
            )
            next_seq = db.scalar(
                select(HadithCommentary.source_sequence).where(
                    HadithCommentary.hadith_id == hadith.id + 1,
                    HadithCommentary.source_key == hc.source_key,
                    HadithCommentary.match_status == "matched",
                )
            )
            if (
                prev_seq is not None
                and next_seq is not None
                and prev_seq < hc.source_sequence < next_seq
                and not (prev_seq < existing.source_sequence < next_seq)
                and score >= 0.80
            ):
                # Detach out-of-order row first to satisfy uq_hadith_commentaries_source_hadith
                existing.hadith_id = None
                existing.match_status = "needs_review"
                db.flush()
                hc.hadith_id = hadith.id
                hc.match_status = "matched"
                hc.match_method = "section_and_text_realigned"
                if hc.match_score is None:
                    hc.match_score = score
                db.flush()
                swapped += 1
    return {"promoted_unlinked": promoted, "swapped_monotonic_inversions": swapped}


def _resolve_unmapped_four_books_nodes(
    db: Session,
    *,
    changed_hadith_ids: list[int],
    quarantined_node_ids: set[int] | None = None,
) -> dict[str, int]:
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
                    ChainNode.node_type.in_(("named_narrator", "imam", "pronoun_relation")),
                    ~ChainNode.id.in_(existing_subq),
                )
                .order_by(ChainNode.chain_id, ChainNode.position)
            )
        )
    if not unmapped:
        return {"unmapped_seen": 0, "resolved": 0, "ambiguous": 0}

    lookup = build_person_lookup(db)
    resolve_fn = None
    try:
        from eshia_research.rijal import person_resolver as pr_mod

        resolve_fn = getattr(pr_mod, "resolve_surface_token", None)
    except Exception:
        resolve_fn = None

    resolved_cnt = 0
    ambig_cnt = 0
    prev_resolved_by_chain: dict[tuple[int, int], int] = {}
    for i in range(0, len(changed_hadith_ids), 500):
        chunk = changed_hadith_ids[i : i + 500]
        for cid_q, pos_q, pid_q in db.execute(
            select(ChainNode.chain_id, ChainNode.position, MentionResolution.person_id)
            .join(MentionResolution, MentionResolution.chain_node_id == ChainNode.id)
            .join(Chain, Chain.id == ChainNode.chain_id)
            .where(
                Chain.hadith_id.in_(chunk),
                MentionResolution.rank == 1,
                MentionResolution.status == "resolved",
                MentionResolution.person_id.isnot(None),
            )
        ).all():
            prev_resolved_by_chain[(int(cid_q), int(pos_q))] = int(pid_q)

    for nd in unmapped:
        tnorm = (nd.token_normalised or "").strip()
        if not tnorm:
            continue
        is_quarantined = nd.id is not None and int(nd.id) in quarantined_set
        # Father pronoun resolution (`أبيه`) when preceding son node is resolved!
        if nd.node_type == "pronoun_relation" and nd.relation_kind == "father" and not is_quarantined:
            son_pid = prev_resolved_by_chain.get((int(nd.chain_id), int(nd.position) - 1))
            if son_pid is not None and son_pid in lookup.father_of:
                f_pid, _ = lookup.father_of[son_pid]
                if f_pid is not None:
                    db.add(
                        MentionResolution(
                            chain_node_id=nd.id,
                            person_id=int(f_pid),
                            rank=1,
                            status="resolved",
                            method="father_relation_v6_post_split",
                            evidence_summary=f"Father of resolved son person_id={son_pid}.",
                            evidence_json={"son_person_id": son_pid},
                            resolver_version=PERSON_RESOLVER_VERSION,
                        )
                    )
                    prev_resolved_by_chain[(int(nd.chain_id), int(nd.position))] = int(f_pid)
                    resolved_cnt += 1
                    continue

        if nd.node_type == "pronoun_relation":
            continue

        winner = None
        ranked: list[tuple[int, str, int]] = []
        matched_form: str | None = None
        is_shared = False
        if resolve_fn is not None and not is_quarantined:
            res_obj = resolve_fn(lookup, tnorm, allow_nisba_strip=True)
            if hasattr(res_obj, "person_id"):
                winner = res_obj.person_id
                cands = list(
                    getattr(res_obj, "candidate_person_ids", None)
                    or getattr(res_obj, "candidate_ids", ())
                    or ()
                )
                meth = getattr(res_obj, "method", None) or "v6_surface"
                ranked = [(int(p), meth, len(cands)) for p in cands]
                matched_form = getattr(res_obj, "matched_form", None) or tnorm
                is_shared = getattr(res_obj, "status", "") == "ambiguous"
        if winner is None and not ranked:
            ranked, matched_form, is_shared = lookup.isnad_candidates(tnorm)
            if ranked and not (is_shared or is_quarantined):
                winner = lookup.decisive(ranked, matched_form)

        if winner is not None and not is_quarantined:
            db.add(
                MentionResolution(
                    chain_node_id=nd.id,
                    person_id=int(winner),
                    rank=1,
                    status="resolved",
                    method="surface_unique_v6_post_split",
                    evidence_summary=(
                        f"Resolved newly split token «{tnorm}» to "
                        f"{lookup.person_name_ar.get(int(winner))} (matched form «{matched_form}»)."
                    ),
                    evidence_json={"matched_form": matched_form},
                    resolver_version=PERSON_RESOLVER_VERSION,
                )
            )
            prev_resolved_by_chain[(int(nd.chain_id), int(nd.position))] = int(winner)
            resolved_cnt += 1
        elif ranked:
            for rank_idx, (pid, deriv, shared) in enumerate(ranked[:MAX_CANDIDATES], start=1):
                db.add(
                    MentionResolution(
                        chain_node_id=nd.id,
                        person_id=int(pid),
                        rank=rank_idx,
                        status="ambiguous",
                        method=f"surface_shared_{deriv}",
                        evidence_summary=(
                            f"Shared token «{tnorm}» candidate {rank_idx}: "
                            f"{lookup.person_name_ar.get(int(pid))} (shared={shared})."
                        ),
                        evidence_json={"matched_form": matched_form, "shared": shared},
                        resolver_version=PERSON_RESOLVER_VERSION,
                    )
                )
            ambig_cnt += 1
    db.flush()
    return {"unmapped_seen": len(unmapped), "resolved": resolved_cnt, "ambiguous": ambig_cnt}


def _verify_canonical_pillar_identities(db: Session) -> None:
    """Fail closed if any major classical pillar resolves to a descendant/homonym stub."""
    from eshia_research.models import Person
    from eshia_research.normalise import normalise_arabic_persian as _n
    from eshia_research.rijal.identity_links import same_person_clusters
    from eshia_research.stage2_extract import _build_stage2_pillar_context

    person_total = int(db.scalar(select(text("COUNT(*) FROM persons"))) or 0)
    if person_total < 1000:
        return
    clusters = same_person_clusters(db)
    pctx = _build_stage2_pillar_context(db, clusters, strict=True)
    expected_pillars = {
        _n("علي بن ابراهيم"): 7781,
        _n("الحسن بن محبوب"): 3063,
        _n("ابن محبوب"): 3063,
        _n("صفوان بن يحيي"): 5894,
        _n("ابن الوليد"): 10478,
        _n("سعد بن عبد الله"): 5027,
    }
    for form_norm, exp_pid in expected_pillars.items():
        got = pctx.unanimous_pillars.get(form_norm)
        exp_root = min(clusters.get(exp_pid, {exp_pid}))
        if got != exp_root:
            got_name = db.get(Person, got).canonical_name_ar if got else None
            raise RuntimeError(
                f"Pillar identity gate failed for «{form_norm}»: got person_id={got} ({got_name}), expected {exp_root}"
            )
    barqi_father = pctx.compiler_fathers.get("15101")
    exp_barqi_father = min(clusters.get(10647, {10647}))
    if barqi_father != exp_barqi_father:
        raise RuntimeError(
            f"Barqi compiler_father gate failed: got {barqi_father}, expected {exp_barqi_father}"
        )
    bad_son_links = int(
        db.execute(
            text(
                "SELECT COUNT(*) FROM staged_chain_nodes "
                "WHERE (surface_norm = :ali AND resolved_person_id = 680) "
                "   OR (surface_norm = :mahbub AND resolved_person_id = 2256) "
                "   OR (surface_norm = :safwan AND resolved_person_id IN (5093, 5896))"
            ),
            {
                "ali": _n("علي بن إبراهيم"),
                "mahbub": _n("الحسن بن محبوب"),
                "safwan": _n("صفوان"),
            },
        ).scalar()
        or 0
    )
    if bad_son_links > 0:
        raise RuntimeError(
            f"Staged chain nodes contain {bad_son_links} misattributed pillar links (680/2256/5093/5896)!"
        )


def run_v6_migration(
    db_path: Path,
    *,
    backup_dir: Path | None = None,
    explicit_backup_path: Path | None = None,
    cache_mb: int = 128,
) -> dict[str, Any]:
    from eshia_research.context_assertions import populate_report_context_assertions
    from eshia_research.library_rechain import (
        rebuild_report_registry,
        rechain_bihar_in_place,
        rechain_staged_books_in_place,
    )
    from eshia_research.lineage_graph import build_corpus_lineage_graph

    t0 = time.perf_counter()
    db_path = db_path.resolve()
    pre_db_bytes = db_path.stat().st_size
    b_dir = (backup_dir or (PKG_ROOT / "scratch_audit")).resolve()

    print(f"[INIT] Bound exclusively to SQLite file: {db_path} ({pre_db_bytes / (1024**3):.2f} GiB)")
    free_bytes = shutil.disk_usage(db_path.parent).free
    free_bkp_bytes = shutil.disk_usage(b_dir if b_dir.exists() else db_path.parent).free
    min_free_bytes = int(2.5 * (1024**3))
    if min(free_bytes, free_bkp_bytes) < min_free_bytes:
        raise RuntimeError(
            f"Insufficient free disk space for safe v6 migration: db_vol={free_bytes / (1024**3):.2f} GiB, "
            f"backup_vol={free_bkp_bytes / (1024**3):.2f} GiB (need >= 2.50 GiB)"
        )
    _verify_exclusive_write_access(db_path)
    pre_fp = _capture_cryptographic_immutability_fingerprint(db_path)
    print(f"       Pre-migration cryptographic raw SHA-256: {pre_fp}")

    backup_path = _create_timestamped_backup(
        db_path, b_dir, pre_fp, explicit_backup_path=explicit_backup_path
    )
    backup_bytes = backup_path.stat().st_size

    need_full_restore_on_exit = False
    bound_engine = None
    try:
        SessionBound = _make_bound_session_factory(db_path, cache_mb=cache_mb)
        bound_engine = SessionBound.kw["bind"]

        print("[1/7] Ensuring additive Usul16 v6 tables & indexes exist ...")
        Base.metadata.create_all(bound_engine)
        need_full_restore_on_exit = True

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

                print("[2/7] Reconciling Four Books continuations, re-tokenizing v6 chains, resolving split nodes, & aligning commentaries ...")
                cont_stats, _ = reconcile_four_books_page_continuations(
                    db, apply=True, commit=False
                )
                ch_stats = rebuild_chain_index_preserving_resolutions(
                    db, only_changed=True, commit=False
                )
                print(f"      Four Books chain rebuild stats: {ch_stats}")
                if ch_stats.dropped_surviving_token_decisions > 0:
                    raise RuntimeError(
                        f"ABORTING & ROLLING BACK: {ch_stats.dropped_surviving_token_decisions} reviewed decisions on surviving tokens would be dropped!"
                    )
                res_stats = _resolve_unmapped_four_books_nodes(
                    db,
                    changed_hadith_ids=ch_stats.changed_hadith_ids,
                    quarantined_node_ids=set(ch_stats.quarantined_node_ids),
                )
                comm_stats = reconcile_kafi_commentary_alignments(db)
                ext_added = reconcile_external_companion_identities(db, commit=False)
                tab_stats = build_tabaqat(db, commit=False)
                print(
                    f"      Post-split resolution={res_stats}; commentaries={comm_stats}; "
                    f"companion_links={ext_added}; tabaqat={tab_stats}"
                )

                print("[3/7] Re-chaining & person-resolving Bihar al-Anwar (49,629) + all 102 Stage-2 collections (261,189) in place ...")
                bihar_stats = rechain_bihar_in_place(db, commit=False)
                print(f"      Bihar rechain stats: {bihar_stats}")
                staged_stats = rechain_staged_books_in_place(db, commit=False)
                print(f"      Stage-2 102-book rechain stats: {staged_stats}")

                print("[4/7] Populating context assertions (matn-opening Ma'sum + cross-report ta'liq + Bihar 'wa-minhu') ...")
                ctx_stats = populate_report_context_assertions(db, commit=False)
                print(f"      Context assertions stats: {ctx_stats}")

                print("[4b/7] Rebuilding unified 351,596-row report_registry with chain & context dispositions ...")
                reg_stats = rebuild_report_registry(db, commit=False)
                print(f"      Unified report_registry stats: {reg_stats}")

                print("[5/7] Building 351k cross-book quotation, primary-parallel, and internal-repeat lineage graph ...")
                lin_stats = build_corpus_lineage_graph(db, commit=False)
                print(f"      Lineage graph stats: {lin_stats}")

                print("[6/7] Pre-commit foreign-key, rank-1 uniqueness, collective-rank, pillar-identity & cryptographic raw-source SHA-256 verification ...")
                _verify_canonical_pillar_identities(db)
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
                    raise RuntimeError(f"Duplicate rank=1 mention_resolutions rows: {dup_rank1}")
                dup_resolved = db.execute(
                    text(
                        "SELECT chain_node_id, resolver_version, COUNT(*) "
                        "FROM mention_resolutions WHERE status = 'resolved' "
                        "GROUP BY chain_node_id, resolver_version HAVING COUNT(*) > 1 LIMIT 10"
                    )
                ).fetchall()
                if dup_resolved:
                    raise RuntimeError(f"Multiple resolved mention_resolutions rows: {dup_resolved}")
                null_rev_dec = int(
                    db.execute(
                        text(
                            "SELECT COUNT(*) FROM person_resolution_external_reviews WHERE decision_id IS NULL"
                        )
                    ).scalar()
                    or 0
                )
                if null_rev_dec > 0:
                    raise RuntimeError(f"External reviews missing decision_id: {null_rev_dec}")
                post_4b_rank1_collective_hids = {
                    int(r[0])
                    for r in db.execute(
                        text(
                            "SELECT DISTINCT c.hadith_id "
                            "FROM chains c "
                            "JOIN hadiths h ON h.id = c.hadith_id "
                            "JOIN books b ON b.id = h.book_id "
                            "JOIN chain_nodes cn ON cn.chain_id = c.id "
                            "JOIN mention_resolutions m ON m.chain_node_id = cn.id "
                            "WHERE b.source_book_id IN ('11005','11021','10083','11002') "
                            "  AND m.rank = 1 AND m.status = 'via_collective'"
                        )
                    ).fetchall()
                }
                gained_rank1_collective = sorted(
                    post_4b_rank1_collective_hids - pre_rank1_collective_hids
                )
                if gained_rank1_collective:
                    raise RuntimeError(
                        f"Four Books reports gained rank=1 via_collective rows: {gained_rank1_collective[:15]}"
                    )
                in_tx_fp = _capture_in_transaction_fingerprint(db)
                if in_tx_fp != pre_fp:
                    raise RuntimeError(
                        f"PRE-COMMIT CRYPTOGRAPHIC IMMUTABILITY VIOLATION! pre={pre_fp} vs in_tx={in_tx_fp}"
                    )

                db.commit()
                print("      Atomic v6 relational transaction committed cleanly!")
            except BaseException:
                db.rollback()
                raise

        with SessionBound() as db:
            print("[7/7] Rebuilding hadiths_fts via atomic shadow swap, running ANALYZE & verifying post-commit SHA-256 ...")
            fts_stats = rebuild_fts_indexes(db, tables=[FTS_HADITHS_TABLE], commit=True)
            db.execute(text("ANALYZE"))
            db.commit()
            fk_after = db.execute(text("PRAGMA foreign_key_check")).fetchall()
            if fk_after:
                raise RuntimeError(f"Foreign key violations after FTS rebuild: {fk_after[:10]}")

        post_fp = _capture_cryptographic_immutability_fingerprint(db_path)
        if post_fp != pre_fp:
            raise RuntimeError(
                f"POST-COMMIT CRYPTOGRAPHIC IMMUTABILITY VIOLATION! pre={pre_fp} vs post={post_fp}"
            )
        need_full_restore_on_exit = False
    except BaseException:
        if bound_engine is not None:
            bound_engine.dispose()
            bound_engine = None
        if need_full_restore_on_exit:
            print(
                f"[ROLLBACK] Unsuccessful exit during v6 migration; restoring pre-migration state from {backup_path} ..."
            )
            _restore_from_backup(db_path, backup_path)
        raise
    finally:
        if bound_engine is not None:
            bound_engine.dispose()

    elapsed = time.perf_counter() - t0
    peak_rss = _peak_rss_mb()
    post_db_bytes = db_path.stat().st_size
    print(
        f"[DONE] Usul16 v6 full-library migration completed cleanly in {elapsed:.1f}s "
        f"(peak_rss={peak_rss:.1f} MiB, backup={backup_bytes / (1024**2):.1f} MiB, "
        f"db_delta={(post_db_bytes - pre_db_bytes) / (1024**2):+.1f} MiB)."
    )
    return {
        "backup_path": str(backup_path),
        "backup_size_mb": round(backup_bytes / (1024**2), 1),
        "pre_db_size_mb": round(pre_db_bytes / (1024**2), 1),
        "post_db_size_mb": round(post_db_bytes / (1024**2), 1),
        "peak_rss_mb": peak_rss,
        "elapsed_seconds": round(elapsed, 2),
        "raw_fingerprint": post_fp,
        "continuations_applied": cont_stats.applied_count,
        "four_books_rebuilt_hadiths": len(ch_stats.changed_hadith_ids),
        "commentaries": comm_stats,
        "bihar": bihar_stats,
        "staged": staged_stats,
        "registry": reg_stats,
        "context_assertions": ctx_stats,
        "lineage": lin_stats,
        "fts_hadiths_indexed": fts_stats.hadiths_indexed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Atomic Usul16 v6 Full-Library SQLite Migration.")
    parser.add_argument("--db-path", type=Path, default=None, help="Explicit path to eshia_research.db")
    parser.add_argument("--backup-dir", type=Path, default=None, help="Directory for overlay backups")
    parser.add_argument("--backup-path", type=Path, default=None, help="Explicit backup SQLite file path")
    parser.add_argument(
        "--restore",
        action="store_true",
        help="Restore overlay tables from --backup-path (or v6_pre_migration_latest.json)",
    )
    args = parser.parse_args()

    target_db = (args.db_path or resolve_database_path()).resolve()
    b_dir = (args.backup_dir or (PKG_ROOT / "scratch_audit")).resolve()

    if args.restore:
        if args.backup_path is not None:
            b_path = args.backup_path.resolve()
        else:
            latest_ptr = b_dir / "v6_pre_migration_latest.json"
            if not latest_ptr.exists():
                raise FileNotFoundError(f"No latest backup manifest at {latest_ptr}")
            b_path = Path(json.loads(latest_ptr.read_text(encoding="utf-8"))["backup_path"]).resolve()
        _restore_from_backup(target_db, b_path)
        return

    summary = run_v6_migration(
        target_db,
        backup_dir=b_dir,
        explicit_backup_path=args.backup_path,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
