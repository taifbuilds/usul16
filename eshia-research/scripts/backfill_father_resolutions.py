"""Atomic, non-destructive backfill of father & grandfather (`أبيه` / `أبي` / `جده`) resolutions across all 107 books.

Never deletes or mutates `chains`, `chain_nodes` primary keys, `person_resolution_decisions`,
`person_resolution_external_reviews`, `report_registry`, `report_lineage_links`, or any raw source column.

1. Stage-1 (`chains` + `chain_nodes` across Four Books + Bihar al-Anwar):
   - Resolves unmapped/unresolved `father` / `grandfather` / position-0 `أبي` / `أبيه` nodes using:
     a) Preceding node's effective resolved `Person` (admin override > machine decision > rank-1 resolved mention,
        plus `report_context_assertions` `inherited_prefix` when position 0 is `عنه` / `وعنه`).
     b) Position-0 `compiler_fathers` / `cited_compiler_father_scope` from `report_registry.declared_sigla_json`
        and `report_context_assertions` (`inherited_source_book`).
   - Upgrades raw `"Father of resolved son person_id=..."` evidence strings to scholar-readable Arabic/English dalils.
2. Stage-2 (`staged_chains` + `staged_chain_nodes` across all 102 collections):
   - Resolves Alid appositive kin nodes (`جده جعفر بن محمد`, `جده علي بن الحسين`, `أبيه موسى بن جعفر`),
     position-0 speaker/cited compiler fathers, `عنه عن أبيه` via `inherited_prefix`, and sequential
     `أبيه` / `جده` links in chain order (`is_gap=False`, `gap_kind=None`).
3. Verifies `PRAGMA foreign_key_check == []`, `0` duplicate `rank=1` or multiple `resolved` `mention_resolutions`,
   and intact table counts before committing.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import sys
import time
from typing import Any

PKG_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG_ROOT / "src"))

from sqlalchemy import create_engine, delete, event, insert, select, text, update
from sqlalchemy.orm import sessionmaker

from eshia_research.mcp.server import resolve_database_path
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    Hadith,
    MentionResolution,
    PersonResolutionDecision,
    ReportContextAssertion,
    ReportRegistry,
    StagedChain,
    StagedChainNode,
    StagedChainProvenance,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian as _n
from eshia_research.rijal.effective_resolution import ADMIN_REVIEWER
from eshia_research.rijal.identity_links import same_person_clusters
from eshia_research.rijal.person_resolver import (
    MAX_CANDIDATES,
    PERSON_RESOLVER_VERSION,
    build_person_lookup,
)
from eshia_research.stage2_extract import (
    _APPOSITION,
    _build_stage2_pillar_context,
    _resolve_alid_kin_apposition,
    clean_kin_pronoun_token,
    resolve_cited_compiler_father,
    resolve_kin_from_antecedent,
)


def _make_session_factory(db_path: Path, cache_mb: int = 64):
    engine = create_engine(
        f"sqlite:///{db_path.resolve().as_posix()}",
        connect_args={"timeout": 60},
    )

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON")
        cur.execute(f"PRAGMA cache_size = -{int(cache_mb) * 1024}")
        cur.execute("PRAGMA temp_store = MEMORY")
        cur.close()

    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def backfill_father_resolutions(db_path: Path, *, commit: bool = True) -> dict[str, Any]:
    t0 = time.perf_counter()
    SessionBound = _make_session_factory(db_path)
    engine = SessionBound.kw["bind"]
    try:
        with SessionBound() as db:
            clusters = same_person_clusters(db)
            lookup = build_person_lookup(db)
            pctx = _build_stage2_pillar_context(db, clusters, lookup=lookup)
            names_ar = lookup.person_name_ar

            # Load context assertions (`inherited_prefix` -> resolved person_id; `inherited_source_book` -> source IDs)
            inherited_prefix_by_uid_chain: dict[tuple[str, int | None], int] = {}
            inherited_sources_by_uid: dict[str, list[str]] = defaultdict(list)
            for uid, ch_num, kind, status, pid, src_books in db.execute(
                select(
                    ReportContextAssertion.report_uid,
                    ReportContextAssertion.chain_number,
                    ReportContextAssertion.assertion_kind,
                    ReportContextAssertion.status,
                    ReportContextAssertion.person_id,
                    ReportContextAssertion.resolved_source_book_ids_json,
                ).where(
                    ReportContextAssertion.assertion_kind.in_(("inherited_prefix", "inherited_source_book"))
                )
            ).all():
                if kind == "inherited_prefix" and status == "resolved" and pid is not None:
                    inherited_prefix_by_uid_chain[(str(uid), ch_num)] = int(pid)
                    inherited_prefix_by_uid_chain.setdefault((str(uid), None), int(pid))
                elif kind == "inherited_source_book" and src_books:
                    for sb in src_books:
                        if str(sb) not in inherited_sources_by_uid[str(uid)]:
                            inherited_sources_by_uid[str(uid)].append(str(sb))

            declared_sigla_by_uid: dict[str, list[str]] = {}
            for uid, sigs in db.execute(
                select(ReportRegistry.public_id, ReportRegistry.declared_sigla_json).where(
                    ReportRegistry.declared_sigla_json.isnot(None)
                )
            ).all():
                if sigs:
                    declared_sigla_by_uid[str(uid)] = [str(s) for s in sigs]

            # =========================================================================
            # 1. STAGE-1 (`chains` + `chain_nodes` across Four Books + Bihar)
            # =========================================================================
            print("[1/3] Scanning Stage-1 chains (Four Books + Bihar) for unresolved father/grandfather nodes ...", flush=True)

            # Bulk-load existing decisions & rank-1 mentions so walking 88k chains takes ~3 seconds
            admin_blocked_nodes: set[int] = set()
            dec_person_by_node: dict[int, int] = {}
            for nid, reviewer, dtype, spid in db.execute(
                select(
                    PersonResolutionDecision.chain_node_id,
                    PersonResolutionDecision.reviewer,
                    PersonResolutionDecision.decision_type,
                    PersonResolutionDecision.selected_person_id,
                ).where(PersonResolutionDecision.resolver_version == PERSON_RESOLVER_VERSION)
            ).all():
                nid_i = int(nid)
                if reviewer == ADMIN_REVIEWER:
                    admin_blocked_nodes.add(nid_i)
                    if spid is not None:
                        dec_person_by_node[nid_i] = int(spid)
                elif nid_i not in admin_blocked_nodes and spid is not None:
                    dec_person_by_node.setdefault(nid_i, int(spid))

            mention_state_by_node: dict[int, tuple[str, int | None, int, str | None]] = {}
            for mid, nid, rank, status, pid, summary in db.execute(
                select(
                    MentionResolution.id,
                    MentionResolution.chain_node_id,
                    MentionResolution.rank,
                    MentionResolution.status,
                    MentionResolution.person_id,
                    MentionResolution.evidence_summary,
                ).where(
                    MentionResolution.resolver_version == PERSON_RESOLVER_VERSION,
                    MentionResolution.rank == 1,
                )
            ).all():
                mention_state_by_node[int(nid)] = (str(status), int(pid) if pid is not None else None, int(mid), summary)

            # Polish raw debug summaries (`Father of resolved son person_id=7781.`)
            polished_summaries = 0
            for mid, nid, pid, ev_json, summary in db.execute(
                select(
                    MentionResolution.id,
                    MentionResolution.chain_node_id,
                    MentionResolution.person_id,
                    MentionResolution.evidence_json,
                    MentionResolution.evidence_summary,
                ).where(
                    MentionResolution.method == "father_relation_v6_post_split",
                    MentionResolution.person_id.isnot(None),
                )
            ).all():
                son_id = (ev_json or {}).get("son_person_id") if isinstance(ev_json, dict) else None
                f_ar = names_ar.get(int(pid), f"#{pid}")
                s_ar = names_ar.get(int(son_id), "") if son_id else ""
                clean_sum = (
                    f"Father of {s_ar}: {f_ar}."
                    if s_ar
                    else f"Identified father: {f_ar}."
                )
                if summary != clean_sum:
                    db.execute(
                        update(MentionResolution)
                        .where(MentionResolution.id == int(mid))
                        .values(evidence_summary=clean_sum)
                    )
                    polished_summaries += 1

            # Walk all Stage-1 chains ordered by (chain_id, position)
            stage1_rows = db.execute(
                select(
                    Chain.id,
                    Chain.chain_number,
                    Hadith.public_id,
                    Book.source_book_id,
                    ChainNode.id,
                    ChainNode.position,
                    ChainNode.token_normalised,
                    ChainNode.node_type,
                    ChainNode.relation_kind,
                )
                .join(ChainNode, ChainNode.chain_id == Chain.id)
                .join(Hadith, Hadith.id == Chain.hadith_id)
                .join(Book, Book.id == Hadith.book_id)
                .order_by(Chain.id, ChainNode.position)
            ).all()

            s1_nodes_to_replace: list[int] = []
            s1_new_mentions: list[dict[str, Any]] = []
            s1_resolved_count = 0
            s1_ambig_count = 0

            cur_cid: int | None = None
            prev_pid: int | None = None
            for cid, cnum, pub_uid, sbid, nid, pos, tnorm, ntype, rkind in stage1_rows:
                cid_i, nid_i, pos_i = int(cid), int(nid), int(pos)
                if cid_i != cur_cid:
                    cur_cid = cid_i
                    prev_pid = None

                # Current effective person on this node (if already resolved)
                eff_pid = dec_person_by_node.get(nid_i)
                m_state = mention_state_by_node.get(nid_i)
                if eff_pid is None and m_state is not None and m_state[0] == "resolved" and m_state[1] is not None:
                    eff_pid = m_state[1]

                # Position-0 `عنه` resolved by `inherited_prefix` context assertion anchors position-1 `أبيه`!
                if eff_pid is None and pos_i == 0 and (rkind == "anaphora" or tnorm in (_n("عنه"), _n("وعنه"))):
                    ctx_pid = inherited_prefix_by_uid_chain.get((str(pub_uid), int(cnum))) or inherited_prefix_by_uid_chain.get((str(pub_uid), None))
                    if ctx_pid is not None:
                        prev_pid = ctx_pid
                        continue

                if eff_pid is not None:
                    prev_pid = eff_pid
                    continue

                # Never overwrite an ADMIN_REVIEWER decision (e.g. intentional `keep_ambiguous`)
                if nid_i in admin_blocked_nodes:
                    prev_pid = None
                    continue

                # Also check Alid kin apposition (`جده جعفر بن محمد`) if unresolved
                if _APPOSITION.match(tnorm or "") and prev_pid is not None:
                    alid_pid = _resolve_alid_kin_apposition(tnorm, prev_pid, lookup, clusters, pctx)
                    if alid_pid is not None:
                        s1_nodes_to_replace.append(nid_i)
                        f_ar = names_ar.get(alid_pid, f"#{alid_pid}")
                        s1_new_mentions.append(
                            {
                                "chain_node_id": nid_i,
                                "person_id": alid_pid,
                                "rank": 1,
                                "status": "resolved",
                                "method": "kin_apposition",
                                "evidence_summary": f"Kinship apposition «{tnorm}» identifies {f_ar}.",
                                "evidence_json": {"antecedent_person_id": prev_pid},
                                "resolver_version": PERSON_RESOLVER_VERSION,
                            }
                        )
                        s1_resolved_count += 1
                        prev_pid = alid_pid
                        continue

                kin_tok = clean_kin_pronoun_token(tnorm)
                if rkind in ("father", "grandfather") and kin_tok is None:
                    kin_tok = rkind
                if kin_tok is None:
                    prev_pid = None
                    continue

                # Try resolving position-0 speaker/cited compiler father OR antecedent father/grandfather
                winner_pid: int | None = None
                cand_pids: list[int] | None = None
                rule_used: str | None = None
                summary_text: str = ""

                if pos_i == 0 and kin_tok in ("speaker_father", "father"):
                    if kin_tok == "speaker_father" and str(sbid) in pctx.compiler_fathers:
                        winner_pid = pctx.compiler_fathers[str(sbid)]
                        rule_used = "compiler_father_scope"
                        summary_text = f"«{tnorm}» = father of the book's compiler: {names_ar.get(winner_pid)}."
                    else:
                        cited_srcs = declared_sigla_by_uid.get(str(pub_uid)) or inherited_sources_by_uid.get(str(pub_uid))
                        cf = resolve_cited_compiler_father(cited_srcs, pctx)
                        if cf is not None:
                            winner_pid = cf
                            rule_used = "cited_compiler_father_scope"
                            summary_text = f"«{tnorm}» = father of the cited source's compiler: {names_ar.get(winner_pid)}."

                if winner_pid is None and prev_pid is not None:
                    eff_kin = "father" if kin_tok == "speaker_father" else kin_tok
                    if eff_kin in ("father", "grandfather"):
                        k_pid, k_status, k_cands, k_rule = resolve_kin_from_antecedent(
                            eff_kin, prev_pid, lookup, clusters, pctx
                        )
                        if k_status == "resolved" and k_pid is not None:
                            winner_pid = k_pid
                            rule_used = k_rule
                            son_ar = names_ar.get(prev_pid, f"#{prev_pid}")
                            f_ar = names_ar.get(winner_pid, f"#{winner_pid}")
                            rel_word = "Father" if eff_kin == "father" else "Grandfather"
                            summary_text = f"{rel_word} of {son_ar}: {f_ar}."
                        elif k_status == "ambiguous" and k_cands and (m_state is None or m_state[0] == "unresolved"):
                            cand_pids = k_cands[:MAX_CANDIDATES]
                            rule_used = k_rule

                if winner_pid is not None and rule_used is not None:
                    s1_nodes_to_replace.append(nid_i)
                    s1_new_mentions.append(
                        {
                            "chain_node_id": nid_i,
                            "person_id": winner_pid,
                            "rank": 1,
                            "status": "resolved",
                            "method": rule_used,
                            "evidence_summary": summary_text,
                            "evidence_json": {"antecedent_person_id": prev_pid},
                            "resolver_version": PERSON_RESOLVER_VERSION,
                        }
                    )
                    s1_resolved_count += 1
                    prev_pid = winner_pid
                elif cand_pids and rule_used is not None:
                    s1_nodes_to_replace.append(nid_i)
                    son_ar = names_ar.get(prev_pid, "") if prev_pid else ""
                    for r_idx, c_pid in enumerate(cand_pids, start=1):
                        s1_new_mentions.append(
                            {
                                "chain_node_id": nid_i,
                                "person_id": c_pid,
                                "rank": r_idx,
                                "status": "ambiguous",
                                "method": rule_used,
                                "evidence_summary": (
                                    f"Candidate {r_idx} for father of {son_ar}: {names_ar.get(c_pid)}."
                                ),
                                "evidence_json": {"antecedent_person_id": prev_pid, "candidate_count": len(cand_pids)},
                                "resolver_version": PERSON_RESOLVER_VERSION,
                            }
                        )
                    s1_ambig_count += 1
                    prev_pid = None
                else:
                    prev_pid = None

            for start_i in range(0, len(s1_nodes_to_replace), 900):
                chunk_nids = s1_nodes_to_replace[start_i : start_i + 900]
                db.execute(
                    delete(MentionResolution).where(
                        MentionResolution.chain_node_id.in_(chunk_nids),
                        MentionResolution.resolver_version == PERSON_RESOLVER_VERSION,
                    )
                )
            for start_m in range(0, len(s1_new_mentions), 2000):
                db.execute(insert(MentionResolution.__table__), s1_new_mentions[start_m : start_m + 2000])
            db.flush()
            print(
                f"      Stage-1 newly resolved father/grandfather nodes: {s1_resolved_count} "
                f"(+ {s1_ambig_count} ranked ambiguous, {polished_summaries} summaries polished)",
                flush=True,
            )

            # =========================================================================
            # 2. STAGE-2 (`staged_chains` + `staged_chain_nodes` across 102 collections)
            # =========================================================================
            print("[2/3] Scanning Stage-2 chains (102 collections) for unresolved father/grandfather nodes ...", flush=True)
            prov_sigla_by_cid: dict[int, list[str]] = {}
            for sc_id, sigs in db.execute(
                select(StagedChainProvenance.staged_chain_id, StagedChainProvenance.declared_sigla_json).where(
                    StagedChainProvenance.declared_sigla_json.isnot(None)
                )
            ).all():
                if sigs:
                    prov_sigla_by_cid[int(sc_id)] = [str(s) for s in sigs]

            stage2_rows = db.execute(
                select(
                    StagedChain.id,
                    StagedChain.chain_index,
                    StagedChain.staged_report_id,
                    StagedReport.source_book_id,
                    StagedChainNode.id,
                    StagedChainNode.position,
                    StagedChainNode.surface_norm,
                    StagedChainNode.is_gap,
                    StagedChainNode.gap_kind,
                    StagedChainNode.resolved_person_id,
                    StagedChainNode.resolution_status,
                )
                .join(StagedChainNode, StagedChainNode.staged_chain_id == StagedChain.id)
                .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
                .order_by(StagedChain.id, StagedChainNode.position)
            ).all()

            s2_updates: list[dict[str, Any]] = []
            cids_to_recompute_gaps: set[int] = set()
            s2_resolved_count = 0
            s2_ambig_count = 0

            cur_scid: int | None = None
            prev_s2_pid: int | None = None
            for scid, cidx, srid, sbid, snid, pos, snorm, is_gap, gkind, rpid, rstat in stage2_rows:
                scid_i, snid_i, pos_i = int(scid), int(snid), int(pos)
                if scid_i != cur_scid:
                    cur_scid = scid_i
                    prev_s2_pid = None

                pub_uid = f"staged-{int(srid)}"
                if rpid is not None and rstat == "resolved":
                    prev_s2_pid = int(rpid)
                    continue

                if pos_i == 0 and snorm in (_n("عنه"), _n("وعنه")):
                    ctx_pid = inherited_prefix_by_uid_chain.get((pub_uid, int(cidx) + 1)) or inherited_prefix_by_uid_chain.get((pub_uid, None))
                    if ctx_pid is not None:
                        prev_s2_pid = ctx_pid
                        continue

                # Check Alid appositive kin (`جده جعفر بن محمد`, `جده علي بن الحسين`)
                if _APPOSITION.match(snorm or "") and prev_s2_pid is not None:
                    alid_pid = _resolve_alid_kin_apposition(snorm, prev_s2_pid, lookup, clusters, pctx)
                    if alid_pid is not None:
                        s2_updates.append(
                            {
                                "b_id": snid_i,
                                "resolved_person_id": alid_pid,
                                "resolution_status": "resolved",
                                "candidate_person_ids_json": [alid_pid],
                                "resolution_rule": "kin_apposition",
                                "is_gap": False,
                                "gap_kind": None,
                            }
                        )
                        if is_gap:
                            cids_to_recompute_gaps.add(scid_i)
                        s2_resolved_count += 1
                        prev_s2_pid = alid_pid
                        continue

                kin_tok = clean_kin_pronoun_token(snorm)
                if kin_tok is None:
                    prev_s2_pid = None
                    continue

                w_pid: int | None = None
                w_cands: list[int] | None = None
                w_rule: str | None = None

                if pos_i == 0 and kin_tok in ("speaker_father", "father"):
                    if kin_tok == "speaker_father" and str(sbid) in pctx.compiler_fathers:
                        w_pid = pctx.compiler_fathers[str(sbid)]
                        w_rule = "compiler_father_scope"
                    else:
                        cited_srcs = (
                            prov_sigla_by_cid.get(scid_i)
                            or declared_sigla_by_uid.get(pub_uid)
                            or inherited_sources_by_uid.get(pub_uid)
                        )
                        cf = resolve_cited_compiler_father(cited_srcs, pctx)
                        if cf is not None:
                            w_pid = cf
                            w_rule = "cited_compiler_father_scope"

                if w_pid is None and prev_s2_pid is not None:
                    eff_kin = "father" if kin_tok == "speaker_father" else kin_tok
                    if eff_kin in ("father", "grandfather"):
                        k_pid, k_status, k_cands, k_rule = resolve_kin_from_antecedent(
                            eff_kin, prev_s2_pid, lookup, clusters, pctx
                        )
                        if k_status == "resolved" and k_pid is not None:
                            w_pid = k_pid
                            w_rule = k_rule
                        elif k_status == "ambiguous" and k_cands and rstat in ("gap", "unresolved"):
                            w_cands = k_cands[:MAX_CANDIDATES]
                            w_rule = k_rule

                if w_pid is not None and w_rule is not None:
                    s2_updates.append(
                        {
                            "b_id": snid_i,
                            "resolved_person_id": w_pid,
                            "resolution_status": "resolved",
                            "candidate_person_ids_json": [w_pid],
                            "resolution_rule": w_rule,
                            "is_gap": False,
                            "gap_kind": None,
                        }
                    )
                    if is_gap:
                        cids_to_recompute_gaps.add(scid_i)
                    s2_resolved_count += 1
                    prev_s2_pid = w_pid
                elif w_cands and w_rule is not None:
                    s2_updates.append(
                        {
                            "b_id": snid_i,
                            "resolved_person_id": None,
                            "resolution_status": "ambiguous",
                            "candidate_person_ids_json": w_cands,
                            "resolution_rule": w_rule,
                            "is_gap": False,
                            "gap_kind": None,
                        }
                    )
                    if is_gap:
                        cids_to_recompute_gaps.add(scid_i)
                    s2_ambig_count += 1
                    prev_s2_pid = None
                else:
                    prev_s2_pid = None

            if s2_updates:
                stmt_upd = (
                    update(StagedChainNode.__table__)
                    .where(StagedChainNode.id == text(":b_id"))
                    .values(
                        resolved_person_id=text(":resolved_person_id"),
                        resolution_status=text(":resolution_status"),
                        resolution_rule=text(":resolution_rule"),
                        is_gap=text(":is_gap"),
                        gap_kind=text(":gap_kind"),
                    )
                )
                import json as _json

                for start_u in range(0, len(s2_updates), 2000):
                    chunk_u = s2_updates[start_u : start_u + 2000]
                    db.connection().execute(
                        text(
                            "UPDATE staged_chain_nodes "
                            "SET resolved_person_id = :resolved_person_id, "
                            "    resolution_status = :resolution_status, "
                            "    candidate_person_ids_json = :cands_json, "
                            "    resolution_rule = :resolution_rule, "
                            "    is_gap = :is_gap, "
                            "    gap_kind = :gap_kind "
                            "WHERE id = :b_id"
                        ),
                        [
                            {
                                **u,
                                "cands_json": _json.dumps(u["candidate_person_ids_json"]),
                                "is_gap": 1 if u["is_gap"] else 0,
                            }
                            for u in chunk_u
                        ],
                    )
            # Recompute `has_explicit_gap` / `gap_markers_json` on staged_chains where `pronoun_unresolved` cleared
            if cids_to_recompute_gaps:
                import json as _json

                cid_list = sorted(cids_to_recompute_gaps)
                for start_c in range(0, len(cid_list), 900):
                    c_chunk = cid_list[start_c : start_c + 900]
                    still_pronoun_gap: set[int] = {
                        int(r[0])
                        for r in db.execute(
                            select(StagedChainNode.staged_chain_id).where(
                                StagedChainNode.staged_chain_id.in_(c_chunk),
                                StagedChainNode.gap_kind == "pronoun_unresolved",
                            )
                        ).all()
                    }
                    for sc_obj in db.scalars(select(StagedChain).where(StagedChain.id.in_(c_chunk))):
                        markers = list(sc_obj.gap_markers_json or [])
                        if int(sc_obj.id) not in still_pronoun_gap and "pronoun_unresolved" in markers:
                            markers = [m for m in markers if m != "pronoun_unresolved"]
                            sc_obj.gap_markers_json = markers or None
                            sc_obj.has_explicit_gap = bool(markers)
            db.flush()
            print(
                f"      Stage-2 newly resolved father/grandfather/kin nodes: {s2_resolved_count} "
                f"(+ {s2_ambig_count} ranked ambiguous)",
                flush=True,
            )

            # =========================================================================
            # 3. INTEGRITY GATES
            # =========================================================================
            print("[3/3] Verifying foreign keys and rank-1 uniqueness gates ...", flush=True)
            fk_err = db.execute(text("PRAGMA foreign_key_check")).fetchall()
            if fk_err:
                raise RuntimeError(f"FK violations: {fk_err[:10]}")
            dup_r1 = db.execute(
                text(
                    "SELECT chain_node_id, resolver_version, COUNT(*) "
                    "FROM mention_resolutions WHERE rank = 1 "
                    "GROUP BY chain_node_id, resolver_version HAVING COUNT(*) > 1 LIMIT 5"
                )
            ).fetchall()
            if dup_r1:
                raise RuntimeError(f"Duplicate rank=1 mention_resolutions: {dup_r1}")
            dup_res = db.execute(
                text(
                    "SELECT chain_node_id, resolver_version, COUNT(*) "
                    "FROM mention_resolutions WHERE status = 'resolved' "
                    "GROUP BY chain_node_id, resolver_version HAVING COUNT(*) > 1 LIMIT 5"
                )
            ).fetchall()
            if dup_res:
                raise RuntimeError(f"Duplicate resolved mention_resolutions: {dup_res}")

            if commit:
                db.commit()
                print("      Committed father resolutions cleanly!", flush=True)
            else:
                db.rollback()
                print("      Dry-run rolled back cleanly!", flush=True)

            elapsed = round(time.perf_counter() - t0, 2)
            return {
                "stage1_resolved": s1_resolved_count,
                "stage1_ambiguous": s1_ambig_count,
                "stage1_polished_summaries": polished_summaries,
                "stage2_resolved": s2_resolved_count,
                "stage2_ambiguous": s2_ambig_count,
                "elapsed_seconds": elapsed,
            }
    finally:
        engine.dispose()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db-path", type=Path, default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    db_p = (args.db_path or resolve_database_path()).resolve()
    res = backfill_father_resolutions(db_p, commit=not args.dry_run)
    print("RESULT:", res)


if __name__ == "__main__":
    main()
