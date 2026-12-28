"""Arabic/Persian text normalisation.

Normalisation is intentionally lossy and is only used to build a search-friendly
("text_normalised") variant of text. The original text is always preserved
alongside it (e.g. Page.text_raw vs Page.text_normalised).
"""

import itertools
import re
import unicodedata

# Arabic combining diacritics (tashkīl) + tatweel + Quranic annotation marks.
_DIACRITICS_RE = re.compile(
    "["
    "ؐ-ؚ"  # Arabic honorifics / Quranic signs
    "ً-ٟ"  # fatha, damma, kasra, shadda, sukun, etc.
    "ٰ"  # superscript alef
    "ۖ-ۜ"  # Quranic annotation signs
    "۟-ۨ"
    "۪-ۭ"
    "ـ"  # tatweel (kashida)
    "]"
)

_YEH_VARIANTS_RE = re.compile("[يىۍێ]")  # Arabic yeh + lookalikes -> Persian yeh (ی)
_ALIF_VARIANTS_RE = re.compile("[أإآٱ]")  # hamza/madda alif variants -> bare alif (ا)
_WHITESPACE_RE = re.compile(r"\s+")
_ZWNJ_RE = re.compile("[‌‍‎‏]")  # zero-width joiners/marks
# Spaced Arabic prefix conjunction `و <word>` (e.g. `وَ ابْنُهُ` -> `و ابنه` vs `وابنه`).
# Requires >=2 Arabic letters after `و` so single-letter spellings (`م ح م د`) stay intact.
_SPACED_WAW_CONJ_RE = re.compile(r"(?:(?<=^)|(?<=\s))و\s+(?=(?!و(?:\s|$))[\u0600-\u06ff]{2,})")


def strip_diacritics(text: str) -> str:
    return _DIACRITICS_RE.sub("", text)


def normalise_yeh(text: str) -> str:
    """Unify Arabic yeh (ي) and Persian yeh (ی) plus other yeh-like glyphs to ی."""
    return _YEH_VARIANTS_RE.sub("ی", text)


def normalise_kaf(text: str) -> str:
    """Unify Arabic kaf (ك) to Persian kaf (ک)."""
    return text.replace("ك", "ک")


def normalise_alif(text: str) -> str:
    """Collapse alif variants (hamza-above/below, madda) to bare alif ا."""
    return _ALIF_VARIANTS_RE.sub("ا", text)


def normalise_whitespace(text: str) -> str:
    text = _ZWNJ_RE.sub(" ", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def normalise_arabic_persian(text: str) -> str:
    """Full normalisation pipeline used to populate *_normalised columns.

    Order matters: strip diacritics first so combining marks don't interfere
    with later character substitutions, then unify letter variants, then
    collapse whitespace last.
    """
    text = unicodedata.normalize("NFC", text)
    text = strip_diacritics(text)
    text = normalise_yeh(text)
    text = normalise_kaf(text)
    text = normalise_alif(text)
    text = normalise_whitespace(text)
    return text


def fold_conjunction_spacing(text: str) -> str:
    """Fold spaced Arabic conjunction `و <word>` into attached `و<word>`.

    Different Arabic editions print `وَ ابْنُهُ`, `وَ اللَّهِ`, `وَ لَمْ` with a space
    after `و`, while standard keyboard input and other editions print `وابنه`,
    `والله`, `ولم`. Folding after `normalise_arabic_persian` makes phrase and
    regex comparisons invariant to conjunction spacing without altering stored
    verbatim text.
    """
    if not text:
        return ""
    return _SPACED_WAW_CONJ_RE.sub("و", text)


def expand_conjunction_variants(norm_query: str, *, max_branches: int = 8) -> list[str]:
    """Return attached/spaced `و` variants of an already-normalised Arabic query.

    Used by SQL `LIKE`/`ILIKE` fallbacks and snippet locators so non-FTS paths
    behave identically to FTS5 conjunction-invariant matching.
    """
    if not norm_query:
        return []
    folded = fold_conjunction_spacing(norm_query)
    words = folded.split()
    if not words:
        return []
    waw_positions = [
        idx
        for idx, w in enumerate(words)
        if len(w) >= 3 and w.startswith("و") and re.match(r"^[\u0600-\u06ff]+$", w)
    ]
    if not waw_positions:
        return list(dict.fromkeys([norm_query, folded]))
    cap = 3 if max_branches >= 8 else 2
    keep = set(waw_positions[:cap])
    slots = [
        (w, f"و {w[1:]}") if idx in keep else (w,)
        for idx, w in enumerate(words)
    ]
    out: list[str] = [norm_query]
    for combo in itertools.product(*slots):
        s = " ".join(combo)
        if s not in out:
            out.append(s)
        if len(out) >= max_branches:
            break
    return out
