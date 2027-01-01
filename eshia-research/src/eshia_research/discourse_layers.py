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
    "11025": "الشيخ الحر العاملي (وسائل الشيعة)",
    "11015": "الميرزا النوري (مستدرك الوسائل)",
    "10565": "جامع أحاديث الشيعة (البروجردي)",
    "71660": "الفيض الكاشاني (الوافي)",
    "71860": "العلامة المجلسي (بحار الأنوار)",
}

# Books where only explicit named compiler headers / book colophons apply
_EXPLICIT_HEADER_ONLY_BOOKS: frozenset[str] = frozenset({"11005"})

# 1. Explicit compiler self-identification headers & al-Muqni'a section quotes
_EXPLICIT_COMPILER_HEADER_RE = re.compile(
    _n(
        r"(?:(?<=[.؟!»)\]\n،؛-])\s*|(?:[-–—]\s*)+)(?="
        r"(?:ثم\s+)?قال\s+(?:محمد\s+بن\s+الحسن|الشيخ(?:\s+رحمه\s+الله|\s+رضي\s+الله\s+عنه|\s+ايده\s+الله(?:\s+تعالي)?|\s*:)|"
        r"ايده\s+الله(?:\s+تعالي)?|رحمه\s+الله\s*:|"
        r"مصنف\s+هذا\s+الكتاب|مؤلف\s+هذا\s+الكتاب|الكليني|محمد\s+بن\s+يعقوب|"
        r"ابو\s+جعفر\s+بن\s+بابويه)(?=\s|:|$)|"
        r"محمد\s+بن\s+الحسن\s*(?::|قال\b)"
        r")"
    )
)

# 2. Scribal / book-division colophons & glued next-chapter headings appended at report tails
_EDITORIAL_COLOPHON_RE = re.compile(
    _n(
        r"(?<=[.؟!»)\n])\s*(?="
        r"(?:كمل\s+الجزء|تم\s+كتاب|تم\s+الجزء)\s+[^\n]{3,100}(?:من\s+كتاب|و\s*لله\s+الحمد|و\s*يتلوه)"
        r")"
    )
)
_TRAILING_CHAPTER_HEADING_RE = re.compile(
    _n(
        r"(?:(?<=[.؟!»)\]\n،؛:-])\s*|(?<=\S)\s+)(?="
        r"(?:ابواب\s+\S+(?:\s+\S+){0,4}\s+)?"
        r"(?:\(\s*\d+\s*\)|\[\s*\d+\s*\])\s*(?:باب|ابواب)\s+\S+\s+\S+"
        r")"
    )
)

# 2b. Secondary-compendium istidlal notes & explicit section commentary headers (`بيان:`, `أقول: قد...`)
_COMPENDIUM_COMMENTARY_RE = re.compile(
    _n(
        r"(?:(?<=[.؟!»)\]\n،؛:-])\s*|(?<=\S)\s+)(?="
        r"(?:و\s*)?قد\s+استدل\s+(?:"
        r"في\s+(?:الوسائل|البحار|المستدرك|الوافي|الكافي|التهذيب|الاستبصار|الفقيه|المقنعة|الحدائق|الجواهر|المختلف|المنتهي|التذكرة|المعتبر|المدارك|المسالك|الشرائع)\b|"
        r"ب(?:ه|ها|هذا|هذه)\s+(?:الشيخ|الصدوق|العلامة|المصنف|المؤلف|بعض\s+اصحابنا|في)\b"
        r")"
        r")|"
        r"(?<=[.؟!»)\]\n])\s*(?="
        r"(?:بيان|توضيح|تبيين|ايضاح)\s*:|"
        r"اقول\s*:\s*(?:قد\s+|هذا\s+|هذه\s+|الظاهر\b|المراد\b|الوجه\b|فيه\b|يعني\b|روي\b|رواه\b|تقدم\b|ياتي\b|استدل\b|لا\s+يخفي\b|يمكن\s+ان\b|يحتمل\b|المشهور\b)"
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
        r"لا\s+يعمل\s+ب|لا\s+حجة\s+في|ليس\s+فيه|لا\s+شبهة\s+في|اصح\s+مما|يقضي\s+علي|مخالف|مخالفة|موافق|موافقة|يحتمل|تحتمل|مختص|مختصة|مخصوص|مخصوصة|"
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
        r"(?:قيل\s+له\s*:?\s*)?(?:و|ف)?\s*ليس\s+(?:بمناف\b|ينافي\b|تنافي\b|بين\s+(?:هذا|هذه|هذين|هاتين)\b|في\s+(?:هذا|هذه|هذين|هذان|هاتين)\s+(?:الخبر|الخبرين|الخبران|الاخبار|الرواية|الروايتين|الروايات)|هذا\s+الخبر\s+منافيا|بينهما\s+تناف)|"
        r"(?:و|ف)?\s*كذلك\s+(?:سائر|ساير)\s+(?:الاخبار|الروايات)\s+التي\s+وردت\b|"
        # D. Ta'wil / wajh / murad (`والوجه في...`, `فالوجه فيه...`, `فما تتضمن هذه الأخبار...`, `قلنا معنى هذا الخبر...`)
        r"(?:و|ف|لان|و\s*لان)?\s*(?:الوجه|المعني|التاويل)(?:\s+(?:الاخر|الثاني|الاول))?\s+في(?:\s+(?:هذا|هذه|هذين|هاتين)|\s+ذلك|\s+تلك|\s+الجمع|\s+الرواية|\s+الروايتين|\s+الخبر|\s+الخبرين|\s+الاخبار|ه|ها)\b|"
        r"(?:و|ف|لان|و\s*لان)?\s*(?:المراد|معني)\s+(?:بقوله|بهذا\s+الخبر|بهذه\s+الاخبار|بهذه\s+الرواية|هذا\s+الخبر|هذه\s+الاخبار|بهذه\s+الروايات)\b|"
        r"(?:و|ف|لان)?\s*(?:ما|اما\s+ما)\s+(?:تضمن|يتضمن|تتضمن|يتمضن|تضمنه|يتضمنه)(?:\s+صدر)?\s+هذ(?:ا|ه|ين|ان)\s+(?:الخبر|الخبران|الخبرين|الاخبار|الحديث|الرواية|الروايات)\b|"
        r"(?:لان|و\s*لان|اذ)\s+هذ(?:ا|ه)\s+(?:الخبر|الرواية|الاخبار)\s+(?:محمول|محمولة|مرسل|مرسلة|ورد|وردت|موافق|موافقة|شاذ|مخالف|مختص|مختصة|مخصوص|مخصوصة|يدل|تدل)\b|"
        r"لانه\s+ليس\s+في\s+(?:هذا|هذه|هذين|هاتين)\s+(?:الخبر|الخبرين|الاخبار|الرواية|الروايتين)\b|"
        r"(?:و|ف)?\s*يحتمل\s+(?:ايضا\s+)?(?:هذ(?:ا|ه)\s+(?:الخبر|الاخبار|الرواية)|ان\s+يكون\s+(?:المراد|هذا\s+الخبر|اراد\s+بقوله|وهم\s+الراوي))\b|"
        r"(?:و|ف)?\s*لولا\s+ان\s+المراد\s+ب(?:قوله|الاول|هذا\s+الخبر|الخبر)\b|"
        r"قوله\b\s*:?\s*[^\n]{2,120}?\s+(?:راجع\s+الي|محمول\s+علي|المراد\s+به|فالمراد\s+به|فالوجه\s+فيه|فانما\s+اراد\s+به|انما\s+اراد\s+به)\b|"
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
        r"(?:ف|و)\s*لا\s+(?:ينافي|تنافي)\s+(?:بين\s+هذا\s+و\s*بين\s+|ذلك\s+|هذا\s+)?(?:الخبر|الخبرين|الاخبار|هذا\s+الخبر|هذه\s+الاخبار|هذين\s+الخبرين|ما\s+تقدم)\b|"
        r"(?:ف|و)?\s*(?:هذ(?:ا(?:\s+الخبر)?|ه(?:\s+الاخبار|\s+الرواية)?)\s+)?(?:محمول|محمولة)\s+علي\s+(?:التقية|الاستحباب|الكراهة|الكراهية|الندب)\b|"
        r"(?:ف|و)\s*هذا\s+الخبر\s+مخالف\s+(?:لاجماع|لظاهر|للكتاب|للسنة|لما\s+تقدم)\b|"
        r"(?:ف|و)\s*الوجه\s+في\s+هذ(?:ا|ه|ين)\s+(?:الخبر|الاخبار|الخبرين|الرواية)\b"
        r")"
    )
)

# 5. Inline transmitter / sub-compiler commentary (`kalam_al_rawi`, e.g. Ibn Sama'a,
#    al-Fadl b. Shadhan, Safwan, Abu Ahmad, al-Saduq quoted in Tahdhib) across ALL books.
_WORD_AR = r"[\u0621-\u064a\u06a9\u06cc]+"
_PATRONYM_UNIT = rf"(?:(?:عبد|ابي|ابو)\s+)?{_WORD_AR}"
_ANTHROPONYM_SPEAKER_PAT = (
    r"(?:"
    rf"ابو\s+{_WORD_AR}(?:\s+{_WORD_AR}(?:\s+(?:بن|ابن)\s+{_PATRONYM_UNIT}){{1,3}})?|"
    rf"ابن\s+(?:ابي\s+)?{_WORD_AR}|"
    rf"{_WORD_AR}\s+(?:بن|ابن)\s+{_PATRONYM_UNIT}(?:\s+(?:بن|ابن)\s+{_PATRONYM_UNIT}){{0,3}}(?:\s+ابو\s+{_WORD_AR})?|"
    r"الحسن|الفضل|صفوان|يونس|الجزري"
    r")"
)
_TRANSMITTER_COMMENTARY_RE = re.compile(
    _n(
        rf"(?:(?<=[.؟!»)\]\n،؛:-])\s*|(?<=\S)\s+)(?:\[[0-9]+\]\s*)?(?=(?:و|ف)?\s*قال\s+(?P<speaker>{_ANTHROPONYM_SPEAKER_PAT})\s*"
        r"(?::\s*|\s+)"
        r"(?:"
        r"(?:[وفب]\s*)*(?:هذا|هذه|هذان|هاتان)\s+(?:الخبر|الاخبار|الرواية|الروايات|الحديث|الكلام\s+سقط|عندي\b)|"
        r"(?:و|ف)?\s*(?:به|بها)\s+(?:ناخذ|ياخذ|نعمل|يعمل)\b|"
        r"(?:و|ف)?\s*(?:ان\s+العمل\s+علي|العمل\s+علي\s+الخبر|ليس\s+ناخذ\s+بقول|لا\s+ناخذ\s+بقول|ما\s+اعرف|لا\s+اعرف|لا\s+نعرف|و\s*انا\s+اقول|قد\s+روي\s+هذه\s+الرواية|"
        r"اخذت\s+هذا\s+الحديث\s+من\s+كتاب|التجديد\s+علي\s+المعني|يعني\s+ابن\s+ابي\s+عمير|قال\s+جميل\s*:\s*و\s*تفسير\s+ذلك)"
        r"))"
    )
)
# Match headers only. A consuming quote pattern would swallow subsequent turns.
_NESTED_RAWI_INSIDE_COMMENTARY_RE = re.compile(_n(
    rf"(?<!\w)(?:[وف]\s*)?قال\s+(?P<speaker>{_ANTHROPONYM_SPEAKER_PAT})"
    r"(?:\s+و\s*(?:كثير|قوم|جماعة)[^:.\n]{0,65})?\s*(?=:|انه\b|ان\s+العمل\s+علي)"
))
_RAWI_REVIEW_RE = re.compile(_n(
    rf"(?<!\w)(?:[وف]\s*)?قال\s+(?P<speaker>{_ANTHROPONYM_SPEAKER_PAT})\s*:?\s+"
    r"(?:هذا\s+غلط|وكان\s+\S+(?:\s+\S+){0,4}\s+يقول|ان\s+العمل\s+علي\s+الخبر)\b"
))
_RESUMPTION_RE = re.compile(_n(
    r"(?<!\w)(?:والصحيح\s+عندي|(?P<tentative>وينبغي\s+ان\s+يكون\s+العمل\s+علي\s+الاخبار))\b"
))
_APPARATUS_RE = re.compile(_n(
    r"[\[(]\s*\d+\s*[\])]\s*(?:بفتح|بضم|بكسر|اي|في\s+(?:بعض\s+)?(?:النسخ|نسخة|الاصل)|كذا\s+في)\b"
))
_CHAINED_QALA_RE = re.compile(_n(
    rf"(?:^|\s)(?P<outer>قال\s+{_ANTHROPONYM_SPEAKER_PAT})\s*[.،:؛-]?\s*$"
))
_STRANDED_SPEAKER_PREFIX_RE = re.compile(
    _n(
        rf"(?:^|[.؟!»)\]\n،؛-])\s*(?P<prefix>(?:و|ف)?\s*قال\s+(?P<speaker>{_ANTHROPONYM_SPEAKER_PAT})\s*:\s*)$"
    )
)
_EXCLUDED_RAWI_SPEAKER_RE = re.compile(
    _n(
        r"^(?:ابو\s+عبد\s+الله|ابو\s+جعفر(?:\s+بن\s+بابويه)?|ابو\s+الحسن|ابو\s+ابراهيم|ابو\s+محمد|"
        r"رسول\s+الله|امير\s+المومنين|النبي|الله|الشيخ|الكليني|محمد\s+بن\s+الحسن|محمد\s+بن\s+يعقوب|مصنف)|"
        r"\b(?:قلت|فقلت|فقال|وقال|قال|سالت|وسالت|الشاعر|الصحابة|الرجل|عليه|صلي)\b"
    )
)
_LATER_MASUM_REPLY_RE = re.compile(
    _n(
        r"\b(?:فقال|قال)\s+(?:ابو\s+عبد\s+الله|ابو\s+جعفر|ابو\s+الحسن|ابو\s+ابراهيم|رسول\s+الله|امير\s+المومنين|عليه\s+السلام|له\s+ع\b)"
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
    """Partition the original string at speaker boundaries, preserving every separator."""
    raw = matn_raw or ""
    norm, offsets = _norm_with_offsets(raw)
    compiler = COMPILER_SPEAKER_BY_BOOK.get(source_book_id, "مصنف الكتاب")
    # Normalised starts map to (layer, speaker, confidence). Only the first
    # implicit discourse cue opens commentary. Later cues can be inside a quote.
    starts: dict[int, tuple[str, str, str]] = {}
    for match in _EXPLICIT_COMPILER_HEADER_RE.finditer(norm):
        if match.start() >= 2:
            starts[match.end()] = ("kalam_al_musannif", compiler, "explicit")
    for match in _EDITORIAL_COLOPHON_RE.finditer(norm):
        if match.start() >= 4:
            starts[match.end()] = ("editorial_apparatus", "ناسخ / تقسيم أجزاء الكتاب", "explicit")
    for match in _TRAILING_CHAPTER_HEADING_RE.finditer(norm):
        if match.start() >= 12:
            starts.setdefault(match.end(), ("editorial_apparatus", "عنوان باب لاحق", "explicit"))
    for match in _APPARATUS_RE.finditer(norm):
        if match.start():
            starts[match.start()] = ("editorial_apparatus", "حاشية", "explicit")

    def add_rawi(match: re.Match[str], start: int) -> None:
        if _EXCLUDED_RAWI_SPEAKER_RE.search(match["speaker"]):
            return
        left, right = match.span("speaker")
        speaker = raw[offsets[left]:offsets[right]].strip()
        starts.setdefault(start, ("kalam_al_rawi", f"الراوي: {speaker}", "explicit"))

    for pattern in (_TRANSMITTER_COMMENTARY_RE, _RAWI_REVIEW_RE):
        for match in pattern.finditer(norm):
            start = match.end() if pattern is _TRANSMITTER_COMMENTARY_RE else match.start()
            if start < 2 or _LATER_MASUM_REPLY_RE.search(norm, start + 10):
                continue
            outer = _CHAINED_QALA_RE.search(norm[:start])
            if outer and outer.start("outer") >= 8 and not _EXCLUDED_RAWI_SPEAKER_RE.search(outer["outer"][4:]):
                start = outer.start("outer")
            add_rawi(match, start)

    if source_book_id not in _EXPLICIT_HEADER_ONLY_BOOKS:
        for pattern, minimum in (
            (_META_COMPILER_DISCOURSE_RE, 2),
            (_UNPUNCTUATED_USULI_FORMULA_RE, 12),
            (_COMPENDIUM_COMMENTARY_RE, 12),
        ):
            match = next((m for m in pattern.finditer(norm) if m.start() >= minimum), None)
            if match and match.end() < min(starts, default=len(norm)):
                prefix = _STRANDED_SPEAKER_PREFIX_RE.search(norm[:match.end()])
                if prefix and prefix.start("prefix") >= 6:
                    add_rawi(prefix, prefix.start("prefix"))
                if match.end() < min(starts, default=len(norm)):
                    conf = "explicit" if pattern is _COMPENDIUM_COMMENTARY_RE else "inferred"
                    starts[match.end()] = ("kalam_al_musannif", compiler, conf)

    first = min(starts, default=len(norm))
    apparatus = min((i for i in starts if starts[i][0] == "editorial_apparatus"), default=len(norm))
    for match in _NESTED_RAWI_INSIDE_COMMENTARY_RE.finditer(norm, first, apparatus):
        add_rawi(match, match.start())
    for match in _RESUMPTION_RE.finditer(norm, first, apparatus):
        prior = max(i for i in starts if i <= match.start())
        if starts[prior][0] == "kalam_al_rawi":
            confidence = "review_recommended" if match["tentative"] else "inferred"
            starts[match.start()] = ("kalam_al_musannif", compiler, confidence)

    boundaries = sorted(starts)
    cut = offsets[first]
    transmitted = raw[:cut]
    leaves = []
    if transmitted:
        leaves.append({"layer_type": "transmitted_matn", "start_offset": 0,
                       "end_offset": cut, "raw_slice": transmitted})
    turns = []
    for index, start in enumerate(boundaries):
        end = boundaries[index + 1] if index + 1 < len(boundaries) else len(norm)
        kind, speaker, confidence = starts[start]
        piece = raw[offsets[start]:offsets[end]]
        body = piece.strip()
        if kind == "editorial_apparatus":
            tags = [
                "editorial_colophon"
                if speaker.startswith("ناسخ")
                else ("trailing_chapter_heading" if speaker.startswith("عنوان") else "editorial_apparatus")
            ]
        else:
            tags = classify_compiler_subkind(norm[start:end])
            if kind == "kalam_al_rawi":
                tags.insert(0, "transmitter_commentary_idraj")
        turn = {
            "turn_index": index, "layer_type": kind, "speaker_ar": speaker,
            "attribution_confidence": confidence, "start_offset": offsets[start],
            "end_offset": offsets[end], "raw_slice": piece, "text_raw": body,
            "trigger_phrase": " ".join(body.split()[:6]),
            "subkinds": tags, "primary_subkind": tags[0],
        }
        leaves.append(turn)
        turns.append(turn)

    # A reference before a reconciliation (فلا ينافي الخبر) belongs to the
    # preceding quotation in the legacy transmitted text, unlike a note lead.
    clean = transmitted.strip().rstrip("،؛:- \t\r\n")
    if not re.match(_n(r"[فو]\s*لا\s+ينافي\s+الخبر\b"), norm[first:]):
        clean = re.sub(r"(?:[\[(]\s*\d+\s*[\])][\s،؛:-]*)+$", "", clean).rstrip("،؛:- \t\r\n")
    return {
        "has_inline_compiler_commentary": bool(turns),
        "transmitted_matn_raw": clean,
        "compiler_commentary_raw": raw[cut:].strip() if turns else None,
        "compiler_commentary": turns,
        "leaf_spans": leaves,
    }


def extract_transmitted_matn_norm(source_book_id: str, matn_raw: str | None) -> str:
    """Return normalised transmitted matn (excluding inline compiler commentary)."""
    seg = segment_hadith_discourse(source_book_id or "", matn_raw)
    return _n(seg["transmitted_matn_raw"])


def extract_compiler_commentary_norm(source_book_id: str, matn_raw: str | None) -> str:
    """Return normalised inline compiler commentary (empty string when none)."""
    seg = segment_hadith_discourse(source_book_id or "", matn_raw)
    return _n(seg["compiler_commentary_raw"] or "")
