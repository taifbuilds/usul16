"""Contextual discourse & speaker layer segmentation for hadith records.

Separates transmitted hadith text (`transmitted_matn_raw`) from appended
compiler commentary, fiqh reconciliations (`tawjih`), and chain criticisms
(`i'tirad`) — most prominently Shaykh al-Tusi's inline commentary in
*Tahdhib al-Ahkam* (`10083`) and *al-Istibsar* (`11002`), al-Saduq's remarks in
*Man la yahduruhu al-Faqih* (`11021`), and al-Kulayni's appended notes in
*al-Kafi* (`11005`) — without ever deleting text from raw printed pages or
`Hadith.full_text_raw`.

Covers eight classical Imami usuli/fiqhi commentary categories:
1. `haml_ala_taqiyya` (حمل على التقية)
2. `mukhalafat_al_ijma` (مخالفة الإجماع والشذوذ)
3. `al_tarjih_bayna_al_akhbar` (الترجيح بين الأخبار وبيان العمل)
4. `al_jam_al_urfi` (الجمع العرفي ونفي التنافي)
5. `itirad_ala_al_sanad` (الاعتراض على السند والوهم والإرسال)
6. `tawil_al_matn` (تأويل المتن وبيان الوجه والمراد)
7. `al_istidlal_bi_riwaya_ukhra` (الاستدلال برواية أخرى والانتقال لمسألة المقنعة)
8. `al_istidlal_bi_zahir_al_quran` (الاستدلال بظاهر القرآن والكتاب)

Design invariant:
- Trigger phrases NEVER blindly truncate reported speech. Every non-named
  trigger requires BOTH:
  1. A preceding sentence/clause completion boundary (`.`, `؟`, `!`, `»`, `)`, or `\n`)
     with non-empty preceding report text (`>= 2` normalised characters so short
     complete answers such as `نعم.` or `لا.` before compiler commentary are
     supported), AND
  2. Meta-hadith usuli discourse grammar referring to reports as objects of legal
     or isnad analysis (`الخبر`, `الأخبار`, `الرواية`, `محمول على`, `إجماع الفرقة`,
     `لا ينافي`, `الوجه في`, `المراد بقوله`, `مرسل`, etc.).
- In *al-Kafi* (`11005`), where al-Kulayni introduces his own remarks explicitly
  (`قال الكليني` / `قال محمد بن يعقوب`), implicit usuli meta-triggers are disabled
  so spliced modern footnote glosses never truncate an Imam's sermon.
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

# Books where only explicit named compiler headers / book colophons apply
_EXPLICIT_HEADER_ONLY_BOOKS: frozenset[str] = frozenset({"11005"})

# 1. Explicit compiler self-identification headers & al-Muqni'a section quotes
_EXPLICIT_COMPILER_HEADER_RE = re.compile(
    _n(
        r"(?:(?<=[.؟!»)\n-])\s*|(?:[-–—]\s*)+)(?="
        r"(?:ثم\s+)?قال\s+(?:محمد\s+بن\s+الحسن|الشيخ(?:\s+رحمه\s+الله|\s+رضي\s+الله\s+عنه|\s+ايده\s+الله(?:\s+تعالي)?|\s*:)|"
        r"ايده\s+الله(?:\s+تعالي)?|رحمه\s+الله\s*:|"
        r"مصنف\s+هذا\s+الكتاب|مؤلف\s+هذا\s+الكتاب|الكليني|محمد\s+بن\s+يعقوب|"
        r"ابو\s+جعفر\s+بن\s+بابويه)(?=\s|:|$)|"
        r"محمد\s+بن\s+الحسن\s*(?::|قال\b)"
        r")"
    )
)

# 2. Scribal / book-division colophons appended at the end of a final chapter report
_EDITORIAL_COLOPHON_RE = re.compile(
    _n(
        r"(?<=[.؟!»)\n])\s*(?="
        r"(?:كمل\s+الجزء|تم\s+كتاب|تم\s+الجزء)\s+[^\n]{3,100}(?:من\s+كتاب|و\s*لله\s+الحمد|و\s*يتلوه)"
        r")"
    )
)

# 3. Inline usuli/fiqhi reconciliation, taqiyya haml, ijma' rejection, sanad objection,
#    tarjih, ta'wil, and transition leads after a sentence/clause boundary.
_META_COMPILER_DISCOURSE_RE = re.compile(
    _n(
        r"(?<=[.؟!»)\]\n،؛:-])\s*(?="
        # A. Explicit sanad/matn status predicates on `هذا الخبر / هذه الأخبار / هذه الرواية / هذان الخبران`
        r"(?:و|ف)?\s*اول\s+ما\s+في(?:\s+هذا|\s+هذه|ه|ها)\b|"
        r"(?:و|ف)?\s*اما\s+(?:ما\s+روي\s+من|الاخبار\s+التي\s+رويت)\b|"
        r"(?:و|ف)?\s*(?:هذا|هذه|هذان|هاتان)\s+"
        r"(?:الخبر|خبر|الاخبار|الرواية|الروايات|الروايتان|الخبران|الخبرين|الحديث)\s+"
        r"(?:ايضا\s+|كلها\s+|كله\s+|و\s*ان\s+كان\s+|و\s*الذي\s+تقدم\s+|و\s*ما\s+يجري\s+مجراهما\s+)?"
        r"(?:مرسل|مرسلة|مرسلان|مرسلتان|شاذ|شاذة|مقطوع|موقوف|ضعيف|ضعيفة|متروك|متروكة|منسوخ|منسوخة|"
        r"محمول|محمولة|محمولان|محمولتان|نحمله|نحملها|لا\s+ينافي|لا\s+تنافي|لا\s+يعارض|لا\s+يعارضان|لا\s+تعارض|"
        r"لا\s+يعمل\s+ب|لا\s+حجة\s+في|ليس\s+فيه|مخالف|مخالفة|موافق|موافقة|يحتمل|تحتمل|مختص|مختصة|"
        r"يدل|يدلان|تدل|دال|دالة|صريح|نظير|وهم\s+من|ظاهره|ورد|وردت|انما\s+ورد)\b|"
        # B. Haml (`فمحمول على...`, `وهذا محمول على...`, `وهذا نحمله على...`, `ثم لو صح ذلك كان محمولا...`)
        r"(?:و|ف)?\s*(?:هذا\s+|ذلك\s+|كل\s+ذلك\s+|فانه\s+|انه\s+|فهو\s+|وهو\s+)?(?:محمول|محمولة|محمولان|محمولتان)\s+علي\b|"
        r"(?:و|ف)?\s*(?:هذا\s+|هذه\s+)?(?:يحمل|تحمل|نحمله|نحملها)\s+(?:هذا\s+الخبر\s+|هذه\s+الرواية\s+|هذه\s+الاخبار\s+|ذلك\s+)?علي\b|"
        r"(?:و|ف)?\s*انما\s+(?:حملنا|حملناه|ورد|وردت)\s+(?:هذا|هذه|ذلك|مورد\s+التقية|للتقية|علي\s+التقية)\b|"
        r"(?:و|ف)?\s*يجوز\s+ان\s+(?:يكون|تكون)\s+(?:هذا\s+الخبر\s+|هذه\s+الاخبار\s+)?ورد(?:ت)?\s+(?:للتقية|مورد\s+التقية)\b|"
        r"ثم\s+لو\s+صح\s+(?:ذلك|هذا(?:\s+الخبر)?)\s+(?:كان\s+محمولا|لحملناه|امكن\s+حمله)\b|"
        r"(?:و|ف)?\s*(?:اذا|متي)\s+ثبت(?:ت)?\s+هذه\s+الاخبار\s+حملنا\b|"
        # C. Jam' 'urfi / non-contradiction (`فلا ينافي...`, `ولا ينافي...`, `فلا تنافي بين...`, `فليس بمناف/ينافي...`)
        r"(?:و|ف)?\s*لا\s+(?:ينافي|تنافي)(?:\s+بين|\s+ذلك|\s+هذا|\s+هذه|\s+هذين|\s+هاتين|\s+الخبر|\s+الخبرين|\s+الاخبار|\s+ما\b)|"
        r"(?:و|ف)?\s*ليس\s+(?:بمناف\b|ينافي\b|تنافي\b|بين\s+هذ(?:ا|ه|ين|اتين)\b|في\s+هذ(?:ا|ه)\s+(?:الخبر|الاخبار|الرواية)|هذا\s+الخبر\s+منافيا|بينهما\s+تناف)|"
        r"(?:و|ف)?\s*كذلك\s+(?:سائر|ساير)\s+(?:الاخبار|الروايات)\s+التي\s+وردت\b|"
        # D. Ta'wil / wajh / murad (`والوجه في...`, `فالوجه فيه...`, `فما تتضمن هذه الأخبار...`, `قلنا معنى هذا الخبر...`)
        r"(?:و|ف|لان|و\s*لان)?\s*(?:الوجه|المعني|التاويل)\s+في(?:\s+هذ(?:ا|ه|ين|اتين)|\s+ذلك|\s+تلك|\s+الجمع|\s+الرواية|\s+الخبر|ه|ها)\b|"
        r"(?:و|ف|لان|و\s*لان)?\s*(?:المراد|معني)\s+(?:بقوله|بهذا\s+الخبر|بهذه\s+الاخبار|بهذه\s+الرواية|هذا\s+الخبر|هذه\s+الاخبار|بهذه\s+الروايات)\b|"
        r"(?:و|ف|لان)?\s*(?:ما|اما\s+ما)\s+(?:تضمن|يتضمن|تتضمن|يتمضن|تضمنه|يتضمنه)(?:\s+صدر)?\s+هذ(?:ا|ه|ين|ان)\s+(?:الخبر|الخبران|الخبرين|الاخبار|الحديث|الرواية|الروايات)\b|"
        r"(?:لان|و\s*لان|اذ)\s+هذ(?:ا|ه)\s+(?:الخبر|الرواية|الاخبار)\s+(?:محمول|محمولة|مرسل|مرسلة|ورد|وردت|موافق|موافقة|شاذ|مخالف|يدل|تدل)\b|"
        r"لانه\s+ليس\s+في\s+هذ(?:ا|ه)\s+(?:الخبر|الاخبار|الرواية)\b|"
        r"(?:و|ف)?\s*يحتمل\s+(?:ايضا\s+)?(?:هذ(?:ا|ه)\s+(?:الخبر|الاخبار|الرواية)|ان\s+يكون\s+(?:المراد|هذا\s+الخبر|اراد\s+بقوله|وهم\s+الراوي))\b|"
        r"(?:و|ف)?\s*لولا\s+ان\s+المراد\s+ب(?:قوله|الاول|هذا\s+الخبر|الخبر)\b|"
        r"قوله(?:\s+عليه\s+السلام|\s+ع)?\s*:\s*[^\n]{2,120}\s+(?:محمول\s+علي|المراد\s+به|فالمراد\s+به|فالوجه\s+فيه|فانما\s+اراد\s+به|انما\s+اراد\s+به)\b|"
        r"قلنا\s*:?\s*(?:ما\s+(?:تضمن|يتضمن|تتضمن|يتمضن)|معني\s+هذا\s+الخبر|الوجه\s+في|المراد\s+ب|هذا\s+الخبر|هذه\s+الاخبار)\b|"
        r"فان\s+قيل\s*:?\s*(?:كيف|فما\s+الوجه|فان\s+رويتم|ما\s+معني|قد\s+روي)\b|"
        r"(?:و|ف)?\s*ليس\s+لاحد\s+ان\s+(?:يقول|يعترض|يحتج|يتعلق)\b|"
        # E. Ijma', tarjih, and Qur'anic zahir (`وقد أجمعت الطائفة...`, `فينبغي أن يكون العمل على...`, `ظاهر الكتاب يدل...`)
        r"(?:و|ف)?\s*(?:قد\s+)?اجمعت\s+(?:الطائفة|الفرقة|الامامية|اصحابنا)\b|"
        r"(?:و|ف)?\s*(?:ينبغي\s+ان\s+يكون\s+العمل|العمل\s+عندي|فالعمل|والعمل)\s+علي\s+(?:ما\b|الخبر|الاخبار|هذه|الاول|الثاني)|"
        r"(?:و\s*مع\s+هذا\s+)?قد\s+روي\s+الخبر\s+الاول\s+مسندا\b|"
        r"(?:و|ف)?\s*ظاهر\s+(?:الكتاب|القران)\s+(?:يدل|يشهد|يقتضي|يخالف)\b|"
        # F. Trailing compiler transition to next report
        r"(?:و|ف)?\s*(?:الذي\s+)?(?:يدل|يكشف|يوضح)\s+(?:علي|عن|عما)\s+(?:ذلك|هذا\s+التاويل|صحة\s+ما\s+ذكرناه|ما\s+ذكرناه|ما\s+بيناه|ما\s+قدمناه|ما\s+قلناه)\b|"
        r"(?:و|ف)?\s*لا\s+ينقض\s+هذا\s+التاويل\b"
        r")"
    )
)

# 4. Ultra-high-specificity multi-word usuli meta-formulas that uniquely signal
#    compiler transition even where the printed edition omitted a period before `فلا ينافي...`
_UNPUNCTUATED_USULI_FORMULA_RE = re.compile(
    _n(
        r"\s+(?="
        r"(?:ف|و)\s*لا\s+(?:ينافي|تنافي)\s+(?:بين\s+هذا\s+و\s*بين\s+|ذلك\s+)?(?:الخبر|الخبرين|الاخبار|هذا\s+الخبر|هذه\s+الاخبار|هذين\s+الخبرين)\b|"
        r"(?:ف|و)\s*هذ(?:ا\s+الخبر|ه\s+الاخبار|ه\s+الرواية)\s+(?:محمول|محمولة)\s+علي\s+(?:التقية|الاستحباب|الكراهة|الكراهية|الندب)\b|"
        r"(?:ف|و)\s*هذا\s+الخبر\s+مخالف\s+لاجماع\s+(?:الفرقة|الطائفة)\b|"
        r"(?:ف|و)\s*الوجه\s+في\s+هذ(?:ا|ه|ين)\s+(?:الخبر|الاخبار|الخبرين|الرواية)\b"
        r")"
    )
)

# Eight fine-grained scholarly discourse categories + backward-compatible umbrella tags
_TAQIYYA_CUE_RE = re.compile(
    _n(r"\b(?:[وفبكل]\s*)?(?:التقية|تقية|مورد\s+التقية|مذهب\s+قوم\s+من\s+المخالفين|فروق\s+العامة|موافق\s+للعامة|مذاهب\s+العامة)\b")
)
_IJMA_CUE_RE = re.compile(
    _n(r"\b(?:[وفبكل]\s*)?(?:اجماع|اجمعت|الفرقة\s+المحقة|الطائفة\s+المحقة|بلا\s+خلاف|لا\s+خلاف)\b")
)
_TARJIH_CUE_RE = re.compile(
    _n(r"\b(?:[وفبكل]\s*)?(?:العمل\s+علي|يكون\s+العمل|الصحيح\s+الاول|الاحوط|الاظهر|الاقوي|ترجيح|اشهر|اضبط)\b")
)
_JAM_URFI_CUE_RE = re.compile(
    _n(r"\b(?:[وفبكل]\s*)?(?:لا\s+ينافي|لا\s+تنافي|ليس\s+بمناف|ليس\s+ينافي|الجمع\s+بين|الاستحباب|الكراهة|الكراهية|الندب)\b")
)
_SANAD_CRITICISM_CUE_RE = re.compile(
    _n(
        r"\b(?:[وفبكل]\s*)?(?:مرسل|مرسلة|مرسلان|مرسلتان|مقطوع|موقوف|ضعيف|ضعيفة|لا\s+يعارض\s+به|لا\s+يعترض\s+به|"
        r"اخبار\s+الاحاد|خبر\s+واحد|شاذ|شاذة|وهم\s+الراوي|وهم\s+من|اشتبه\s+علي\s+الراوي)\b"
    )
)
_TAWIL_MATN_CUE_RE = re.compile(
    _n(r"\b(?:[وفبكل]\s*)?(?:المراد\s+ب|اراد\s+ب|الوجه\s+في|المعني\s+في|معني\s+هذا|هذا\s+التاويل|محمول\s+علي|محمولة\s+علي|يحمل\s+علي|نحمله\s+علي)\b")
)
_ISTIDLAL_RIWAYA_CUE_RE = re.compile(
    _n(r"\b(?:[وفبكل]\s*)?(?:يدل\s+علي\s+ذلك|يكشف\s+عما|يكشف\s+عن\s+هذا|ما\s+رواه|روي\s+ذلك|قال\s+الشيخ|قال\s+ايده\s+الله|بدلالة\s+ما\s+تقدم)\b")
)
_ISTIDLAL_QURAN_CUE_RE = re.compile(
    _n(r"\b(?:[وفبكل]\s*)?(?:ظاهر\s+الكتاب|ظاهر\s+القران|قوله\s+تعالي|قال\s+الله\s+تعالي|كتاب\s+الله|ظاهر\s+الاية)\b")
)
_OBJECTION_CUE_RE = re.compile(
    _n(r"\b(?:[وف]\s*)?(?:ان\s+قيل|ان\s+قال\s+قائل|من\s+اين|ليس\s+لاحد\s+ان)\b")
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
    if _TAQIYYA_CUE_RE.search(comment_norm):
        tags.append("haml_ala_taqiyya")
    if _IJMA_CUE_RE.search(comment_norm):
        tags.append("mukhalafat_al_ijma")
    if _SANAD_CRITICISM_CUE_RE.search(comment_norm):
        tags.append("itirad_ala_al_sanad")
        tags.append("chain_criticism_itirad")
    if _TARJIH_CUE_RE.search(comment_norm):
        tags.append("al_tarjih_bayna_al_akhbar")
    if _JAM_URFI_CUE_RE.search(comment_norm):
        tags.append("al_jam_al_urfi")
    if _TAWIL_MATN_CUE_RE.search(comment_norm):
        tags.append("tawil_al_matn")
    if _ISTIDLAL_QURAN_CUE_RE.search(comment_norm):
        tags.append("al_istidlal_bi_zahir_al_quran")
    if _ISTIDLAL_RIWAYA_CUE_RE.search(comment_norm):
        tags.append("al_istidlal_bi_riwaya_ukhra")
    if _OBJECTION_CUE_RE.search(comment_norm):
        tags.append("dialectical_objection_and_response")
    if any(
        t in tags
        for t in ("haml_ala_taqiyya", "al_jam_al_urfi", "tawil_al_matn")
    ):
        tags.append("reconciliation_tawjih")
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
    if len(norm_text) < 6:
        return {
            "has_inline_compiler_commentary": False,
            "transmitted_matn_raw": raw,
            "compiler_commentary_raw": None,
            "compiler_commentary": [],
        }

    best_norm_cut: int | None = None
    best_norm_comment_start: int | None = None
    best_layer_type = "kalam_al_musannif"

    patterns: list[tuple[re.Pattern[str], int, str]] = [
        (_EXPLICIT_COMPILER_HEADER_RE, 2, "kalam_al_musannif"),
        (_EDITORIAL_COLOPHON_RE, 4, "editorial_colophon"),
    ]
    if (source_book_id or "") not in _EXPLICIT_HEADER_ONLY_BOOKS:
        patterns.append((_META_COMPILER_DISCOURSE_RE, 2, "kalam_al_musannif"))
        patterns.append((_UNPUNCTUATED_USULI_FORMULA_RE, 12, "kalam_al_musannif"))

    for rx, min_prefix, ltype in patterns:
        for m in rx.finditer(norm_text):
            if m.start() < min_prefix:
                continue
            if best_norm_cut is None or m.start() < best_norm_cut:
                best_norm_cut = m.start()
                best_norm_comment_start = m.end()
                best_layer_type = ltype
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

    # Keep closing punctuation on `transmitted_matn_raw` if present
    while raw_cut < raw_comment_start and raw[raw_cut] in ".؟!»)]":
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
    if best_layer_type == "editorial_colophon":
        subkinds = ["editorial_colophon"]
        speaker = "ناسخ / تقسيم أجزاء الكتاب"
    else:
        subkinds = classify_compiler_subkind(comment_norm)
        speaker = COMPILER_SPEAKER_BY_BOOK.get(source_book_id, "مصنف الكتاب")
    trigger_words = " ".join(comment_raw.split()[:6])

    return {
        "has_inline_compiler_commentary": True,
        "transmitted_matn_raw": transmitted_raw,
        "compiler_commentary_raw": comment_raw,
        "compiler_commentary": [
            {
                "layer_type": best_layer_type,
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
