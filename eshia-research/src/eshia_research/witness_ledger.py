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

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.forensic_sweep import (
    _load_compiler_priors,
    _load_teacher_student_priors,
    _programmatic_rijal_join,
)
from eshia_research.mcp.audit import _cached_same_person_clusters, _manifest_for_book
from eshia_research.models import (
    Book,
    Chain,
    Hadith,
    HadithGrading,
    MashyakhaExpansion,
    MentionResolution,
    Person,
    RijalEntry,
    RijalStatement,
    StagedChain,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.rijal.effective_resolution import (
    ADMIN_REVIEWER,
    apply_admin_decision,
    load_admin_decisions,
)
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.stage2_extract import strip_cross_ref_suffix

_STAGED_UID_RE = re.compile(r"^staged:(?:.+:)?(\d+)$")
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
    """
    if mode not in ("most_probable", "conservative"):
        return {
            "status": "error",
            "error": f"Invalid mode {mode!r}. Use 'most_probable' or 'conservative'.",
        }

    # Deduplicate preserving caller order
    ordered_uids: list[str] = []
    seen_input: set[str] = set()
    for raw_uid in witness_ids or []:
        u = str(raw_uid or "").strip()
        if u and u not in seen_input:
            seen_input.add(u)
            ordered_uids.append(u)

    if not ordered_uids:
        return {
            "status": "ok",
            "mode": mode,
            "total_witnesses": 0,
            "four_books_count": 0,
            "stage2_count": 0,
            "per_book_counts": {},
            "not_found_uids": [],
            "distinct_endpoint_count": 0,
            "distinct_endpoints": [],
            "shared_lower_link_count": 0,
            "shared_lower_links": [],
            "narrator_profiles": [],
            "witnesses": [],
        }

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

    # 1. Fetch Four Books hadiths
    fb_by_uid: dict[str, Hadith] = {}
    chains_by_hid: dict[int, list[Chain]] = defaultdict(list)
    gradings_by_hid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    mashyakha_count_by_cid: dict[int, int] = defaultdict(int)
    rank1_by_nid: dict[int, MentionResolution] = {}
    cands_by_nid: dict[int, list[int]] = defaultdict(list)
    admin_decs: dict[int, Any] = {}
    referenced_pids: set[int] = set()

    if fb_requested:
        for h in db.scalars(
            select(Hadith)
            .options(joinedload(Hadith.book))
            .where(Hadith.public_id.in_(fb_requested))
        ):
            fb_by_uid[h.public_id] = h

        hids = [h.id for h in fb_by_uid.values()]
        if hids:
            node_ids: list[int] = []
            chain_ids: list[int] = []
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

    # 2. Fetch Stage 2 reports
    st_by_id: dict[int, StagedReport] = {}
    st_chains_by_rid: dict[int, list[StagedChain]] = defaultdict(list)
    st_books_by_sbid: dict[str, Book] = {}
    if st_requested:
        sr_ids = sorted(set(st_requested.values()))
        for sr in db.scalars(select(StagedReport).where(StagedReport.id.in_(sr_ids))):
            st_by_id[sr.id] = sr
        if st_by_id:
            sbids = sorted({sr.source_book_id for sr in st_by_id.values()})
            for b in db.scalars(select(Book).where(Book.source_book_id.in_(sbids))):
                st_books_by_sbid[b.source_book_id] = b
            for sc in db.scalars(
                select(StagedChain)
                .options(selectinload(StagedChain.nodes))
                .where(StagedChain.staged_report_id.in_(list(st_by_id.keys())))
                .order_by(StagedChain.staged_report_id, StagedChain.chain_index)
            ):
                st_chains_by_rid[sc.staged_report_id].append(sc)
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

    # Pre-include compiler/ts prior target person IDs so names resolve cleanly
    for pid, _ in compiler_priors.values():
        referenced_pids.add(pid)
    for pid in ts_priors.values():
        referenced_pids.add(pid)

    persons_by_id: dict[int, Person] = {}
    pid_list = sorted(referenced_pids)
    for i in range(0, len(pid_list), 500):
        for p in db.scalars(select(Person).where(Person.id.in_(pid_list[i : i + 500]))):
            persons_by_id[p.id] = p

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
    not_found_uids: list[str] = []
    per_book: dict[str, dict[str, Any]] = {}
    four_books_count = 0
    stage2_count = 0

    # Aggregation maps (key -> sets/lists)
    endpoint_map: dict[str, dict[str, Any]] = {}
    link_roles: dict[str, dict[str, Any]] = {}
    resolved_roots_seen: set[int] = set()

    def _register_witness_links(
        uid: str,
        non_masum_nodes: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        """Identify endpoint immediately below the Ma'sum and register all links."""
        if not non_masum_nodes:
            return None
        # Lowest non-Ma'sum node (last non-gap named narrator, or last node if all gap)
        named_nodes = [n for n in non_masum_nodes if not n["is_gap"]]
        ep_node = named_nodes[-1] if named_nodes else non_masum_nodes[-1]
        ep_key, ep_label = _normalise_link_key(
            ep_node["cluster_root_id"],
            ep_node["canonical_name_ar"],
            ep_node["surface_norm"],
        )
        ep_entry = endpoint_map.setdefault(
            ep_key,
            {
                "endpoint_key": ep_key,
                "cluster_root_person_id": ep_node["cluster_root_id"],
                "canonical_name_ar": ep_label,
                "resolution_status": ep_node["resolution_status"],
                "witness_uids": [],
            },
        )
        if uid not in ep_entry["witness_uids"]:
            ep_entry["witness_uids"].append(uid)

        # Register every non-Ma'sum named node with its role (endpoint vs intermediary)
        for nd in named_nodes:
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
            if nd is ep_node:
                if uid not in rec["as_endpoint_uids"]:
                    rec["as_endpoint_uids"].append(uid)
            else:
                if uid not in rec["as_intermediary_uids"]:
                    rec["as_intermediary_uids"].append(uid)

        return {
            "endpoint_key": ep_key,
            "cluster_root_person_id": ep_node["cluster_root_id"],
            "canonical_name_ar": ep_label,
            "surface_form": ep_node["surface_form"],
            "resolution_status": ep_node["resolution_status"],
        }

    for uid in ordered_uids:
        if uid in st_requested:
            sr = st_by_id.get(st_requested[uid])
            if sr is None:
                not_found_uids.append(uid)
                continue
            stage2_count += 1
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
                applied_priors = _apply_priors_to_nodes(sbid, primary_nodes)

            non_masum = [n for n in primary_nodes if not n["is_masum"]]
            ep_summary = _register_witness_links(uid, non_masum)
            matn_raw = sr.matn_raw or ""
            witness_records.append(
                {
                    "witness_uid": uid,
                    "origin": "stage2",
                    "source_book_id": sbid,
                    "book_title_ar": btitle,
                    "volume": sr.volume,
                    "page_start": sr.start_page,
                    "source_url": sr.source_url,
                    "layer": sr.layer,
                    "isnad_raw": sr.isnad_raw or "",
                    "matn_snippet": " ".join(matn_raw.split())[:280],
                    "matn_sha256_short": _short_hash(matn_raw),
                    "endpoint": ep_summary,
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
                    "applied_priors": applied_priors,
                    "gradings": [],
                    "mashyakha_proposal_count": 0,
                    "digital_warning": manifest_meta.get("digital_warning"),
                    "action": manifest_meta.get("action"),
                    "trap": manifest_meta.get("trap"),
                }
            )
        else:
            h = fb_by_uid.get(uid)
            if h is None:
                not_found_uids.append(uid)
                continue
            four_books_count += 1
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
            applied_priors = []
            mash_cnt = 0
            if c_list:
                c0 = c_list[0]
                mash_cnt = mashyakha_count_by_cid.get(c0.id, 0)
                for nd in sorted(c0.nodes, key=lambda x: x.position):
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
                    primary_nodes.append(
                        {
                            "position": nd.position,
                            "surface_form": clean_raw,
                            "surface_norm": clean_norm,
                            "cluster_root_id": root,
                            "canonical_name_ar": pobj.canonical_name_ar if pobj else None,
                            "resolution_status": rstatus,
                            "is_masum": is_masum,
                            "is_gap": is_gap,
                            "prior_rule": None,
                        }
                    )
                applied_priors = _apply_priors_to_nodes(sbid, primary_nodes)

            non_masum = [n for n in primary_nodes if not n["is_masum"]]
            ep_summary = _register_witness_links(uid, non_masum)
            matn_raw = h.matn_raw or h.full_text_raw or ""
            witness_records.append(
                {
                    "witness_uid": uid,
                    "origin": "four_books",
                    "source_book_id": sbid,
                    "book_title_ar": btitle,
                    "volume": h.volume_start,
                    "page_start": h.page_start,
                    "source_url": h.source_url,
                    "layer": "primary_text",
                    "isnad_raw": h.isnad_raw or (c_list[0].raw_isnad if c_list else ""),
                    "matn_snippet": " ".join(matn_raw.split())[:280],
                    "matn_sha256_short": _short_hash(matn_raw),
                    "endpoint": ep_summary,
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
                    "applied_priors": applied_priors,
                    "gradings": gradings_by_hid.get(h.id, []),
                    "mashyakha_proposal_count": mash_cnt,
                    "digital_warning": manifest_meta.get("digital_warning"),
                    "action": manifest_meta.get("action"),
                    "trap": manifest_meta.get("trap"),
                }
            )

    # 4. Build sorted distinct_endpoints, shared_lower_links, and narrator_profiles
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

    return {
        "status": "ok",
        "mode": mode,
        "total_witnesses": len(witness_records),
        "four_books_count": four_books_count,
        "stage2_count": stage2_count,
        "per_book_counts": per_book,
        "not_found_uids": not_found_uids,
        "distinct_endpoint_count": len(distinct_endpoints),
        "distinct_endpoints": distinct_endpoints,
        "shared_lower_link_count": len(shared_lower_links),
        "shared_lower_links": shared_lower_links,
        "narrator_profiles": narrator_profiles,
        "witnesses": witness_records,
    }
