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
from collections.abc import Mapping, Sequence
from functools import lru_cache
import re
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from eshia_research.compiler_dependency import texts_share_report_matn
from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.discourse_layers import segment_hadith_discourse
from eshia_research.fts import search_hadiths_fts, search_pages_fts
from eshia_research.mcp.audit import (
    _extract_verbatim_window,
    _find_candidate_persons_by_name,
)
from eshia_research.models import (
    Book,
    Chain,
    ChainName,
    ChainNode,
    Hadith,
    MentionResolution,
    Page,
    Person,
    PersonEntryLink,
    PersonSurfaceForm,
    RijalEntry,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.report_groups import core_matn_for_matching, find_parallels
from eshia_research.rijal.identity_links import same_person_clusters
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.witness_ledger import compute_witness_ledger

_n = normalise_arabic_persian
_PRONOMINAL_SLOT_RE = re.compile(_n(r"^(?:ابيه|ابوه|اخيه|اخوه|جده|عمه|خاله)$"))
_BACKREF_SLOT_SURFACES = frozenset(
    _n(x) for x in ("عنه", "وعنه", "وبهذا الاسناد", "بهذا الاسناد", "عنهما", "وعنهما")
)
_NEGATION_OR_EXCEPTION_WORDS = frozenset(
    _n(x) for x in ("لا", "لم", "لن", "ليس", "ليست", "ما", "الا", "غير", "دون",
                     "ولا", "فلا", "ألا", "ولم", "فلم", "ألم", "ولن", "فلن", "وليس", "فليس", "وليست", "فليست")
)
_MATN_HONORIFIC_STRIP_RE = re.compile(
    _n(
        r"\b(?:صلي\s+الله\s+عليه\s+و\s*اله(?:\s+و\s*سلم)?|عليهما\s+السلام|عليهم\s+السلام|عليه\s+السلام|رضي\s+الله\s+عنه|عز\s+و\s*جل)\b"
    )
)
_POST_AUTHORITY_PROMPT_RE = re.compile(
    _n(
        r"(?:عن|سمعت|سالت)\s+"
        r"(?:ابي\s+عبد\s+الله|ابي\s+جعفر(?:\s+الثاني)?|ابي\s+الحسن(?:\s+(?:الاول|الثاني|الثالث|الرضا|موسي|علي|العسكري))?|"
        r"ابي\s+ابراهيم|ابي\s+محمد(?:\s+العسكري)?|احدهما|الرضا|الصادق|الباقر|الكاظم|الهادي|الجواد|"
        r"امير\s+المومنين|رسول\s+الله|النبي|العالم|العبد\s+الصالح)"
        r"(?:\s+(?:ع|ص))?\s+"
        r"(?P<prompt>(?:في\s+\S+|سالته\s+عن|سئل\s+عن|قال\s*:?\s*سالته)[\s\S]+)$"
    )
)
_CHAIN_VERB_GUARD_RE = re.compile(_n(r"\b(?:حدثنا|حدثني|اخبرنا|اخبرني)\b"))


def _extract_situational_prompt_tokens(isnad_raw: str | None) -> list[str]:
    """Extract post-authority situational question tokens left at the tail of `isnad_raw`."""
    if not isnad_raw:
        return []
    digits = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
    norm_isn = _MATN_HONORIFIC_STRIP_RE.sub(" ", _n(isnad_raw.translate(digits)))
    norm_isn = " ".join(norm_isn.split())
    last_match: re.Match[str] | None = None
    for m in _POST_AUTHORITY_PROMPT_RE.finditer(norm_isn):
        last_match = m
    if last_match is None:
        return []
    prompt = last_match.group("prompt")
    if _CHAIN_VERB_GUARD_RE.search(prompt):
        return []
    return [
        t
        for t in re.findall(r"[\u0621-\u064a\u06a9\u06cc0-9]+", prompt)
        if t not in ("ع", "ص")
    ]


def _slot_norm(surface: str | None) -> str:
    return re.sub(r"\bابن\b", "بن", _n(surface or ""))


def _classify_slot_representation(link: dict[str, Any], *, is_pos0: bool = False) -> str:
    surf_n = _n(link.get("surface_form") or "")
    if is_pos0 and surf_n in _BACKREF_SLOT_SURFACES:
        return "back_reference"
    if _PRONOMINAL_SLOT_RE.match(surf_n):
        return "pronominal"
    if link.get("resolution_status") in ("anonymous_intermediary", "unnamed_kin_intermediary") or surf_n in {
        _n("عمن حدثه"), _n("من حدثه"), _n("عمن ذكره"), _n("عمن أخبره")
    }:
        return "anonymous_intermediary"
    return "explicit"


def compare_parallel_matns(
    witness_texts: Sequence[tuple[str, str]],
    *,
    witness_isnads: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """Deterministically compare transmitted matn wording across parallel witnesses."""
    import re
    from difflib import SequenceMatcher
    from itertools import combinations
    from eshia_research.discourse_layers import _norm_with_offsets

    offsets: dict[str, list[tuple[int, int]]] = {}
    raw_by_uid: dict[str, str] = {}
    prompt_by_uid: dict[str, list[str]] = {}
    tokenized: list[tuple[str, list[str]]] = []
    digits = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
    for uid, raw in witness_texts:
        if not uid:
            continue
        raw_by_uid[uid] = raw or ""
        if witness_isnads is not None:
            prompt_by_uid[uid] = _extract_situational_prompt_tokens(witness_isnads.get(uid))
        # Mask editorial material without moving the original character offsets.
        masked = re.sub(r"\[\s*[0-9٠-٩۰-۹]+\s*\]", lambda m: " " * len(m[0]), raw or "")
        norm, positions = _norm_with_offsets(masked.translate(digits))
        norm = _MATN_HONORIFIC_STRIP_RE.sub(lambda m: " " * len(m[0]), norm)
        tokens = []
        offsets[uid] = []
        for match in re.finditer(r"[\u0621-\u064a\u06a9\u06cc0-9]+", norm):
            if match[0] not in ("ع", "ص"):
                tokens.append(match[0])
                offsets[uid].append((positions[match.start()], positions[match.end()]))
        tokenized.append((uid, tokens))
    word_counts = {uid: len(toks) for uid, toks in tokenized}

    def _pair_has_seam_drift(p_a: list[str], t_a: list[str], p_b: list[str], t_b: list[str]) -> bool:
        if not (p_a or p_b) or p_a == p_b:
            return False
        if len(p_a) > len(p_b) and t_b:
            rem = p_a[len(p_b) :]
            k = min(len(rem), len(t_b), 2)
            if k >= 1 and p_a[: len(p_b)] == p_b and rem[:k] == t_b[:k]:
                return True
        if len(p_b) > len(p_a) and t_a:
            rem = p_b[len(p_a) :]
            k = min(len(rem), len(t_a), 2)
            if k >= 1 and p_b[: len(p_a)] == p_a and rem[:k] == t_a[:k]:
                return True
        return False

    def _slice_offsets(
        uid: str,
        pair_offs: list[tuple[int, int] | None],
        start: int,
        end: int,
    ) -> list[int] | None:
        if end <= start:
            return None
        real = [off for off in pair_offs[start:end] if off is not None]
        if real:
            return [real[0][0], real[-1][1]]
        r_len = len(raw_by_uid.get(uid, ""))
        return [0, min(1, r_len)] if r_len > 0 else None

    pairwise_diffs: list[dict[str, Any]] = []
    polarity_diffs: list[dict[str, Any]] = []
    interpolation_cands: list[dict[str, Any]] = []
    seam_reconciled_pairs: list[dict[str, Any]] = []

    function_words = frozenset("و ف من عن الی فی علی ان او ثم هذا هذه ذلک".split())
    clause_marker = re.compile(r"\b(?:فانما|انما|الا ان|لا یجوز|لا یحل|یجب|حرام|واجب|فرض الله)\b")
    all_pairs = len(tokenized) <= 12
    pairs_to_compare = combinations(tokenized, 2) if all_pairs else (
        (tokenized[0], other) for other in tokenized[1:]
    )
    for (u_a, base_toks_a), (u_b, base_toks_b) in pairs_to_compare:
        p_a = prompt_by_uid.get(u_a, [])
        p_b = prompt_by_uid.get(u_b, [])
        if _pair_has_seam_drift(p_a, base_toks_a, p_b, base_toks_b):
            toks_a = [*p_a, *base_toks_a]
            toks_b = [*p_b, *base_toks_b]
            offs_a: list[tuple[int, int] | None] = [*([None] * len(p_a)), *offsets[u_a]]
            offs_b: list[tuple[int, int] | None] = [*([None] * len(p_b)), *offsets[u_b]]
            word_counts[u_a] = max(word_counts.get(u_a, 0), len(toks_a))
            word_counts[u_b] = max(word_counts.get(u_b, 0), len(toks_b))
            seam_reconciled_pairs.append(
                {
                    "witness_a": u_a,
                    "witness_b": u_b,
                    "reconciled_prompt_norm": " ".join(p_a if len(p_a) >= len(p_b) else p_b),
                }
            )
        else:
            toks_a = base_toks_a
            toks_b = base_toks_b
            offs_a = list(offsets[u_a])
            offs_b = list(offsets[u_b])
        if toks_a == toks_b:
            continue
        sm = SequenceMatcher(None, toks_a, toks_b)
        spans: list[dict[str, Any]] = []
        total_spans = 0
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
                "a_offsets": _slice_offsets(u_a, offs_a, i1, i2),
                "b_offsets": _slice_offsets(u_b, offs_b, j1, j2),
                "a_span": span_a_str,
                "b_span": span_b_str,
                "word_delta": (j2 - j1) - (i2 - i1),
                "polarity_or_exception_shift": pol_shift,
            }
            total_spans += 1
            if len(spans) < 32:
                spans.append(span_rec)
            if pol_shift:
                polarity_diffs.append(
                    {
                        "witness_a": u_a,
                        "witness_b": u_b,
                        "a_span": span_a_str,
                        "b_span": span_b_str,
                        "differing_particles": sorted(neg_a ^ neg_b),
                    }
                )
            if tag in {"insert", "delete"}:
                added_words = seg_b or seg_a
                content_count = sum(word not in function_words for word in added_words)
                if content_count < 6 and not clause_marker.search(span_b_str or span_a_str):
                    continue
                longer_u, shorter_u = (u_b, u_a) if seg_b else (u_a, u_b)
                interpolation_cands.append(
                    {
                        "present_in_witness": longer_u,
                        "absent_in_witness": shorter_u,
                        "added_word_count": len(added_words),
                        "added_content_word_count": content_count,
                        "span_norm": " ".join(added_words[:24]),
                        "offsets": span_rec["b_offsets" if seg_b else "a_offsets"],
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
                    "diff_spans_truncated": total_spans > 32,
                }
            )

    res_matn: dict[str, Any] = {
        "comparison_scope": "all_pairs" if all_pairs else "reference_vs_others",
        "unilateral_addition_spans": interpolation_cands,
        "substantial_addition_spans": interpolation_cands,
        "interpretation_note": (
            "Length alone is not proof of interpolation. A unilateral passage may also "
            "reflect abridgment (اختصار) in the shorter witness."
        ),
        "has_matn_variants": len(pairwise_diffs) > 0,
        "witness_word_counts": word_counts,
        "polarity_or_negation_differences": polarity_diffs,
        "substantial_addition_or_interpolation_candidates": interpolation_cands,
        "pairwise_differences": pairwise_diffs,
    }
    if seam_reconciled_pairs:
        res_matn["seam_reconciled_pairs"] = seam_reconciled_pairs
    return res_matn


def align_parallel_isnads(
    witnesses: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Align `non_masum_links` across 2+ parallel witnesses of a report.

    Preserves every witness's exact printed tokens while identifying slots that
    are `explicit` in one witness, `pronominal` (`عن أبيه`) in a second,
    `back_reference` (`وبهذا الإسناد` / `عنه`), or `absent` (scribal drop / `سقط`
    or mashyakha abbreviation).
    """
    # Give each printed branch a separate reading while keeping the source
    # witness identity for family support and witness counts.
    valid: list[dict[str, Any]] = []
    reading_sources: dict[str, str] = {}
    for w in sorted(witnesses, key=lambda item: item["witness_uid"]):
        uid = w["witness_uid"]
        if w.get("non_masum_links"):
            valid.append(w)
            reading_sources[uid] = uid
        for idx, branch in enumerate(w.get("additional_chain_branches") or [], 2):
            if not branch.get("non_masum_links"):
                continue
            key = f"{uid}:c{branch.get('chain_number', idx)}"
            valid.append({**branch, "witness_uid": key, "isnad_raw": branch.get("raw_isnad")})
            reading_sources[key] = uid
    counts = {
        "witness_count_aligned": len(set(reading_sources.values())),
        "branch_count_aligned": len(valid),
        "reading_source_uids": reading_sources,
    }
    if len(valid) < 2:
        return {
            **counts,
            "aligned_slots": [],
            "discrepancies": [],
        }

    raw_links_by_uid = {w["witness_uid"]: list(w.get("non_masum_links") or []) for w in valid}
    # Determine whether pos-0 back-references (`عنه` / `وبهذا الإسناد`) correspond to an omitted/abbreviated
    # upper tariq in a shorter partner chain (e.g. `وبهذا الإسناد عن الحسين بن سعيد` vs `الحسين عن القاسم...`)
    non_backref_first_norms = {
        _slot_norm(lnks[0].get("surface_form"))
        for lnks in raw_links_by_uid.values()
        if lnks and _slot_norm(lnks[0].get("surface_form")) not in _BACKREF_SLOT_SURFACES
    }
    keep_pos0_backref = False
    for lnks in raw_links_by_uid.values():
        if len(lnks) >= 2 and _slot_norm(lnks[0].get("surface_form")) in _BACKREF_SLOT_SURFACES:
            second_n = _slot_norm(lnks[1].get("surface_form"))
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
        # A raw isnad may contain internal عمن ... عن أبي بصير. Only split
        # an anonymous marker still glued to the final non-Imam link itself.
        if out and not any(node["_rep_kind"] == "anonymous_intermediary" for node in out):
            last = _n(raw_lnks[-1].get("surface_form") or "")
            terminal = re.search(_n(r"\s+(عمن(?:\s+(?:حدثه|ذكره|اخبره))?)$"), last)
            if terminal:
                named = last[:terminal.start()].strip()
                raw_last = (raw_lnks[-1].get("surface_form") or "").strip()
                marker_word_cnt = len(terminal[1].split())
                raw_parts = raw_last.split()
                named_raw = " ".join(raw_parts[:-marker_word_cnt]) if len(raw_parts) > marker_word_cnt else named
                out[-1]["surface_form"] = named_raw
                out[-1]["_alignment_surface"] = named
                if not out[-1].get("canonical_name_ar"):
                    out[-1]["_effective_name"] = named_raw
                surface = terminal[1]
                if surface == _n("عمن"):
                    # Legacy tokenizers sometimes consumed the verb as a separator.
                    match = re.search(
                        re.escape(last) + _n(r"\s+(حدثه|ذكره|اخبره)\b"),
                        _n(w.get("isnad_raw") or ""),
                    )
                    if match:
                        surface += " " + match[1]
                out.append({"surface_form": surface, "_effective_name": surface,
                            "_effective_pid": None, "_rep_kind": "anonymous_intermediary"})
        return out

    def _slot_nodes_match(
        sp_node: dict[str, Any], cand: dict[str, Any], sp_idx: int, idx_c: int
    ) -> bool:
        sp_pid = sp_node["_effective_pid"]
        sp_surf_n = _slot_norm(sp_node.get("_alignment_surface") or sp_node.get("surface_form"))
        c_pid = cand["_effective_pid"]
        c_surf_n = _slot_norm(cand.get("_alignment_surface") or cand.get("surface_form"))
        if "anonymous_intermediary" in (sp_node["_rep_kind"], cand["_rep_kind"]):
            return sp_node["_rep_kind"] == cand["_rep_kind"]
        if sp_pid is not None and c_pid is not None and sp_pid == c_pid:
            return True
        if sp_surf_n and sp_surf_n == c_surf_n:
            return True
        if (
            c_surf_n in (_n("اخيه"), _n("اخوه"))
            and (sp_surf_n.startswith(_n("اخيه")) or sp_idx == idx_c)
        ):
            return True
        return False

    chains_by_uid = {w["witness_uid"]: _clean_chain(w) for w in valid}
    spine_uid = max(chains_by_uid, key=lambda u: (
        len(chains_by_uid[u]), sum(n["_rep_kind"] == "anonymous_intermediary" for n in chains_by_uid[u])
    ))
    spine = list(chains_by_uid[spine_uid])

    # Build a topological consensus super-spine so interior links omitted in the
    # longest upper-tariq witness (e.g. `صفوان عن منصور عن أبي بصير` when a longer
    # mashyakha route has `... عن صفوان عن أبي بصير`) are preserved as aligned slots.
    for other_uid in sorted(
        (u for u in chains_by_uid if u != spine_uid),
        key=lambda u: (-len(chains_by_uid[u]), u),
    ):
        ch = chains_by_uid[other_uid]
        if not ch:
            continue
        ch_to_sp: dict[int, int] = {}
        sp_cursor = 0
        for idx_c, cand in enumerate(ch):
            if cand["_rep_kind"] == "anonymous_intermediary":
                continue
            for sp_idx in range(sp_cursor, len(spine)):
                if spine[sp_idx]["_rep_kind"] == "anonymous_intermediary":
                    continue
                if _slot_nodes_match(spine[sp_idx], cand, sp_idx, idx_c):
                    ch_to_sp[idx_c] = sp_idx
                    sp_cursor = sp_idx + 1
                    break
        if not ch_to_sp:
            continue
        matched_c_indices = sorted(ch_to_sp)
        non_anon_ch = [
            (i, nd) for i, nd in enumerate(ch) if nd["_rep_kind"] != "anonymous_intermediary"
        ]
        if len(matched_c_indices) == len(non_anon_ch):
            continue
        insert_before_sp: dict[int, list[dict[str, Any]]] = defaultdict(list)
        first_c = matched_c_indices[0]
        first_sp = ch_to_sp[first_c]
        for i, nd in non_anon_ch:
            if i < first_c:
                insert_before_sp[first_sp].append(nd)
        for mc_a, mc_b in zip(matched_c_indices, matched_c_indices[1:]):
            target_sp = ch_to_sp[mc_b]
            for i, nd in non_anon_ch:
                if mc_a < i < mc_b:
                    insert_before_sp[target_sp].append(nd)
        last_c = matched_c_indices[-1]
        after_sp = ch_to_sp[last_c] + 1
        for i, nd in non_anon_ch:
            if i > last_c:
                insert_before_sp[after_sp].append(nd)
        merged_spine: list[dict[str, Any]] = []
        for sp_idx, sp_nd in enumerate(spine):
            if sp_idx in insert_before_sp:
                merged_spine.extend(insert_before_sp[sp_idx])
            merged_spine.append(sp_nd)
        if len(spine) in insert_before_sp:
            merged_spine.extend(insert_before_sp[len(spine)])
        spine = merged_spine

    # A longer upper route may still lack the anonymous terminal slot
    # preserved by a shorter witness. Include that reading in the alignment.
    if spine and spine[-1]["_rep_kind"] != "anonymous_intermediary":
        terminal = next((chain[-1] for chain in chains_by_uid.values()
                         if chain and chain[-1]["_rep_kind"] == "anonymous_intermediary"), None)
        if terminal:
            spine.append(terminal)

    aligned_slots: list[dict[str, Any]] = []
    discrepancies: list[dict[str, Any]] = []

    last_matched_idx: dict[str, int] = {u: -1 for u in chains_by_uid}

    for slot_idx, sp_node in enumerate(spine):
        sp_pid = sp_node["_effective_pid"]
        per_witness: dict[str, dict[str, Any]] = {}

        for uid, ch in chains_by_uid.items():
            matched_idx: int | None = None
            for idx_c in range(last_matched_idx[uid] + 1, len(ch)):
                cand = ch[idx_c]
                if _slot_nodes_match(sp_node, cand, slot_idx, idx_c):
                    matched_idx = idx_c
                    break

            if matched_idx is not None:
                last_matched_idx[uid] = matched_idx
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
        surfaces = {_n(v["printed_surface"] or "") for v in per_witness.values()}
        orthographic = presences == {"explicit"} and len(surfaces) > 1 and len({_slot_norm(x) for x in surfaces}) == 1
        slot_record = {
            "slot_index": slot_idx,
            "canonical_slot_person_id": sp_pid,
            "canonical_slot_label_ar": sp_node["_effective_name"],
            "witness_readings": per_witness,
            "has_variation": orthographic or len(presences) > 1 or "pronominal" in presences,
        }
        aligned_slots.append(slot_record)

        explicit_uids = [u for u, v in per_witness.items() if v["presence"] == "explicit"]
        pronominal_uids = [u for u, v in per_witness.items() if v["presence"] == "pronominal"]
        backref_uids = [u for u, v in per_witness.items() if v["presence"] == "back_reference"]
        absent_uids = [u for u, v in per_witness.items() if v["presence"] == "absent"]

        if orthographic or {"absent", "anonymous_intermediary"} <= presences:
            discrepancies.append({
                "slot_index": slot_idx,
                "discrepancy_type": ("orthographic_variant_only" if orthographic
                                     else "anonymous_intermediary_present_vs_absent"),
                "target_person_id": sp_pid,
                "target_name_ar": sp_node["_effective_name"],
                "explicit_in_witnesses": explicit_uids,
                "anonymous_in_witnesses": [u for u, v in per_witness.items() if v["presence"] == "anonymous_intermediary"],
                "pronominal_in_witnesses": pronominal_uids,
                "absent_in_witnesses": absent_uids,
            })
        elif "absent" in presences and ("explicit" in presences or "pronominal" in presences):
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
        **counts,
        "reference_spine_uid": spine_uid,
        "aligned_slots": aligned_slots,
        "discrepancies": discrepancies,
        "methodology_caveat": (
            "Shared wording and parallel chain alignment establish textual relationship "
            "between witnesses, not independent historical origins."
        ),
    }


def _telling_words(text: str) -> set[str]:
    common = set(_n("الله عليه السلام رسول فقال سألت يقول محمد الحسن جعفر أخبرنا حدثنا").split())
    return {w for w in re.findall(r"\w{4,}", _n(text)) if w not in common and not w.isdigit()}


def _witness_families(items, texts):
    """Require pairwise agreement to prevent a composite text bridging unrelated reports."""
    cores = {uid: core_matn_for_matching(item.isnad_raw, texts[uid], item.source_book_id)
             for uid, item in items.items()}

    def compatible(a, b):
        left, right = items[a], items[b]
        if cores[a] and cores[a] == cores[b]:
            return True
        if texts_share_report_matn(left.isnad_raw, texts[a], left.source_book_id,
                                   right.isnad_raw, texts[b], right.source_book_id):
            return True
        x, y = _telling_words(cores[a]), _telling_words(cores[b])
        return len(x & y) >= max(3, 0.6 * min(len(x), len(y)))

    families = []
    for uid in sorted(items):
        for family in families:
            if all(compatible(uid, other) for other in family):
                family.append(uid)
                break
        else:
            families.append([uid])
    return families


def reconstruct_isnad_variants(
    db: Session,
    *,
    witness_ids: Sequence[str] | None = None,
    seed_uid: str | None = None,
    allow_exploratory_mismatch: bool = False,
) -> dict[str, Any]:
    """Discover from one seed or compare an explicit set without expanding it.

    Exploratory comparisons preserve readings but never propose emendations.
    """
    from eshia_research.mcp.corpus_tools import _load_item

    requested = sorted({u.strip() for u in [*(witness_ids or []), seed_uid] if u and u.strip()})
    if not requested:
        return {"status": "error", "error": "Provide witness_ids or seed_uid."}

    items = {}
    for uid in requested:
        item = _load_item(db, uid)
        if item is None:
            return {"status": "not_found", "error": f"Unknown witness {uid}"}
        items[item.uid] = item
    explicit = len(items) > 1
    if not explicit:
        group = find_parallels(db, next(iter(items.values())))
        items.update((item.uid, item) for item in group.primary_witnesses)
    uids = sorted(items)
    parallel_matn_by_uid = {
        uid: segment_hadith_discourse(items[uid].source_book_id, items[uid].matn_raw)["transmitted_matn_raw"]
        for uid in uids
    }
    families = _witness_families(items, parallel_matn_by_uid) if explicit else [uids]
    mismatch = len(families) > 1
    if mismatch and not allow_exploratory_mismatch:
        return {
            "status": "incompatible_witness_families",
            "error": "The supplied witnesses do not share a compatible transmitted matn.",
            "distinct_families": families,
        }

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
    sample_matn_words = set().union(*map(_telling_words, parallel_matn_by_uid.values()))
    family_by_uid = {
        w["witness_uid"]: w.get("family_id")
        for w in enriched_witnesses if not w.get("is_quarantined_compilation")
    }
    kinship_analysis = []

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
        if disc_type in {"orthographic_variant_only", "anonymous_intermediary_present_vs_absent",
                         "upper_tariq_referenced_vs_abbreviated"} or mismatch:
            continue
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
                    .join(Chain, Chain.id == c1.c.chain_id)
                    .join(Hadith, Hadith.id == Chain.hadith_id)
                    .join(Book, Book.id == Hadith.book_id)
                    .join(mr1, (mr1.c.chain_node_id == c1.c.id) & (mr1.c.rank == 1) & (mr1.c.resolver_version == PERSON_RESOLVER_VERSION))
                    .join(mr2, (mr2.c.chain_node_id == c2.c.id) & (mr2.c.rank == 1) & (mr2.c.resolver_version == PERSON_RESOLVER_VERSION))
                    .where(
                        ~Hadith.public_id.in_(uids),
                        mr1.c.person_id == prev_pid,
                        Book.source_book_id.in_(CANONICAL_FOUR_BOOK_SOURCE_IDS),
                        mr2.c.person_id == target_pid,
                        mr1.c.status.in_(("resolved", "via_collective")),
                        mr2.c.status.in_(("resolved", "via_collective")),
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
        cand_pids = [pid for pid in (target_pid, prev_pid) if pid is not None]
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
        if not chosen_pages and clean_fts_name:
            search_q = f"اختلاف الكتب {clean_fts_name}".strip()
            pg_ids = search_pages_fts(
                db, search_q, source_book_ids=["14036"], limit=4, phrase=False
            )
            chosen_pages = list(db.scalars(select(Page).where(Page.id.in_(pg_ids))))

        same_report = False
        for pg in chosen_pages:
            matched_words = sample_matn_words & _telling_words(pg.text_raw or pg.text_normalised or "")
            scope = "same_report" if len(matched_words) >= 2 else "contextual_narrator_pair_only"
            same_report |= scope == "same_report"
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
                    "match_scope": scope,
                    "matched_matn_words": sorted(matched_words),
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

        supporting = sorted(disc["explicit_in_witnesses"] + disc["pronominal_in_witnesses"])
        supporting_uids = {alignment["reading_source_uids"][key] for key in supporting}
        families_supporting = sorted({family_by_uid[u] for u in supporting_uids if family_by_uid.get(u)})
        evidence = {
            "slot_index": slot_idx, "pair_edge_count": pair_edge_count,
            "supporting_independent_families": families_supporting,
            "same_report_discussion": same_report,
        }
        corroboration_analyses[-1].update(evidence)
        absent = disc["absent_in_witnesses"]
        if not absent:
            kinship_analysis.append({
                **evidence, "hypothesis": "kinship_identification_analysis",
                "candidate_person_id": target_pid, "candidate_name_ar": target_name,
                "pronominal_in_witnesses": disc["pronominal_in_witnesses"],
                "explicit_in_witnesses": disc["explicit_in_witnesses"],
            })
            continue

        # Lexical overlap establishes page relevance, not the direction of an
        # emendation. Do not promote it alone without edge or family support.
        ranked = prev_pid is not None and (pair_edge_count > 0 or len(families_supporting) >= 2)
        evidence["ranking_status"] = "ranked_by_evidence" if ranked else "unranked_insufficient_evidence"
        reconstructions.extend([
            {
                **evidence, "rank": 1 if ranked else None,
                "hypothesis": "scribal_omission_of_intermediary",
                "reconstructed_link_ar": target_name,
                "supporting_witnesses": supporting,
                "variant_witnesses_retaining_uncorrected_print": absent,
                "reasoning": (
                    f"{len(supporting_uids)} witnesses preserve this slot across {len(families_supporting)} "
                    f"families. {pair_edge_count} other Four Books chains attest the resolved pair. "
                    "An attested edge alone cannot establish a scribal error."
                ),
            },
            {
                **evidence, "rank": 2 if ranked else None,
                "hypothesis": "distinct_direct_or_abridged_route_as_printed",
                "retained_witnesses": absent,
                "reasoning": "Retain the shorter printed route without emendation.",
            },
        ])

    matn_variants = compare_parallel_matns(
        [
            (
                w["witness_uid"],
                parallel_matn_by_uid.get(w["witness_uid"], w.get("matn_snippet") or ""),
            )
            for w in ledger_cons["witnesses"]
        ],
        witness_isnads={
            w["witness_uid"]: (
                items[w["witness_uid"]].isnad_raw
                if w["witness_uid"] in items
                else w.get("isnad_raw")
            )
            for w in ledger_cons["witnesses"]
        },
    )

    scholarly_discussions.sort(
        key=lambda d: (
            d.get("match_scope") != "same_report",
            -len(d.get("matched_matn_words") or ()),
        )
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
        "scholarly_ikhtilaf_discussions": scholarly_discussions[:8],
        "competing_reconstructions": [] if allow_exploratory_mismatch else reconstructions,
        "kinship_identification_analysis": kinship_analysis,
        "exploratory_mismatch": mismatch,
        "distinct_families": families,
        "independence_metrics": ledger_cons.get("independence_metrics"),
        "source_dependencies": ledger_cons.get("source_dependencies", []),
    }


_PRINCIPLES = {
    _n("لا يروي ولا يرسل إلا عن ثقة"): "only_trustworthy_direct_and_mursal",
    _n("لا يروي إلا عن ثقة"): "only_trustworthy_direct",
    _n("لا يرسل إلا عن ثقة"): "only_trustworthy_mursal",
    _n("لم يرو عن أحد قط"): "no_transmissions",
    _n("لا يروي عن أحد"): "no_transmissions",
}


def _evaluate_principle(proposition: str, outgoing: int, weakened: int) -> dict[str, Any]:
    kind = _PRINCIPLES.get(_n(proposition), "unparsed_custom_proposition_census_only")
    if kind == "no_transmissions":
        count = outgoing
        summary = f"{count} outgoing links in the Four Books."
    elif kind.startswith("only_trustworthy_"):
        count = 0 if kind == "only_trustworthy_mursal" else weakened
        summary = f"{count} explicitly weakened direct teachers within scope."
        if kind.endswith("_mursal"):
            summary += " Anonymous links and compiler objections do not establish the reliability of an unnamed teacher."
    else:
        count = 0
        summary = "Unrecognized proposition. Only the transmission census was computed."
    return {
        "proposition_kind": kind,
        "is_empirically_refuted": count > 0 if kind in _PRINCIPLES.values() else None,
        "refuting_evidence_count": count,
        "summary": summary,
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
    all_clusters = same_person_clusters(db)
    target_pid: int | None = None
    if isinstance(subject, int) or (isinstance(subject, str) and subject.strip().isdigit()):
        target_pid = int(str(subject).strip())
    else:
        subj_str = str(subject).strip()
        subj_norm = " ".join(_n(subj_str).split())
        cn_row = db.scalar(select(ChainName).where(ChainName.name_norm == subj_norm))
        if cn_row is not None and cn_row.status == "identified" and cn_row.person_id is not None:
            target_pid = int(cn_row.person_id)
        else:
            cands = _find_candidate_persons_by_name(db, subj_str, max_matches=100)
            if not cands:
                return {"status": "not_found", "subject": subject}
            non_proxy = [c for c in cands if c["person"]["kind"] != "bare_form_proxy"]
            if cn_row is not None and cn_row.status == "shared":
                choices = non_proxy or cands
                return {
                    "status": "ambiguous_subject",
                    "subject": subject,
                    "candidate_count": len(choices),
                    "candidates": choices,
                }
            exact = [c for c in non_proxy if c["match_reason"] == "exact_canonical_name"]
            exact_roots = {c["person"]["cluster_root_person_id"] for c in exact}
            if len(exact_roots) != 1:
                choices = exact or non_proxy or cands
                return {
                    "status": "ambiguous_subject",
                    "subject": subject,
                    "candidate_count": len(choices),
                    "candidates": choices,
                }
            target_pid = exact[0]["person"]["person_id"]

    target_person = db.get(Person, target_pid)
    if target_person is None:
        return {"status": "not_found", "subject": subject}

    cluster_ids = sorted(all_clusters.get(target_person.id, {target_person.id}))
    cluster_root = min(cluster_ids)

    # Collect known unambiguous surface forms for this narrator (e.g. `ابن أبي عمير`, `محمد بن أبي عمير`)
    unambiguous_surface_norms: set[str] = set()
    for sf_norm, shared_cnt in db.execute(
        select(PersonSurfaceForm.form_norm, PersonSurfaceForm.shared_count).where(
            PersonSurfaceForm.person_id.in_(cluster_ids)
        )
    ):
        if shared_cnt == 1:
            unambiguous_surface_norms.add(sf_norm)
    for (cn_norm,) in db.execute(
        select(ChainName.name_norm).where(
            ChainName.status == "identified",
            ChainName.person_id.in_(cluster_ids),
        )
    ):
        if cn_norm:
            unambiguous_surface_norms.add(cn_norm)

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
            Chain.chain_number >= 1,
            or_(
                mr_subj.c.person_id.in_(cluster_ids)
                & mr_subj.c.status.in_(("resolved", "via_collective")),
                mr_subj.c.person_id.is_(None)
                & c_subj.c.token_normalised.in_(sorted(unambiguous_surface_norms)),
            ),
        )
    ).all()

    # Cache by normalized spelling. A shared surface remains ambiguous even
    # when only one bearer uses the spelling as their canonical name.
    @lru_cache(maxsize=None)
    def _unique_teacher_root(name: str) -> int | None:
        forms = db.execute(
            select(PersonSurfaceForm.person_id, PersonSurfaceForm.shared_count)
            .where(PersonSurfaceForm.form_norm == name)
        ).all()
        if any(shared != 1 for _, shared in forms):
            return None
        pids = {pid for pid, _ in forms}
        pids.update(db.scalars(select(Person.id).where(Person.canonical_name_norm == name)))
        roots = {min(all_clusters.get(pid, {pid})) for pid in pids}
        return next(iter(roots)) if len(roots) == 1 else None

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
        elif nxt_pid is None and len(nn.split()) >= 3:
            resolved_t_pid = _unique_teacher_root(nn)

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
    subject_reports = {row[0] for row in fb_edge_rows}
    if mursal_crit_hids:
        for h in db.scalars(
            select(Hadith)
            .options(selectinload(Hadith.book))
            .where(Hadith.id.in_(sorted(mursal_crit_hids)))
        ):
            if h.public_id in subject_reports:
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
            "matched_surface_forms": sorted(unambiguous_surface_norms),
        },
        "tested_proposition": proposition,
        "proposition_evaluation": _evaluate_principle(proposition, len(fb_edge_rows), len(weakened_teachers)),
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
