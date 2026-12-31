"""Deterministic witness-ledger calculator for Usul16 v3.1 forensic audits.

Eliminates LLM hand-counting drift and cross-witness narrative blending by
computing exact witness totals, per-book breakdowns, deduplicated companion
endpoints immediately below the Ma'sum, shared lower links across BOTH
endpoint and intermediary positions (e.g. Sama'a appearing directly and as an
intermediary for Abu Basir), narrator profiles, and per-witness SHA-256
snippet fingerprints strictly read-only against SQLite (`eshia_research.db`).
"""

from __future__ import annotations

from collections import defaultdict
import hashlib
import re
from typing import Any

from sqlalchemy import or_, select, tuple_
from sqlalchemy.orm import Session, joinedload, selectinload

from eshia_research.compiler_dependency import (
    COMPILER_BY_BOOK_ID,
    detect_compilers_in_chain,
    segment_matn_spans,
    texts_share_report_matn,
    verify_proposition_in_witness,
)
from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.witness_eligibility import is_primary_witness_eligible
from eshia_research.discourse_layers import segment_hadith_discourse
from eshia_research.effective_reports import get_effective_hadith_text, is_retired_hadith
from eshia_research.fts import search_hadiths_fts, search_staged_reports_fts
from eshia_research.forensic_sweep import (
    _load_compiler_priors,
    _load_teacher_student_priors,
    _programmatic_rijal_join,
)
from eshia_research.isnad.tokenizer import split_gap_marker
from eshia_research.mcp.audit import (
    _RAF_OR_IRSAL_PHRASE_RE,
    _cached_same_person_clusters,
    _manifest_for_book,
    infer_fixed_masum_tabaqa,
    pure_biographical_anchor_bounds,
    quarantined_source_book_ids,
)
from eshia_research.models import (
    Book,
    Chain,
    Hadith,
    HadithGrading,
    HadithSplitReview,
    MashyakhaExpansion,
    MentionResolution,
    Person,
    PersonGeneration,
    PersonRelation,
    RijalEntry,
    RijalStatement,
    StagedChain,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.report_groups import ReportItem, _lookups, load_report_items
from eshia_research.rijal.effective_resolution import (
    ADMIN_REVIEWER,
    apply_admin_decision,
    load_admin_decisions,
)
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.rijal.tabaqat import RELIABLE_GEN_METHODS
from eshia_research.stage2_extract import COMPILER_DEATH_AH, strip_cross_ref_suffix

_STAGED_UID_RE = re.compile(r"^(?:staged-|(?:staged|collection):(?:.+:)?)(\d+)$")
_BACKREF_SURFACES = frozenset(
    normalise_arabic_persian(x)
    for x in ("عنه", "وعنه", "وبهذا الإسناد", "بهذا الإسناد", "عنهما", "وعنهما")
)
_BOOK_PRIMARY_ORDER: dict[str, int] = {
    "11005": 1,
    "11021": 2,
    "10083": 3,
    "11002": 4,
}
_MASUM_SURFACE_RE = re.compile(
    normalise_arabic_persian(
        r"^(?:رسول\s+الله|النبي|امير\s+المومنين|ابي\s+عبد\s+الله|ابو\s+عبد\s+الله|"
        r"ابي\s+جعفر|ابو\s+جعفر|ابي\s+الحسن|ابو\s+الحسن|الرضا|الصادق|الباقر|"
        r"الكاظم|العسكري|العالم|احدهما|علي\s+بن\s+الحسين|موسي\s+بن\s+جعفر|"
        r"علي\s+بن\s+موسي|محمد\s+بن\s+علي\s+الباقر|جعفر\s+بن\s+محمد\s+الصادق|"
        r"ابيه\s+عن\s+ابائه)(?:\s+(?:ع|عليه\s+السلام|عليهما\s+السلام|ص|صلي\s+الله\s+عليه\s+واله))?$"
    )
)
_GAP_OR_PRONOUN_TYPES = frozenset({"unknown_person", "pronoun_relation", "collective_phrase"})
_ANONYMOUS_INTERMEDIARY_RE = re.compile(
    normalise_arabic_persian(
        r"^(?:رجل|امراة|بعض\s+اصحابنا|بعض\s+اصحابه|بعضهم|بعض\s+اهلنا|"
        r"شيخ\s+من\s+اصحابنا|من\s+اخبره|من\s+حدثه|من\s+ذكره|عمن\s+اخبره|"
        r"عمن\s+حدثه|عمن\s+ذكره|غير\s+واحد|رفعه|مرسلا|مقطوعا)(?:\s+من\s+.+)?$"
    )
)
_UNNAMED_KIN_RE = re.compile(
    normalise_arabic_persian(r"^(?:خاله|عمه|خالته|عمته|بعض\s+ولده|بعض\s+اهله)$")
)
_PRONOMINAL_KIN_RE = re.compile(
    normalise_arabic_persian(r"^(?P<kin>ابيه|ابوه|اخيه|اخوه|جده|ابنه)$")
)
_APPOSITIVE_KIN_NAME_RE = re.compile(
    normalise_arabic_persian(
        r"^(?P<kin>ابيه|ابوه|اخيه|اخوه|عمه|خاله|جده|ابنه)\s+(?P<explicit_name>[\u0600-\u06ff].{2,})$"
    )
)
_DEFINED_COLLECTIVE_IDDAH_RE = re.compile(
    normalise_arabic_persian(r"^(?:عدة\s+من\s+اصحابنا|جماعة\s+من\s+اصحابنا|جماعة)$")
)


def _classify_unnamed_node(surface_norm: str, position: int) -> str | None:
    """Return `'anonymous_intermediary'`, `'unnamed_kin_intermediary'`, or None."""
    s = " ".join((surface_norm or "").split())
    if not s:
        return None
    if _DEFINED_COLLECTIVE_IDDAH_RE.match(s) and position <= 1:
        return None
    if _UNNAMED_KIN_RE.match(s):
        return "unnamed_kin_intermediary"
    if _ANONYMOUS_INTERMEDIARY_RE.match(s):
        return "anonymous_intermediary"
    return None


def _compare_compiler_wordings(comm_a: str | None, comm_b: str | None) -> list[dict[str, str]]:
    """Highlight lexical differences between two parallel compiler comments (e.g. يعارض vs يعترض)."""
    if not comm_a or not comm_b:
        return []
    wa = normalise_arabic_persian(comm_a).split()
    wb = normalise_arabic_persian(comm_b).split()
    from difflib import SequenceMatcher

    diffs: list[dict[str, str]] = []
    sm = SequenceMatcher(None, wa, wb)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace" and (i2 - i1) <= 3 and (j2 - j1) <= 3:
            ta = " ".join(wa[i1:i2]).strip(".,:؛!؟")
            tb = " ".join(wb[j1:j2]).strip(".,:؛!؟")
            if ta and tb and ta != tb:
                diffs.append({"upstream_wording": ta, "dependent_wording": tb})
        if len(diffs) >= 8:
            break
    return diffs


def _segment_spans_with_discourse(raw_body: str, disc: dict[str, Any]) -> dict[str, Any]:
    """Segment embedded sub-narrations and tail transmission notes while excluding inline compiler commentary."""
    seg = segment_matn_spans(raw_body)
    transmitted = disc["transmitted_matn_raw"]
    if len(transmitted) < len(seg["main_matn_raw"]):
        seg["main_matn_raw"] = transmitted
        seg["embedded_sub_narrations"] = [
            e for e in seg["embedded_sub_narrations"] if e["raw_start"] < len(transmitted)
        ]
    return seg


def _printed_number_note(uid: str, printed_number: str | None) -> str | None:
    if not printed_number:
        return None
    m_uid = re.search(r"-(\d+)$", uid)
    if not m_uid:
        return None
    uid_num = int(m_uid.group(1))
    trans_digits = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
    nums = [int(x) for x in re.findall(r"\d+", printed_number.translate(trans_digits))]
    if nums and nums[0] != uid_num:
        return (
            f"Global UID {uid} corresponds to printed edition number {printed_number} "
            f"(sequential UID suffix {uid_num} is a corpus index, not the printed number)."
        )
    return None


def _is_masum_surface(surface_norm: str) -> bool:
    if not surface_norm:
        return False
    cleaned = re.sub(
        normalise_arabic_persian(
            r"\s+(?:عليه\s+السلام|عليهما\s+السلام|عليهم\s+السلام|صلي\s+الله\s+عليه\s+واله|ع|ص)$"
        ),
        "",
        surface_norm,
    ).strip()
    return bool(_MASUM_SURFACE_RE.match(cleaned))


def _short_hash(text: str) -> str:
    norm = " ".join(normalise_arabic_persian(text or "").split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:12]


def _normalise_link_key(
    cluster_root: int | None,
    canonical_name: str | None,
    surface_norm: str,
) -> tuple[str, str]:
    """Return `(stable_key, display_label)` for grouping endpoints and shared links."""
    if cluster_root is not None:
        return f"person:{cluster_root}", canonical_name or f"person:{cluster_root}"
    clean = " ".join((surface_norm or "").split())
    return f"surface:{clean}", clean or "(unresolved)"


def compute_witness_ledger(
    db: Session,
    *,
    witness_ids: list[str],
    mode: str = "most_probable",
    proposition_queries: list[str] | None = None,
    resolver_version: str = PERSON_RESOLVER_VERSION,
) -> dict[str, Any]:
    """Compute a deterministic witness ledger for any verified list of witness UIDs.

    Parameters
    ----------
    db:
        Read-only SQLAlchemy Session.
    witness_ids:
        Ordered list of witness UIDs (`alkafi-*`, `tahdhib-*`, `faqih-*`,
        `istibsar-*`, or `staged:<source_book_id>:<vol>:<page>:<id>` / `staged:<id>`).
    mode:
        `"most_probable"` (applies reversible compiler/teacher-student priors on
        ambiguous homonyms without altering stored DB data) or `"conservative"`
        (strict DB-resolved person IDs only).
    proposition_queries:
        Optional Arabic word(s) or phrase(s) stating the specific proposition
        under audit. When supplied, verifies which structural span of each
        witness (`main_matn`, `embedded_sub_narration`, `appended_tail_note`,
        or `unmatched`) contains the proposition and counts verified independent
        witnesses separately.
    """
    if mode not in ("most_probable", "conservative"):
        return {
            "status": "error",
            "error": f"Invalid mode {mode!r}. Use 'most_probable' or 'conservative'.",
        }
    clean_prop_queries = [
        str(q).strip() for q in (proposition_queries or []) if q and str(q).strip()
    ]

    # Deduplicate preserving caller order
    ordered_uids: list[str] = []
    seen_input: set[str] = set()
    for raw_uid in witness_ids or []:
        u = str(raw_uid or "").strip()
        if u and u not in seen_input:
            seen_input.add(u)
            ordered_uids.append(u)

    if not ordered_uids:
        empty_out: dict[str, Any] = {
            "status": "ok",
            "mode": mode,
            "total_witnesses": 0,
            "independent_witness_count": 0,
            "derivative_or_duplicate_witness_count": 0,
            "independent_book_count": 0,
            "independence_metrics": {
                "surviving_document_records": 0,
                "quarantined_secondary_witness_count": 0,
                "transmission_family_count": 0,
                "independent_family_count": 0,
                "independent_witness_records": 0,
                "independent_compiler_authorities": 0,
                "vertex_disjoint_transmission_routes": 0,
            },
            "four_books_count": 0,
            "stage2_count": 0,
            "per_book_counts": {},
            "not_found_uids": [],
            "distinct_endpoint_count": 0,
            "distinct_endpoints": [],
            "independent_endpoint_count": 0,
            "independent_endpoints": [],
            "endpoint_uncertainty_bounds": {
                "min_independent_endpoints": 0,
                "max_independent_endpoints": 0,
                "max_endpoints_if_disputed_variants_split": 0,
                "distinct_printed_endpoints_across_all_witnesses": 0,
                "disputed_family_count": 0,
                "disputed_families": [],
            },
            "transmission_families": [],
            "source_dependencies": [],
            "shared_lower_link_count": 0,
            "shared_lower_links": [],
            "narrator_profiles": [],
            "witnesses": [],
        }
        if clean_prop_queries:
            empty_out["proposition_verification"] = {
                "proposition_queries": clean_prop_queries,
                "verified_matching_witness_count": 0,
                "verified_independent_witness_count": 0,
                "verified_independent_endpoint_count": 0,
                "by_governing_span": {},
                "unmatched_witness_uids": [],
                "embedded_narration_witness_uids": [],
                "tail_note_only_witness_uids": [],
            }
        return empty_out

    fb_requested: list[str] = []
    st_requested: dict[str, int] = {}
    for uid in ordered_uids:
        m = _STAGED_UID_RE.match(uid)
        if m:
            st_requested[uid] = int(m.group(1))
        else:
            fb_requested.append(uid)

    # Load same-person clusters and optional reversible priors
    all_clusters = _cached_same_person_clusters(db, set())
    if not all_clusters:
        from eshia_research.rijal.identity_links import same_person_clusters

        all_clusters = same_person_clusters(db, None)

    compiler_priors = _load_compiler_priors(db, all_clusters) if mode == "most_probable" else {}
    ts_priors = _load_teacher_student_priors(db, all_clusters) if mode == "most_probable" else {}

    # 1. Fetch Four Books hadiths (plus preceding 1-5 hadiths for `عنه` / `وبهذا الإسناد` back-references)
    fb_by_uid: dict[str, Hadith] = {}
    split_reviews_by_hid: dict[int, HadithSplitReview] = {}
    retired_fragment_uids: list[str] = []
    prev_fb_by_key: dict[tuple[int, int], Hadith] = {}
    chains_by_hid: dict[int, list[Chain]] = defaultdict(list)
    gradings_by_hid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    mashyakha_count_by_cid: dict[int, int] = defaultdict(int)
    rank1_by_nid: dict[int, MentionResolution] = {}
    cands_by_nid: dict[int, list[int]] = defaultdict(list)
    admin_decs: dict[int, Any] = {}
    referenced_pids: set[int] = set()

    if fb_requested:
        raw_fb_rows = list(
            db.scalars(
                select(Hadith)
                .options(joinedload(Hadith.book))
                .where(Hadith.public_id.in_(fb_requested))
            )
        )
        raw_hids = [h.id for h in raw_fb_rows]
        if raw_hids:
            for sr_row in db.scalars(
                select(HadithSplitReview).where(HadithSplitReview.hadith_id.in_(raw_hids))
            ):
                split_reviews_by_hid[sr_row.hadith_id] = sr_row
        for h in raw_fb_rows:
            if is_retired_hadith(h, split_reviews_by_hid.get(h.id)):
                retired_fragment_uids.append(h.public_id)
                continue
            fb_by_uid[h.public_id] = h
            prev_fb_by_key[(h.book_id, h.sequence_in_book)] = h

        hids = [h.id for h in fb_by_uid.values()]
        if hids:
            node_ids: list[int] = []
            chain_ids: list[int] = []
            backref_fb_keys: set[tuple[int, int]] = set()
            by_hid_temp = {h.id: h for h in fb_by_uid.values()}
            for c in db.scalars(
                select(Chain)
                .options(selectinload(Chain.nodes))
                .where(Chain.hadith_id.in_(hids))
                .order_by(Chain.hadith_id, Chain.chain_number)
            ):
                chains_by_hid[c.hadith_id].append(c)
                chain_ids.append(c.id)
                for nd in c.nodes:
                    node_ids.append(nd.id)
                    if nd.position == 0 and (
                        nd.node_type == "pronoun_relation"
                        or normalise_arabic_persian(nd.token_normalised or nd.raw_token) in _BACKREF_SURFACES
                    ):
                        h_curr = by_hid_temp.get(c.hadith_id)
                        if h_curr is not None:
                            for back in range(1, 6):
                                if h_curr.sequence_in_book - back > 0:
                                    backref_fb_keys.add((h_curr.book_id, h_curr.sequence_in_book - back))

            missing_fb_keys = sorted(k for k in backref_fb_keys if k not in prev_fb_by_key)
            if missing_fb_keys:
                prev_hids: list[int] = []
                for i_k in range(0, len(missing_fb_keys), 250):
                    chunk_k = missing_fb_keys[i_k : i_k + 250]
                    for ph in db.scalars(
                        select(Hadith).where(
                            tuple_(Hadith.book_id, Hadith.sequence_in_book).in_(chunk_k)
                        )
                    ):
                        prev_fb_by_key[(ph.book_id, ph.sequence_in_book)] = ph
                        prev_hids.append(ph.id)
                if prev_hids:
                    for pc in db.scalars(
                        select(Chain)
                        .options(selectinload(Chain.nodes))
                        .where(Chain.hadith_id.in_(prev_hids))
                        .order_by(Chain.hadith_id, Chain.chain_number)
                    ):
                        chains_by_hid[pc.hadith_id].append(pc)
                        for pnd in pc.nodes:
                            node_ids.append(pnd.id)

            for g in db.scalars(
                select(HadithGrading).where(HadithGrading.hadith_id.in_(hids))
            ):
                gradings_by_hid[g.hadith_id].append(
                    {
                        "grader_key": g.grader_key,
                        "grade_ar": g.grade_ar,
                        "reference_en": g.reference_en,
                    }
                )

            if chain_ids:
                for cid in db.scalars(
                    select(MashyakhaExpansion.chain_id).where(
                        MashyakhaExpansion.chain_id.in_(chain_ids)
                    )
                ):
                    mashyakha_count_by_cid[cid] += 1

            if node_ids:
                for mr in db.scalars(
                    select(MentionResolution)
                    .where(
                        MentionResolution.chain_node_id.in_(node_ids),
                        MentionResolution.resolver_version == resolver_version,
                    )
                    .order_by(MentionResolution.chain_node_id, MentionResolution.rank)
                ):
                    if mr.rank == 1 and mr.chain_node_id not in rank1_by_nid:
                        rank1_by_nid[mr.chain_node_id] = mr
                    if mr.person_id is not None:
                        root = min(all_clusters.get(mr.person_id, {mr.person_id}))
                        if root not in cands_by_nid[mr.chain_node_id]:
                            cands_by_nid[mr.chain_node_id].append(root)
                        referenced_pids.add(root)
                        referenced_pids.add(mr.person_id)

                admin_decs.update(
                    load_admin_decisions(
                        db,
                        resolver_version=resolver_version,
                        chain_node_ids=node_ids,
                        reviewer=ADMIN_REVIEWER,
                    )
                )
                for dec in admin_decs.values():
                    if dec.selected_person_id is not None:
                        root = min(
                            all_clusters.get(
                                dec.selected_person_id, {dec.selected_person_id}
                            )
                        )
                        referenced_pids.add(root)
                        referenced_pids.add(dec.selected_person_id)

    # 2. Fetch Stage 2 reports (plus preceding 1-2 reports for `back_reference` openings)
    st_by_id: dict[int, StagedReport] = {}
    st_chains_by_rid: dict[int, list[StagedChain]] = defaultdict(list)
    st_books_by_sbid: dict[str, Book] = {}
    prev_st_by_id: dict[int, StagedReport] = {}
    prev_st_chains_by_rid: dict[int, list[StagedChain]] = defaultdict(list)
    if st_requested:
        sr_ids = sorted(set(st_requested.values()))
        for sr in db.scalars(select(StagedReport).where(StagedReport.id.in_(sr_ids))):
            st_by_id[sr.id] = sr
        if st_by_id:
            sbids = sorted({sr.source_book_id for sr in st_by_id.values()})
            for b in db.scalars(select(Book).where(Book.source_book_id.in_(sbids))):
                st_books_by_sbid[b.source_book_id] = b
            backref_prev_ids: set[int] = set()
            for sc in db.scalars(
                select(StagedChain)
                .options(selectinload(StagedChain.nodes))
                .where(StagedChain.staged_report_id.in_(list(st_by_id.keys())))
                .order_by(StagedChain.staged_report_id, StagedChain.chain_index)
            ):
                st_chains_by_rid[sc.staged_report_id].append(sc)
                if sc.opening_type == "back_reference":
                    for back in range(1, 6):
                        if sc.staged_report_id - back > 0:
                            backref_prev_ids.add(sc.staged_report_id - back)
                for sn in sc.nodes:
                    if sn.resolved_person_id is not None:
                        root = min(
                            all_clusters.get(
                                sn.resolved_person_id, {sn.resolved_person_id}
                            )
                        )
                        referenced_pids.add(root)
                        referenced_pids.add(sn.resolved_person_id)
                    for cp in sn.candidate_person_ids_json or []:
                        root = min(all_clusters.get(int(cp), {int(cp)}))
                        referenced_pids.add(root)
            if backref_prev_ids:
                missing_prev_st = [pid for pid in sorted(backref_prev_ids) if pid not in st_by_id]
                for psr in db.scalars(select(StagedReport).where(StagedReport.id.in_(missing_prev_st))):
                    prev_st_by_id[psr.id] = psr
                for pid in backref_prev_ids:
                    if pid in st_by_id:
                        prev_st_by_id[pid] = st_by_id[pid]
                if prev_st_by_id:
                    for psc in db.scalars(
                        select(StagedChain)
                        .options(selectinload(StagedChain.nodes))
                        .where(StagedChain.staged_report_id.in_(list(prev_st_by_id.keys())))
                        .order_by(StagedChain.staged_report_id, StagedChain.chain_index)
                    ):
                        prev_st_chains_by_rid[psc.staged_report_id].append(psc)
                        for psn in psc.nodes:
                            if psn.resolved_person_id is not None:
                                root = min(all_clusters.get(psn.resolved_person_id, {psn.resolved_person_id}))
                                referenced_pids.add(root)
                                referenced_pids.add(psn.resolved_person_id)

    # Pre-include compiler/ts prior target person IDs so names resolve cleanly
    for pid, _ in compiler_priors.values():
        referenced_pids.add(pid)
    for pid in ts_priors.values():
        referenced_pids.add(pid)

    persons_by_id: dict[int, Person] = {}
    gens_by_pid: dict[int, PersonGeneration] = {}
    pid_list = sorted(referenced_pids)
    for i in range(0, len(pid_list), 500):
        chunk_pids = pid_list[i : i + 500]
        for p in db.scalars(select(Person).where(Person.id.in_(chunk_pids))):
            persons_by_id[p.id] = p
        for pg_row in db.scalars(select(PersonGeneration).where(PersonGeneration.person_id.in_(chunk_pids))):
            gens_by_pid[pg_row.person_id] = pg_row

    def _compute_primary_node_chrono_anomalies(p_nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len(p_nodes) < 2:
            return []
        extracted: list[tuple[int | None, str | None, int, int, str] | None] = []
        for idx_n, nd in enumerate(p_nodes):
            if nd.get("is_gap") or split_gap_marker(nd.get("surface_norm") or "")[1] is not None:
                extracted.append(None)
                continue
            pid_c = nd.get("cluster_root_id") or nd.get("rank1_masum_pid")
            pg_obj = gens_by_pid.get(pid_c) if pid_c is not None else None
            if pg_obj is not None and pg_obj.gen_lo is not None and pg_obj.gen_hi is not None:
                p_lbl = nd.get("canonical_name_ar") or (
                    persons_by_id[pid_c].canonical_name_ar if pid_c in persons_by_id else nd.get("surface_form")
                )
                a_lo, a_hi = pure_biographical_anchor_bounds(
                    int(pg_obj.gen_lo),
                    int(pg_obj.gen_hi),
                    pg_obj.method,
                    pg_obj.evidence_summary,
                )
                extracted.append((pid_c, p_lbl, a_lo, a_hi, str(pg_obj.method or "")))
                continue
            if idx_n == len(p_nodes) - 1 or nd.get("is_masum"):
                m_inf = infer_fixed_masum_tabaqa(nd.get("surface_form"))
                if m_inf is not None:
                    mpid, mcname, mtab = m_inf
                    extracted.append((mpid, mcname, mtab, mtab, "imam_fixed"))
                    continue
            extracted.append(None)

        anoms: list[dict[str, Any]] = []
        for idx_n in range(len(p_nodes) - 1):
            s_inf = extracted[idx_n]
            t_inf = extracted[idx_n + 1]
            if s_inf is None or t_inf is None:
                continue
            s_pid, s_name, s_lo, s_hi, s_m = s_inf
            t_pid, t_name, t_lo, t_hi, t_m = t_inf
            if s_m not in RELIABLE_GEN_METHODS or t_m not in RELIABLE_GEN_METHODS:
                continue
            if s_m == "imam_fixed" and t_m == "imam_fixed":
                continue
            tp_n = normalise_arabic_persian(p_nodes[idx_n + 1].get("transmission_phrase") or "")
            if _RAF_OR_IRSAL_PHRASE_RE.search(tp_n):
                continue
            if s_lo - t_hi >= 3:
                anoms.append(
                    {
                        "anomaly_type": "generational_chasm_inqaṭa",
                        "student_position": p_nodes[idx_n].get("position", idx_n),
                        "student_surface": p_nodes[idx_n].get("surface_form"),
                        "student_person_id": s_pid,
                        "student_cluster_root_person_id": s_pid,
                        "student_name_ar": s_name,
                        "student_tabaqa_interval": [s_lo, s_hi],
                        "teacher_position": p_nodes[idx_n + 1].get("position", idx_n + 1),
                        "teacher_surface": p_nodes[idx_n + 1].get("surface_form"),
                        "teacher_person_id": t_pid,
                        "teacher_cluster_root_person_id": t_pid,
                        "teacher_name_ar": t_name,
                        "teacher_tabaqa_interval": [t_lo, t_hi],
                        "generation_gap": s_lo - t_hi,
                    }
                )
            elif t_lo - s_hi >= 2:
                anoms.append(
                    {
                        "anomaly_type": "chronological_inversion",
                        "student_position": p_nodes[idx_n].get("position", idx_n),
                        "student_surface": p_nodes[idx_n].get("surface_form"),
                        "student_person_id": s_pid,
                        "student_cluster_root_person_id": s_pid,
                        "student_name_ar": s_name,
                        "student_tabaqa_interval": [s_lo, s_hi],
                        "teacher_position": p_nodes[idx_n + 1].get("position", idx_n + 1),
                        "teacher_surface": p_nodes[idx_n + 1].get("surface_form"),
                        "teacher_person_id": t_pid,
                        "teacher_cluster_root_person_id": t_pid,
                        "teacher_name_ar": t_name,
                        "teacher_tabaqa_interval": [t_lo, t_hi],
                        "inversion_generations": t_lo - s_hi,
                    }
                )
        return anoms

    # Pre-compute normalised surface cues for reversible most_probable route priors
    _n_attar = normalise_arabic_persian("محمد بن يحيى")
    _n_ahmad_isa = normalise_arabic_persian("أحمد بن محمد بن عيسى")
    _n_ahmad_m = normalise_arabic_persian("أحمد بن محمد")
    _n_ibn_umayr = normalise_arabic_persian("ابن أبي عمير")
    _n_husayn_said = normalise_arabic_persian("الحسين بن سعيد")
    _n_husayn = normalise_arabic_persian("الحسين")
    _n_ibn_mahbub = normalise_arabic_persian("الحسن بن محبوب")
    _n_samaa = normalise_arabic_persian("سماعة")
    _n_zura = normalise_arabic_persian("زرعة")

    _ORTHO_SUBS = (
        (normalise_arabic_persian("الحرث"), normalise_arabic_persian("الحارث")),
        (normalise_arabic_persian("اسحق"), normalise_arabic_persian("اسحاق")),
        (normalise_arabic_persian("ابرهيم"), normalise_arabic_persian("ابراهيم")),
        (normalise_arabic_persian("اسمعيل"), normalise_arabic_persian("اسماعيل")),
        (normalise_arabic_persian("سليمن"), normalise_arabic_persian("سليمان")),
        (normalise_arabic_persian("معوية"), normalise_arabic_persian("معاوية")),
    )
    _bn_tok = normalise_arabic_persian("بن")
    _ibn_tok = normalise_arabic_persian("ابن")
    _n_abd_allah_joined = normalise_arabic_persian("عبدالله")
    _n_abd_allah_split = normalise_arabic_persian("عبد الله")
    _amr_waw_tok = normalise_arabic_persian("عمرو")
    _umar_tok = normalise_arabic_persian("عمر")
    _ortho_cache: dict[str, tuple[int, Person] | None] = {}

    def _ortho_normalise(norm_s: str) -> str:
        toks = norm_s.split()
        out: list[str] = []
        for i, t in enumerate(toks):
            if i > 0 and t == _ibn_tok:
                t = _bn_tok
            for old_t, new_t in _ORTHO_SUBS:
                if t == old_t:
                    t = new_t
                    break
            out.append(t)
        return " ".join(out)

    def _lookup_ortho_canonical(norm_s: str) -> tuple[int, Person] | None:
        if norm_s in _ortho_cache:
            return _ortho_cache[norm_s]
        o = _ortho_normalise(norm_s)
        toks = o.split()
        result: tuple[int, Person] | None = None
        if len(toks) >= 2:
            # 1) Exact match on normalised orthographic canonical name
            exact_rows = list(
                db.scalars(
                    select(Person)
                    .where(Person.canonical_name_norm == o)
                    .order_by(Person.id)
                    .limit(5)
                )
            )
            roots = {min(all_clusters.get(p.id, {p.id})) for p in exact_rows}
            if len(roots) == 1:
                r = next(iter(roots))
                p0 = exact_rows[0]
                result = (r, p0)
            elif len(toks) >= 3 and _bn_tok in toks[1:2]:
                # 2) Unique ism + بن + father prefix match (handles nisba dot typos like النضري/النصري)
                prefix = " ".join(toks[:3])
                pref_rows = list(
                    db.scalars(
                        select(Person)
                        .where(Person.canonical_name_norm.like(f"{prefix}%"))
                        .order_by(Person.id)
                        .limit(5)
                    )
                )
                proots = {min(all_clusters.get(p.id, {p.id})) for p in pref_rows}
                if len(proots) == 1:
                    r = next(iter(proots))
                    result = (r, pref_rows[0])
        _ortho_cache[norm_s] = result
        return result

    def _enrich_kinship_and_unnamed_nodes(nodes: list[dict[str, Any]], applied: list[str]) -> None:
        """Classify anonymous/unnamed-kin nodes, split legacy glued gap markers, and resolve kinship."""
        idx_scan = 0
        while idx_scan < len(nodes):
            nd = nodes[idx_scan]
            if not nd["is_masum"]:
                sn_scan = " ".join((nd["surface_norm"] or "").split())
                clean_part, gap_part = split_gap_marker(sn_scan)
                if gap_part and clean_part:
                    nd["surface_form"] = clean_part
                    nd["surface_norm"] = clean_part
                    om_clean = _lookup_ortho_canonical(clean_part)
                    if nd["cluster_root_id"] is None and om_clean is not None:
                        r_cl, p_cl = om_clean
                        persons_by_id.setdefault(r_cl, p_cl)
                        nd["cluster_root_id"] = r_cl
                        nd["canonical_name_ar"] = p_cl.canonical_name_ar
                        nd["resolution_status"] = "resolved"
                    nodes.insert(
                        idx_scan + 1,
                        {
                            "position": nd["position"],
                            "surface_form": gap_part,
                            "surface_norm": gap_part,
                            "transmission_phrase": None,
                            "cluster_root_id": None,
                            "canonical_name_ar": None,
                            "resolution_status": "anonymous_intermediary",
                            "is_masum": False,
                            "is_gap": True,
                            "unnamed_kind": "anonymous_intermediary",
                            "prior_rule": None,
                        },
                    )
                    idx_scan += 2
                    continue
                elif gap_part and not clean_part:
                    nd["is_gap"] = True
                    nd["unnamed_kind"] = "anonymous_intermediary"
                    nd["cluster_root_id"] = None
                    nd["canonical_name_ar"] = None
                    nd["resolution_status"] = "anonymous_intermediary"
            idx_scan += 1

        for idx, nd in enumerate(nodes):
            if nd["is_masum"]:
                continue
            snorm = " ".join((nd["surface_norm"] or "").split())

            # 1) Explicit anonymous or unnamed-relative intermediary (`رجل`, `بعض أصحابنا`, `خاله`)
            unnamed_kind = _classify_unnamed_node(snorm, idx) or (
                nd.get("unnamed_kind") if nd.get("is_gap") else None
            )
            if unnamed_kind is not None:
                nd["is_gap"] = True
                nd["unnamed_kind"] = unnamed_kind
                nd["cluster_root_id"] = None
                nd["canonical_name_ar"] = None
                nd["resolution_status"] = unnamed_kind
                continue

            # 2) Explicit appositive kinship + named person (`أبيه علي ابن يقطين`, `أخيه الحسين بن علي بن يقطين`)
            m_app = _APPOSITIVE_KIN_NAME_RE.match(snorm)
            if m_app and nd["cluster_root_id"] is None:
                kin_word = m_app.group("kin")
                exp_name = _ortho_normalise(m_app.group("explicit_name").strip())
                nd["kinship_apposition"] = kin_word
                # If single given name after `أخيه` (e.g. `أخيه الحسين` after `الحسن بن علي بن يقطين`),
                # inherit the preceding brother's patronymic `بن ...`
                if " " not in exp_name and kin_word in (
                    normalise_arabic_persian("اخيه"),
                    normalise_arabic_persian("اخوه"),
                ) and idx > 0:
                    prev_norm = _ortho_normalise(nodes[idx - 1]["surface_norm"] or "")
                    if f" {_bn_tok} " in prev_norm:
                        patronym = prev_norm.split(f" {_bn_tok} ", 1)[1]
                        exp_name = f"{exp_name} {_bn_tok} {patronym}"
                om = _lookup_ortho_canonical(exp_name)
                if om is not None:
                    r_om, p_om = om
                    persons_by_id.setdefault(r_om, p_om)
                    nd["cluster_root_id"] = r_om
                    nd["canonical_name_ar"] = p_om.canonical_name_ar
                    nd["resolution_status"] = "resolved"
                    nd["is_gap"] = False
                    nd["prior_rule"] = f"explicit_appositive_kin:{kin_word}"
                    continue

            # 3) Pure pronominal kinship (`أبيه` / `أخيه`)
            m_pron = _PRONOMINAL_KIN_RE.match(snorm)
            if m_pron and nd["cluster_root_id"] is None:
                kin_word = m_pron.group("kin")
                nd["is_gap"] = True
                if kin_word in (
                    normalise_arabic_persian("ابيه"),
                    normalise_arabic_persian("ابوه"),
                ):
                    # Walk back across `أخيه` if needed (two brothers share the same father)
                    anchor_pid: int | None = None
                    for back_idx in range(idx - 1, -1, -1):
                        prev_nd = nodes[back_idx]
                        if prev_nd["cluster_root_id"] is not None:
                            anchor_pid = prev_nd["cluster_root_id"]
                            break
                        prev_m = _PRONOMINAL_KIN_RE.match(prev_nd["surface_norm"] or "")
                        if prev_m and prev_m.group("kin") in (
                            normalise_arabic_persian("اخيه"),
                            normalise_arabic_persian("اخوه"),
                        ):
                            continue
                        break
                    if anchor_pid is not None:
                        f_rel = db.scalar(
                            select(PersonRelation.related_person_id).where(
                                PersonRelation.person_id == anchor_pid,
                                PersonRelation.relation_kind == "father",
                                PersonRelation.related_person_id.isnot(None),
                            )
                        )
                        if f_rel is not None:
                            f_root = min(all_clusters.get(int(f_rel), {int(f_rel)}))
                            f_obj = persons_by_id.get(f_root) or db.get(Person, f_root)
                            if f_obj is not None:
                                persons_by_id.setdefault(f_root, f_obj)
                                nd["inferred_kin_person"] = {
                                    "person_id": f_root,
                                    "canonical_name_ar": f_obj.canonical_name_ar,
                                    "relation": "father",
                                }
                                if mode == "most_probable":
                                    nd["cluster_root_id"] = f_root
                                    nd["canonical_name_ar"] = f_obj.canonical_name_ar
                                    nd["resolution_status"] = "prior_inferred"
                                    nd["is_gap"] = False
                                    nd["prior_rule"] = "kinship_father_resolution"
                                    applied.append(f"kinship_father_resolution:{nd['surface_form']}")
                                else:
                                    nd["resolution_status"] = "pronominal_kinship"

    # Prefer canonical cluster root of الحسين بن سعيد الأهوازي if present
    _husayn_ahwazi_pid: int | None = None
    if mode == "most_probable":
        _p_ha = db.scalar(
            select(Person)
            .where(Person.canonical_name_norm == normalise_arabic_persian("الحسين بن سعيد الأهوازي"))
            .order_by(Person.id)
            .limit(1)
        )
        if _p_ha is not None:
            _husayn_ahwazi_pid = min(all_clusters.get(_p_ha.id, {_p_ha.id}))
            persons_by_id.setdefault(_husayn_ahwazi_pid, _p_ha)
        elif "husayn_b_said" in ts_priors:
            _husayn_ahwazi_pid = ts_priors["husayn_b_said"]

    # Helper to apply reversible most_probable priors on a sequence of node dicts
    def _apply_priors_to_nodes(
        sbid: str, nodes: list[dict[str, Any]]
    ) -> list[str]:
        applied: list[str] = []
        if mode != "most_probable":
            return applied

        def _assign(nd: dict[str, Any], pid: int | None, rule: str) -> None:
            if pid is None:
                return
            nd["cluster_root_id"] = pid
            nd["canonical_name_ar"] = (
                persons_by_id[pid].canonical_name_ar if pid in persons_by_id else None
            )
            nd["resolution_status"] = "prior_inferred"
            nd["prior_rule"] = rule
            applied.append(f"{rule}:{nd['surface_form']}")

        # Pass 1: compiler opening prior on pos 0
        if nodes and nodes[0]["cluster_root_id"] is None and not nodes[0]["is_masum"] and not nodes[0]["is_gap"]:
            pr = compiler_priors.get((sbid, nodes[0]["surface_norm"]))
            if pr is not None:
                _assign(nodes[0], pr[0], pr[1])

        # Pass 2: high-precision adjacent surface-context route priors & orthographic canonical match
        surfs = [n["surface_norm"] for n in nodes]
        for idx, nd in enumerate(nodes):
            if nd["cluster_root_id"] is not None or nd["is_masum"] or nd["is_gap"]:
                continue
            s = surfs[idx]
            prev_s = surfs[idx - 1] if idx > 0 else ""
            next_s = surfs[idx + 1] if idx + 1 < len(nodes) else ""
            if s == _n_ahmad_isa and "ahmad_b_isa" in ts_priors:
                _assign(nd, ts_priors["ahmad_b_isa"], "route_prior:ahmad_b_isa")
            elif s == _n_ibn_umayr and "ibn_abi_umayr" in ts_priors:
                _assign(nd, ts_priors["ibn_abi_umayr"], "route_prior:ibn_abi_umayr")
            elif s == _n_ahmad_m and (_n_attar in prev_s or _n_ibn_mahbub in next_s or _n_husayn in next_s) and "ahmad_b_isa" in ts_priors:
                _assign(nd, ts_priors["ahmad_b_isa"], "route_prior:context_ahmad_b_isa")
            elif s == _n_husayn and _n_ahmad_m in prev_s and _husayn_ahwazi_pid is not None:
                _assign(nd, _husayn_ahwazi_pid, "route_prior:ahmad_to_husayn_b_said")
            elif s == _n_samaa and (_n_zura in prev_s or _n_husayn_said in prev_s or idx >= 1):
                p_sam = db.scalar(
                    select(Person)
                    .where(Person.canonical_name_norm == normalise_arabic_persian("سماعة بن مهران"))
                    .order_by(Person.id)
                    .limit(1)
                )
                if p_sam is not None:
                    r_sam = min(all_clusters.get(p_sam.id, {p_sam.id}))
                    persons_by_id.setdefault(r_sam, p_sam)
                    _assign(nd, r_sam, "route_prior:samaa_b_mihran")
            elif nd["resolution_status"] == "unresolved":
                om = _lookup_ortho_canonical(s)
                if om is not None:
                    r_om, p_om = om
                    persons_by_id.setdefault(r_om, p_om)
                    _assign(nd, r_om, "ortho_canonical_match")
        return applied

    # 3. Assemble per-witness deterministic records
    witness_records: list[dict[str, Any]] = []
    witness_internals: list[dict[str, Any]] = []
    not_found_uids: list[str] = []
    per_book: dict[str, dict[str, Any]] = {}
    four_books_count = 0
    stage2_count = 0

    quarantined_ids = quarantined_source_book_ids()
    eligible_uids = {
        uid for uid, h in fb_by_uid.items()
        if is_primary_witness_eligible(
            source_book_id=h.book.source_book_id, store="hadith",
            is_quarantined=h.book.source_book_id in quarantined_ids,
            is_retired=uid in retired_fragment_uids,
        )
    }
    eligible_uids.update(
        uid for uid, rid in st_requested.items()
        if (sr := st_by_id.get(rid)) is not None and is_primary_witness_eligible(
            source_book_id=sr.source_book_id, store="staged", tier=sr.tier, layer=sr.layer,
            is_quarantined=sr.source_book_id in quarantined_ids,
        )
    )

    # Aggregation maps (key -> sets/lists)
    endpoint_map: dict[str, dict[str, Any]] = {}
    link_roles: dict[str, dict[str, Any]] = {}
    resolved_roots_seen: set[int] = set()

    def _register_witness_links(
        uid: str,
        non_masum_nodes: list[dict[str, Any]],
    ) -> tuple[
        dict[str, Any] | None,
        dict[str, Any] | None,
        list[dict[str, Any]],
        list[dict[str, Any]],
    ]:
        """Identify direct reporter immediately below the Ma'sum without skipping anonymous links.

        Returns `(endpoint_summary, last_named_transmitter, anonymous_intermediaries, verified_prefix_edges)`.
        """
        if not non_masum_nodes:
            return None, None, [], []

        # Keep secondary chains inspectable without registering them in
        # the aggregate endpoint and common-link maps.
        endpoints = endpoint_map if uid in eligible_uids else {}
        named_nodes = [n for n in non_masum_nodes if not n["is_gap"]]
        terminal_node = non_masum_nodes[-1]
        last_named_node = named_nodes[-1] if named_nodes else None

        last_named_summary: dict[str, Any] | None = None
        if last_named_node is not None:
            ln_key, ln_label = _normalise_link_key(
                last_named_node["cluster_root_id"],
                last_named_node["canonical_name_ar"],
                last_named_node["surface_norm"],
            )
            last_named_summary = {
                "endpoint_key": ln_key,
                "cluster_root_person_id": last_named_node["cluster_root_id"],
                "canonical_name_ar": ln_label,
                "surface_form": last_named_node["surface_form"],
                "resolution_status": last_named_node["resolution_status"],
                "role": (
                    "direct_named_reporter"
                    if terminal_node is last_named_node
                    else "last_named_before_anonymous_intermediary"
                ),
            }

        if terminal_node["is_gap"]:
            u_kind = terminal_node.get("unnamed_kind") or terminal_node["resolution_status"]
            via_suffix = (
                f":via:{last_named_summary['endpoint_key']}"
                if last_named_summary is not None
                else f":uid:{uid}"
            )
            ep_key = f"anonymous:{terminal_node['surface_norm']}{via_suffix}"
            ep_label = f"[راوٍ غير مسمى: {terminal_node['surface_form']}]"
            ep_entry = endpoints.setdefault(
                ep_key,
                {
                    "endpoint_key": ep_key,
                    "cluster_root_person_id": None,
                    "canonical_name_ar": ep_label,
                    "surface_form": terminal_node["surface_form"],
                    "resolution_status": u_kind,
                    "is_anonymous_endpoint": True,
                    "last_named_transmitter": (
                        last_named_summary["canonical_name_ar"] if last_named_summary else None
                    ),
                    "witness_uids": [],
                },
            )
            if uid not in ep_entry["witness_uids"]:
                ep_entry["witness_uids"].append(uid)
            ep_summary: dict[str, Any] = {
                "endpoint_key": ep_key,
                "cluster_root_person_id": None,
                "canonical_name_ar": ep_label,
                "surface_form": terminal_node["surface_form"],
                "resolution_status": u_kind,
                "is_anonymous_endpoint": True,
                "inferred_kin_person": terminal_node.get("inferred_kin_person"),
            }
        else:
            ep_key, ep_label = _normalise_link_key(
                terminal_node["cluster_root_id"],
                terminal_node["canonical_name_ar"],
                terminal_node["surface_norm"],
            )
            ep_entry = endpoints.setdefault(
                ep_key,
                {
                    "endpoint_key": ep_key,
                    "cluster_root_person_id": terminal_node["cluster_root_id"],
                    "canonical_name_ar": ep_label,
                    "resolution_status": terminal_node["resolution_status"],
                    "is_anonymous_endpoint": False,
                    "witness_uids": [],
                },
            )
            if uid not in ep_entry["witness_uids"]:
                ep_entry["witness_uids"].append(uid)
            ep_summary = {
                "endpoint_key": ep_key,
                "cluster_root_person_id": terminal_node["cluster_root_id"],
                "canonical_name_ar": ep_label,
                "surface_form": terminal_node["surface_form"],
                "kinship_apposition": terminal_node.get("kinship_apposition"),
                "resolution_status": terminal_node["resolution_status"],
                "is_anonymous_endpoint": False,
            }

        # Register every non-Ma'sum named node with its TRUE role
        # (a transmitter before `عن رجل` is an intermediary, NEVER a direct endpoint!)
        for nd in named_nodes if uid in eligible_uids else ():
            lk, ll = _normalise_link_key(
                nd["cluster_root_id"], nd["canonical_name_ar"], nd["surface_norm"]
            )
            if nd["cluster_root_id"] is not None:
                resolved_roots_seen.add(nd["cluster_root_id"])
            rec = link_roles.setdefault(
                lk,
                {
                    "link_key": lk,
                    "cluster_root_person_id": nd["cluster_root_id"],
                    "canonical_name_ar": ll,
                    "as_endpoint_uids": [],
                    "as_intermediary_uids": [],
                    "all_witness_uids": [],
                },
            )
            if uid not in rec["all_witness_uids"]:
                rec["all_witness_uids"].append(uid)
            if nd is terminal_node and not terminal_node["is_gap"]:
                if uid not in rec["as_endpoint_uids"]:
                    rec["as_endpoint_uids"].append(uid)
            else:
                if uid not in rec["as_intermediary_uids"]:
                    rec["as_intermediary_uids"].append(uid)

        # Collect all anonymous / unresolved intermediaries anywhere in the chain
        anon_links: list[dict[str, Any]] = []
        for idx_n, nd in enumerate(non_masum_nodes):
            if not nd["is_gap"]:
                continue
            s_n = " ".join((nd["surface_norm"] or "").split())
            if idx_n <= 1 and (
                _DEFINED_COLLECTIVE_IDDAH_RE.match(s_n)
                or s_n in (normalise_arabic_persian("عنه"), normalise_arabic_persian("وعنه"))
            ):
                continue
            prev_lbl = (
                (non_masum_nodes[idx_n - 1]["canonical_name_ar"] or non_masum_nodes[idx_n - 1]["surface_form"])
                if idx_n > 0
                else None
            )
            next_lbl = (
                (non_masum_nodes[idx_n + 1]["canonical_name_ar"] or non_masum_nodes[idx_n + 1]["surface_form"])
                if idx_n + 1 < len(non_masum_nodes)
                else "المعصوم / المنتهى"
            )
            anon_links.append(
                {
                    "position": nd["position"],
                    "surface_form": nd["surface_form"],
                    "kind": nd.get("unnamed_kind") or nd["resolution_status"],
                    "is_terminal_direct_reporter": (nd is terminal_node),
                    "between": [prev_lbl, next_lbl],
                    "inferred_kin_person": nd.get("inferred_kin_person"),
                }
            )

        # Collect contiguous named prefix edges (`A -> B`) even when downstream chain is weak/mursal
        downstream_has_gap = bool(anon_links)
        prefix_edges: list[dict[str, Any]] = []
        for idx_n in range(len(non_masum_nodes) - 1):
            a_nd = non_masum_nodes[idx_n]
            b_nd = non_masum_nodes[idx_n + 1]
            if a_nd["is_gap"] or b_nd["is_gap"]:
                if a_nd["is_gap"] and idx_n == 0:
                    continue
                break
            prefix_edges.append(
                {
                    "from_position": a_nd["position"],
                    "from_surface": a_nd["surface_form"],
                    "from_person_id": a_nd["cluster_root_id"],
                    "from_canonical_ar": a_nd["canonical_name_ar"],
                    "to_position": b_nd["position"],
                    "to_surface": b_nd["surface_form"],
                    "to_person_id": b_nd["cluster_root_id"],
                    "to_canonical_ar": b_nd["canonical_name_ar"],
                    "downstream_chain_has_gap": downstream_has_gap,
                }
            )

        return ep_summary, last_named_summary, anon_links, prefix_edges

    not_found_set: set[str] = set()
    # Process all witnesses in canonical sorted UID order so every internal structure,
    # map, tie-break, and dependency graph is 100% invariant under input permutations.
    for uid in sorted(ordered_uids):
        if uid in st_requested:
            sr = st_by_id.get(st_requested[uid])
            if sr is None:
                not_found_set.add(uid)
                continue
            stage2_count += int(uid in eligible_uids)
            sbid = sr.source_book_id
            book = st_books_by_sbid.get(sbid)
            btitle = book.title_original if book else sbid
            manifest_meta = _manifest_for_book(book) if book else {}
            pb = per_book.setdefault(
                sbid,
                {
                    "source_book_id": sbid,
                    "book_title_ar": btitle,
                    "origin": "stage2",
                    "count": 0,
                    "witness_uids": [],
                },
            )
            pb["count"] += 1
            pb["witness_uids"].append(uid)

            sc_list = st_chains_by_rid.get(sr.id, [])
            primary_nodes: list[dict[str, Any]] = []
            backref_upper_nodes: list[dict[str, Any]] = []
            applied_priors: list[str] = []
            if sc_list:
                sc0 = sc_list[0]
                for sn in sorted(sc0.nodes, key=lambda x: x.position):
                    rpid = sn.resolved_person_id
                    root = min(all_clusters.get(rpid, {rpid})) if rpid is not None else None
                    pobj = persons_by_id.get(root) if root is not None else None
                    clean_raw, clean_norm, _ = strip_cross_ref_suffix(
                        sn.surface_form,
                        sn.surface_norm or normalise_arabic_persian(sn.surface_form),
                    )
                    is_masum = bool(
                        (pobj is not None and pobj.kind == "masum")
                        or _is_masum_surface(clean_norm)
                    )
                    primary_nodes.append(
                        {
                            "position": sn.position,
                            "surface_form": clean_raw,
                            "surface_norm": clean_norm,
                            "cluster_root_id": root,
                            "canonical_name_ar": pobj.canonical_name_ar if pobj else None,
                            "resolution_status": sn.resolution_status,
                            "is_masum": is_masum,
                            "is_gap": bool(sn.is_gap),
                            "prior_rule": None,
                        }
                    )
                # Inspect preceding 1-5 Stage 2 reports for `وبهذا الإسناد` / `عنه` upper chain
                if sc0.opening_type == "back_reference" and primary_nodes:
                    for back in range(1, 6):
                        psr = prev_st_by_id.get(sr.id - back)
                        if (
                            psr is None
                            or psr.source_book_id != sr.source_book_id
                            or psr.volume != sr.volume
                            or (uid in eligible_uids and not is_primary_witness_eligible(
                                source_book_id=psr.source_book_id, store="staged",
                                tier=psr.tier, layer=psr.layer,
                                is_quarantined=psr.source_book_id in quarantined_ids,
                            ))
                        ):
                            continue
                        psc_list = prev_st_chains_by_rid.get(psr.id) or st_chains_by_rid.get(psr.id, [])
                        if not psc_list or psc_list[0].opening_type == "back_reference":
                            continue
                        p_nodes_sorted = sorted(psc_list[0].nodes, key=lambda x: x.position)
                        if not p_nodes_sorted:
                            continue
                        first_named_norm = next(
                            (n["surface_norm"] for n in primary_nodes if not n["is_gap"] and not n["is_masum"]),
                            "",
                        )
                        graft_idx = -1
                        for idx_p, psn in enumerate(p_nodes_sorted):
                            psn_norm = psn.surface_norm or normalise_arabic_persian(psn.surface_form)
                            if first_named_norm and psn_norm == first_named_norm and idx_p > 0:
                                graft_idx = idx_p
                                break
                        # For `عنه عن X` where X diverges after pos 0 shaykh (e.g. `وروى محمد بن يعقوب...` -> `عنه عن الأسدي`),
                        # `عنه` refers to pos 0 of the preceding report.
                        upper_slice = (
                            p_nodes_sorted[:graft_idx]
                            if graft_idx > 0
                            else p_nodes_sorted[:1]
                        )
                        for psn in upper_slice:
                            prpid = psn.resolved_person_id
                            proot = min(all_clusters.get(prpid, {prpid})) if prpid is not None else None
                            ppobj = persons_by_id.get(proot) if proot is not None else None
                            p_raw, p_norm, _ = strip_cross_ref_suffix(
                                psn.surface_form,
                                psn.surface_norm or normalise_arabic_persian(psn.surface_form),
                            )
                            backref_upper_nodes.append(
                                {
                                    "position": psn.position,
                                    "surface_form": p_raw,
                                    "surface_norm": p_norm,
                                    "cluster_root_id": proot,
                                    "canonical_name_ar": ppobj.canonical_name_ar if ppobj else None,
                                    "resolution_status": psn.resolution_status,
                                    "is_masum": bool(
                                        (ppobj is not None and ppobj.kind == "masum")
                                        or _is_masum_surface(p_norm)
                                    ),
                                    "is_gap": bool(psn.is_gap),
                                    "prior_rule": f"back_reference_upper_chain:staged:{psr.source_book_id}:{psr.volume}:{psr.start_page}:{psr.id}",
                                }
                            )
                        if mode == "most_probable" and backref_upper_nodes:
                            # Strip leading unresolved pronoun/compressed back-ref token (`عنه` / `وبهذا الإسناد`)
                            tail_primary = (
                                primary_nodes[1:]
                                if primary_nodes[0]["is_gap"]
                                else primary_nodes
                            )
                            primary_nodes = [*backref_upper_nodes, *tail_primary]
                            applied_priors.append(
                                f"back_reference_upper_chain:staged:{psr.source_book_id}:{psr.volume}:{psr.start_page}:{psr.id}"
                            )
                        break
                _enrich_kinship_and_unnamed_nodes(primary_nodes, applied_priors)
                applied_priors.extend(_apply_priors_to_nodes(sbid, primary_nodes))

            non_masum = [n for n in primary_nodes if not n["is_masum"]]
            ep_summary, last_named_tx, anon_links, prefix_edges = _register_witness_links(
                uid, non_masum
            )
            raw_body_st = sr.matn_raw or ""
            disc_st = segment_hadith_discourse(sbid, raw_body_st)
            matn_raw = disc_st["transmitted_matn_raw"]
            isnad_val = sr.isnad_raw or ""
            seg = _segment_spans_with_discourse(raw_body_st, disc_st)
            compiler_scan_nodes = (
                non_masum
                if mode == "most_probable" or not backref_upper_nodes
                else [*(n for n in backref_upper_nodes if not n["is_masum"]), *non_masum]
            )
            via_compilers = detect_compilers_in_chain(sbid, compiler_scan_nodes)
            rec_obj: dict[str, Any] = {
                "witness_uid": uid,
                "origin": "stage2",
                "source_book_id": sbid,
                "book_title_ar": btitle,
                "volume": sr.volume,
                "page_start": sr.start_page,
                "printed_number": sr.report_number,
                "uid_vs_printed_number_note": _printed_number_note(uid, sr.report_number),
                "source_url": sr.source_url,
                "layer": sr.layer,
                "isnad_raw": isnad_val,
                "matn_snippet": " ".join(matn_raw.split())[:280],
                "matn_sha256_short": _short_hash(matn_raw),
                "compiler_commentary": disc_st["compiler_commentary"],
                "is_independent_witness": True,
                "source_dependency": None,
                "via_extant_compilers": via_compilers,
                "endpoint": ep_summary,
                "last_named_transmitter": last_named_tx,
                "anonymous_or_unresolved_intermediaries": anon_links,
                "chronological_anomalies": _compute_primary_node_chrono_anomalies(primary_nodes),
                "verified_named_transmission_edges": prefix_edges,
                "non_masum_links": [
                    {
                        "position": n["position"],
                        "surface_form": n["surface_form"],
                        "cluster_root_person_id": n["cluster_root_id"],
                        "canonical_name_ar": n["canonical_name_ar"],
                        "resolution_status": n["resolution_status"],
                        "prior_rule": n["prior_rule"],
                    }
                    for n in non_masum
                ],
                "embedded_sub_narrations": [
                    {
                        "span_index": e["span_index"],
                        "embedded_transmitter": e["embedded_transmitter_norm"],
                        "attributed_authority": e["attributed_authority_norm"],
                        "excerpt_raw": e["excerpt_raw"],
                    }
                    for e in seg["embedded_sub_narrations"]
                ],
                "appended_tail_note": (
                    {
                        "note_raw": seg["appended_tail_note"]["note_raw"],
                        "has_anonymous_or_mursal_link": seg["appended_tail_note"][
                            "has_anonymous_or_mursal_link"
                        ],
                    }
                    if seg["appended_tail_note"]
                    else None
                ),
                "applied_priors": applied_priors,
                "gradings": [],
                "mashyakha_proposal_count": 0,
                "digital_warning": manifest_meta.get("digital_warning"),
                "action": manifest_meta.get("action"),
                "trap": manifest_meta.get("trap"),
            }
            if clean_prop_queries:
                rec_obj["proposition_match"] = verify_proposition_in_witness(
                    isnad_raw=isnad_val,
                    matn_raw=matn_raw,
                    outer_endpoint_label=(ep_summary or {}).get("canonical_name_ar"),
                    segmentation=seg,
                    proposition_queries=clean_prop_queries,
                )
            witness_records.append(rec_obj)
            witness_internals.append(
                {"isnad_raw": isnad_val, "matn_raw": matn_raw, "segmentation": seg}
            )
        else:
            if uid in retired_fragment_uids:
                continue
            h = fb_by_uid.get(uid)
            if h is None:
                not_found_set.add(uid)
                continue
            four_books_count += int(uid in eligible_uids)
            sbid = h.book.source_book_id
            btitle = h.book.title_original
            manifest_meta = _manifest_for_book(h.book)
            pb = per_book.setdefault(
                sbid,
                {
                    "source_book_id": sbid,
                    "book_title_ar": btitle,
                    "origin": (
                        "four_books"
                        if sbid in CANONICAL_FOUR_BOOK_SOURCE_IDS
                        else "other_hadith_book"
                    ),
                    "count": 0,
                    "witness_uids": [],
                },
            )
            pb["count"] += 1
            pb["witness_uids"].append(uid)

            c_list = chains_by_hid.get(h.id, [])
            primary_nodes = []
            backref_upper_nodes = []
            applied_priors = []
            mash_cnt = sum(mashyakha_count_by_cid.get(cx.id, 0) for cx in c_list)
            all_branch_node_lists: list[tuple[Chain, list[dict[str, Any]], list[dict[str, Any]]]] = []

            for c_branch in c_list:
                b_nodes: list[dict[str, Any]] = []
                b_backref_upper: list[dict[str, Any]] = []
                b_priors: list[str] = []
                for nd in sorted(c_branch.nodes, key=lambda x: x.position):
                    top = rank1_by_nid.get(nd.id)
                    dec = admin_decs.get(nd.id)
                    eff = apply_admin_decision(
                        top.status if top else None,
                        top.person_id if top else None,
                        dec,
                    )
                    rpid = eff.person_id if eff.confident else None
                    root = min(all_clusters.get(rpid, {rpid})) if rpid is not None else None
                    pobj = persons_by_id.get(root) if root is not None else None
                    clean_raw, clean_norm, _ = strip_cross_ref_suffix(
                        nd.raw_token,
                        nd.token_normalised or normalise_arabic_persian(nd.raw_token),
                    )
                    is_masum = bool(
                        nd.node_type == "imam"
                        or (pobj is not None and pobj.kind == "masum")
                        or _is_masum_surface(clean_norm)
                    )
                    is_gap = bool(
                        nd.node_type in _GAP_OR_PRONOUN_TYPES and root is None
                    )
                    if root is not None:
                        rstatus = "resolved"
                    elif is_gap:
                        rstatus = "gap"
                    elif cands_by_nid.get(nd.id):
                        rstatus = "ambiguous"
                    else:
                        rstatus = "unresolved"
                    rank1_masum_pid: int | None = None
                    if root is None and top is not None and top.person_id is not None:
                        tp_obj = persons_by_id.get(top.person_id)
                        if tp_obj is not None and tp_obj.kind == "masum":
                            rank1_masum_pid = top.person_id
                    b_nodes.append(
                        {
                            "position": nd.position,
                            "surface_form": clean_raw,
                            "surface_norm": clean_norm,
                            "transmission_phrase": nd.transmission_phrase,
                            "cluster_root_id": root,
                            "rank1_masum_pid": rank1_masum_pid,
                            "canonical_name_ar": pobj.canonical_name_ar if pobj else None,
                            "resolution_status": rstatus,
                            "is_masum": is_masum,
                            "is_gap": is_gap,
                            "prior_rule": None,
                        }
                    )

                # Inspect preceding 1-5 Four Books hadiths in the same volume when node 0 is `عنه` / `وعنه` / `وبهذا الإسناد`
                if b_nodes and (
                    b_nodes[0]["surface_norm"] in _BACKREF_SURFACES
                    or (
                        c_branch.nodes
                        and sorted(c_branch.nodes, key=lambda x: x.position)[0].node_type == "pronoun_relation"
                        and b_nodes[0]["cluster_root_id"] is None
                    )
                ):
                    for back in range(1, 6):
                        ph = prev_fb_by_key.get((h.book_id, h.sequence_in_book - back))
                        if ph is None or ph.volume_start != h.volume_start:
                            continue
                        pc_list = chains_by_hid.get(ph.id, [])
                        if not pc_list:
                            continue
                        p_nodes_sorted = sorted(pc_list[0].nodes, key=lambda x: x.position)
                        if not p_nodes_sorted:
                            continue
                        p0_norm = normalise_arabic_persian(
                            p_nodes_sorted[0].token_normalised or p_nodes_sorted[0].raw_token
                        )
                        if p_nodes_sorted[0].node_type == "pronoun_relation" or p0_norm in _BACKREF_SURFACES:
                            continue
                        first_named_norm = next(
                            (n["surface_norm"] for n in b_nodes[1:] if not n["is_gap"] and not n["is_masum"]),
                            "",
                        )
                        graft_idx = -1
                        for idx_p, pnd in enumerate(p_nodes_sorted):
                            pnd_norm = normalise_arabic_persian(pnd.token_normalised or pnd.raw_token)
                            if first_named_norm and pnd_norm == first_named_norm and idx_p > 0:
                                graft_idx = idx_p
                                break
                        upper_slice = p_nodes_sorted[:graft_idx] if graft_idx > 0 else p_nodes_sorted[:1]
                        for pnd in upper_slice:
                            ptop = rank1_by_nid.get(pnd.id)
                            pdec = admin_decs.get(pnd.id)
                            peff = apply_admin_decision(
                                ptop.status if ptop else None,
                                ptop.person_id if ptop else None,
                                pdec,
                            )
                            prpid = peff.person_id if peff.confident else None
                            proot = min(all_clusters.get(prpid, {prpid})) if prpid is not None else None
                            ppobj = persons_by_id.get(proot) if proot is not None else None
                            p_raw, p_norm, _ = strip_cross_ref_suffix(
                                pnd.raw_token,
                                pnd.token_normalised or normalise_arabic_persian(pnd.raw_token),
                            )
                            b_backref_upper.append(
                                {
                                    "position": pnd.position,
                                    "surface_form": p_raw,
                                    "surface_norm": p_norm,
                                    "cluster_root_id": proot,
                                    "canonical_name_ar": ppobj.canonical_name_ar if ppobj else None,
                                    "resolution_status": "resolved" if proot is not None else "unresolved",
                                    "is_masum": bool(
                                        pnd.node_type == "imam"
                                        or (ppobj is not None and ppobj.kind == "masum")
                                        or _is_masum_surface(p_norm)
                                    ),
                                    "is_gap": False,
                                    "prior_rule": f"back_reference_upper_chain:{ph.public_id}",
                                }
                            )
                        if mode == "most_probable" and b_backref_upper:
                            b_nodes = [*b_backref_upper, *b_nodes[1:]]
                            b_priors.append(f"back_reference_upper_chain:{ph.public_id}")
                        break

                _enrich_kinship_and_unnamed_nodes(b_nodes, b_priors)
                b_priors.extend(_apply_priors_to_nodes(sbid, b_nodes))
                all_branch_node_lists.append((c_branch, b_nodes, b_backref_upper))
                for pr_item in b_priors:
                    if pr_item not in applied_priors:
                        applied_priors.append(pr_item)

            if all_branch_node_lists:
                primary_nodes = all_branch_node_lists[0][1]
                backref_upper_nodes = all_branch_node_lists[0][2]

            non_masum = [n for n in primary_nodes if not n["is_masum"]]
            ep_summary, last_named_tx, anon_links, prefix_edges = _register_witness_links(
                uid, non_masum
            )
            all_chain_endpoints: list[dict[str, Any]] = [ep_summary] if ep_summary else []
            additional_chain_branches: list[dict[str, Any]] = []
            all_chrono_anoms = list(_compute_primary_node_chrono_anomalies(primary_nodes))

            for c_br, br_nodes, _ in all_branch_node_lists[1:]:
                br_non_masum = [n for n in br_nodes if not n["is_masum"]]
                br_ep, br_ln, br_anon, br_pref = _register_witness_links(uid, br_non_masum)
                if br_ep and not any(x["endpoint_key"] == br_ep["endpoint_key"] for x in all_chain_endpoints):
                    all_chain_endpoints.append(br_ep)
                for ba in br_anon:
                    if ba not in anon_links:
                        anon_links.append(ba)
                br_chrono = _compute_primary_node_chrono_anomalies(br_nodes)
                for ca in br_chrono:
                    if ca not in all_chrono_anoms:
                        all_chrono_anoms.append(ca)
                additional_chain_branches.append(
                    {
                        "chain_number": c_br.chain_number,
                        "raw_isnad": c_br.raw_isnad,
                        "endpoint": br_ep,
                        "last_named_transmitter": br_ln,
                        "anonymous_or_unresolved_intermediaries": br_anon,
                        "chronological_anomalies": br_chrono,
                        "verified_named_transmission_edges": br_pref,
                        "non_masum_links": [
                            {
                                "position": n["position"],
                                "surface_form": n["surface_form"],
                                "cluster_root_person_id": n["cluster_root_id"],
                                "canonical_name_ar": n["canonical_name_ar"],
                                "resolution_status": n["resolution_status"],
                                "prior_rule": n["prior_rule"],
                            }
                            for n in br_non_masum
                        ],
                    }
                )

            sr_fb = split_reviews_by_hid.get(h.id)
            eff_isnad_fb, eff_matn_fb, _ = get_effective_hadith_text(h, sr_fb)
            raw_body_fb = eff_matn_fb or h.full_text_raw or ""
            disc_fb = segment_hadith_discourse(sbid, raw_body_fb)
            matn_raw = disc_fb["transmitted_matn_raw"]
            isnad_val = eff_isnad_fb or (c_list[0].raw_isnad if c_list else "")
            seg = _segment_spans_with_discourse(raw_body_fb, disc_fb)
            compiler_scan_nodes_fb = (
                non_masum
                if mode == "most_probable" or not backref_upper_nodes
                else [*(n for n in backref_upper_nodes if not n["is_masum"]), *non_masum]
            )
            via_compilers = detect_compilers_in_chain(sbid, compiler_scan_nodes_fb)
            rec_obj = {
                "witness_uid": uid,
                "origin": "four_books",
                "source_book_id": sbid,
                "book_title_ar": btitle,
                "volume": h.volume_start,
                "page_start": h.page_start,
                "printed_number": h.printed_number,
                "uid_vs_printed_number_note": _printed_number_note(uid, h.printed_number),
                "source_url": h.source_url,
                "layer": "primary_text",
                "isnad_raw": isnad_val,
                "matn_snippet": " ".join(matn_raw.split())[:280],
                "matn_sha256_short": _short_hash(matn_raw),
                "compiler_commentary": disc_fb["compiler_commentary"],
                "is_independent_witness": True,
                "source_dependency": None,
                "via_extant_compilers": via_compilers,
                "endpoint": ep_summary,
                "all_chain_endpoints": all_chain_endpoints,
                "additional_chain_branches": additional_chain_branches,
                "last_named_transmitter": last_named_tx,
                "anonymous_or_unresolved_intermediaries": anon_links,
                "chronological_anomalies": all_chrono_anoms,
                "verified_named_transmission_edges": prefix_edges,
                "non_masum_links": [
                    {
                        "position": n["position"],
                        "surface_form": n["surface_form"],
                        "cluster_root_person_id": n["cluster_root_id"],
                        "canonical_name_ar": n["canonical_name_ar"],
                        "resolution_status": n["resolution_status"],
                        "prior_rule": n["prior_rule"],
                    }
                    for n in non_masum
                ],
                "embedded_sub_narrations": [
                    {
                        "span_index": e["span_index"],
                        "embedded_transmitter": e["embedded_transmitter_norm"],
                        "attributed_authority": e["attributed_authority_norm"],
                        "excerpt_raw": e["excerpt_raw"],
                    }
                    for e in seg["embedded_sub_narrations"]
                ],
                "appended_tail_note": (
                    {
                        "note_raw": seg["appended_tail_note"]["note_raw"],
                        "has_anonymous_or_mursal_link": seg["appended_tail_note"][
                            "has_anonymous_or_mursal_link"
                        ],
                    }
                    if seg["appended_tail_note"]
                    else None
                ),
                "applied_priors": applied_priors,
                "gradings": gradings_by_hid.get(h.id, []),
                "mashyakha_proposal_count": mash_cnt,
                "digital_warning": manifest_meta.get("digital_warning"),
                "action": manifest_meta.get("action"),
                "trap": manifest_meta.get("trap"),
            }
            if clean_prop_queries:
                rec_obj["proposition_match"] = verify_proposition_in_witness(
                    isnad_raw=isnad_val,
                    matn_raw=matn_raw,
                    outer_endpoint_label=(ep_summary or {}).get("canonical_name_ar"),
                    segmentation=seg,
                    proposition_queries=clean_prop_queries,
                )
            witness_records.append(rec_obj)
            witness_internals.append(
                {"isnad_raw": isnad_val, "matn_raw": matn_raw, "segmentation": seg}
            )

    not_found_uids = sorted(not_found_set)

    # 3b. Permutation-invariant dependency graph & Transmission Family construction
    n_wit = len(witness_records)
    for w in witness_records:
        w["primary_witness_eligible"] = w["witness_uid"] in eligible_uids
        w["is_quarantined_compilation"] = not w["primary_witness_eligible"]
    primary_indices = {
        i for i, w in enumerate(witness_records) if not w["is_quarantined_compilation"]
    }
    directed_parents: dict[int, list[int]] = defaultdict(list)
    directed_dep_record: dict[int, dict[str, Any]] = {}
    equiv_edges: dict[tuple[int, int], tuple[str, str]] = {}

    # Pre-compute resolved non-Ma'sum person sets per witness for route compatibility checks
    resolved_pid_sets = [
        {
            int(lnk["cluster_root_person_id"])
            for lnk in w.get("non_masum_links", [])
            if lnk.get("cluster_root_person_id") is not None
        }
        for w in witness_records
    ]

    for i, w_i in enumerate(witness_records):
        wi_int = witness_internals[i]
        ep_pid_i = (w_i.get("endpoint") or {}).get("cluster_root_person_id")
        ep_key_i = (w_i.get("endpoint") or {}).get("endpoint_key")
        ln_key_i = (w_i.get("last_named_transmitter") or {}).get("endpoint_key")
        # Tier A: Strict chronological dependency via extant compiler named in chain
        for comp in w_i["via_extant_compilers"]:
            comp_books = set(comp["compiled_book_ids"])
            comp_pos = int(comp.get("node_position", 0))
            downstream_pids_i = {
                int(lnk["cluster_root_person_id"])
                for lnk in w_i.get("non_masum_links", [])
                if lnk.get("cluster_root_person_id") is not None
                and int(lnk.get("position", 0)) > comp_pos
            }
            matched_up_indices: list[int] = []
            matched_method: str | None = None
            for j, w_j in enumerate(witness_records):
                if i == j or w_j["source_book_id"] not in comp_books:
                    continue
                # If both downstream chain and candidate upstream witness have links,
                # verify lower-chain compatibility (by person_id OR orthographically normalised surface)
                # so a second independent companion chain in the same chapter (e.g. Zurara vs Yaqtin)
                # is never falsely merged, while Stage 2 unresolved or homonym-shifted chains still link!
                def _canon_surf_match(raw_s: str | None) -> str:
                    s = re.sub(r"[()\[\]«»،.:؛-]", " ", normalise_arabic_persian(raw_s or ""))
                    s = re.sub(_n_abd_allah_joined, _n_abd_allah_split, s)
                    toks = []
                    for i_t, t in enumerate(s.split()):
                        if i_t > 0 and t == _ibn_tok:
                            t = _bn_tok
                        elif t == _amr_waw_tok:
                            t = _umar_tok
                        toks.append(t)
                    return " ".join(toks)

                ep_obj_i = w_i.get("endpoint") or {}
                ep_obj_j = w_j.get("endpoint") or {}
                ep_pid_j = ep_obj_j.get("cluster_root_person_id")
                ep_key_j = ep_obj_j.get("endpoint_key")
                ln_obj_i = w_i.get("last_named_transmitter") or {}
                ln_obj_j = w_j.get("last_named_transmitter") or {}
                ln_key_j = ln_obj_j.get("endpoint_key")
                s_ep_i = _canon_surf_match(ep_obj_i.get("surface_form"))
                s_ep_j = _canon_surf_match(ep_obj_j.get("surface_form"))
                s_ln_i = _canon_surf_match(ln_obj_i.get("surface_form"))
                s_ln_j = _canon_surf_match(ln_obj_j.get("surface_form"))

                from difflib import SequenceMatcher

                conflicting_resolved_ep_pids = (
                    ep_pid_i is not None
                    and ep_pid_j is not None
                    and ep_pid_i != ep_pid_j
                )
                surf_ep_match = bool(
                    not conflicting_resolved_ep_pids
                    and len(s_ep_i) >= 4
                    and len(s_ep_j) >= 4
                    and not ep_obj_i.get("is_anonymous_endpoint")
                    and not ep_obj_j.get("is_anonymous_endpoint")
                    and (
                        s_ep_i == s_ep_j
                        or SequenceMatcher(None, s_ep_i, s_ep_j).ratio() >= 0.86
                        or (
                            len(s_ep_i.split()) >= 2
                            and len(s_ep_j.split()) >= 2
                            and (s_ep_j.startswith(s_ep_i + " ") or s_ep_i.startswith(s_ep_j + " "))
                        )
                    )
                )
                anon_ep_match = bool(
                    ep_obj_i.get("is_anonymous_endpoint")
                    and ep_obj_j.get("is_anonymous_endpoint")
                    and (
                        (ln_key_i and ln_key_i == ln_key_j)
                        or (len(s_ln_i) >= 4 and s_ln_i == s_ln_j)
                    )
                )
                if conflicting_resolved_ep_pids:
                    # An omitted terminal link needs a second shared transmitter,
                    # distinct from either endpoint and the named compiler.
                    inner_i = downstream_pids_i - {ep_pid_i}
                    inner_j = resolved_pid_sets[j] - {ep_pid_j}
                    if not ((ep_pid_j in inner_i or ep_pid_i in inner_j) and inner_i & inner_j):
                        continue
                elif (downstream_pids_i and resolved_pid_sets[j]) or (s_ep_i and s_ep_j):
                    chain_compatible = bool(
                        (ep_key_i and ep_key_i == ep_key_j)
                        or (ep_pid_j is not None and ep_pid_j in downstream_pids_i)
                        or (ep_pid_i is not None and ep_pid_i in resolved_pid_sets[j])
                        or surf_ep_match
                        or anon_ep_match
                    )
                    if not chain_compatible:
                        continue
                wj_int = witness_internals[j]
                m = texts_share_report_matn(
                    wi_int["isnad_raw"],
                    wi_int["matn_raw"],
                    w_i["source_book_id"],
                    wj_int["isnad_raw"],
                    wj_int["matn_raw"],
                    w_j["source_book_id"],
                )
                if m is not None:
                    matched_up_indices.append(j)
                    matched_method = matched_method or m
            if matched_up_indices:
                matched_up_uids = sorted(witness_records[j]["witness_uid"] for j in matched_up_indices)
                directed_parents[i].extend(matched_up_indices)
                directed_dep_record[i] = {
                    "dependent_witness_uid": w_i["witness_uid"],
                    "dependent_source_book_id": w_i["source_book_id"],
                    "type": "transmits_via_extant_compiler",
                    "via_compiler_key": comp["compiler_key"],
                    "via_compiler_name_ar": comp["compiler_name_ar"],
                    "upstream_witness_uids": matched_up_uids,
                    "match_method": matched_method,
                    "explanation": (
                        f"{w_i['witness_uid']} ({w_i['source_book_id']}) transmits explicitly through "
                        f"{comp['compiler_name_ar']}, duplicating extant witness(es) {', '.join(matched_up_uids)}."
                    ),
                }
                break
            else:
                probe_item = ReportItem(
                    uid=w_i["witness_uid"],
                    source_book_id=w_i["source_book_id"],
                    isnad_raw=wi_int["isnad_raw"],
                    matn_raw=wi_int["matn_raw"],
                )
                fb_targets = [b for b in comp_books if b in CANONICAL_FOUR_BOOK_SOURCE_IDS]
                st_targets = [b for b in comp_books if b not in CANONICAL_FOUR_BOOK_SOURCE_IDS]
                cand_hids: set[int] = set()
                cand_sids: set[int] = set()
                for tq in _lookups(probe_item)[:3]:
                    if fb_targets:
                        cand_hids.update(
                            search_hadiths_fts(db, tq, source_book_ids=fb_targets, limit=10)
                        )
                    if st_targets:
                        cand_sids.update(
                            search_staged_reports_fts(
                                db, tq, source_book_ids=st_targets, limit=10
                            )
                        )
                unlisted_uids: list[str] = []
                for cand in load_report_items(
                    db, hadith_ids=cand_hids, staged_report_ids=cand_sids
                ):
                    if texts_share_report_matn(
                        wi_int["isnad_raw"],
                        wi_int["matn_raw"],
                        w_i["source_book_id"],
                        cand.isnad_raw,
                        cand.matn_raw,
                        cand.source_book_id,
                    ):
                        unlisted_uids.append(cand.uid)
                if unlisted_uids:
                    w_i["unlisted_upstream_compiler_parallels"] = sorted(set(unlisted_uids))[:5]

        # Tier B: Strict structural dependency — excerpt of an embedded sub-narration inside a longer witness
        if i not in directed_dep_record and w_i["endpoint"]:
            ep_words = {
                w
                for w in normalise_arabic_persian(
                    f"{w_i['endpoint'].get('canonical_name_ar') or ''} {w_i['endpoint'].get('surface_form') or ''}"
                ).split()
                if len(w) >= 3 and w != "بن"
            }
            if len(ep_words) >= 2:
                for j, w_j in enumerate(witness_records):
                    if i == j or not w_j["embedded_sub_narrations"]:
                        continue
                    wj_int = witness_internals[j]
                    if len(wj_int["matn_raw"]) <= len(wi_int["matn_raw"]):
                        continue
                    for emb in w_j["embedded_sub_narrations"]:
                        emb_words = {
                            w
                            for w in (emb.get("embedded_transmitter") or "").split()
                            if len(w) >= 3 and w != "بن"
                        }
                        if len(ep_words & emb_words) >= 2:
                            m = texts_share_report_matn(
                                wi_int["isnad_raw"],
                                wi_int["matn_raw"],
                                w_i["source_book_id"],
                                wj_int["isnad_raw"],
                                wj_int["matn_raw"],
                                w_j["source_book_id"],
                            )
                            if m is not None:
                                directed_parents[i].append(j)
                                directed_dep_record[i] = {
                                    "dependent_witness_uid": w_i["witness_uid"],
                                    "dependent_source_book_id": w_i["source_book_id"],
                                    "type": "embedded_subchain_excerpt",
                                    "upstream_witness_uids": [w_j["witness_uid"]],
                                    "embedded_transmitter": emb["embedded_transmitter"],
                                    "match_method": m,
                                    "explanation": (
                                        f"{w_i['witness_uid']} excerpts an embedded sub-narration "
                                        f"({emb['embedded_transmitter']}) inside {w_j['witness_uid']}."
                                    ),
                                }
                                break
                    if i in directed_dep_record:
                        break

    # Tier C: Symmetric unordered same-origin equivalence (`intra_book_duplicate_transmission` / `same_compiler_parallel_work`)
    for i in range(n_wit):
        w_i = witness_records[i]
        wi_int = witness_internals[i]
        ep_i = (w_i["endpoint"] or {}).get("endpoint_key")
        ln_i = (w_i.get("last_named_transmitter") or {}).get("endpoint_key")
        own_comp_i = COMPILER_BY_BOOK_ID.get(w_i["source_book_id"])
        for j in range(i + 1, n_wit):
            w_j = witness_records[j]
            same_book = w_j["source_book_id"] == w_i["source_book_id"]
            own_comp_j = COMPILER_BY_BOOK_ID.get(w_j["source_book_id"])
            same_compiler = bool(
                not same_book
                and own_comp_i is not None
                and own_comp_j is not None
                and own_comp_i.key == own_comp_j.key
            )
            if not same_book and not same_compiler:
                continue
            ep_j = (w_j["endpoint"] or {}).get("endpoint_key")
            ln_j = (w_j.get("last_named_transmitter") or {}).get("endpoint_key")
            ep_pid_i_c = (w_i["endpoint"] or {}).get("cluster_root_person_id")
            ep_pid_j_c = (w_j["endpoint"] or {}).get("cluster_root_person_id")
            shared_resolved_count = len(resolved_pid_sets[i] & resolved_pid_sets[j])
            same_terminal_exact = bool(
                (ep_i and ep_i == ep_j)
                or (
                    ln_i
                    and ln_i == ln_j
                    and (w_i["endpoint"] or {}).get("is_anonymous_endpoint")
                    and (w_j["endpoint"] or {}).get("is_anonymous_endpoint")
                )
            )
            # In parallel works by the same compiler (e.g. Tahdhib + Istibsar), one print may omit
            # or retain a terminal father link (`الحسين` vs `الحسين عن أبيه علي بن يقطين`), so one
            # endpoint appears inside the other's resolved chain alongside >=2 shared transmitters.
            # Never merge two distinct companion chains (e.g. Zurara vs Yaqtin) that merely share an upper shaykh!
            same_route = same_terminal_exact or bool(
                same_compiler
                and shared_resolved_count >= 2
                and (
                    (ep_pid_i_c is not None and ep_pid_i_c in resolved_pid_sets[j])
                    or (ep_pid_j_c is not None and ep_pid_j_c in resolved_pid_sets[i])
                )
            )
            if not same_route:
                continue
            wj_int = witness_internals[j]
            m = texts_share_report_matn(
                wi_int["isnad_raw"],
                wi_int["matn_raw"],
                w_i["source_book_id"],
                wj_int["isnad_raw"],
                wj_int["matn_raw"],
                w_j["source_book_id"],
            )
            if m is not None:
                ekind = "intra_book_duplicate_transmission" if same_book else "same_compiler_parallel_work"
                equiv_edges[(i, j)] = (ekind, m)
                equiv_edges[(j, i)] = (ekind, m)

    # Union-Find over directed + symmetric dependency edges to form Transmission Families
    uf_parent = list(range(n_wit))

    def _uf_find(x: int) -> int:
        while uf_parent[x] != x:
            uf_parent[x] = uf_parent[uf_parent[x]]
            x = uf_parent[x]
        return x

    def _uf_union(a: int, b: int) -> None:
        ra, rb = _uf_find(a), _uf_find(b)
        if ra != rb:
            uf_parent[max(ra, rb)] = min(ra, rb)

    # A secondary citation may belong to a primary family, but cannot
    # bridge two otherwise independent families.
    citation_edges: list[tuple[int, int]] = []

    def _link_family(a: int, b: int) -> None:
        if (a in primary_indices) == (b in primary_indices):
            _uf_union(a, b)
        else:
            citation_edges.append((b, a) if a in primary_indices else (a, b))

    for child_idx, p_indices in directed_parents.items():
        for p_idx in p_indices:
            _link_family(child_idx, p_idx)
    for a_idx, b_idx in equiv_edges:
        if a_idx < b_idx:
            _link_family(a_idx, b_idx)
    cited_families: dict[int, set[int]] = defaultdict(set)
    for secondary, primary in citation_edges:
        cited_families[_uf_find(secondary)].add(_uf_find(primary))
    for secondary, cited in cited_families.items():
        if len(cited) == 1:
            _uf_union(secondary, next(iter(cited)))

    raw_components: dict[int, list[int]] = defaultdict(list)
    for idx in range(n_wit):
        raw_components[_uf_find(idx)].append(idx)

    # Pre-compute undominated candidate roots per component & external endpoint corroboration
    comp_cand_roots: dict[int, list[int]] = {}
    for comp_id, members in raw_components.items():
        eligible = [idx for idx in members if idx in primary_indices]
        undom = [idx for idx in eligible if primary_indices.isdisjoint(directed_parents.get(idx, ()))]
        comp_cand_roots[comp_id] = undom or eligible

    def _philological_rank(idx: int, external_ep_keys: set[str]) -> tuple[Any, ...]:
        w = witness_records[idx]
        ep = w.get("endpoint") or {}
        ep_k = ep.get("endpoint_key") or ""
        sbid = w["source_book_id"]
        resolved_cnt = sum(
            1 for lnk in w.get("non_masum_links", []) if lnk.get("cluster_root_person_id") is not None
        )
        return (
            0 if (ep_k and ep_k in external_ep_keys) else 1,
            COMPILER_DEATH_AH.get(sbid) or 9999,
            1 if ep.get("is_anonymous_endpoint") else 0,
            -resolved_cnt,
            -len(w.get("non_masum_links", [])),
            _BOOK_PRIMARY_ORDER.get(sbid, 50),
            sbid,
            w["witness_uid"],
        )

    family_specs: list[tuple[tuple[Any, ...], int, list[int]]] = []
    for comp_id, members in raw_components.items():
        ext_eps: set[str] = set()
        for other_cid, other_roots in comp_cand_roots.items():
            if other_cid == comp_id:
                continue
            for o_idx in other_roots:
                o_ep = (witness_records[o_idx].get("endpoint") or {}).get("endpoint_key")
                if o_ep:
                    ext_eps.add(o_ep)
        # For secondary-only families this index supplies a stable sort key only.
        rep_idx = min(comp_cand_roots[comp_id] or members, key=lambda idx: _philological_rank(idx, ext_eps))
        family_specs.append((_philological_rank(rep_idx, ext_eps), rep_idx, sorted(members)))

    family_specs.sort(key=lambda item: item[0])

    source_dependencies: list[dict[str, Any]] = []
    transmission_families: list[dict[str, Any]] = []
    family_ep_sets: list[set[str]] = []
    competing_by_rep_uid: dict[str, list[dict[str, Any]]] = {}

    for fam_num, (_, rep_idx, members) in enumerate(family_specs, start=1):
        fam_id = f"family-{fam_num}"
        w_rep = witness_records[rep_idx]
        independent_family = rep_idx in primary_indices

        fam_compilers: set[str] = set()
        fam_ep_variants_map: dict[str, dict[str, Any]] = {}

        for m_idx in members:
            w_m = witness_records[m_idx]
            w_m["family_id"] = fam_id
            own_c = COMPILER_BY_BOOK_ID.get(w_m["source_book_id"])
            if m_idx in primary_indices:
                fam_compilers.add(own_c.key if own_c is not None else f"book:{w_m['source_book_id']}")

            w_m["is_independent_witness"] = w_m["is_family_representative"] = (
                independent_family and m_idx == rep_idx
            )
            m_eps = w_m.get("all_chain_endpoints") or (
                [w_m["endpoint"]] if w_m.get("endpoint") else []
            )
            if w_m["is_quarantined_compilation"]:
                m_eps = []
            for ep_m in m_eps:
                if not ep_m:
                    continue
                ek = ep_m["endpoint_key"]
                vrec = fam_ep_variants_map.setdefault(
                    ek,
                    {
                        "endpoint_key": ek,
                        "cluster_root_person_id": ep_m.get("cluster_root_person_id"),
                        "canonical_name_ar": ep_m.get("canonical_name_ar"),
                        "is_anonymous_endpoint": bool(ep_m.get("is_anonymous_endpoint")),
                        "witness_uids": [],
                    },
                )
                if w_m["witness_uid"] not in vrec["witness_uids"]:
                    vrec["witness_uids"].append(w_m["witness_uid"])

            if w_m["is_family_representative"]:
                continue
            if not independent_family and m_idx not in directed_dep_record:
                continue
            if m_idx in directed_dep_record:
                dep = directed_dep_record[m_idx]
            else:
                pair_info = equiv_edges.get((m_idx, rep_idx))
                if pair_info is not None:
                    ekind, m_method = pair_info
                    target_up_idx = rep_idx
                else:
                    # Connected transitively within the family
                    nbr_idx = next(
                        (k for k in members if (m_idx, k) in equiv_edges),
                        rep_idx,
                    )
                    ekind, m_method = equiv_edges.get(
                        (m_idx, nbr_idx),
                        (
                            "intra_book_duplicate_transmission"
                            if w_m["source_book_id"] == w_rep["source_book_id"]
                            else "same_compiler_parallel_work",
                            "family_transitive",
                        ),
                    )
                    target_up_idx = rep_idx if w_m["source_book_id"] != witness_records[nbr_idx]["source_book_id"] else nbr_idx
                w_up = witness_records[target_up_idx]
                if ekind == "intra_book_duplicate_transmission" or w_m["source_book_id"] == w_up["source_book_id"]:
                    dep = {
                        "dependent_witness_uid": w_m["witness_uid"],
                        "dependent_source_book_id": w_m["source_book_id"],
                        "type": "intra_book_duplicate_transmission",
                        "upstream_witness_uids": [w_up["witness_uid"]],
                        "match_method": m_method,
                        "explanation": (
                            f"{w_m['witness_uid']} repeats the same transmission as "
                            f"{w_up['witness_uid']} within book {w_m['source_book_id']}."
                        ),
                    }
                else:
                    own_cm = COMPILER_BY_BOOK_ID.get(w_m["source_book_id"])
                    comm_up_txt = (
                        w_up["compiler_commentary"][0]["text_raw"]
                        if w_up.get("compiler_commentary")
                        else None
                    )
                    comm_m_txt = (
                        w_m["compiler_commentary"][0]["text_raw"]
                        if w_m.get("compiler_commentary")
                        else None
                    )
                    comm_diffs = _compare_compiler_wordings(comm_up_txt, comm_m_txt)
                    dep = {
                        "dependent_witness_uid": w_m["witness_uid"],
                        "dependent_source_book_id": w_m["source_book_id"],
                        "type": "same_compiler_parallel_work",
                        "via_compiler_key": own_cm.key if own_cm else None,
                        "via_compiler_name_ar": own_cm.canonical_name_ar if own_cm else None,
                        "upstream_witness_uids": [w_up["witness_uid"]],
                        "match_method": m_method,
                        "compiler_commentary_wording_differences": comm_diffs,
                        "explanation": (
                            f"{w_m['witness_uid']} ({w_m['source_book_id']}) and "
                            f"{w_up['witness_uid']} ({w_up['source_book_id']}) are parallel works "
                            f"compiled by {own_cm.canonical_name_ar if own_cm else 'the same compiler'} "
                            f"transmitting one underlying report."
                        ),
                    }
            w_m["source_dependency"] = dep
            source_dependencies.append(dep)

        rep_ep_key = (w_rep.get("endpoint") or {}).get("endpoint_key")
        endpoint_variants = sorted(
            (
                {
                    **v,
                    "witness_uids": sorted(v["witness_uids"]),
                    "is_representative_reading": (v["endpoint_key"] == rep_ep_key),
                }
                for v in fam_ep_variants_map.values()
            ),
            key=lambda v: (not v["is_representative_reading"], -len(v["witness_uids"]), v["endpoint_key"]),
        )
        has_disagreement = len(endpoint_variants) > 1
        if has_disagreement:
            competing_by_rep_uid[w_rep["witness_uid"]] = [
                v for v in endpoint_variants if not v["is_representative_reading"]
            ]

        if fam_ep_variants_map:
            family_ep_sets.append(set(fam_ep_variants_map.keys()))

        transmission_families.append(
            {
                "family_id": fam_id,
                "is_independent_family": independent_family,
                "representative_witness_uid": w_rep["witness_uid"] if independent_family else None,
                "member_witness_uids": sorted(witness_records[m]["witness_uid"] for m in members),
                "member_count": len(members),
                "compiler_authorities": sorted(fam_compilers),
                "has_endpoint_disagreement": has_disagreement,
                "endpoint_variants": endpoint_variants,
            }
        )

    source_dependencies.sort(key=lambda d: d["dependent_witness_uid"])

    # Exact uncertainty bounds over per-family competing endpoint reconstructions
    if not family_ep_sets:
        min_indep_eps = 0
        max_indep_eps = 0
        max_split_eps = 0
    else:
        fixed_eps: set[str] = set()
        variable_sets: list[list[str]] = []
        for s in family_ep_sets:
            if len(s) == 1:
                fixed_eps.update(s)
            else:
                variable_sets.append(sorted(s))
        max_split_eps = len(set().union(*family_ep_sets))
        if not variable_sets:
            min_indep_eps = len(fixed_eps)
            max_indep_eps = len(fixed_eps)
        elif len(variable_sets) <= 12:
            min_indep_eps = max_split_eps
            max_indep_eps = len(fixed_eps)

            def _search_ep_bounds(v_idx: int, chosen_eps: set[str]) -> None:
                nonlocal min_indep_eps, max_indep_eps
                if v_idx >= len(variable_sets):
                    c_len = len(chosen_eps)
                    if c_len < min_indep_eps:
                        min_indep_eps = c_len
                    if c_len > max_indep_eps:
                        max_indep_eps = c_len
                    return
                for cand_ep in variable_sets[v_idx]:
                    _search_ep_bounds(v_idx + 1, chosen_eps | {cand_ep})

            _search_ep_bounds(0, set(fixed_eps))
        else:
            # Deterministic greedy bounds for >12 simultaneously disputed families
            cur_min = set(fixed_eps)
            for vs in variable_sets:
                hit = next((e for e in vs if e in cur_min), vs[0])
                cur_min.add(hit)
            cur_max = set(fixed_eps)
            for vs in variable_sets:
                miss = next((e for e in vs if e not in cur_max), vs[0])
                cur_max.add(miss)
            min_indep_eps = len(cur_min)
            max_indep_eps = len(cur_max)

    primary_uids = {witness_records[i]["witness_uid"] for i in primary_indices}
    primary_endpoint_keys = {key for endpoints in family_ep_sets for key in endpoints}
    disputed_families_summary = [
        {
            "family_id": fam["family_id"],
            "representative_witness_uid": fam["representative_witness_uid"],
            "member_witness_uids": [uid for uid in fam["member_witness_uids"] if uid in primary_uids],
            "competing_endpoints": [
                {
                    "endpoint_key": v["endpoint_key"],
                    "cluster_root_person_id": v["cluster_root_person_id"],
                    "canonical_name_ar": v["canonical_name_ar"],
                    "witness_uids": v["witness_uids"],
                }
                for v in fam["endpoint_variants"]
            ],
        }
        for fam in transmission_families
        if fam["has_endpoint_disagreement"]
    ]

    endpoint_uncertainty_bounds = {
        "min_independent_endpoints": min_indep_eps,
        "max_independent_endpoints": max_indep_eps,
        "max_endpoints_if_disputed_variants_split": max_split_eps,
        "distinct_printed_endpoints_across_all_witnesses": len(primary_endpoint_keys),
        "disputed_family_count": len(disputed_families_summary),
        "disputed_families": disputed_families_summary,
    }

    # Order witnesses canonically by family rank then UID so the entire JSON output is 100% permutation-invariant
    fam_order_by_id = {fam["family_id"]: idx for idx, fam in enumerate(transmission_families)}
    witness_records.sort(
        key=lambda w: (
            fam_order_by_id.get(w.get("family_id", ""), 999999),
            0 if w.get("is_family_representative") else 1,
            w["witness_uid"],
        )
    )

    # 4. Build sorted distinct_endpoints, independent_endpoints, shared_lower_links, and narrator_profiles
    indep_endpoint_map: dict[str, dict[str, Any]] = {}
    for w in witness_records:
        if not w["is_independent_witness"]:
            continue
        w_eps = w.get("all_chain_endpoints") or ([w["endpoint"]] if w.get("endpoint") else [])
        for ep in w_eps:
            if not ep:
                continue
            ep_k = ep["endpoint_key"]
            entry = indep_endpoint_map.setdefault(
                ep_k,
                {
                    "endpoint_key": ep_k,
                    "cluster_root_person_id": ep["cluster_root_person_id"],
                    "canonical_name_ar": ep["canonical_name_ar"],
                    "resolution_status": ep["resolution_status"],
                    "witness_uids": [],
                    "has_within_family_variant": False,
                    "competing_family_endpoints": [],
                },
            )
            if w["witness_uid"] not in entry["witness_uids"]:
                entry["witness_uids"].append(w["witness_uid"])
            for comp_v in competing_by_rep_uid.get(w["witness_uid"], []):
                entry["has_within_family_variant"] = True
                if not any(x["endpoint_key"] == comp_v["endpoint_key"] for x in entry["competing_family_endpoints"]):
                    entry["competing_family_endpoints"].append(
                        {
                            "endpoint_key": comp_v["endpoint_key"],
                            "cluster_root_person_id": comp_v["cluster_root_person_id"],
                            "canonical_name_ar": comp_v["canonical_name_ar"],
                            "witness_uids": comp_v["witness_uids"],
                        }
                    )

    independent_endpoints = sorted(
        (
            {**ep, "witness_count": len(ep["witness_uids"])}
            for ep in indep_endpoint_map.values()
        ),
        key=lambda x: (-x["witness_count"], x["endpoint_key"]),
    )
    distinct_endpoints = sorted(
        (
            {
                **ep,
                "witness_count": len(ep["witness_uids"]),
            }
            for ep in endpoint_map.values()
        ),
        key=lambda x: (-x["witness_count"], x["endpoint_key"]),
    )

    shared_lower_links = sorted(
        (
            {
                **lk,
                "total_witness_count": len(lk["all_witness_uids"]),
                "dual_role": bool(lk["as_endpoint_uids"] and lk["as_intermediary_uids"]),
            }
            for lk in link_roles.values()
            if len(lk["all_witness_uids"]) >= 2
        ),
        key=lambda x: (-x["total_witness_count"], not x["dual_role"], x["link_key"]),
    )

    # Programmatic rijal profiles for all resolved person roots seen across the witnesses
    non_masum_roots = {
        pid
        for pid in resolved_roots_seen
        if pid in persons_by_id and persons_by_id[pid].kind != "masum"
    }
    rijal_map = (
        _programmatic_rijal_join(db, non_masum_roots, all_clusters, persons_by_id)
        if non_masum_roots
        else {}
    )
    narrator_profiles: list[dict[str, Any]] = []
    for lk in sorted(
        link_roles.values(),
        key=lambda x: (-len(x["all_witness_uids"]), x["link_key"]),
    ):
        pid = lk["cluster_root_person_id"]
        rm = rijal_map.get(pid, {}) if pid is not None else {}
        narrator_profiles.append(
            {
                "link_key": lk["link_key"],
                "cluster_root_person_id": pid,
                "canonical_name_ar": lk["canonical_name_ar"],
                "total_witness_count": len(lk["all_witness_uids"]),
                "as_endpoint_uids": lk["as_endpoint_uids"],
                "as_intermediary_uids": lk["as_intermediary_uids"],
                "dual_role": bool(lk["as_endpoint_uids"] and lk["as_intermediary_uids"]),
                "rijal_summary": {
                    "early_tawthiq_sources": rm.get("early_tawthiq_sources", []),
                    "early_tadif_sources": rm.get("early_tadif_sources", []),
                    "disputed_27444_markers": rm.get("disputed_27444_markers", []),
                    "doctrinal_or_sect_labels": rm.get("doctrinal_or_sect_labels", []),
                    "book_route_ratings": rm.get("book_route_ratings", {}),
                    "verdict_tier": rm.get("verdict_tier"),
                }
                if rm
                else None,
            }
        )

    independent_witnesses = [w for w in witness_records if w["is_independent_witness"]]

    # Compute distinct compiler authorities & greedy exact vertex-disjoint route count
    compiler_authorities: set[str] = set()
    route_vertex_sets: list[set[str]] = []
    for w in independent_witnesses:
        c_spec = COMPILER_BY_BOOK_ID.get(w["source_book_id"])
        compiler_authorities.add(c_spec.key if c_spec is not None else f"book:{w['source_book_id']}")
        branch_link_lists = [w.get("non_masum_links", [])] + [
            br.get("non_masum_links", []) for br in w.get("additional_chain_branches", [])
        ]
        for lnk_list in branch_link_lists:
            vset: set[str] = set()
            for lnk in lnk_list:
                s_norm = normalise_arabic_persian(lnk.get("surface_form") or "")
                if lnk.get("position", 99) <= 1 and _DEFINED_COLLECTIVE_IDDAH_RE.match(s_norm):
                    continue
                if lnk.get("cluster_root_person_id") is not None:
                    vset.add(f"p:{lnk['cluster_root_person_id']}")
                elif s_norm and not _classify_unnamed_node(s_norm, int(lnk.get("position", 99))):
                    vset.add(f"s:{s_norm}")
            if vset:
                route_vertex_sets.append(vset)

    # Exact max packing over witness set (small N <= 400; exact backtracking for N <= 20, greedy otherwise)
    if len(route_vertex_sets) <= 20:
        ordered_vsets = sorted(route_vertex_sets, key=len)
        best_vdp = 0

        def _pack(idx_r: int, used: set[str], chosen: int) -> None:
            nonlocal best_vdp
            if chosen > best_vdp:
                best_vdp = chosen
            if idx_r >= len(ordered_vsets) or chosen + (len(ordered_vsets) - idx_r) <= best_vdp:
                return
            vs = ordered_vsets[idx_r]
            if not (vs & used):
                _pack(idx_r + 1, used | vs, chosen + 1)
            _pack(idx_r + 1, used, chosen)

        _pack(0, set(), 0)
    else:
        used_v: set[str] = set()
        best_vdp = 0
        for vs in sorted(route_vertex_sets, key=len):
            if not (vs & used_v):
                used_v |= vs
                best_vdp += 1

    named_direct_eps = [
        ep for ep in distinct_endpoints if ep["endpoint_key"] in primary_endpoint_keys and not ep.get("is_anonymous_endpoint")
    ]
    anon_direct_routes = sum(
        sum(
            1
            for ep in (w.get("all_chain_endpoints") or ([w["endpoint"]] if w.get("endpoint") else []))
            if ep and ep.get("is_anonymous_endpoint")
        )
        for w in witness_records if not w["is_quarantined_compilation"]
    )

    result_payload: dict[str, Any] = {
        "status": "ok",
        "mode": mode,
        "total_witnesses": len(witness_records),
        "independent_witness_count": len(independent_witnesses),
        "derivative_or_duplicate_witness_count": len(witness_records) - len(independent_witnesses),
        "independent_book_count": len({w["source_book_id"] for w in independent_witnesses}),
        "independence_metrics": {
            "surviving_document_records": len(witness_records),
            "quarantined_secondary_witness_count": n_wit - len(primary_indices),
            "transmission_family_count": len(transmission_families),
            "independent_family_count": len(independent_witnesses),
            "independent_witness_records": len(independent_witnesses),
            "independent_compiler_authorities": len(compiler_authorities),
            "vertex_disjoint_transmission_routes": best_vdp,
            "distinct_named_direct_reporters": len(named_direct_eps),
            "anonymous_direct_reporter_routes": anon_direct_routes,
            "disputed_endpoint_family_count": len(disputed_families_summary),
            "interpretive_caveat": (
                "independent_witness_count counts canonical families with non-quarantined witnesses; "
                "use endpoint_uncertainty_bounds and transmission_families[k].endpoint_variants when "
                "parallel witnesses within one family disagree on the direct reporter, and "
                "vertex_disjoint_transmission_routes to distinguish shared lower routes (madar) from separate routes."
            ),
        },
        "four_books_count": four_books_count,
        "stage2_count": stage2_count,
        "per_book_counts": dict(sorted(per_book.items())),
        "not_found_uids": not_found_uids,
        "retired_fragment_uids": sorted(set(retired_fragment_uids)),
        "distinct_endpoint_count": len(distinct_endpoints),
        "distinct_endpoints": distinct_endpoints,
        "independent_endpoint_count": len(independent_endpoints),
        "independent_endpoints": independent_endpoints,
        "endpoint_uncertainty_bounds": endpoint_uncertainty_bounds,
        "transmission_families": transmission_families,
        "source_dependencies": source_dependencies,
        "shared_lower_link_count": len(shared_lower_links),
        "shared_lower_links": shared_lower_links,
        "narrator_profiles": narrator_profiles,
        "witnesses": witness_records,
    }
    if clean_prop_queries:
        span_counts: dict[str, int] = defaultdict(int)
        verified_matching: list[dict[str, Any]] = []
        verified_indep: list[dict[str, Any]] = []
        unmatched_uids: list[str] = []
        embedded_uids: list[str] = []
        tail_only_uids: list[str] = []
        for w in witness_records:
            pm = w.get("proposition_match") or {}
            gspan = pm.get("governing_span", "unmatched")
            span_counts[gspan] += 1
            if gspan in ("main_matn", "embedded_sub_narration"):
                verified_matching.append(w)
                if w["is_independent_witness"]:
                    verified_indep.append(w)
                if gspan == "embedded_sub_narration":
                    embedded_uids.append(w["witness_uid"])
            elif gspan == "appended_tail_note":
                tail_only_uids.append(w["witness_uid"])
            elif not pm.get("matched"):
                unmatched_uids.append(w["witness_uid"])
        verified_indep_eps = {
            (w["endpoint"] or {}).get("endpoint_key")
            for w in verified_indep
            if w.get("endpoint")
        }
        result_payload["proposition_verification"] = {
            "proposition_queries": clean_prop_queries,
            "verified_matching_witness_count": len(verified_matching),
            "verified_independent_witness_count": len(verified_indep),
            "verified_independent_endpoint_count": len(verified_indep_eps),
            "by_governing_span": dict(span_counts),
            "unmatched_witness_uids": unmatched_uids,
            "embedded_narration_witness_uids": embedded_uids,
            "tail_note_only_witness_uids": tail_only_uids,
        }
    return result_payload
