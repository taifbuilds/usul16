"""Compiler-mediation dependency detection and sub-span proposition attribution.

Addresses two core methodological pitfalls in computational hadith auditing:
1. Compiler-mediated source dependence: when a later primary compilation (e.g.
   al-Tusi's al-Ghayba 15084, al-Mufid's al-Irshad 27035, al-Khazzaz's Kifayat
   al-Athar 16054) explicitly transmits *through* the compiler of an earlier
   surviving book in our corpus (e.g. Muhammad b. Ya'qub al-Kulayni -> 11005
   al-Kafi; Muhammad b. 'Ali b. al-Husayn al-Saduq -> 11021/27045/...), counting
   both books as independent witnesses or separate transmission routes inflates
   corroboration.
2. Embedded sub-narration & proposition-specific clause attribution: long
   composite reports frequently contain dialogue-internal sub-narrations
   (`وقد أخبرنا أحمد بن إسحاق عن أبي الحسن ع ...`) or appended compiler tail
   remarks (`قال الكليني وحدثني شيخ من أصحابنا ذهب عني اسمه ...`) whose
   epistemological transmitter differs from the outer chain's terminal link.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Sequence

from eshia_research.normalise import (
    fold_conjunction_spacing,
    normalise_arabic_persian,
    strip_diacritics,
)
from eshia_research.report_groups import ReportItem, _Text, _compare
from eshia_research.stage2_extract import COMPILER_DEATH_AH

_n = normalise_arabic_persian


@dataclass(frozen=True)
class ExtantCompilerSpec:
    key: str
    canonical_name_ar: str
    death_ah: int
    compiled_book_ids: frozenset[str]
    known_person_ids: frozenset[int]
    explicit_surface_re: re.Pattern[str]
    upper_chain_bare_re: re.Pattern[str] | None = None


EXTANT_COMPILERS: tuple[ExtantCompilerSpec, ...] = (
    ExtantCompilerSpec(
        key="kulayni",
        canonical_name_ar="محمد بن يعقوب الكليني",
        death_ah=329,
        compiled_book_ids=frozenset({"11005"}),
        known_person_ids=frozenset({16355, 11995, 15662, 15376, 11994}),
        explicit_surface_re=re.compile(
            _n(
                r"^(?:(?:ابو|ابي) جعفر\s+)?(?:محمد بن يعقوب(?:\s+بن اسحاق)?\s+الكليني(?:\s+تعالي)?|الكليني)$"
            )
        ),
        upper_chain_bare_re=re.compile(
            _n(r"^(?:(?:ابو|ابي) جعفر\s+)?محمد بن يعقوب(?:\s+بن اسحاق)?$")
        ),
    ),
    ExtantCompilerSpec(
        key="saduq",
        canonical_name_ar="محمد بن علي بن الحسين بن بابويه الصدوق",
        death_ah=381,
        compiled_book_ids=frozenset(
            {
                "11021",
                "27045",
                "15046",
                "14032",
                "15257",
                "10107",
                "15339",
                "15151",
                "15033",
                "27040",
                "15197",
                "15213",
                "15254",
            }
        ),
        known_person_ids=frozenset({11238, 15309}),
        explicit_surface_re=re.compile(
            _n(
                r"^(?:(?:الشيخ|الفقيه|الجليل)\s+)*(?:(?:ابو|ابي) جعفر\s+)?"
                r"(?:محمد بن علي(?:\s+بن الحسين)?(?:\s+بن موسي)?\s+بن بابويه(?:\s+القمي)?|"
                r"(?:ابو|ابي) جعفر بن بابويه|الشيخ الصدوق|الصدوق)$"
            )
        ),
        upper_chain_bare_re=re.compile(
            _n(r"^(?:(?:ابو|ابي) جعفر\s+)?محمد بن علي بن الحسين(?:\s+بن موسي)?$")
        ),
    ),
    ExtantCompilerSpec(
        key="ibn_babawayh_sr",
        canonical_name_ar="علي بن الحسين بن موسى بن بابويه",
        death_ah=329,
        compiled_book_ids=frozenset({"70349"}),
        known_person_ids=frozenset({8027, 8005, 7910}),
        explicit_surface_re=re.compile(
            _n(
                r"^(?:(?:ابو|ابي) الحسن\s+)?علي(?:\s+بن الحسين)?(?:\s+بن موسي)?\s+بن بابويه(?:\s+القمي)?$"
            )
        ),
    ),
    ExtantCompilerSpec(
        key="saffar",
        canonical_name_ar="محمد بن الحسن الصفار",
        death_ah=290,
        compiled_book_ids=frozenset({"15136"}),
        known_person_ids=frozenset({10470, 10493, 15311}),
        explicit_surface_re=re.compile(
            _n(r"^(?:محمد بن الحسن(?:\s+بن فروخ)?\s+الصفار|محمد بن الحسن بن فروخ|الصفار)$")
        ),
    ),
    ExtantCompilerSpec(
        key="barqi",
        canonical_name_ar="أحمد بن محمد بن خالد البرقي",
        death_ah=274,
        compiled_book_ids=frozenset({"15101"}),
        known_person_ids=frozenset({860, 861, 414, 800, 382, 792}),
        explicit_surface_re=re.compile(
            _n(
                r"^(?:احمد بن محمد بن خالد(?:\s+البرقي)?|احمد بن (?:محمد بن )?ابي عبد الله(?:\s+البرقي)?|البرقي)$"
            )
        ),
    ),
    ExtantCompilerSpec(
        key="himyari",
        canonical_name_ar="عبد الله بن جعفر الحميري",
        death_ah=300,
        compiled_book_ids=frozenset({"27041"}),
        known_person_ids=frozenset({6719, 6724, 15228}),
        explicit_surface_re=re.compile(
            _n(r"^(?:(?:ابو|ابي) العباس\s+)?عبد الله بن جعفر\s+الحميري$")
        ),
    ),
    ExtantCompilerSpec(
        key="ali_b_ibrahim",
        canonical_name_ar="علي بن إبراهيم بن هاشم القمي",
        death_ah=307,
        compiled_book_ids=frozenset({"12015"}),
        known_person_ids=frozenset({7781}),
        explicit_surface_re=re.compile(
            _n(r"^(?:(?:ابو|ابي) الحسن\s+)?علي بن ابراهيم(?:\s+بن هاشم)?(?:\s+القمي)?$")
        ),
    ),
    ExtantCompilerSpec(
        key="ibn_qulawayh",
        canonical_name_ar="جعفر بن محمد بن قولويه",
        death_ah=368,
        compiled_book_ids=frozenset({"86827"}),
        known_person_ids=frozenset({2252, 2275, 15073}),
        explicit_surface_re=re.compile(
            _n(
                r"^(?:(?:ابو|ابي) القاسم\s+)?(?:جعفر بن محمد(?:\s+بن جعفر)?\s+بن قولويه(?:\s+القمي)?|ابن قولويه)$"
            )
        ),
    ),
    ExtantCompilerSpec(
        key="numani",
        canonical_name_ar="محمد بن إبراهيم النعماني",
        death_ah=360,
        compiled_book_ids=frozenset({"15220"}),
        known_person_ids=frozenset({24580, 27969}),
        explicit_surface_re=re.compile(
            _n(
                r"^(?:(?:ابو|ابي) عبد الله\s+)?(?:محمد بن ابراهيم(?:\s+بن جعفر)?\s+النعماني|ابن ابي زينب(?:\s+النعماني)?)$"
            )
        ),
    ),
    ExtantCompilerSpec(
        key="husayn_b_said",
        canonical_name_ar="الحسين بن سعيد الأهوازي",
        death_ah=240,
        compiled_book_ids=frozenset({"10414", "27013"}),
        known_person_ids=frozenset({3406}),
        explicit_surface_re=re.compile(
            _n(r"^الحسين بن سعيد(?:\s+الاهوازي)?$")
        ),
    ),
    ExtantCompilerSpec(
        key="ahmad_b_muhammad_b_isa",
        canonical_name_ar="أحمد بن محمد بن عيسى الأشعري",
        death_ah=274,
        compiled_book_ids=frozenset({"15126"}),
        known_person_ids=frozenset({901, 902}),
        explicit_surface_re=re.compile(
            _n(r"^احمد بن محمد بن عيسي(?:\s+الاشعري)?(?:\s+القمي)?$")
        ),
    ),
    ExtantCompilerSpec(
        key="mufid",
        canonical_name_ar="الشيخ المفيد محمد بن محمد بن النعمان",
        death_ah=413,
        compiled_book_ids=frozenset({"27035", "15035", "15107"}),
        known_person_ids=frozenset({11673, 15406}),
        explicit_surface_re=re.compile(
            _n(
                r"^(?:(?:الشيخ|المفيد)\s+)*(?:(?:ابو|ابي) عبد الله\s+)?محمد بن محمد بن النعمان(?:\s+الحارثي)?$|^(?:الشيخ المفيد|المفيد)$"
            )
        ),
    ),
    ExtantCompilerSpec(
        key="tusi",
        canonical_name_ar="الشيخ الطوسي محمد بن الحسن الطوسي",
        death_ah=460,
        compiled_book_ids=frozenset({"10083", "11002", "15084", "27725", "10267"}),
        known_person_ids=frozenset({10464, 10497, 10498}),
        explicit_surface_re=re.compile(
            _n(
                r"^(?:(?:الشيخ)\s+)?(?:(?:ابو|ابي) جعفر\s+)?محمد بن الحسن(?:\s+بن علي)?\s+الطوسي$|^شيخ الطائفة$"
            )
        ),
    ),
)

COMPILER_BY_KEY: dict[str, ExtantCompilerSpec] = {c.key: c for c in EXTANT_COMPILERS}
COMPILER_BY_BOOK_ID: dict[str, ExtantCompilerSpec] = {
    sbid: c for c in EXTANT_COMPILERS for sbid in c.compiled_book_ids
}
_HONORIFIC_CLEAN_RE = re.compile(
    _n(
        r"\s+(?:رحمه الله(?:\s+تعالي)?|رضي الله(?:\s+تعالي)?\s+عنه|قدس الله روحه|تعالي|ره|رض|قده)\b"
    )
)


def _clean_node_surface(surface_norm: str) -> str:
    cleaned = _HONORIFIC_CLEAN_RE.sub("", surface_norm or "")
    cleaned = re.sub(_n(r"\s+كلهم$|\s+جميعا$"), "", cleaned)
    return " ".join(cleaned.split()).strip(" -،:.")


def detect_compilers_in_chain(
    source_book_id: str,
    nodes: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return extant corpus compilers through whom `nodes` explicitly transmit.

    Enforces chronological direction (`book_death_ah >= compiler.death_ah`) and
    excludes self-compilation (`source_book_id not in compiler.compiled_book_ids`).
    """
    book_death = COMPILER_DEATH_AH.get(source_book_id) or 9999
    found: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    for idx, nd in enumerate(nodes):
        pid = nd.get("cluster_root_id")
        if pid is None:
            pid = nd.get("cluster_root_person_id")
        raw_surf = nd.get("surface_norm") or _n(nd.get("surface_form") or "")
        surf = _clean_node_surface(raw_surf)
        pos = int(nd.get("position", idx))

        for spec in EXTANT_COMPILERS:
            if spec.key in seen_keys:
                continue
            if source_book_id in spec.compiled_book_ids:
                continue
            if book_death < spec.death_ah:
                continue

            matched = False
            if pid is not None and int(pid) in spec.known_person_ids:
                matched = True
            elif surf and spec.explicit_surface_re.match(surf):
                matched = True
            elif (
                surf
                and spec.upper_chain_bare_re is not None
                and pos <= 2
                and book_death > spec.death_ah
                and spec.upper_chain_bare_re.match(surf)
            ):
                matched = True

            if matched:
                seen_keys.add(spec.key)
                found.append(
                    {
                        "compiler_key": spec.key,
                        "compiler_name_ar": spec.canonical_name_ar,
                        "compiler_death_ah": spec.death_ah,
                        "compiled_book_ids": sorted(spec.compiled_book_ids),
                        "node_position": pos,
                        "surface_form": nd.get("surface_form") or surf,
                    }
                )
    return found


def texts_share_report_matn(
    isnad_a: str | None,
    matn_a: str,
    book_a: str,
    isnad_b: str | None,
    matn_b: str,
    book_b: str,
) -> str | None:
    """Return match method (`'exact_core'`, `'near_match'`, `'excerpt'`) if two reports share matn."""
    item_a = ReportItem(uid="a", source_book_id=book_a, isnad_raw=isnad_a, matn_raw=matn_a or "")
    item_b = ReportItem(uid="b", source_book_id=book_b, isnad_raw=isnad_b, matn_raw=matn_b or "")
    ta = _Text.of(item_a)
    tb = _Text.of(item_b)
    method = _compare(ta, tb)
    if method is not None:
        return method
    # Fallback for folded conjunction spacing or substring containment on >= 6 telling words
    fa = fold_conjunction_spacing(" ".join(ta.words))
    fb = fold_conjunction_spacing(" ".join(tb.words))
    if fa and fb and min(len(ta.words), len(tb.words)) >= 6 and (fa in fb or fb in fa):
        return "folded_substring"
    # Short parallel maxim variant (3-8 telling words with minor orthographic/inflectional variant, e.g. المعتق/العتق)
    if (
        fa
        and fb
        and 3 <= min(len(ta.words), len(tb.words)) <= 8
        and abs(len(ta.words) - len(tb.words)) <= 1
    ):
        from difflib import SequenceMatcher

        if SequenceMatcher(None, fa, fb).ratio() >= 0.85:
            return "short_parallel_variant"
    return None


# --- Structural sub-span segmentation & proposition attribution ----------------

_APPENDED_TAIL_NOTE_NORM_RE = re.compile(
    _n(
        r"(?:[-–—.]\s*)*(?="
        r"قال\s+(?:الكليني|محمد\s+بن\s+يعقوب|ابو\s+جعفر(?:\s+بن\s+بابويه)?|الشيخ|مصنف\s+هذا|المؤلف)(?=\s|$)|"
        r"و\s*قد\s+قدمنا\s+هذه\s+الرواية(?=\s|$)"
        r")"
    )
)
_ANON_OR_MURSAL_IN_NOTE_RE = re.compile(
    _n(r"(?:شيخ من اصحابنا|ذهب عني اسمه|بعض اصحابنا|رجل من|مرسلا|رفعه|روي عن)")
)
_EMBEDDED_INTRO_NORM_RE = re.compile(
    _n(
        r"(?:(?:و\s*قد|فقد)\s+(?:اخبرنا|اخبرني|حدثنا|حدثني)|"
        r"(?:قال\s+)?و\s*(?:اخبرني|اخبرنا|حدثني|حدثنا)\s+[^\n.،:]{2,50}\s+انه\s+سال)"
        r"\s+([^\n.]{4,140})"
    )
)
_EMBEDDED_CLOSE_NORM_RE = re.compile(
    _n(
        r"(?:فهذا قول[^\n.]*\.?|قال\s+فخر\s+|فقال\s+ابو\s+عمرو|ثم\s+قال\s+سل)"
    )
)


def _norm_with_map(raw: str) -> tuple[str, list[int]]:
    """Normalise Arabic while preserving character-level start offsets into `raw`."""
    chars: list[str] = []
    offsets: list[int] = []
    prev_space = True
    for idx, ch in enumerate(raw):
        stripped = strip_diacritics(ch)
        if not stripped or stripped in "\u200c\u200d\u200e\u200f":
            continue
        if stripped.isspace():
            if not prev_space:
                chars.append(" ")
                offsets.append(idx)
                prev_space = True
            continue
        norm_ch = normalise_arabic_persian(stripped)
        if not norm_ch:
            continue
        for c in norm_ch:
            chars.append(c)
            offsets.append(idx)
        prev_space = False
    if chars and chars[-1] == " ":
        chars.pop()
        offsets.pop()
    offsets.append(len(raw))
    return "".join(chars), offsets


def _extract_embedded_transmitter_and_authority(header_norm: str) -> tuple[str, str | None]:
    """Parse `أحمد بن إسحاق أبو علي عن أبي الحسن ع قال...` into `(transmitter, authority)`."""
    # Trim after speech/question opener
    cut = re.split(
        _n(r"\s+(?:قال|قالت|انه\s+سال|انها\s+سالت|سالته|فقلت)\b"),
        header_norm,
        maxsplit=1,
    )[0].strip()
    if _n("انه سال") in header_norm:
        parts = re.split(_n(r"\s+انه\s+سال\s+"), header_norm, maxsplit=1)
        trans = parts[0].strip()
        auth = re.split(_n(r"\s+(?:عن\s+مثل|فقال|قال)\b"), parts[1], maxsplit=1)[0].strip() if len(parts) > 1 else None
        return trans, auth
    if _n(" عن ") in cut:
        t_part, a_part = cut.split(_n(" عن "), 1)
        return t_part.strip(), a_part.strip() or None
    return cut, None


def segment_matn_spans(matn_raw: str) -> dict[str, Any]:
    """Deterministically segment `matn_raw` into main text, embedded sub-narrations, and tail notes."""
    if not matn_raw:
        return {
            "main_matn_raw": "",
            "embedded_sub_narrations": [],
            "appended_tail_note": None,
        }

    body_raw = matn_raw
    tail_note_raw: str | None = None
    full_norm, full_map = _norm_with_map(matn_raw)
    tail_threshold = max(50, int(len(full_norm) * 0.45))
    for cand_tail in _APPENDED_TAIL_NOTE_NORM_RE.finditer(full_norm):
        if cand_tail.start() >= tail_threshold:
            raw_cut = full_map[cand_tail.start()]
            raw_note = full_map[min(cand_tail.end(), len(full_map) - 1)]
            body_raw = matn_raw[:raw_cut].strip()
            tail_note_raw = matn_raw[raw_note:].strip()
            break

    norm_body, pos_map = _norm_with_map(body_raw)
    embedded: list[dict[str, Any]] = []
    matches = list(_EMBEDDED_INTRO_NORM_RE.finditer(norm_body))
    for idx, m in enumerate(matches):
        start_norm = m.start()
        next_intro = matches[idx + 1].start() if idx + 1 < len(matches) else len(norm_body)
        window_after = norm_body[m.end() : next_intro]
        close_m = _EMBEDDED_CLOSE_NORM_RE.search(window_after)
        if close_m:
            # Include `فهذا قول إمامين قد مضيا فيك` inside the embedded span, stop before `قال فخر`
            matched_close = close_m.group(0)
            if matched_close.startswith(_n("فهذا قول")):
                end_norm = m.end() + close_m.end()
            else:
                end_norm = m.end() + close_m.start()
        else:
            end_norm = min(next_intro, m.end() + 650)

        raw_start = pos_map[start_norm]
        raw_end = pos_map[min(end_norm, len(pos_map) - 1)]
        sub_raw = body_raw[raw_start:raw_end].strip()
        full_intro_norm = norm_body[start_norm : min(end_norm, start_norm + 160)]
        after_verb = re.sub(
            _n(r"^(?:(?:و\s*قد|فقد)\s+(?:اخبرنا|اخبرني|حدثنا|حدثني)|(?:قال\s+)?و\s*(?:اخبرني|اخبرنا|حدثني|حدثنا))\s+"),
            "",
            full_intro_norm,
        )
        trans, auth = _extract_embedded_transmitter_and_authority(after_verb)
        embedded.append(
            {
                "span_index": idx,
                "raw_start": raw_start,
                "raw_end": raw_end,
                "embedded_transmitter_norm": trans,
                "attributed_authority_norm": auth,
                "excerpt_raw": " ".join(sub_raw.split())[:360],
                "full_span_raw": sub_raw,
            }
        )

    tail_info: dict[str, Any] | None = None
    if tail_note_raw:
        tail_norm = _n(strip_diacritics(tail_note_raw))
        tail_info = {
            "note_raw": " ".join(tail_note_raw.split())[:360],
            "full_note_raw": tail_note_raw,
            "has_anonymous_or_mursal_link": bool(_ANON_OR_MURSAL_IN_NOTE_RE.search(tail_norm)),
        }

    return {
        "main_matn_raw": body_raw,
        "embedded_sub_narrations": embedded,
        "appended_tail_note": tail_info,
    }


def verify_proposition_in_witness(
    *,
    isnad_raw: str | None,
    matn_raw: str,
    outer_endpoint_label: str | None,
    segmentation: dict[str, Any],
    proposition_queries: Sequence[str],
) -> dict[str, Any]:
    """Locate which structural span of a witness supports `proposition_queries`."""
    clean_qs: list[tuple[str, str]] = []
    for q in proposition_queries:
        if not q or not q.strip():
            continue
        fq = fold_conjunction_spacing(_n(strip_diacritics(q.strip())))
        if fq:
            clean_qs.append((q.strip(), fq))

    if not clean_qs:
        return {"matched": False, "governing_span": "no_queries_supplied"}

    body_raw: str = segmentation["main_matn_raw"]
    embedded: list[dict[str, Any]] = segmentation["embedded_sub_narrations"]
    tail_info: dict[str, Any] | None = segmentation["appended_tail_note"]

    # Build main_matn with embedded spans masked out so we know whether main_matn itself states it
    masked_parts: list[str] = []
    cursor = 0
    for emb in embedded:
        if emb["raw_start"] > cursor:
            masked_parts.append(body_raw[cursor : emb["raw_start"]])
        cursor = max(cursor, emb["raw_end"])
    if cursor < len(body_raw):
        masked_parts.append(body_raw[cursor:])
    outer_only_raw = " ".join(masked_parts)

    def _matches_in(raw_slice: str) -> tuple[list[str], str | None]:
        if not raw_slice:
            return [], None
        norm_s, pmap = _norm_with_map(raw_slice)
        folded_s = fold_conjunction_spacing(norm_s)
        matched_raw_qs: list[str] = []
        first_snippet: str | None = None
        for raw_q, fq in clean_qs:
            # Either exact folded substring or all >=2-char tokens present in the span
            idx = folded_s.find(fq)
            toks = [t for t in fq.split() if len(t) >= 2]
            tok_hit = len(toks) >= 2 and all(t in folded_s for t in toks)
            if idx != -1 or tok_hit:
                matched_raw_qs.append(raw_q)
                if first_snippet is None:
                    if idx != -1 and len(folded_s) > 0:
                        approx_raw = int((idx / max(len(folded_s), 1)) * len(raw_slice))
                    else:
                        first_tok = toks[0] if toks else fq
                        t_idx = norm_s.find(first_tok)
                        approx_raw = pmap[t_idx] if 0 <= t_idx < len(pmap) else 0
                    s0 = max(0, approx_raw - 70)
                    s1 = min(len(raw_slice), approx_raw + 170)
                    first_snippet = " ".join(raw_slice[s0:s1].split())
        return matched_raw_qs, first_snippet

    outer_qs, outer_snip = _matches_in(outer_only_raw)
    if outer_qs:
        return {
            "matched": True,
            "matched_queries": outer_qs,
            "governing_span": "main_matn",
            "effective_clause_transmitter": outer_endpoint_label,
            "supporting_clause_snippet": outer_snip,
        }

    for emb in embedded:
        emb_qs, emb_snip = _matches_in(emb["full_span_raw"])
        if emb_qs:
            emb_trans = emb["embedded_transmitter_norm"]
            eff_trans = (
                f"{emb_trans} (embedded inside narration of {outer_endpoint_label})"
                if outer_endpoint_label
                else f"{emb_trans} (embedded sub-narration)"
            )
            return {
                "matched": True,
                "matched_queries": emb_qs,
                "governing_span": "embedded_sub_narration",
                "embedded_transmitter": emb_trans,
                "embedded_attributed_authority": emb["attributed_authority_norm"],
                "effective_clause_transmitter": eff_trans,
                "supporting_clause_snippet": emb_snip,
            }

    if tail_info:
        tail_qs, tail_snip = _matches_in(tail_info["full_note_raw"])
        if tail_qs:
            return {
                "matched": True,
                "matched_queries": tail_qs,
                "governing_span": "appended_tail_note",
                "effective_clause_transmitter": (
                    "appended_compiler_or_tail_note (NOT governed by primary outer chain)"
                ),
                "tail_note_has_anonymous_or_mursal_link": tail_info[
                    "has_anonymous_or_mursal_link"
                ],
                "supporting_clause_snippet": tail_snip,
            }

    isn_qs, isn_snip = _matches_in(isnad_raw or "")
    if isn_qs:
        return {
            "matched": True,
            "matched_queries": isn_qs,
            "governing_span": "isnad_only",
            "effective_clause_transmitter": outer_endpoint_label,
            "supporting_clause_snippet": isn_snip,
        }

    return {
        "matched": False,
        "matched_queries": [],
        "governing_span": "unmatched",
        "effective_clause_transmitter": None,
        "supporting_clause_snippet": None,
    }
