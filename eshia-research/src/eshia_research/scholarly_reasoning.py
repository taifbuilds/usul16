"""Computational ijtihād & rijāl reasoning tools for Usul16:
1. `reconstruct_isnad_variants` (تعويض السقط بالقرائن / اختلاف الكتب والنسخ):
   Aligns parallel chains of one report across compilations, detects omitted,
   pronominal, or substituted slots (e.g. explicit `عن علي بن يقطين` in al-Kafi
   vs pronominal `عن أبيه` in al-Istibsar vs omitted father in al-Tahdhib),
   measures empirical transmission-edge frequencies in the corpus, retrieves
   scholarly discussions (such as al-Khu'i's `اختلاف الكتب` notes in Mu'jam),
   and ranks competing reconstructions without overwriting printed readings.
2. `test_rijal_principle` (اختبار القواعد الرجالية الكلية):
   Empirically tests general methodological claims about a transmitter (e.g.
   `محمد بن أبي عمير`: `لا يروي ولا يرسل إلا عن ثقة`) against all parsed chains
   and compiler commentaries in the corpus: explicitly weakened direct teachers,
   unaccredited teachers, anonymous intermediaries (`مراسيل`), contrary
   applications by classical compilers (e.g. al-Tusi rejecting an Ibn Abi 'Umayr
   mursal in Tahdhib 8:257 / Istibsar 4:27), and primary theoretical discussions.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
import re
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.fts import search_hadiths_fts, search_pages_fts
from eshia_research.mcp.audit import (
    _cached_same_person_clusters,
    _extract_verbatim_window,
    _find_candidate_persons_by_name,
)
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    Hadith,
    MentionResolution,
    Page,
    Person,
    PersonEntryLink,
    PersonSurfaceForm,
    RijalEntry,
    StagedChain,
    StagedChainNode,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.report_groups import find_parallels
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.witness_ledger import compute_witness_ledger

_n = normalise_arabic_persian
_PRONOMINAL_SLOT_RE = re.compile(_n(r"^(?:ابيه|ابوه|اخيه|اخوه|جده|عمه|خاله)$"))
_BACKREF_SLOT_SURFACES = frozenset(
    _n(x) for x in ("عنه", "وعنه", "وبهذا الاسناد", "بهذا الاسناد", "عنهما", "وعنهما")
)
_NEGATION_OR_EXCEPTION_WORDS = frozenset(
    _n(x) for x in ("لا", "لم", "لن", "ليس", "ليست", "ما", "الا", "غير", "دون")
)
_MATN_HONORIFIC_STRIP_RE = re.compile(
    _n(
        r"\b(?:صلي\s+الله\s+عليه\s+و\s*اله(?:\s+و\s*سلم)?|عليهما\s+السلام|عليهم\s+السلام|عليه\s+السلام|رضي\s+الله\s+عنه|عز\s+و\s*جل)\b|"
        r"\[[0-9]+\]"
    )
)


def _slot_identity_key(link: dict[str, Any]) -> str:
    pid = link.get("cluster_root_person_id")
    if pid is not None:
        return f"person:{pid}"
    sn = _n(link.get("surface_form") or "")
    return f"surface:{sn}"


def _classify_slot_representation(link: dict[str, Any], *, is_pos0: bool = False) -> str:
    surf_n = _n(link.get("surface_form") or "")
    if is_pos0 and surf_n in _BACKREF_SLOT_SURFACES:
        return "back_reference"
    if _PRONOMINAL_SLOT_RE.match(surf_n):
        return "pronominal"
    if link.get("resolution_status") in ("anonymous_intermediary", "unnamed_kin_intermediary"):
        return "anonymous_intermediary"
    return "explicit"


def compare_parallel_matns(
    witness_texts: Sequence[tuple[str, str]],
) -> dict[str, Any]:
    """Deterministically compare transmitted matn wording across parallel witnesses."""
    from difflib import SequenceMatcher
    from eshia_research.normalise import strip_diacritics

    def _matn_tokens(raw_matn: str) -> list[str]:
        norm_m = _n(strip_diacritics(raw_matn or ""))
        norm_m = _MATN_HONORIFIC_STRIP_RE.sub(" ", norm_m)
        return [
            t
            for t in re.findall(r"[\u0621-\u064a\u06a9\u06cc0-9]+", norm_m)
            if t not in (_n("ع"), _n("ص"))
        ]

    tokenized: list[tuple[str, list[str]]] = [
        (uid, _matn_tokens(m_raw)) for uid, m_raw in witness_texts if uid
    ]
    word_counts = {uid: len(toks) for uid, toks in tokenized}
    if len(tokenized) < 2:
        return {
            "has_matn_variants": False,
            "witness_word_counts": word_counts,
            "polarity_or_negation_differences": [],
            "substantial_addition_or_interpolation_candidates": [],
            "pairwise_differences": [],
        }

    pairwise_diffs: list[dict[str, Any]] = []
    polarity_diffs: list[dict[str, Any]] = []
    interpolation_cands: list[dict[str, Any]] = []

    ref_uid, ref_toks = tokenized[0]
    pairs_to_compare: list[tuple[tuple[str, list[str]], tuple[str, list[str]]]] = [
        ((ref_uid, ref_toks), tokenized[k]) for k in range(1, len(tokenized))
    ]
    # If >=3 witnesses and all matched ref_toks identically, none differ; if some differ from each other, ref captures it.
    for (u_a, toks_a), (u_b, toks_b) in pairs_to_compare:
        if toks_a == toks_b:
            continue
        sm = SequenceMatcher(None, toks_a, toks_b)
        spans: list[dict[str, Any]] = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            seg_a = toks_a[i1:i2]
            seg_b = toks_b[j1:j2]
            span_a_str = " ".join(seg_a)
            span_b_str = " ".join(seg_b)
            neg_a = {w for w in seg_a if w in _NEGATION_OR_EXCEPTION_WORDS}
            neg_b = {w for w in seg_b if w in _NEGATION_OR_EXCEPTION_WORDS}
            pol_shift = neg_a != neg_b
            span_rec = {
                "operation": tag,
                "a_span": span_a_str,
                "b_span": span_b_str,
                "word_delta": (j2 - j1) - (i2 - i1),
                "polarity_or_exception_shift": pol_shift,
            }
            if len(spans) < 12:
                spans.append(span_rec)
            if pol_shift and len(polarity_diffs) < 10:
                polarity_diffs.append(
                    {
                        "witness_a": u_a,
                        "witness_b": u_b,
                        "a_span": span_a_str,
                        "b_span": span_b_str,
                        "differing_particles": sorted(neg_a ^ neg_b),
                    }
                )
            if (len(seg_a) == 0 and len(seg_b) >= 4) or (len(seg_b) == 0 and len(seg_a) >= 4):
                if len(interpolation_cands) < 10:
                    longer_u = u_b if len(seg_b) > len(seg_a) else u_a
                    shorter_u = u_a if longer_u == u_b else u_b
                    added_words = seg_b if len(seg_b) > len(seg_a) else seg_a
                    interpolation_cands.append(
                        {
                            "present_in_witness": longer_u,
                            "absent_in_witness": shorter_u,
                            "added_word_count": len(added_words),
                            "span_norm": " ".join(added_words[:24]),
                        }
                    )
        if spans:
            pairwise_diffs.append(
                {
                    "witness_a": u_a,
                    "witness_b": u_b,
                    "similarity_ratio": round(sm.ratio(), 4),
                    "word_count_a": len(toks_a),
                    "word_count_b": len(toks_b),
                    "diff_spans": spans,
                }
            )

    return {
        "has_matn_variants": len(pairwise_diffs) > 0,
        "witness_word_counts": word_counts,
        "polarity_or_negation_differences": polarity_diffs,
        "substantial_addition_or_interpolation_candidates": interpolation_cands,
        "pairwise_differences": pairwise_diffs,
    }


def align_parallel_isnads(
    witnesses: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Align `non_masum_links` across 2+ parallel witnesses of a report.

    Preserves every witness's exact printed tokens while identifying slots that
    are `explicit` in one witness, `pronominal` (`عن أبيه`) in a second,
    `back_reference` (`وبهذا الإسناد` / `عنه`), or `absent` (scribal drop / `سقط`
    or mashyakha abbreviation).
    """
    valid = [w for w in witnesses if w.get("non_masum_links")]
    if len(valid) < 2:
        return {
            "witness_count_aligned": len(valid),
            "aligned_slots": [],
            "discrepancies": [],
        }

    raw_links_by_uid = {w["witness_uid"]: list(w.get("non_masum_links") or []) for w in valid}
    # Determine whether pos-0 back-references (`عنه` / `وبهذا الإسناد`) correspond to an omitted/abbreviated
    # upper tariq in a shorter partner chain (e.g. `وبهذا الإسناد عن الحسين بن سعيد` vs `الحسين عن القاسم...`)
    non_backref_first_norms = {
        _n(lnks[0].get("surface_form") or "")
        for lnks in raw_links_by_uid.values()
        if lnks and _n(lnks[0].get("surface_form") or "") not in _BACKREF_SLOT_SURFACES
    }
    keep_pos0_backref = False
    for lnks in raw_links_by_uid.values():
        if len(lnks) >= 2 and _n(lnks[0].get("surface_form") or "") in _BACKREF_SLOT_SURFACES:
            second_n = _n(lnks[1].get("surface_form") or "")
            # If the link AFTER `وبهذا الإسناد` matches the FIRST link of a shorter witness,
            # `وبهذا الإسناد` represents an upper tariq that the shorter witness abbreviated!
            if any(
                second_n == fn or second_n.startswith(fn + " ") or fn.startswith(second_n + " ")
                for fn in non_backref_first_norms
                if fn
            ):
                keep_pos0_backref = True
                break

    def _clean_chain(w: dict[str, Any]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        raw_lnks = w.get("non_masum_links") or []
        for idx, lnk in enumerate(raw_lnks):
            sn = _n(lnk.get("surface_form") or "")
            if idx == 0 and sn in _BACKREF_SLOT_SURFACES and not keep_pos0_backref:
                continue
            ep = w.get("endpoint") or {}
            inferred_pid = None
            inferred_name = None
            if lnk is raw_lnks[-1] and ep.get("inferred_kin_person"):
                inferred_pid = ep["inferred_kin_person"].get("person_id")
                inferred_name = ep["inferred_kin_person"].get("canonical_name_ar")
            out.append(
                {
                    **lnk,
                    "_effective_pid": lnk.get("cluster_root_person_id") or inferred_pid,
                    "_effective_name": lnk.get("canonical_name_ar") or inferred_name or lnk.get("surface_form"),
                    "_rep_kind": _classify_slot_representation(lnk, is_pos0=(idx == 0)),
                }
            )
        return out

    chains_by_uid = {w["witness_uid"]: _clean_chain(w) for w in valid}
    spine_uid = max(chains_by_uid, key=lambda u: len(chains_by_uid[u]))
    spine = chains_by_uid[spine_uid]

    aligned_slots: list[dict[str, Any]] = []
    discrepancies: list[dict[str, Any]] = []

    used_indices: dict[str, set[int]] = {u: set() for u in chains_by_uid}

    for slot_idx, sp_node in enumerate(spine):
        sp_pid = sp_node["_effective_pid"]
        sp_surf_n = _n(sp_node.get("surface_form") or "")
        per_witness: dict[str, dict[str, Any]] = {}

        for uid, ch in chains_by_uid.items():
            matched_idx: int | None = None
            for idx_c, cand in enumerate(ch):
                if idx_c in used_indices[uid]:
                    continue
                c_pid = cand["_effective_pid"]
                c_surf_n = _n(cand.get("surface_form") or "")
                if sp_pid is not None and c_pid is not None and sp_pid == c_pid:
                    matched_idx = idx_c
                    break
                if sp_surf_n and sp_surf_n == c_surf_n:
                    matched_idx = idx_c
                    break
                if (
                    c_surf_n in (_n("اخيه"), _n("اخوه"))
                    and (sp_surf_n.startswith(_n("اخيه")) or slot_idx == idx_c)
                ):
                    matched_idx = idx_c
                    break

            if matched_idx is not None:
                used_indices[uid].add(matched_idx)
                m_node = ch[matched_idx]
                per_witness[uid] = {
                    "presence": m_node["_rep_kind"],
                    "printed_surface": m_node.get("surface_form"),
                    "resolved_person_id": m_node["_effective_pid"],
                    "resolved_name_ar": m_node["_effective_name"],
                }
            else:
                per_witness[uid] = {
                    "presence": "absent",
                    "printed_surface": None,
                    "resolved_person_id": None,
                    "resolved_name_ar": None,
                }

        presences = {v["presence"] for v in per_witness.values()}
        slot_record = {
            "slot_index": slot_idx,
            "canonical_slot_person_id": sp_pid,
            "canonical_slot_label_ar": sp_node["_effective_name"],
            "witness_readings": per_witness,
            "has_variation": len(presences) > 1 or "pronominal" in presences,
        }
        aligned_slots.append(slot_record)

        explicit_uids = [u for u, v in per_witness.items() if v["presence"] == "explicit"]
        pronominal_uids = [u for u, v in per_witness.items() if v["presence"] == "pronominal"]
        backref_uids = [u for u, v in per_witness.items() if v["presence"] == "back_reference"]
        absent_uids = [u for u, v in per_witness.items() if v["presence"] == "absent"]

        if "absent" in presences and ("explicit" in presences or "pronominal" in presences):
            discrepancies.append(
                {
                    "slot_index": slot_idx,
                    "discrepancy_type": "intermediary_present_vs_omitted",
                    "target_person_id": sp_pid,
                    "target_name_ar": sp_node["_effective_name"],
                    "explicit_in_witnesses": explicit_uids,
                    "pronominal_in_witnesses": pronominal_uids,
                    "absent_in_witnesses": absent_uids,
                }
            )
        elif "absent" in presences and "back_reference" in presences:
            discrepancies.append(
                {
                    "slot_index": slot_idx,
                    "discrepancy_type": "upper_tariq_referenced_vs_abbreviated",
                    "target_person_id": sp_pid,
                    "target_name_ar": sp_node["_effective_name"],
                    "explicit_in_witnesses": backref_uids,
                    "pronominal_in_witnesses": [],
                    "absent_in_witnesses": absent_uids,
                }
            )
        elif "explicit" in presences and "pronominal" in presences:
            discrepancies.append(
                {
                    "slot_index": slot_idx,
                    "discrepancy_type": "explicit_vs_pronominal_kin",
                    "target_person_id": sp_pid,
                    "target_name_ar": sp_node["_effective_name"],
                    "explicit_in_witnesses": explicit_uids,
                    "pronominal_in_witnesses": pronominal_uids,
                    "absent_in_witnesses": [],
                }
            )
        elif "pronominal" in presences:
            discrepancies.append(
                {
                    "slot_index": slot_idx,
                    "discrepancy_type": "pronominal_kin_requiring_identification",
                    "target_person_id": sp_pid,
                    "target_name_ar": sp_node["_effective_name"],
                    "explicit_in_witnesses": [],
                    "pronominal_in_witnesses": pronominal_uids,
                    "absent_in_witnesses": [],
                }
            )

    return {
        "witness_count_aligned": len(valid),
        "reference_spine_uid": spine_uid,
        "aligned_slots": aligned_slots,
        "discrepancies": discrepancies,
        "methodology_caveat": (
            "Shared wording and parallel chain alignment establish textual relationship "
            "between witnesses, not independent historical origins."
        ),
    }


def reconstruct_isnad_variants(
    db: Session,
    *,
    witness_ids: Sequence[str] | None = None,
    seed_uid: str | None = None,
) -> dict[str, Any]:
    """Align parallel chains of one report, test omissions against corpus edges, and retrieve Mu'jam discussions."""
    from eshia_research.mcp.corpus_tools import _load_item

    uids: list[str] = [str(u).strip() for u in (witness_ids or []) if str(u).strip()]
    if seed_uid and seed_uid.strip() not in uids:
        uids.insert(0, seed_uid.strip())
    if not uids:
        return {"status": "error", "error": "Provide `witness_ids` or `seed_uid`."}

    # Symmetrically discover parallel primary witnesses if <= 1 witness was supplied or parallels exist
    seed_item = _load_item(db, uids[0])
    parallel_matn_by_uid: dict[str, str] = {}
    if seed_item is not None:
        parallel_matn_by_uid[seed_item.uid] = seed_item.matn_raw or ""
        grp = find_parallels(db, seed_item)
        for pw in grp.primary_witnesses:
            parallel_matn_by_uid[pw.uid] = pw.matn_raw or ""
            if pw.uid not in uids:
                uids.append(pw.uid)
    for u in uids:
        if u not in parallel_matn_by_uid:
            it_u = _load_item(db, u)
            if it_u is not None:
                parallel_matn_by_uid[u] = it_u.matn_raw or ""

    ledger_cons = compute_witness_ledger(db, witness_ids=uids, mode="conservative")
    ledger_mp = compute_witness_ledger(db, witness_ids=uids, mode="most_probable")
    if ledger_cons.get("status") != "ok":
        return ledger_cons

    # Merge inferred kinship resolution from `most_probable` into alignment view while keeping printed tokens
    mp_by_uid = {w["witness_uid"]: w for w in ledger_mp.get("witnesses", [])}
    enriched_witnesses: list[dict[str, Any]] = []
    for w in ledger_cons.get("witnesses", []):
        w_mp = mp_by_uid.get(w["witness_uid"], w)
        merged_links = []
        mp_links = w_mp.get("non_masum_links") or []
        mp_by_pos = {
            m.get("position"): m
            for m in mp_links
            if not str(m.get("prior_rule") or "").startswith("back_reference_upper_chain:")
        }
        for idx, lnk in enumerate(w.get("non_masum_links") or []):
            mp_lnk = mp_by_pos.get(lnk.get("position")) or (mp_links[idx] if idx < len(mp_links) else lnk)
            merged_links.append(
                {
                    **lnk,
                    "cluster_root_person_id": (
                        lnk.get("cluster_root_person_id") or mp_lnk.get("cluster_root_person_id")
                    ),
                    "canonical_name_ar": (
                        lnk.get("canonical_name_ar") or mp_lnk.get("canonical_name_ar")
                    ),
                }
            )
        enriched_witnesses.append({**w, "non_masum_links": merged_links})

    alignment = align_parallel_isnads(enriched_witnesses)

    # Empirical edge-frequency check + Mu'jam `اختلاف الكتب` lookup for each discrepancy
    corroboration_analyses: list[dict[str, Any]] = []
    scholarly_discussions: list[dict[str, Any]] = []
    seen_discussion_pages: set[tuple[int | None, int]] = set()
    reconstructions: list[dict[str, Any]] = []

    mujam_book_id = db.scalar(select(Book.id).where(Book.source_book_id == "14036"))
    sample_matn_words = list(
        dict.fromkeys(
            w
            for w in _n((enriched_witnesses[0].get("matn_snippet") if enriched_witnesses else "") or "").split()
            if len(w) >= 4
        )
    )[:10]

    _disc_prio = {
        "intermediary_present_vs_omitted": 0,
        "explicit_vs_pronominal_kin": 1,
        "pronominal_kin_requiring_identification": 2,
        "upper_tariq_referenced_vs_abbreviated": 3,
    }
    ordered_discs = sorted(
        alignment["discrepancies"],
        key=lambda d: (_disc_prio.get(d.get("discrepancy_type", ""), 9), d["slot_index"]),
    )

    for disc in ordered_discs:
        disc_type = disc.get("discrepancy_type")
        target_pid = disc.get("target_person_id")
        target_name = disc.get("target_name_ar") or ""
        slot_idx = disc["slot_index"]
        prev_slot = (
            alignment["aligned_slots"][slot_idx - 1]
            if slot_idx > 0
            else None
        )
        prev_pid = prev_slot.get("canonical_slot_person_id") if prev_slot else None
        prev_name = (prev_slot.get("canonical_slot_label_ar") or "") if prev_slot else ""

        pair_edge_count = 0
        if prev_pid is not None and target_pid is not None:
            # Count Four Books chains where `prev_pid` transmits directly from `target_pid` (or `أبيه` resolved to `target_pid`)
            c1 = ChainNode.__table__.alias("c1")
            c2 = ChainNode.__table__.alias("c2")
            mr1 = MentionResolution.__table__.alias("mr1")
            mr2 = MentionResolution.__table__.alias("mr2")
            pair_edge_count = int(
                db.scalar(
                    select(func.count(func.distinct(c1.c.chain_id)))
                    .select_from(c1)
                    .join(c2, (c2.c.chain_id == c1.c.chain_id) & (c2.c.position == c1.c.position + 1))
                    .join(mr1, (mr1.c.chain_node_id == c1.c.id) & (mr1.c.rank == 1) & (mr1.c.resolver_version == PERSON_RESOLVER_VERSION))
                    .outerjoin(mr2, (mr2.c.chain_node_id == c2.c.id) & (mr2.c.rank == 1) & (mr2.c.resolver_version == PERSON_RESOLVER_VERSION))
                    .where(
                        mr1.c.person_id == prev_pid,
                        or_(
                            mr2.c.person_id == target_pid,
                            c2.c.token_normalised.in_([_n("أبيه"), _n("ابيه")]),
                        ),
                    )
                )
                or 0
            )

        corroboration_analyses.append(
            {
                "slot_index": slot_idx,
                "preceding_transmitter_ar": prev_name,
                "target_transmitter_ar": target_name,
                "corpus_chains_with_intermediary_edge": pair_edge_count,
            }
        )

        # Search Mu'jam Rijal al-Hadith (14036) inside the narrator's own entry `اختلاف الكتب` pages first
        matched_entry_pages: list[tuple[int, Page]] = []
        cand_pids = (
            []
            if disc_type == "upper_tariq_referenced_vs_abbreviated"
            else [pid for pid in (target_pid, prev_pid) if pid is not None]
        )
        if mujam_book_id is not None and cand_pids:
            entry_ids: set[int] = {
                int(eid)
                for (eid,) in db.execute(
                    select(Person.primary_entry_id).where(
                        Person.id.in_(cand_pids), Person.primary_entry_id.is_not(None)
                    )
                )
                if eid is not None
            }
            entry_ids.update(
                int(eid)
                for (eid,) in db.execute(
                    select(PersonEntryLink.entry_id).where(
                        PersonEntryLink.person_id.in_(cand_pids),
                        PersonEntryLink.link_type == "primary_mujam",
                    )
                )
                if eid is not None
            )
            if entry_ids:
                ikhtilaf_marker = _n("اختلاف الكتب")
                prev_n = _n(prev_name)
                targ_n = _n(target_name)
                tah_n, ist_n, kafi_n = _n("التهذيب"), _n("الاستبصار"), _n("الكافي")
                abihi_n = _n("عن أبيه")
                for ent in db.scalars(
                    select(RijalEntry).where(
                        RijalEntry.id.in_(entry_ids),
                        RijalEntry.book_id == mujam_book_id,
                    )
                ):
                    if ent.volume_start is None or ent.page_start is None:
                        continue
                    p_end = ent.page_end if ent.page_end is not None else ent.page_start
                    ent_pages = list(
                        db.scalars(
                            select(Page)
                            .where(
                                Page.book_id == mujam_book_id,
                                Page.volume_number == ent.volume_start,
                                Page.page_number >= ent.page_start,
                                Page.page_number <= p_end + 1,
                            )
                            .order_by(Page.page_number)
                        )
                    )
                    if not ent_pages:
                        continue
                    ikh_idx = next(
                        (
                            i
                            for i, pg in enumerate(ent_pages)
                            if ikhtilaf_marker in (pg.text_normalised or _n(pg.text_raw or ""))
                        ),
                        None,
                    )
                    scan_slice = ent_pages[ikh_idx:] if ikh_idx is not None else ent_pages
                    for pg in scan_slice:
                        pnorm = pg.text_normalised or _n(pg.text_raw or "")
                        sc = 0
                        if ikh_idx is not None:
                            sc += 3
                        if ikhtilaf_marker in pnorm:
                            sc += 2
                        if prev_n and prev_n in pnorm:
                            sc += 4
                        if targ_n and targ_n in pnorm:
                            sc += 3
                        if tah_n in pnorm:
                            sc += 3
                        if ist_n in pnorm:
                            sc += 3
                        if kafi_n in pnorm:
                            sc += 2
                        if disc["pronominal_in_witnesses"] and abihi_n in pnorm:
                            sc += 4
                        for mw in sample_matn_words:
                            if mw in pnorm:
                                sc += 2
                        if sc >= 5:
                            matched_entry_pages.append((sc, pg))

        matched_entry_pages.sort(key=lambda item: (-item[0], item[1].page_number))
        chosen_pages: list[Page] = [pg for _, pg in matched_entry_pages[:4]]

        clean_fts_name = next(
            (
                nm
                for nm in (prev_name, target_name)
                if nm
                and _n(nm) not in _BACKREF_SLOT_SURFACES
                and not _PRONOMINAL_SLOT_RE.match(_n(nm))
            ),
            "",
        )
        if not chosen_pages and clean_fts_name and disc_type != "upper_tariq_referenced_vs_abbreviated":
            search_q = f"اختلاف الكتب {clean_fts_name}".strip()
            pg_ids = search_pages_fts(
                db, search_q, source_book_ids=["14036"], limit=4, phrase=False
            )
            chosen_pages = list(db.scalars(select(Page).where(Page.id.in_(pg_ids))))

        for pg in chosen_pages:
            pkey = (pg.volume_number, pg.page_number)
            if pkey in seen_discussion_pages:
                continue
            seen_discussion_pages.add(pkey)
            scholarly_discussions.append(
                {
                    "scholar_ar": "السيد أبو القاسم الخوئي",
                    "work_ar": "معجم رجال الحديث",
                    "source_book_id": "14036",
                    "volume": pg.volume_number,
                    "page": pg.page_number,
                    "source_url": pg.source_url,
                    "attribution_note": (
                        "Scholarly textual-criticism opinion (ikhtilāf al-kutub) of al-Khu'i; "
                        "preserved separately from the printed manuscript/edition readings."
                    ),
                    "verbatim_excerpt": _extract_verbatim_window(
                        pg.text_raw or "",
                        [prev_name, "التهذيب", "الاستبصار", target_name, "اختلاف الكتب"],
                        radius=420,
                    ),
                }
            )

        reconstructions.append(
            {
                "rank": 1,
                "hypothesis": "scribal_omission_of_intermediary",
                "reconstructed_link_ar": target_name,
                "supporting_witnesses": [
                    *disc["explicit_in_witnesses"],
                    *disc["pronominal_in_witnesses"],
                ],
                "variant_witnesses_retaining_uncorrected_print": disc["absent_in_witnesses"],
                "reasoning": (
                    f"{len(disc['explicit_in_witnesses']) + len(disc['pronominal_in_witnesses'])} parallel "
                    f"witness(es) preserve {target_name} (explicitly or pronominally via `عن أبيه`), "
                    f"supported by {pair_edge_count} parallel chain occurrence(s) of `{prev_name} -> {target_name}` "
                    f"in the Four Books."
                ),
            }
        )
        reconstructions.append(
            {
                "rank": 2,
                "hypothesis": "distinct_direct_or_abridged_route_as_printed",
                "retained_witnesses": disc["absent_in_witnesses"],
                "reasoning": (
                    "Retains the shorter printed isnād at face value without emendation "
                    "(rejecting `تعويض السقط بالقرائن` unless manuscript omission is accepted)."
                ),
            }
        )

    matn_variants = compare_parallel_matns(
        [
            (
                w["witness_uid"],
                parallel_matn_by_uid.get(w["witness_uid"], w.get("matn_snippet") or ""),
            )
            for w in ledger_cons["witnesses"]
        ]
    )

    return {
        "status": "ok",
        "evaluated_witness_uids": [w["witness_uid"] for w in ledger_cons["witnesses"]],
        "printed_readings_preserved": [
            {
                "uid": w["witness_uid"],
                "source_book_id": w["source_book_id"],
                "book_title_ar": w["book_title_ar"],
                "volume": w["volume"],
                "page": w["page_start"],
                "printed_number": w.get("printed_number"),
                "source_url": w["source_url"],
                "verbatim_isnad_raw": w["isnad_raw"],
                "transmitted_matn_snippet": w["matn_snippet"],
            }
            for w in ledger_cons["witnesses"]
        ],
        "isnad_alignment": alignment,
        "matn_variants": matn_variants,
        "empirical_edge_corroboration": corroboration_analyses,
        "scholarly_ikhtilaf_discussions": scholarly_discussions[:6],
        "competing_reconstructions": reconstructions,
        "independence_metrics": ledger_cons.get("independence_metrics"),
        "source_dependencies": ledger_cons.get("source_dependencies", []),
    }


def test_rijal_principle(
    db: Session,
    *,
    subject: str | int,
    proposition: str = "لا يروي ولا يرسل إلا عن ثقة",
    max_examples_per_category: int = 12,
) -> dict[str, Any]:
    """Empirically test a general rijal proposition about a narrator against the entire corpus."""
    from eshia_research.forensic_sweep import _programmatic_rijal_join

    max_ex = max(3, min(max_examples_per_category, 30))
    target_pid: int | None = None
    if isinstance(subject, int) or (isinstance(subject, str) and subject.strip().isdigit()):
        target_pid = int(str(subject).strip())
    else:
        subj_str = str(subject).strip()
        cands = _find_candidate_persons_by_name(db, subj_str, max_matches=8)
        if not cands:
            return {"status": "not_found", "subject": subject}
        # Prefer exact canonical or highest-mention well-known figure (e.g. محمد بن أبي عمير الزيادي)
        target_pid = cands[0]["person"]["person_id"]

    target_person = db.get(Person, target_pid)
    if target_person is None:
        return {"status": "not_found", "subject": subject}

    all_clusters = _cached_same_person_clusters(db, set()) or {}
    cluster_ids = sorted(all_clusters.get(target_person.id, {target_person.id}))
    cluster_root = min(cluster_ids)

    # Collect known unambiguous surface forms for this narrator (e.g. `ابن أبي عمير`, `محمد بن أبي عمير`)
    surface_norms: set[str] = {target_person.canonical_name_norm}
    for sf_norm, shared_cnt in db.execute(
        select(PersonSurfaceForm.form_norm, PersonSurfaceForm.shared_count).where(
            PersonSurfaceForm.person_id.in_(cluster_ids)
        )
    ):
        if shared_cnt == 1 or len(sf_norm.split()) >= 3:
            surface_norms.add(sf_norm)

    # 1. Scan all Four Books chains where `subject` stands at position `k` and transmits from `k + 1`
    c_subj = ChainNode.__table__.alias("c_subj")
    c_next = ChainNode.__table__.alias("c_next")
    mr_subj = MentionResolution.__table__.alias("mr_subj")
    mr_next = MentionResolution.__table__.alias("mr_next")

    fb_edge_rows = db.execute(
        select(
            Hadith.public_id,
            Book.source_book_id,
            Hadith.volume_start,
            Hadith.page_start,
            Hadith.source_url,
            Chain.id,
            c_subj.c.position,
            c_subj.c.raw_token,
            c_next.c.id,
            c_next.c.position,
            c_next.c.raw_token,
            c_next.c.token_normalised,
            c_next.c.node_type,
            mr_next.c.person_id,
            mr_next.c.status,
        )
        .select_from(c_subj)
        .join(Chain, Chain.id == c_subj.c.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .join(Book, Book.id == Hadith.book_id)
        .join(c_next, (c_next.c.chain_id == c_subj.c.chain_id) & (c_next.c.position == c_subj.c.position + 1))
        .outerjoin(
            mr_subj,
            (mr_subj.c.chain_node_id == c_subj.c.id)
            & (mr_subj.c.rank == 1)
            & (mr_subj.c.resolver_version == PERSON_RESOLVER_VERSION),
        )
        .outerjoin(
            mr_next,
            (mr_next.c.chain_node_id == c_next.c.id)
            & (mr_next.c.rank == 1)
            & (mr_next.c.resolver_version == PERSON_RESOLVER_VERSION),
        )
        .where(
            Book.source_book_id.in_(CANONICAL_FOUR_BOOK_SOURCE_IDS),
            Chain.chain_number == 1,
            or_(
                mr_subj.c.person_id.in_(cluster_ids),
                c_subj.c.token_normalised.in_(sorted(surface_norms)),
            ),
        )
    ).all()

    teacher_pids: set[int] = set()
    teacher_occurrences: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
    anonymous_examples: list[dict[str, Any]] = []
    anon_surface_counts: Counter[str] = Counter()
    unresolved_teacher_surfaces: Counter[str] = Counter()
    unresolved_examples: list[dict[str, Any]] = []

    _anon_re = re.compile(
        _n(
            r"^(?:رجل|امراة|بعض\s+اصحابنا|بعض\s+اصحابه|بعضهم|شيخ\s+من\s+اصحابنا|"
            r"من\s+اخبره|من\s+حدثه|من\s+ذكره|عمن\s+اخبره|عمن\s+حدثه|عمن\s+ذكره|"
            r"رفعه|مرسلا|مقطوعا|غير\s+واحد)(?:\s+من\s+.+)?$"
        )
    )

    # Also detect downstream gaps on chains where the direct teacher IS named (e.g. al-Minqari -> عن خاله)
    chain_ids_seen = sorted({int(r[5]) for r in fb_edge_rows})
    downstream_gap_by_cid: dict[int, list[str]] = defaultdict(list)
    for i in range(0, len(chain_ids_seen), 500):
        batch_cids = chain_ids_seen[i : i + 500]
        for cid_v, rtok, tnorm, ntype in db.execute(
            select(
                ChainNode.chain_id,
                ChainNode.raw_token,
                ChainNode.token_normalised,
                ChainNode.node_type,
            ).where(ChainNode.chain_id.in_(batch_cids))
        ):
            tn = " ".join((tnorm or _n(rtok or "")).split())
            if ntype == "unknown_person" or _anon_re.match(tn) or tn in (_n("خاله"), _n("عمه")):
                downstream_gap_by_cid[int(cid_v)].append(rtok)

    for (
        pub_id,
        sbid,
        vol,
        pg,
        surl,
        cid,
        subj_pos,
        subj_raw,
        _nxt_id,
        nxt_pos,
        nxt_raw,
        nxt_norm,
        nxt_type,
        nxt_pid,
        nxt_status,
    ) in fb_edge_rows:
        if nxt_type == "imam":
            continue
        nn = " ".join((nxt_norm or _n(nxt_raw or "")).split())
        if nxt_type == "unknown_person" or _anon_re.match(nn):
            anon_surface_counts[nxt_raw] += 1
            if len(anonymous_examples) < max_ex:
                anonymous_examples.append(
                    {
                        "uid": pub_id,
                        "source_book_id": sbid,
                        "volume": vol,
                        "page": pg,
                        "source_url": surl,
                        "subject_surface": subj_raw,
                        "anonymous_intermediary_surface": nxt_raw,
                        "position": nxt_pos,
                    }
                )
            continue

        resolved_t_pid: int | None = None
        if nxt_pid is not None and nxt_status in ("resolved", "via_collective"):
            resolved_t_pid = min(all_clusters.get(int(nxt_pid), {int(nxt_pid)}))
        elif len(nn.split()) >= 3:
            # Exact unique canonical lookup (e.g. `الحسين بن أحمد المنقري`)
            exact_p = list(
                db.scalars(select(Person.id).where(Person.canonical_name_norm == nn).limit(3))
            )
            roots_p = {min(all_clusters.get(int(x), {int(x)})) for x in exact_p}
            if len(roots_p) == 1:
                resolved_t_pid = next(iter(roots_p))

        if resolved_t_pid is not None:
            teacher_pids.add(resolved_t_pid)
            if len(teacher_occurrences[resolved_t_pid]) < 6:
                ds_gaps = [g for g in downstream_gap_by_cid.get(int(cid), []) if g != nxt_raw]
                teacher_occurrences[resolved_t_pid].append(
                    {
                        "uid": pub_id,
                        "source_book_id": sbid,
                        "volume": vol,
                        "page": pg,
                        "source_url": surl,
                        "subject_surface": subj_raw,
                        "teacher_surface": nxt_raw,
                        "prefix_edge_established": True,
                        "downstream_chain_gaps_after_teacher": ds_gaps,
                    }
                )
        else:
            unresolved_teacher_surfaces[nxt_raw] += 1
            if len(unresolved_examples) < max_ex:
                unresolved_examples.append(
                    {
                        "uid": pub_id,
                        "source_book_id": sbid,
                        "volume": vol,
                        "page": pg,
                        "source_url": surl,
                        "subject_surface": subj_raw,
                        "teacher_surface": nxt_raw,
                        "resolution_status": nxt_status or "unresolved",
                    }
                )

    # 2. Evaluate direct resolved teachers against primary rijal sources
    persons_by_id = (
        {p.id: p for p in db.scalars(select(Person).where(Person.id.in_(teacher_pids)))}
        if teacher_pids
        else {}
    )
    non_masum_teachers = {
        pid for pid, p in persons_by_id.items() if p.kind != "masum"
    }
    rijal_map = (
        _programmatic_rijal_join(db, non_masum_teachers, all_clusters, persons_by_id)
        if non_masum_teachers
        else {}
    )

    weakened_teachers: list[dict[str, Any]] = []
    unaccredited_teachers: list[dict[str, Any]] = []
    accredited_teachers_count = 0

    for t_pid in sorted(non_masum_teachers):
        rm = rijal_map.get(t_pid, {})
        t_obj = persons_by_id[t_pid]
        taw = rm.get("early_tawthiq_sources") or []
        tad = rm.get("early_tadif_sources") or []
        disp = rm.get("disputed_27444_markers") or []
        excerpts = rm.get("primary_proof_excerpts") or {}

        if tad:
            weakened_teachers.append(
                {
                    "teacher_person_id": t_pid,
                    "teacher_canonical_name_ar": t_obj.canonical_name_ar,
                    "primary_tadif_sources": tad,
                    "competing_tawthiq_sources": taw,
                    "disputed_27444_markers": disp,
                    "primary_rijal_excerpts": excerpts,
                    "sample_transmissions_from_teacher": teacher_occurrences[t_pid],
                    "epistemic_distinction_note": (
                        "These chains establish the transmission edge (`subject -> teacher`) "
                        "even when downstream links (e.g. `عن خاله`) are weak; establishing "
                        "that the subject knowingly narrated from him while regarding him as "
                        "weak requires independent chronological evidence."
                    ),
                }
            )
        elif taw:
            accredited_teachers_count += 1
        else:
            unaccredited_teachers.append(
                {
                    "teacher_person_id": t_pid,
                    "teacher_canonical_name_ar": t_obj.canonical_name_ar,
                    "sample_transmissions_from_teacher": teacher_occurrences[t_pid][:3],
                }
            )

    weakened_teachers.sort(
        key=lambda x: (-len(x["primary_tadif_sources"]), -len(x["sample_transmissions_from_teacher"]))
    )
    unaccredited_teachers.sort(
        key=lambda x: -len(x["sample_transmissions_from_teacher"])
    )

    # 3. Search al-Tusi's compiler commentary layer (`10083` & `11002`) for contrary mursal rejections
    contrary_applications: list[dict[str, Any]] = []
    mursal_crit_hids: set[int] = set()
    for crit_q in ("لا يعارض به الأخبار المسندة", "لا يعترض به", "أنه مرسل"):
        mursal_crit_hids.update(
            search_hadiths_fts(
                db,
                crit_q,
                source_book_ids=["10083", "11002"],
                limit=40,
                phrase=(" " in crit_q),
                compiler_commentary_only=True,
            )
        )
    if mursal_crit_hids:
        from eshia_research.discourse_layers import segment_hadith_discourse

        for h in db.scalars(
            select(Hadith)
            .options(selectinload(Hadith.book))
            .where(Hadith.id.in_(sorted(mursal_crit_hids)))
        ):
            isnad_n = h.isnad_normalised or _n(h.isnad_raw or "")
            if any(sn in isnad_n for sn in surface_norms):
                disc = segment_hadith_discourse(h.book.source_book_id, h.matn_raw)
                contrary_applications.append(
                    {
                        "uid": h.public_id,
                        "source_book_id": h.book.source_book_id,
                        "book_title_ar": h.book.title_original,
                        "compiler_ar": "الشيخ الطوسي",
                        "volume": h.volume_start,
                        "page": h.page_start,
                        "source_url": h.source_url,
                        "isnad_raw": h.isnad_raw,
                        "transmitted_matn_raw": disc["transmitted_matn_raw"],
                        "compiler_criticism_raw": disc["compiler_commentary_raw"],
                    }
                )

    # 4. Retrieve primary theoretical discussions in Mu'jam Rijal al-Hadith (14036)
    theoretical_passages: list[dict[str, Any]] = []
    subj_short = " ".join(target_person.canonical_name_ar.split()[:3])
    for th_q in (f"مراسيل {subj_short}", f"{subj_short} لا يروي إلا عن ثقة"):
        for pg_id in search_pages_fts(
            db, th_q, source_book_ids=["14036"], limit=4, phrase=False
        ):
            pg = db.get(Page, pg_id)
            if pg is not None and not any(
                tp["volume"] == pg.volume_number and tp["page"] == pg.page_number
                for tp in theoretical_passages
            ):
                theoretical_passages.append(
                    {
                        "scholar_ar": "السيد أبو القاسم الخوئي",
                        "work_ar": "معجم رجال الحديث",
                        "source_book_id": "14036",
                        "volume": pg.volume_number,
                        "page": pg.page_number,
                        "source_url": pg.source_url,
                        "verbatim_excerpt": _extract_verbatim_window(
                            pg.text_raw or "", [subj_short, "مراسيل", "ثقة"], radius=420
                        ),
                    }
                )

    return {
        "status": "ok",
        "subject": {
            "person_id": target_person.id,
            "cluster_root_person_id": cluster_root,
            "canonical_name_ar": target_person.canonical_name_ar,
            "matched_surface_forms": sorted(surface_norms),
        },
        "tested_proposition": proposition,
        "corpus_transmission_census": {
            "total_four_books_outgoing_links_scanned": len(fb_edge_rows),
            "distinct_resolved_direct_teachers": len(non_masum_teachers),
            "accredited_direct_teachers": accredited_teachers_count,
            "explicitly_weakened_direct_teachers": len(weakened_teachers),
            "unaccredited_direct_teachers": len(unaccredited_teachers),
            "anonymous_intermediary_transmissions": sum(anon_surface_counts.values()),
            "anonymous_surface_breakdown": dict(anon_surface_counts.most_common(15)),
            "unresolved_or_homonym_teacher_transmissions": sum(unresolved_teacher_surfaces.values()),
            "contrary_compiler_mursal_rejections_found": len(contrary_applications),
        },
        "explicitly_weakened_teachers": weakened_teachers[:max_ex],
        "unaccredited_teachers_sample": unaccredited_teachers[:max_ex],
        "anonymous_intermediaries_sample": anonymous_examples[:max_ex],
        "unresolved_teacher_surfaces_sample": unresolved_examples[:max_ex],
        "contrary_scholarly_applications": contrary_applications[:max_ex],
        "scholarly_theoretical_discussions": theoretical_passages[:6],
    }


test_rijal_principle.__test__ = False  # type: ignore[attr-defined]
