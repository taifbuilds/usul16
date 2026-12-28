"""Contextual discourse & speaker layer segmentation for hadith records.

Separates transmitted hadith text (`transmitted_matn_raw`) from appended
compiler commentary, fiqh reconciliations (`tawjih`), and chain criticisms
(`i'tirad`) — most prominently Shaykh al-Tusi's inline commentary in
*Tahdhib al-Ahkam* (`10083`) and *al-Istibsar* (`11002`), al-Saduq's remarks in
*Man la yahduruhu al-Faqih* (`11021`), and al-Kulayni's appended notes in
*al-Kafi* (`11005`) — without ever deleting text from raw printed pages or
`Hadith.full_text_raw`.

Design invariant:
- Trigger phrases NEVER blindly truncate reported speech. Every non-named
  trigger requires BOTH:
  1. A preceding sentence/clause completion (at least 12 normalised characters
     and a boundary punctuation mark `.`, `؟`, `!`, `»`, `\n`, or `-`), AND
  2. Meta-hadith discourse vocabulary referring to reports as objects of legal
     or isnad analysis (`الخبر`, `الأخبار`, `الرواية`, `الروايتان`, `محمول على`,
     `مرسل`, `مسندة`, `مناقضا له وذلك منتف عن أقوالهم`, etc.).
"""

from __future__ import annotations

import re
from typing import Any

from eshia_research.normalise import normalise_arabic_persian, strip_diacritics

_n = normalise_arabic_persian

COMPILER_SPEAKER_BY_BOOK: dict[str, str] = {
    "10083": "الشيخ الطوسي (محمد بن الحسن)",
    "11002": "الشيخ الطوسي (محمد بن الحسن)",
    "15084": "الشيخ الطوسي (محمد بن الحسن)",
    "11021": "الشيخ الصدوق (محمد بن علي بن الحسين)",
    "27045": "الشيخ الصدوق (محمد بن علي بن الحسين)",
    "11005": "الشيخ الكليني (محمد بن يعقوب)",
    "27035": "الشيخ المفيد (محمد بن محمد بن النعمان)",
}

# 1. Explicit compiler self-identification headers (valid across all compilations)
_EXPLICIT_COMPILER_HEADER_RE = re.compile(
    _n(
        r"(?:(?<=[.؟!»\n-])\s*|(?:[-–—]\s*)+)(?="
        r"قال\s+(?:محمد\s+بن\s+الحسن|الشيخ(?:\s+رحمه\s+الله|\s+رضي\s+الله\s+عنه|\s*:)|"
        r"مصنف\s+هذا\s+الكتاب|مؤلف\s+هذا\s+الكتاب|الكليني|محمد\s+بن\s+يعقوب|"
        r"ابو\s+جعفر\s+بن\s+بابويه)(?=\s|:|$)"
        r")"
    )
)

# 2. Inline fiqh reconciliation (tawjih), chain objection (i'tirad), and transition leads
#    after a sentence boundary. Each alternative embeds meta-report grammar so
#    ordinary dialogue inside a matn is never split.
_META_COMPILER_DISCOURSE_RE = re.compile(
    _n(
        r"(?<=[.؟!»\n])\s*(?="
        # A. Explicit chain/transmission objection (`فأول ما فيه أنه مرسل...`, `فهاتان الروايتان مرسلتان...`)
        r"ف?\s*اول\s+ما\s+في(?:\s+هذا\s+الخبر|\s+هذه\s+الرواية|ه)\s+ان(?:ه|ها)\b|"
        r"ف?\s*(?:هاتان\s+الروايتان|هذان\s+البران|هذه\s+الرواية|هذا\s+الخبر)\s+(?:مرسل|شاذ|مقطوع|محمول|لا\s+ينافي)|"
        # B. Explicit non-contradiction / haml reconciliation (`فلا ينافي الخبر الأول...`, `لأن هذا الخبر محمول على...`)
        r"ف?\s*لا\s+ينافي\s+(?:ذلك\s+)?(?:الخبر|الاخبار|هذه\s+الاخبار|ما\s+قدمناه|ما\s+ذكرناه|ما\s+رويناه)\b|"
        r"(?:ف|و)?\s*الوجه\s+في\s+هذ(?:ا|ه)\s+(?:الخبر|الاخبار|الرواية|الروايات|الاحاديث)\b|"
        r"(?:لان|و\s*لان|اذ)\s+هذ(?:ا|ه)\s+(?:الخبر|الرواية|الاخبار)\s+(?:محمول|مرسل|ورد|موافق|شاذ)|"
        r"(?:و\s*هو|ف\s*هو)\s+محمول\s+علي\b|"
        r"ف?\s*يحمل\s+(?:هذا\s+الخبر|هذه\s+الرواية)\s+علي\b|"
        r"(?:و\s*)?يحتمل\s+ان\s+يكون\s+(?:المراد\s+ب(?:ه|قوله|هذا)|هذا\s+الخبر\s+محمولا)\b|"
        # C. Logical non-contradiction proof over infallible speech (`فلولا أن المراد بقوله ... مناقضا له وذلك منتف عن أقوالهم`)
        r"ف?\s*لولا\s+ان\s+المراد\s+ب(?:قوله|الاول|هذا\s+الخبر|الخبر)\b|"
        # D. Trailing compiler lead-in to the next cited report
        r"(?:و\s*)?الذي\s+(?:يدل\s+علي|يكشف\s+عما)\s+(?:ذلك|ذكرناه)(?:\s+ايضا)?(?:\s+ما\s+رواه)?\s*:?\s*$"
        r")"
    )
)

_CHAIN_CRITICISM_CUE_RE = re.compile(
    _n(r"\b(?:مرسل|مرسلة|مرسلتان|مقطوع|لا\s+يعارض\s+به|لا\s+يعترض\s+به|اخبار\s+الاحاد|شاذ|ضعيف)\b")
)
_RECONCILIATION_CUE_RE = re.compile(
    _n(r"\b(?:محمول|يحمل|لا\s+ينافي|الوجه\s+في|المراد\s+ب|تقية|الاستحباب|الكراهة|الجمع\s+بين)\b")
)
_OBJECTION_CUE_RE = re.compile(
    _n(r"\b(?:فان\s+قيل|ان\s+قال\s+قائل|فمن\s+اين)\b")
)


def _norm_with_offsets(raw: str) -> tuple[str, list[int]]:
    """Normalise Arabic while preserving character-level start offsets into `raw`."""
    chars: list[str] = []
    offsets: list[int] = []
    prev_space = True
    for idx, ch in enumerate(raw):
        if ch == "\n":
            if not prev_space:
                chars.append("\n")
                offsets.append(idx)
                prev_space = True
            continue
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
    if chars and chars[-1] in (" ", "\n"):
        chars.pop()
        offsets.pop()
    offsets.append(len(raw))
    return "".join(chars), offsets


def classify_compiler_subkind(comment_norm: str) -> list[str]:
    """Return ordered scholarly discourse tags present in a compiler commentary block."""
    tags: list[str] = []
    if _CHAIN_CRITICISM_CUE_RE.search(comment_norm):
        tags.append("chain_criticism_itirad")
    if _RECONCILIATION_CUE_RE.search(comment_norm):
        tags.append("reconciliation_tawjih")
    if _OBJECTION_CUE_RE.search(comment_norm):
        tags.append("dialectical_objection_and_response")
    if not tags:
        tags.append("compiler_commentary")
    return tags


def segment_hadith_discourse(
    source_book_id: str,
    matn_raw: str | None,
) -> dict[str, Any]:
    """Split a printed report body into `transmitted_matn_raw` and `compiler_commentary`.

    Never mutates or deletes the underlying database text. Returns:
    - `has_inline_compiler_commentary`: bool
    - `transmitted_matn_raw`: str (the report text before compiler commentary)
    - `compiler_commentary_raw`: str | None
    - `compiler_commentary`: list[dict] (speaker-attributed commentary layers)
    """
    raw = matn_raw or ""
    if not raw.strip():
        return {
            "has_inline_compiler_commentary": False,
            "transmitted_matn_raw": raw,
            "compiler_commentary_raw": None,
            "compiler_commentary": [],
        }

    norm_text, pos_map = _norm_with_offsets(raw)
    if len(norm_text) < 18:
        return {
            "has_inline_compiler_commentary": False,
            "transmitted_matn_raw": raw,
            "compiler_commentary_raw": None,
            "compiler_commentary": [],
        }

    best_norm_cut: int | None = None
    best_norm_comment_start: int | None = None

    for rx in (_EXPLICIT_COMPILER_HEADER_RE, _META_COMPILER_DISCOURSE_RE):
        for m in rx.finditer(norm_text):
            # Require at least one complete short clause (>= 12 norm chars) before cut
            if m.start() < 12:
                continue
            if best_norm_cut is None or m.start() < best_norm_cut:
                best_norm_cut = m.start()
                best_norm_comment_start = m.end()
            break

    if best_norm_cut is None or best_norm_comment_start is None:
        return {
            "has_inline_compiler_commentary": False,
            "transmitted_matn_raw": raw,
            "compiler_commentary_raw": None,
            "compiler_commentary": [],
        }

    raw_cut = pos_map[min(best_norm_cut, len(pos_map) - 1)]
    raw_comment_start = pos_map[min(best_norm_comment_start, len(pos_map) - 1)]

    # Keep the closing sentence period `.` on `transmitted_matn_raw` if present
    while raw_cut < raw_comment_start and raw[raw_cut] in ".؟!»":
        raw_cut += 1

    transmitted_raw = raw[:raw_cut].strip()
    comment_raw = raw[raw_comment_start:].strip()
    if not transmitted_raw or not comment_raw:
        return {
            "has_inline_compiler_commentary": False,
            "transmitted_matn_raw": raw,
            "compiler_commentary_raw": None,
            "compiler_commentary": [],
        }

    comment_norm = _n(strip_diacritics(comment_raw))
    subkinds = classify_compiler_subkind(comment_norm)
    speaker = COMPILER_SPEAKER_BY_BOOK.get(source_book_id, "مصنف الكتاب")
    trigger_words = " ".join(comment_raw.split()[:6])

    return {
        "has_inline_compiler_commentary": True,
        "transmitted_matn_raw": transmitted_raw,
        "compiler_commentary_raw": comment_raw,
        "compiler_commentary": [
            {
                "layer_type": "kalam_al_musannif",
                "subkinds": subkinds,
                "primary_subkind": subkinds[0],
                "speaker_ar": speaker,
                "trigger_phrase": trigger_words,
                "text_raw": comment_raw,
            }
        ],
    }


def extract_transmitted_matn_norm(source_book_id: str, matn_raw: str | None) -> str:
    """Return normalised transmitted matn (excluding inline compiler commentary)."""
    seg = segment_hadith_discourse(source_book_id or "", matn_raw)
    return _n(seg["transmitted_matn_raw"])


def extract_compiler_commentary_norm(source_book_id: str, matn_raw: str | None) -> str:
    """Return normalised inline compiler commentary (empty string when none)."""
    seg = segment_hadith_discourse(source_book_id or "", matn_raw)
    return _n(seg["compiler_commentary_raw"] or "")
