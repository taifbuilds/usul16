"""Group repeats of one hadith across the books, and trace where it survives.

The late compendia quote the early books, whole or in excerpts (taqti'), so a
topic search returns one report many times over. `group_reports` puts the
repeats together under the earliest surviving witness, keeps every re-quoting
apart from the primary witnesses, and singles out the reports that survive only
in a late compendium, with the source that compendium names.

Texts are compared by their words alone, without chain, honorifics, citation
or compiler's remarks. A match is evidence of shared wording: it never says
that two reports are independent, nor that either is authentic.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from itertools import chain
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from eshia_research.corpus import STAGE2_CHAINED_SOURCE_BOOK_IDS
from eshia_research.discourse_layers import segment_hadith_discourse
from eshia_research.effective_reports import get_effective_hadith_text, is_retired_hadith
from eshia_research.fts import search_hadiths_fts, search_staged_reports_fts
from eshia_research.models import Book, Hadith, HadithSplitReview, StagedReport
from eshia_research.normalise import (
    normalise_alif,
    normalise_arabic_persian,
    normalise_kaf,
    normalise_whitespace,
    normalise_yeh,
    strip_diacritics,
)
from eshia_research.stage2_extract import COMPILER_DEATH_AH

FOUR_BOOKS = "four_books"
STAGE2_PRIMARY = "stage2_primary"
SECONDARY = "secondary_collection"
EDITORIAL = "editorial_or_supplement"

EARLY_PRIMARY = "early_primary"
UNCHAINED_MONOGRAPH = "unchained_monograph"
LATE_ORPHAN = "late_compendium_orphan"
_ORIGIN_RANK = {EARLY_PRIMARY: 0, UNCHAINED_MONOGRAPH: 1, LATE_ORPHAN: 2}

FOUR_BOOK_IDS = ("11005", "11021", "10083", "11002")
WASAIL, MUSTADRAK, JAMI, WAFI, BIHAR = "11025", "11015", "10565", "71660", "71860"
BURHAN, NUR, ITHBAT, AWALIM, AWALIM_SUPPLEMENT = "71664", "12024", "71405", "86805", "13244"

# Works whose whole method is to re-quote named earlier books. Medieval
# anthologies without chains (Makarim, Kashf al-Ghumma, 'Awali …) are not here:
# they are what the late compendia cite, and may be the only surviving source.
DERIVATIVE_COMPENDIUM_IDS = frozenset(
    {
        *(WASAIL, MUSTADRAK, JAMI, WAFI, BIHAR, BURHAN, NUR, ITHBAT, AWALIM, AWALIM_SUPPLEMENT),
        "16007",  # al-Jawahir al-Saniyya (al-Hurr al-'Amili)
        "27083",  # al-Iqaz min al-Haj'a (al-Hurr al-'Amili)
        "16028",  # Hilyat al-Abrar (al-Bahrani)
        "86666",  # Ta'wil al-Ayat al-Zahira (al-Astarabadi)
    }
)

# Approximate, and used only to put the unchained works in order. Works of
# disputed attribution (Sulaym, Fiqh al-Rida, Tafsir al-'Askari …) are left out,
# because a date would present the attribution as settled.
COLLECTION_DEATH_AH: dict[str, int] = {
    "12013": 320, "86423": 346, "71525": 350, "71542": 363, "16045": 363, "10050": 381, "15139": 381,
    "10419": 406, "11001": 413, "15269": 500, "11012": 508, "27186": 548, "71401": 550, "15047": 560,
    "15052": 573, "15056": 573, "10412": 588, "16066": 588, "15249": 598, "15253": 600, "27049": 600,
    "71659": 600, "15078": 664, "15191": 664, "15226": 664, "71423": 664, "71551": 664, "71561": 664,
    "86593": 664, "86840": 693, "15102": 802, "27046": 802, "86907": 803, "12538": 841, "27033": 841,
    "71576": 841, "11013": 904, "86666": 940, WAFI: 1091, WASAIL: 1104, "16007": 1104, "27083": 1104,
    ITHBAT: 1104, BURHAN: 1107, "16028": 1107, BIHAR: 1110, NUR: 1112, AWALIM: 1130, MUSTADRAK: 1320,
    JAMI: 1380, AWALIM_SUPPLEMENT: 1435,
}  # fmt: skip

_EDITORIAL_LAYERS = frozenset({"modern_mustadrak", "editorial_supplement", "author_commentary"})
_REPORT_LAYERS = frozenset({None, "primary_text", "embedded_letter"})


@lru_cache(maxsize=1)
def _quarantined_ids() -> frozenset[str]:
    from eshia_research.mcp.audit import quarantined_source_book_ids

    return frozenset(quarantined_source_book_ids())


def is_derivative_compendium(source_book_id: str) -> bool:
    """True for the late compendia that re-quote earlier books, false for standalone works."""
    return source_book_id in DERIVATIVE_COMPENDIUM_IDS


def classify_book_stratum(source_book_id: str, tier: str | None = None, layer: str | None = None) -> str:
    if layer in _EDITORIAL_LAYERS:
        return EDITORIAL
    if source_book_id in FOUR_BOOK_IDS:
        return FOUR_BOOKS
    chained = source_book_id in STAGE2_CHAINED_SOURCE_BOOK_IDS or tier in ("1B", "1C")
    if chained and source_book_id not in _quarantined_ids():
        # Text of a primary book that no report number or opening claims is not a witness.
        return STAGE2_PRIMARY if layer in _REPORT_LAYERS else EDITORIAL
    return SECONDARY


@dataclass
class ReportItem:
    uid: str
    source_book_id: str
    book_title_ar: str = ""
    stratum: str = SECONDARY
    compiler_death_ah: int | None = None
    volume: int | None = None
    page: int | None = None
    report_number: str | None = None
    source_url: str | None = None
    isnad_raw: str | None = None
    matn_raw: str = ""
    matn_norm: str | None = None
    chapter: str | None = None
    layer: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def is_primary(self) -> bool:
        return self.stratum in (FOUR_BOOKS, STAGE2_PRIMARY)

    @property
    def origin_class(self) -> str:
        """What this witness alone shows about where the report survives."""
        if self.is_primary:
            return EARLY_PRIMARY
        late = is_derivative_compendium(self.source_book_id) or self.layer in _EDITORIAL_LAYERS
        return LATE_ORPHAN if late else UNCHAINED_MONOGRAPH


@dataclass
class ReportGroup:
    group_id: int
    origin_class: str
    canonical_head: ReportItem
    primary_witnesses: list[ReportItem] = field(default_factory=list)
    secondary_citations: list[ReportItem] = field(default_factory=list)
    cited_sources: list[str] = field(default_factory=list)
    match_methods: list[str] = field(default_factory=list)


# --- Sources the compendia cite ----------------------------------------------


def _printed(text: str) -> str:
    """The text without vowel signs, letter for letter as long as `_letters` of it."""
    return normalise_whitespace(strip_diacritics(unicodedata.normalize("NFC", text)))


def _letters(printed: str) -> str:
    return normalise_alif(normalise_kaf(normalise_yeh(printed)))


def _re(pattern: str) -> re.Pattern[str]:
    return re.compile(_letters(pattern).replace("ئ", "[ئی]"))


_SADUQ = "صدوق|بابويه|محمد بن علي بن الحسين"
_MUFID = "مفيد|محمد بن محمد"
_TUSI = "طوسي|الشيخ|محمد بن الحسن|الحسن بن محمد|شيخ الطائفة|أبو علي"
_OF_USUL_16 = _re(
    "زيد الزراد|زيد النرسي|عاصم بن حميد|جعفر بن محمد بن شريح|محمد بن (?:ال)?مثنى|عبد الملك بن حكيم|"
    "مثنى بن الوليد|خلاد السندي|حسين بن عثمان|عبد الله بن يحيى الكاهلي|سلام بن أبي عمرة|علي بن أسباط|"
    "العلاء بن رزين|درست بن أبي منصور|ظريف بن ناصح"
)
# (title, author it needs or None, books). The first that fits a citation wins,
# so a title that several books share stands under each of its authors.
_TITLES: tuple[tuple[re.Pattern[str], re.Pattern[str] | None, tuple[str, ...]], ...] = tuple(
    (_re(rf"(?<!\w)(?:و?ال|و)?(?:{title})(?!\w)"), _re(author) if author else None, tuple(books.split()))
    for title, author, books in (
        ("كافي", None, "11005"),
        ("تهذيب|تهذيب الأحكام", None, "10083"),
        ("استبصار", None, "11002"),
        ("فقيه|يحضره الفقيه", None, "11021"),
        ("مجالس والأخبار", None, "27725"),
        ("أمالي|أماليه|مجالس|مجالسه", _MUFID, "15035"),
        ("أمالي|أماليه|مجالس|مجالسه", _SADUQ, "15033"),
        ("أمالي|أماليه|مجالس|مجالسه", _TUSI, "27725"),
        ("أمالي|غرر والدرر", "مرتضى", "15032"),
        ("علل|علل الشرائع", None, "10107"),
        ("عيون|عيون الأخبار|عيون أخبار الرضا", _SADUQ + "|أخبار|^العيون$", "14032"),
        ("خصال", None, "15339"),
        ("معاني|معاني الأخبار", None, "15257"),
        ("ثواب|ثواب الأعمال|عقاب|عقاب الأعمال", None, "15151"),
        ("توحيد", "مفضل", "71404"),
        ("توحيد", None, "15046"),
        ("كمال الدين|إكمال الدين|إكمال", None, "27045"),
        ("صفات الشيعة", None, "15197"),
        ("فضائل الشيعة|فضل الشيعة", None, "15213"),
        ("مصادقة الإخوان|إخوان", None, "15254"),
        ("فضائل (?:شهر رمضان|شعبان|رجب|الأشهر)", None, "27040"),
        ("مقنع", None, "10050"),
        ("محاسن", "^(?!.*العيون و)", "15101"),
        ("بصائر|بصائر الدرجات", "منتخب|مختصر|سعد بن عبد الله", "27046"),
        ("بصائر|بصائر الدرجات", None, "15136"),
        ("قرب الإسناد", None, "27041"),
        ("كامل|كامل الزيارات|كامل الزيارة", None, "86827"),
        ("كفاية الأثر|كفاية|نصوص", "أثر|خزاز|^الكفاية$", "16054"),
        ("مقتضب الأثر|مقتضب", None, "16063"),
        ("غيبة", "نعماني|محمد بن إبراهيم", "15220"),
        ("غيبة", _TUSI, "15084"),
        ("مصباح|مصباح المتهجد|متهجد", _TUSI + "|متهجد", "10267"),
        ("إرشاد القلوب|إرشاد", "ديلمي|قلوب", "12538"),
        ("إرشاد", None, "27035"),
        ("مزار", _MUFID, "15107"),
        ("مزار|مزار الكبير", "مشهدي|كبير", "27788"),
        ("اختصاص", None, "11001"),
        ("تفسير|تفسيره|رسالة|محكم والمتشابه", "نعماني|متشابه", "ab:13367"),
        ("تفسير|تفسيره", "عياشي", "12013"),
        ("تفسير|تفسيره", "علي بن إبراهيم|قمي", "12015"),
        ("تفسير|تفسيره", "فرات", "27170"),
        ("تفسير|تفسيره", "عسكري|تفسير الإمام", "12008"),
        ("مجمع البيان", None, "12023"),
        ("احتجاج", None, "10412"),
        ("نهج البلاغة|نهج", None, "10419"),
        ("تحف العقول|تحف", None, "15139"),
        ("مكارم|مكارم الأخلاق", None, "27049"),
        ("مشكاة|مشكاة الأنوار", None, "15253"),
        ("إعلام الورى", None, "27186"),
        ("روضة الواعظين", None, "11012"),
        ("دعائم|دعائم الإسلام", None, "71542"),
        ("شرح الأخبار", None, "16045"),
        ("جعفريات|أشعثيات", None, "71525"),
        ("فقه الرضا|فقه الرضوي|نسخ الرضوي", None, "10112"),
        ("صحيفة الرضا", None, "71546"),
        ("مصباح الشريعة", None, "15255"),
        ("عوالي|عوالي اللآلي|عوالي اللئالي|غوالي اللئالي", None, "11013"),
        ("سرائر|مستطرفات السرائر", "آخر|مستطرفات|^السرائر$|ابن إدريس|محمد بن إدريس", "15249"),
        ("غرر|غرر الحكم", None, "71401"),
        ("مناقب", "شهر ?آشوب|شهراشوب", "16066"),
        ("خرائج|خرائج والجرائح", None, "15052"),
        ("قصص الأنبياء|قصص", None, "27025"),
        ("دعوات|دعواته", "راوندي", "15056"),
        ("نوادر|نوادره", "راوندي", "ab:4860"),
        ("نوادر|نوادره", "محمد بن عيسى|أحمد بن عيسى|^نوادر أحمد بن محمد$", "15126"),
        ("حسين بن سعيد أو النوادر|حسين بن سعيد", None, "10414 15126"),
        ("زهد", None, "10414"),
        ("كتاب المؤمن|مؤمن", "كتاب المؤمن|حسين بن سعيد|^المؤمن$", "27013"),
        ("تمحيص", None, "27036"),
        ("مسائل علي بن جعفر|كتابه|كتاب", "^و?علي بن جعفر|مسائل", "27047"),
        ("إمامة والتبصرة", None, "70349"),
        ("دلائل الإمامة", None, "15165"),
        ("بشارة المصطفى", None, "27197"),
        ("كتاب سليم|سليم بن قيس", None, "15224"),
        ("ثاقب في المناقب|ثاقب", None, "15047"),
        ("إثبات الوصية", None, "86423"),
        ("هداية|هداية الكبرى", "حضيني|خصيبي|كبرى", "ab:2975"),
        ("تأويل الآيات(?: الظاهرة)?", None, "86666"),
        ("كشف الغمة", None, "86840"),
        ("طرائف", None, "15078"),
        ("سعد السعود", None, "15191"),
        ("كشف المحجة", None, "15226"),
        ("فلاح السائل", None, "71551"),
        ("مهج الدعوات", None, "71561"),
        ("إقبال|إقبال الأعمال", None, "71423"),
        ("ملاحم|ملاحم والفتن", None, "86593"),
        ("عدة الداعي", None, "71576"),
        ("أعلام الدين", None, "27033"),
        ("جامع الأخبار", None, "71659"),
        ("نزهة الناظر", None, "15269"),
        ("محتضر", None, "15102"),
        ("غارات", None, "ab:2820"),
        ("صفين", None, "ab:6590"),
        ("تنزيل والتحريف|قراءات", "سياري|تحريف", "sayyari:qiraat"),
        ("مستدرك", "^(?!.*عوالم)", MUSTADRAK),
        ("وسائل", None, WASAIL),
        ("بحار|بحار الأنوار", None, BIHAR),
        ("وافي", None, WAFI),
    )
)
# The compiler's letters. Al-Majlisi's «ك» is Kamal al-Din; in Jami' it is the Mustadrak.
_BIHAR_SIGLA = {
    _letters(siglum): book.replace("_", " ")
    for siglum, book in (pair.split("=") for pair in (
        "ب=27041 بشا=27197 تم=71551 ثو=15151 ج=10412 جا=15035 جع=71659 ختص=11001 خص=27046 سر=15249 سن=15101 "
        "شا=27035 شى=12013 ص=27025 صا=11002 صح=71546 ضا=10112 ضه=11012 ع=10107 عا=71542 عدة=71576 عم=27186 "
        "غط=15084 غو=11013 غر=71401 ف=15139 فر=27170 فس=12015 قب=16066 قل=71423 ك=27045 كا=11005 كشف=86840 "
        "كنز=86666 ل=15339 لى=15033 م=12008 ما=27725 محص=27036 مص=15255 مصبا=10267 مع=15257 مكا=27049 "
        "مل=86827 مهج=71561 ن=14032 نص=16054 نهج=10419 نى=15220 يب=10083 يج=15052 يد=15046 ير=15136 يف=15078 "
        "ين=10414 يه=11021 كش=رجال_الكشي جش=رجال_النجاشي طب=طب_الأئمة مد=العمدة شف=كشف_اليقين د=العدد_القوية "
        "حة=فرحة_الغري كف=مصباح_الكفعمي لد=البلد_الأمين يل=الفضائل فض=الروضة نبه=تنبيه_الخاطر هد=الهداية"
    ).split())
}
_JAMI_SIGLA = {
    _letters(key): book
    for key, book in {"كا": "11005", "يب": "10083", "صا": "11002", "فقيه": "11021", "ك": MUSTADRAK, "ئل": WASAIL}.items()
}
# An author named alone stands for the work the compendium means by him.
_AUTHORS: tuple[tuple[re.Pattern[str], tuple[str, ...], frozenset[str]], ...] = tuple(
    (_re(rf"^(?:و?(?:رواه|قال) )?(?:{name})(?!\w)"), tuple(books.split()), frozenset(where))
    for name, books, where in (
        ("محمد بن يعقوب|الكليني|ثقة الإسلام", "11005", (WASAIL, MUSTADRAK, BURHAN, ITHBAT)),
        ("محمد بن الحسن الصفار", "15136", (WASAIL, MUSTADRAK, BURHAN, ITHBAT)),
        ("محمد بن الحسن(?: الطوسي)?(?: ب[اإ]سناده|$)", "10083 11002", (WASAIL,)),
        ("الشيخ|الشيخ الطوسي", "10083 11002", (WASAIL, BURHAN)),
        ("محمد بن علي بن الحسين|الصدوق", "11021", (WASAIL,)),
        ("العياشي|محمد بن مسعود", "12013", (WASAIL, MUSTADRAK, BURHAN)),
        ("علي بن إبراهيم", "12015", (BURHAN,)),
        ("الطبرسي|أبو علي الطبرسي", "12023", (BURHAN,)),
        ("ابن شهر ?آشوب", "16066", (BURHAN, MUSTADRAK)),
        ("شرف الدين النجفي", "86666", (BURHAN,)),
        ("محمد بن إبراهيم النعماني", "15220", (BURHAN, ITHBAT)),
        ("أحمد بن (?:محمد بن خالد|أبي ?عبد ?الله)(?: البرقي)?", "15101", (WASAIL, BURHAN)),
        ("عبد ?الله بن جعفر الحميري", "27041", (WASAIL, BURHAN)),
        ("سليم بن قيس", "15224", (BURHAN,)),
    )
)
_AUTHOR_STYLE = frozenset({WASAIL, MUSTADRAK, BURHAN, ITHBAT})
_COLON_STYLE = frozenset({BIHAR, AWALIM, AWALIM_SUPPLEMENT})
_WAFI_CITATION = _re(
    r"(?<!\w)((?:(?:الكافي|التهذيب|الفقيه|الاستبصار)[\W_]+)+)(?:[\d٠-٩]+\s*[/:][\s\d٠-٩/]*(?:رقم\s*[\d٠-٩]+)?|عن(?!\w))"
)
_JAMI_CITATION = _re(
    r"(?<!\w)((?:[^\W\d_]+\s+){0,3}?[^\W\d_]+(?:\s*\([^()\d]{1,16}\))?)\s+(?:ج\s*\d+\s*)?(?:ص\s*)?(?:\d+|(?<=\d\s))(?:\s*ج\s*\d+)?\s*(?:\([^()]{1,12}\)\s*)?-"
)
_HEAD_END = _re(
    r":|\s-|ـ|[،,]\s*عن\s|[\s،,](?:عن|ب[اإ]سناده|ب[اإ]سنادهم|قال|قالا|روى|روي|أنه|حدثنا|حدثني|أخبرنا|أخبرني|نقلا|مرسلا|في قوله|في قول)(?!\w)"
)
# Openings that carry on from the entry before, or are no citation at all.
_NOT_TITLE = _re(
    r"^(?:و?\s?(?:عنه|عنهم|عنهما|منه|فيه|منها|منهم|بهذا|به|بالإسناد|ب[اإ]سناده|عن|من|أما|كان|لما|هو|في رواية|في حديث|في خبر)"
    r"|و?\s?قال|و?\s?قوله?|معنى|أي|فقالا|فظاهر|والأول|والثان[يى]|آخره|حديث|خبر|رواية|فيها|فمنها|غيره|و?\s?روي|و?\s?روى|و?\s?قيل|أقول|بيان|إيضاح|توضيح|تفسير$|تبيين|تذنيب|ثم|يا|إلى|الأخبار|الأئمة|"
    r"الصحابة|استدراك|الكتب|الآيات|الجواد|باب|\W*$|رواه السيد|ومثله|حدثنا|أخبرنا|سمعت|سألت|إن|أن)(?!\w)"
)
_IN_BOOK = _re(r"(?<!\w)(?:و\s?)?في\s*(?:(?:كتاب|رسالة)\s+)?(?:\(\s*([^()]{2,45}?)\s*\)|(\S.{1,45}))")
_ALSO_RELATED = _re(r"(?<!\w)و\s?(?:رواه|رواها|رواهما)\s+((?:\S+\s){0,5}?\S+?(?:\s+في\s*(?:كتاب\s*)?\(\s*[^()]{2,40}\s*\)|(?=\s*(?:عن|ب[اإ]سناده|مرسلا|\.|،|$))))")
_NUR_TITLE = _re(r"^(?:في\s?من|في|من)\s+(?:كتاب\s+)?(.{3,70})")
_HIS_BOOK = _re(r"(?<!\w)(?:أصله|كتابه|نوادره|تفسيره|أماليه|مجالسه|رسالته|رجاله|مشيخته)(?!\w)")
_LABEL_HONORIFIC = re.compile(r"\(?\s*(?:عليه(?:م|ما|ا)?\s+السلام|رحمه الله|صل[يى] الله عليه و ?آله)\s*\)?")
_LEAD = re.compile(r"^(?:[\W\d_]+|\d+\s*\(\d+\)\s*)+")
_TITLE_WORDS = 7


def _titles_in(phrase: str, author: str = "") -> list[str]:
    """Books a citation names; `author` is whatever stands beside the title."""
    phrase = _letters(phrase).strip()
    for title, needs, books in _TITLES:
        if title.search(phrase) and (needs is None or needs.search(phrase) or needs.search(author)):
            return list(books)
    return []


def _label(printed: str) -> str:
    """A title we do not hold, as printed; empty if the words are no title."""
    words = re.sub(r"[^\w\s]", " ", _LABEL_HONORIFIC.sub(" ", printed)).split()
    if words and words[0] in ("و", "في"):
        words = words[1:]
    label = " ".join(words)
    bad = _NOT_TITLE.search(_letters(label)) or "الله عل" in label or len(label) < 3
    return "" if bad or len(words) > _TITLE_WORDS else label


def _author_work(printed: str, source_book_id: str | None, *, whole: bool = True) -> list[str]:
    """«الصدوق في (الخصال)», «محمد بن يعقوب». `whole`: `printed` ends where the title does."""
    letters = _letters(printed)
    inside = _IN_BOOK.search(letters)
    if inside:
        title = inside[1] or inside[2]
        author = letters[: inside.start()]
        found: list[str] = []
        for part in re.split(r"[،,]", title):
            found += _titles_in(part, author)
        if _OF_USUL_16.search(letters):
            found.append("86022")
        elif found:
            return found
        start = inside.start(1 if inside[1] else 2)
        name = printed[start : start + len(title)]
        if _HIS_BOOK.search(title):
            name = printed
        elif not inside[1]:
            if source_book_id in (WASAIL, BURHAN) or not (whole or source_book_id == JAMI):
                return found  # these put every title in brackets
            if not whole:
                name = " ".join(name.split()[:3])
        return [*found, *filter(None, [_label(name)])]
    if source_book_id is None or source_book_id in _AUTHOR_STYLE:
        for pattern, books, where in _AUTHORS:
            if pattern.search(letters) and (source_book_id is None or source_book_id in where):
                return list(books)
    return []


def _named_title(printed: str) -> list[str]:
    """A citation that is a title and nothing else, held or not."""
    letters = _letters(printed)
    if _NOT_TITLE.search(letters.strip()):
        return []
    found = _titles_in(printed)
    if _OF_USUL_16.search(letters):
        found.append("86022")
    elif found:
        return found
    return [*found, *filter(None, [_label(printed)])]


def _sources_before_colon(head: str) -> list[str]:
    """«الكافي:», «ع ، ن :», «الفقيه والمقنعة والتهذيب:»."""
    found: list[str] = []
    for part in re.split(r"[،,]", head):
        words = re.sub(r"[\W\d]+", " ", _letters(part)).split()
        if words and all(word in _BIHAR_SIGLA for word in words):
            found += [_BIHAR_SIGLA[word] for word in words]
        else:
            joined = [book for piece in re.split(r"\s*(?<!\w)و\s?(?=ال)", part) for book in _titles_in(piece)]
            found += joined or _named_title(part)
    return found


def _head(printed: str) -> tuple[str, bool]:
    """The opening of an entry up to its chain or text, and whether a colon ends it."""
    end = _HEAD_END.search(_letters(printed))
    return (printed[: end.start()], end[0] == ":") if end else (printed[:70], False)


def extract_cited_sources(
    isnad_raw: str | None, matn_raw: str, source_book_id: str | None = None
) -> list[str]:
    """The books an entry says it is taken from, in the order they are cited.

    A book we hold is given by its `source_book_id`, any other by its printed
    name. Where a citation leaves the book open, as «الشيخ بإسناده» does between
    the Tahdhib and the Istibsar, both are given. An entry that only carries on
    from the one before («وعنه», «ومنه») names no book, so it gives none.
    """
    if source_book_id is not None and not is_derivative_compendium(source_book_id):
        return []
    printed = _printed(f"{isnad_raw or ''} {matn_raw}")
    lead = _LEAD.match(printed)
    body = printed[lead.end() :] if lead else printed
    letters = _letters(body)
    found: list[str] = []
    if source_book_id in (None, WAFI):
        for cited in _WAFI_CITATION.finditer(letters[:400]):
            for word in cited[1].split():
                found += _titles_in(word)
    if source_book_id in (None, JAMI):
        for cited in _JAMI_CITATION.finditer(letters):
            siglum = next((_JAMI_SIGLA[word] for word in reversed(cited[1].split()[-2:]) if word in _JAMI_SIGLA), None)
            if siglum:  # the chain can run straight into it: «… عن يب 234 -»
                found.append(siglum)
            elif books := _titles_in(re.split(r"(?:^|\s)(?:عن|قال|مثله|نحوه|انه)\s", cited[1])[-1]):
                found += books
            elif cited.start() == 0:
                found += filter(None, [_label(body[: cited.end(1)])])
            if found[-1:] == [MUSTADRAK]:  # which itself names the book it quotes
                found += _author_work(_head(body[cited.end() :].lstrip())[0], JAMI, whole=False)
    if not found and source_book_id != JAMI:
        head, colon = _head(body)
        title = _NUR_TITLE.match(_letters(head)) if source_book_id in (None, NUR) else None
        if title:
            unheld = _label(" ".join(head.split()[:5])) if source_book_id == NUR and "کتاب" in title[0] else ""
            found = _titles_in(title[1]) or list(filter(None, [unheld]))
        if not found and colon and (source_book_id is None or source_book_id in _COLON_STYLE):
            found = _sources_before_colon(head)
        if not found and (source_book_id is None or source_book_id in _AUTHOR_STYLE):
            # «محمد بن الحسن بإسناده» is al-Tusi, «محمد بن الحسن الصفار» is not.
            opening = body[: len(head) + 12] if _letters(head).strip() == "محمد بن الحسن" else head
            found = _author_work(re.sub(r"^و\s?(?=في\s)", "", opening), source_book_id, whole=colon)
            if not found and colon and source_book_id != WASAIL:
                found = _named_title(head)
    if source_book_id in (None, WASAIL, BURHAN, ITHBAT):
        for also in _ALSO_RELATED.finditer(letters):
            found += _author_work(body[also.start(1) : also.end(1)], source_book_id)
    return list(dict.fromkeys(found))


# --- The words of the report alone ---------------------------------------------

_BREAK = "|"  # stands where something was taken out, so that no phrase is read across it
_HONORIFIC = _re(
    r"(?<!\w)(?:صلى الله علي(?:ه|هما|هم)(?:\s*و\s?(?:على\s)?آله)?(?:\s*و\s?سلم)?|"
    r"(?:صلوات الله(?: و\s?سلامه)? )?علي(?:ه|ها|هما|هم)(?: (?:الصلاة و\s?)?السلام|(?<=الله عليه)|(?<=الله عليهم))|"
    r"صلوات الله عليه(?:م|ما|ا)?(?: و\s?آله)?|عز و\s?جل|عزوجل|(?<=الله )تعالى|تبارك و\s?تعالى|جل جلاله|سبحانه و\s?تعالى|"
    r"رضي الله عن(?:ه|هما|ها|هم)|رحمه الله|رحمة الله عليه|قدس سره|جعلت فداك|"
    r"ع|ص|ره|رض|رضي|صلعم)(?!\w)"
)
_VARIANT = _re(r"\([^()]{0,40}[-ـ]\s*[^()\d]{1,14}\)")  # «(أوسع - صا)»: another edition's reading
_NUMBER = re.compile(r"\d+")
_NAME_IN_NOTE = "الشيخ|الصدوق|الكليني|البرقي|المفيد|الطبرسي|الحميري|العياشي|ابن|أبو|أحمد|محمد|علي|الحسين|الحسن|جعفر|عبد ?الله|السيد|في|عن|أيضا|بإسناد|باسناد|صاحب|جماعة"
_STARTS_NOTE = (
    rf"(?:و\s?(?:رواه|رواها|رواهما|رووه|أورده|أخرجه)\s+(?:{_NAME_IN_NOTE})"
    r"|(?:بيان|إيضاح|توضيح|تبيين|أقول|تنوير|تذييل)\s*:|و\s?(?:تقدم|يأتي) (?:ما يدل|في|ما)"
    r"|(?:قال|أقول)\s*:?\s*(?:الشيخ|الصدوق|الكليني|مؤلف هذا الكتاب|مصنف هذا الكتاب|المجلسي)|فهذا (?:حديث|الخبر|خبر))"
)
_TAIL = _re(
    rf"(?:\n|[.؟!»\]|]\s*){_STARTS_NOTE}"
    r"|\n[\s|\d(-]*(?:باب|أبواب)\s"  # the next chapter's heading
    r"|\n\s*(?:[^\W\d_]+\s+){0,2}[^\W\d_]+\s+(?:ج\s*\d+\s*)?\d+(?:\s*ج\s*\d+)?\s*-\s"  # Jami': «ك 405 ج 2 - …»
    r"|\s(?:حمله الشيخ|قال الشيخ (?:قده|ره|رحمه|قدس)|و\s?(?:تقدم|يأتي) في (?:أحاديث|رواية|باب|الباب|غير واحد))"
    r"|(?:إلى آخر|و\s?ذكر|و\s?ذكر باقي)\s+(?:الحديث|الخبر)\b[^\n]{0,60}$"
    r"|\n[^:\n]{3,45}:[^\n]{3,400}\(?(?:مثله|نحوه)\)?"  # 'Awalim: «غيبة الطوسي: … (مثله)»
)
_TOLD = _re(r"(?<!\w)(?:قال|قالا|انه|أن|يقول|مثله|نحوه|سئل|سألت|سألته|قلت)(?!\w)(?!\s*(?:حدثن|أخبرن|عن\s))")
_WORD = re.compile(r"[^\W\d_]+|\|")
_LINKS = frozenset(_letters("وحدثنا وحدثني وأخبرنا وأخبرني عن حدثنا حدثني حدثه حدثهم أخبرنا أخبرني أخبره أنبأنا أنبأني روى روي رواه بإسناده باسناده بالإسناد وعن").split())
_TELLS = frozenset(_letters("وحدثنا وحدثني وأخبرنا وأخبرني حدثنا حدثني أخبرنا أخبرني أنبأنا أنبأني روى روي حدثهم أخبره حدثه").split())
_SAID = frozenset(_letters("قال قالا قالوا وقال فقال يقول أنه انه يذكر رفعه").split())
_ASKED = frozenset(
    _letters(
        "سألت سألته سألنا سألناه سألتهما سئل سئلت سأله وسألته وسئل قلت وقلت فقلت قلنا سمعت سمعته كتبت كتب دخلت كنت كنا رأيت أتيت"
    ).split()
)
_IMAM = frozenset(
    _letters(
        "أبو أبا أبي لأبي عبد الله عبدالله لأبيعبدالله جعفر الحسن الحسين الرضا الصادق الباقر الكاظم أمير المؤمنين علي بن محمد موسى رسول "
        "النبي العالم الصالح العبد الأول الثاني الثالث الماضي طالب إبراهيم له لهما"
    ).split()
)
_END_WORDS = frozenset(_letters("الحديث الخبر مثله نحوه").split())
_CHAIN_NAME = 14  # words: a longer stretch without a link or a father's name is no longer a chain


def _after_chain(words: list[str]) -> int:
    """Where the report itself begins."""
    link = name = -1
    for at, word in enumerate(words):
        ahead = [w for w in words[at + 1 : at + 4] if w != _BREAK]
        if word in _ASKED and (link >= 0 or at < 2):
            return at
        if word in _SAID and (link >= 0 or at < 2) and not (ahead and (ahead[0] in _TELLS or ahead[0] in ("عن",))):
            return at
        if word == "فی" and link >= 0 and ahead and ahead[0] in _SAID | {"قول", "قوله"}:
            return at
        if word in _LINKS:
            link = name = at
        elif word in ("بن", "ابن"):
            name = at
        elif at - max(name, 0) > _CHAIN_NAME:
            break
    if link < 0:
        return 0
    for at in range(link + 1, min(link + 10, len(words))):
        if words[at] == _BREAK or words[at] in ("ان", "انه"):
            return at
    return link + 1


def _after_speech(words: list[str], at: int) -> int:
    """Past «قال: سألت أبا عبد الله عن»."""
    speech = asked = False
    while at < len(words):
        word = words[at]
        if word == _BREAK:
            pass
        elif word in _ASKED or word in _SAID:
            speech, asked = True, word in _ASKED
            at += 1
            continue
        elif speech and word in _IMAM:
            at += 1
            continue
        elif asked and word == "عن":
            return at + 1
        else:
            return at
        speech = False
        at += 1
    return at


def _without_jami_citations(text: str) -> str:
    """Citations stand before the chain and inside it; once the report is told, the next one opens a parallel."""
    out, at = "", 0
    for cited in _JAMI_CITATION.finditer(text):
        if _TOLD.search(text, 0, cited.start(1) + len(cited[1].rpartition(" ")[0])):
            return out + text[at : cited.start()]
        words = cited[1].split()
        kept = " ".join(words[:-1]) if words[-1] in _JAMI_SIGLA else ""
        out += f"{text[at : cited.start()]} {kept} {_BREAK} عن "
        at = cited.end()
    return out + text[at:]


def _core_words(isnad_raw: str | None, matn_raw: str, source_book_id: str | None) -> list[str]:
    head = normalise_arabic_persian(isnad_raw or "")
    matn = normalise_arabic_persian(matn_raw.strip().replace("\n", " ¶ ")).replace(" ¶ ", "\n")
    text = f"{head} {matn}".strip()
    lead = _LEAD.match(text)
    text = text[lead.end() :] if lead else text
    if source_book_id == JAMI:
        text = _without_jami_citations(text)
    elif source_book_id == WAFI:
        text = _WAFI_CITATION.sub(f" {_BREAK} عن ", text[:400]) + text[400:]
    elif is_derivative_compendium(source_book_id or ""):
        printed, colon = _head(text)
        if colon and extract_cited_sources(None, text[: len(printed) + 1], source_book_id):
            text = text[len(printed) + 1 :]
    text = _HONORIFIC.sub(f" {_BREAK} ", _VARIANT.sub(" ", text))
    note = _TAIL.search(text, min(len(head) + 25, len(text)))
    if note:
        text = text[: note.start() + 1]
    text = _NUMBER.sub(f" {_BREAK} ", text)
    words = _WORD.findall(text)
    core = words[_after_speech(words, _after_chain(words)) :]
    refers_back = False
    while core and (core[-1] == _BREAK or core[-1] in _END_WORDS):
        refers_back |= core.pop() != _BREAK
    # «… عن أبي عبد الله مثله» has no text of its own.
    return core if refers_back or any(word != _BREAK for word in core) else [w for w in words if w != _BREAK]


def core_matn_for_matching(isnad_raw: str | None, matn_raw: str, source_book_id: str | None = None) -> str:
    """The statement itself, normalised: no citation, chain, honorific, «he said» or remark.

    Empty for an entry that only says «مثله», the same as the one before.
    """
    return " ".join(word for word in _core_words(isnad_raw, matn_raw, source_book_id) if word != _BREAK)


# --- Comparing ---------------------------------------------------------------------

_FOLD = str.maketrans({"ة": "ه", "ؤ": "و", "ئ": "ی", "ء": None})
# Said around any statement, or in answer to any question.
_COMMON = frozenset(
    word.translate(_FOLD)
    for word in _letters(
        "من في ما لا إلى على أن إن إنه أنه هو هي هم ذلك هذا هذه تلك الذي التي الذين ثم أو إذا إذ لم لن قد كان كانت يكون "
        "تكون بل حتى كل كما لو ليس عليه عليها عليهم فيه فيها به بها له لها لهم لك منه منها عنه عنها بن ابن أبي أبو أبا "
        "عبد الله رسول النبي غير بعد قبل عند مع بين أي أما فلا ولا وما وإن فإن وهو وهي وكان فهو يا أنا أنت نحن نعم بأس "
        "يجوز ينبغي شيء رجل الرجل المرأة امرأة الناس أحد وقد فإذا وإذا كذلك مثل ذاك يفعل فعل شاء أحب إلي يصلح تصلح واجب تجب تجوز حلال "
        "حرام صحيح جائز مكروه يعيد تعيد يقضي تقضي عن قال"
    ).split()
)
_DROPPED = frozenset(word.translate(_FOLD) for word in (*_SAID, "قلت", "فقلت", "له", _BREAK))
_SAME = 0.45  # shared share of all the words of two whole texts
_WITHIN = 0.7  # share of the shorter text found in the longer
_WITHIN_LONG = 0.55  # enough in a text of this many shingles: one word changed spoils three
_LONG = 9
_WHOLE = 0.5  # shorter/longer: below it the shorter is an excerpt
_MIN_SHINGLES = 5  # below it every word of an excerpt must be found
_MIN_TELLING = 4  # words of its own an excerpt needs, so that «لا بأس به» never matches
_MIN_TELLING_EXACT = 3  # enough where the two agree word for word
_MIN_WORDS_WHOLE = 5
_BRIEF = 30  # words: up to here a word or two can turn one ruling into another
_NOT = frozenset(word.translate(_FOLD) for word in _letters("لا ولا فلا لم ولم فلم لن ليس وليس فليس").split())
_RULING = _NOT | frozenset(
    word.translate(_FOLD)
    for word in _letters("نعم بلى بأس يجوز يصلح ينبغي يكره مكروه حرام حلال جائز واجب يعيد يجزيه يجزئه").split()
)
_HUBS = 60  # texts a phrase links to: enough to join them, without comparing each pair


def _shingles(words: Sequence[str]) -> frozenset[int]:
    """Every three words running, as numbers: they are only counted and compared."""
    return frozenset(map(hash, zip(words, words[1:], words[2:], strict=False)))


@dataclass(frozen=True)
class _Text:
    words: tuple[str, ...]
    shingles: frozenset[int]
    telling: frozenset[str]

    @classmethod
    def of(cls, item: ReportItem) -> _Text:
        words = " ".join(_core_words(item.isnad_raw, item.matn_raw, item.source_book_id)).translate(_FOLD)
        # Some editions print «و ما» / «أ يجزئه» / «لا بد» / «أولا يجب», others «وما» / «أيجزيه» / «لابد» / «أو لا يجب».
        words = re.sub(r"(?<!\S)([وف]?لا)\s+بد(?!\w)", r"\1بد", words)
        words = re.sub(r"(?<!\S)اولا(?=\s+[يتنأ]\w{2,})", "او لا", words)
        words = [word for word in re.sub(r"(?<!\S)([وا]) (?=\w)", r"\1", words).split() if word not in _DROPPED]
        shingles = _shingles(words) or frozenset({hash(tuple(words))} if words else ())
        return cls(tuple(words), shingles, frozenset(w for w in words if len(w) > 2 and w not in _COMMON))


def _polarity(words: Sequence[str]) -> set[tuple[str, bool]]:
    """Each word, and whether it is denied."""
    return {(word, before in _NOT) for before, word in zip(("", *words), words, strict=False) if word not in _NOT}


def _says_the_same(short: _Text, long: _Text) -> bool:
    """Whether a brief text also ends alike and denies the same things.

    Two reports can share a question, or the verse they explain, and differ
    only in the answer.
    """
    words, other = short.words, long.words
    if len(words) > _BRIEF:
        return True
    known = set(other)
    if {pair for pair in _polarity(words) if pair[0] in known} - _polarity(other):
        return False
    last = next((at for at in range(len(words) - 3, -1, -1) if hash(words[at : at + 3]) in long.shingles), None)
    if last is None:
        return False
    if last == len(words) - 3:
        return True
    pos_ruling_vocab = _RULING - _NOT
    ruling_pos = pos_ruling_vocab & set(words[last:])
    ruling_neg = bool(_NOT & set(words[last:]))
    for at in range(len(other) - 2):
        if other[at : at + 3] == words[last : last + 3]:
            answer = other[at : at + len(words) - last]
            if (
                ruling_neg == bool(_NOT & set(answer))
                and ruling_pos == (pos_ruling_vocab & set(answer))
                and len(set(words[-3:]) & {*answer, *other[at : at + 8]}) >= 2
            ):
                return True
    return False


def _compare(a: _Text, b: _Text) -> str | None:
    """How two texts repeat each other, or None. The longer of the two may stand first or second."""
    if a.words == b.words:
        return "exact_core" if len(a.telling) >= _MIN_TELLING_EXACT else None
    short, long = sorted((a, b), key=lambda text: len(text.shingles))
    shared = len(short.shingles & long.shingles)
    if not shared:
        return None
    within = shared / len(short.shingles)
    whole = within == 1 and len(short.words) >= _MIN_WORDS_WHOLE
    if len(short.telling & long.telling) < (_MIN_TELLING_EXACT if whole else _MIN_TELLING):
        return None
    if shared < _SAME * len(short.shingles):
        # Short statement (5-18 words) where 1-2 single-letter verb/noun inflections (e.g. أتنقض/أينقض)
        # break 3-gram shingles despite >=88% character identity, >=4 shared telling words, and identical polarity/ruling.
        if (
            len(short.words) >= _MIN_WORDS_WHOLE
            and len(long.words) <= 20
            and len(short.words) / max(1, len(long.words)) >= 0.8
            and _says_the_same(short, long)
        ):
            from difflib import SequenceMatcher

            if SequenceMatcher(None, " ".join(short.words), " ".join(long.words)).ratio() >= 0.88:
                return "near_match"
        return None
    if not _says_the_same(short, long):
        return None
    if shared / (len(short.shingles) + len(long.shingles) - shared) >= _SAME:
        return "near_match"
    size = len(short.shingles)
    if within < (_WITHIN_LONG if size >= _LONG else _WITHIN if size >= _MIN_SHINGLES else 1):
        return None
    return "near_match" if len(short.shingles) / len(long.shingles) >= _WHOLE else "excerpt"


def _opens_with(long: _Text, short: _Text) -> bool:
    """Whether `long` is `short` with something after it: a remark, or a parallel run on."""
    opening = _shingles(long.words[: len(short.words)])
    return len(short.shingles) >= _MIN_SHINGLES and len(opening & short.shingles) >= _WITHIN * len(opening)


class _Clusters:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))
        self.methods: dict[int, set[str]] = defaultdict(set)

    def root(self, at: int) -> int:
        while self.parent[at] != at:
            self.parent[at] = self.parent[self.parent[at]]
            at = self.parent[at]
        return at

    def join(self, child: int, parent: int, method: str) -> None:
        child, parent = self.root(child), self.root(parent)
        if child != parent:
            self.parent[child] = parent
            self.methods[parent] |= self.methods.pop(child, set())
        self.methods[parent].add(method)


def _cluster(items: Sequence[ReportItem], texts: Sequence[_Text], cited: Sequence[list[str]]) -> _Clusters:
    clusters = _Clusters(len(items))
    # Primary and longer texts first: they are what the others are joined to.
    order = sorted(range(len(items)), key=lambda i: (not items[i].is_primary, -len(texts[i].words), items[i].uid))
    seen: set[int] = set()
    repeated: set[int] = set()
    for text in set(texts):
        repeated |= seen & text.shingles
        seen |= text.shingles
    first: dict[tuple[str, ...], int] = {}
    postings: dict[int, list[int]] = defaultdict(list)
    excerpts: list[tuple[int, int]] = []
    for at in order:
        text = texts[at]
        if text.words in first:
            if len(text.telling) >= _MIN_TELLING_EXACT:
                clusters.join(at, first[text.words], "exact_core")
            continue
        first[text.words] = at
        hubs = [postings[shingle] for shingle in text.shingles & repeated]
        shared = Counter(chain.from_iterable(hubs))
        for hub in hubs:
            if len(hub) < _HUBS:
                hub.append(at)
        near = (
            i
            for i, n in shared.items()
            if n >= _SAME * min(len(text.shingles), len(texts[i].shingles))
            or (n >= 1 and max(len(text.words), len(texts[i].words)) <= 20)
        )
        for other in sorted(near):
            method = _compare(text, texts[other])
            if method == "excerpt":
                excerpts.append((at, other) if len(text.words) < len(texts[other].words) else (other, at))
            elif method:
                clusters.join(at, other, method)
    _place_excerpts(items, texts, cited, clusters, excerpts)
    return clusters


def _place_excerpts(
    items: Sequence[ReportItem],
    texts: Sequence[_Text],
    cited: Sequence[list[str]],
    clusters: _Clusters,
    excerpts: Iterable[tuple[int, int]],
) -> None:
    """Put each excerpt under the one report it was cut from.

    One sentence can stand in several long reports. Joining it to all of them
    would make them one hadith, so it goes to the best of them only. Nor does a
    primary excerpt go under a late text: the rest of that text would then pass
    as attested early. Only a late entry that cites the primary book, and opens
    with its report, is that report with the compiler's words run on.
    """
    rank: dict[int, int] = defaultdict(lambda: 9)
    length: Counter[int] = Counter()
    sources: dict[int, set[str]] = defaultdict(set)
    for at, item in enumerate(items):
        root = clusters.root(at)
        rank[root] = min(rank[root], _ORIGIN_RANK[item.origin_class])
        length[root] = max(length[root], len(texts[at].words))
        sources[root].update(cited[at])
    best: dict[int, tuple[Any, int]] = {}
    quoted: list[tuple[int, int]] = []
    for short, long in excerpts:
        child, parent = clusters.root(short), clusters.root(long)
        if (
            items[short].is_primary
            and rank[parent] > 0
            and items[short].source_book_id in cited[long]
            and _opens_with(texts[long], texts[short])
        ):
            quoted.append((parent, child))
            continue
        if child == parent or rank[parent] > rank[child] or (length[child], child) >= (length[parent], parent):
            continue
        within = len(texts[short].shingles & texts[long].shingles) / len(texts[short].shingles)
        score = (
            items[long].source_book_id in sources[child],
            -rank[parent],
            round(within, 1),
            -(items[long].compiler_death_ah or 9999),
            -len(texts[long].words),
            items[long].uid,
        )
        if child not in best or score > best[child][0]:
            best[child] = (score, parent)
    for child, (_, parent) in sorted(best.items(), key=lambda entry: length[entry[0]]):
        clusters.join(child, parent, "excerpt")
    for late, primary in quoted:
        clusters.join(late, primary, "opens_with_cited")


def _head_key(item: ReportItem) -> tuple[Any, ...]:
    death = item.compiler_death_ah or COLLECTION_DEATH_AH.get(item.source_book_id) or 9999
    return (_ORIGIN_RANK[item.origin_class], death, item.stratum != FOUR_BOOKS, -len(item.matn_raw), item.uid)


def _group(members: Sequence[ReportItem], cited: Iterable[str], methods: Iterable[str]) -> ReportGroup:
    ordered = sorted(members, key=_head_key)
    return ReportGroup(
        group_id=0,
        origin_class=ordered[0].origin_class,
        canonical_head=ordered[0],
        primary_witnesses=[item for item in ordered if item.is_primary],
        secondary_citations=[item for item in ordered if not item.is_primary],
        cited_sources=list(dict.fromkeys(cited)),
        match_methods=sorted(methods),
    )


# --- Looking for the original of an orphan ------------------------------------------

_LOOKUPS = 4
_LOOKUP_WORDS = 3
_HITS = 25
_LOOK_BACK = 30  # entries
_OPENING = 200  # letters
_STANDALONE_IDS = tuple(sorted(set(COLLECTION_DEATH_AH) - DERIVATIVE_COMPENDIUM_IDS)) + (
    *("10112", "12008", "15224", "15255", "71404", "71546", "86532"),
)


def load_report_items(
    db: Session, *, hadith_ids: Iterable[int] = (), staged_report_ids: Iterable[int] = ()
) -> list[ReportItem]:
    """Reports as `ReportItem`s, under the uids the sweeps and the witness ledger use."""
    items: list[ReportItem] = []
    wanted = sorted(set(hadith_ids))
    for start in range(0, len(wanted), 500):
        rows = (
            select(Hadith, HadithSplitReview, Book.source_book_id, Book.title_original)
            .join(Book, Book.id == Hadith.book_id)
            .outerjoin(HadithSplitReview, HadithSplitReview.hadith_id == Hadith.id)
        )
        for h, sr, book_id, title in db.execute(rows.where(Hadith.id.in_(wanted[start : start + 500]))):
            if is_retired_hadith(h, sr):
                continue
            eff_isnad, eff_matn, used_approved = get_effective_hadith_text(h, sr)
            seg = segment_hadith_discourse(book_id, eff_matn)
            clean_matn = seg["transmitted_matn_raw"]
            items.append(
                ReportItem(
                    uid=h.public_id,
                    source_book_id=book_id,
                    book_title_ar=title,
                    stratum=classify_book_stratum(book_id),
                    compiler_death_ah=COMPILER_DEATH_AH.get(book_id) or COLLECTION_DEATH_AH.get(book_id),
                    volume=h.volume_start,
                    page=h.page_start,
                    report_number=h.printed_number,
                    source_url=h.source_url,
                    isnad_raw=eff_isnad,
                    matn_raw=clean_matn,
                    matn_norm=(
                        normalise_arabic_persian(clean_matn)
                        if (seg["has_inline_compiler_commentary"] or used_approved)
                        else h.matn_normalised
                    ),
                    chapter=h.section_title,
                    extra={
                        "compiler_commentary": seg["compiler_commentary"],
                        "printed_matn_with_compiler_raw": eff_matn if seg["has_inline_compiler_commentary"] else None,
                    },
                )
            )
    wanted = sorted(set(staged_report_ids))
    for start in range(0, len(wanted), 500):
        rows = select(StagedReport, Book.title_original).outerjoin(
            Book, Book.source_book_id == StagedReport.source_book_id
        )
        for r, title in db.execute(rows.where(StagedReport.id.in_(wanted[start : start + 500]))):
            meta = r.metadata_json if isinstance(r.metadata_json, dict) else {}
            prefix = "collection" if r.tier == "collection" else "staged"
            seg = segment_hadith_discourse(r.source_book_id, r.matn_raw or "")
            clean_matn = seg["transmitted_matn_raw"] if seg["has_inline_compiler_commentary"] else (r.matn_raw or "")
            items.append(
                ReportItem(
                    uid=f"{prefix}:{r.source_book_id}:{r.volume}:{r.start_page}:{r.id}",
                    source_book_id=r.source_book_id,
                    book_title_ar=title or "",
                    stratum=classify_book_stratum(r.source_book_id, r.tier, r.layer),
                    compiler_death_ah=r.compiler_death_ah or COLLECTION_DEATH_AH.get(r.source_book_id),
                    volume=r.volume,
                    page=r.start_page,
                    report_number=r.report_number,
                    source_url=r.source_url,
                    isnad_raw=r.isnad_raw,
                    matn_raw=clean_matn,
                    matn_norm=(
                        normalise_arabic_persian(clean_matn)
                        if seg["has_inline_compiler_commentary"]
                        else r.matn_norm
                    ),
                    chapter=meta.get("chapter"),
                    layer=r.layer,
                    extra={
                        "staged_report_id": r.id,
                        "tier": r.tier,
                        "parser_confidence": r.parser_confidence,
                        "compiler_note": meta.get("compiler_note"),
                        "compiler_commentary": seg["compiler_commentary"],
                        "printed_matn_with_compiler_raw": r.matn_raw if seg["has_inline_compiler_commentary"] else None,
                    },
                )
            )
    return items


def _lookups(item: ReportItem) -> list[str]:
    """Telling words to look the report up by, a few from each stretch of it.

    Not a phrase: a footnote mark, an honorific or «و ما» for «وما» would break it.
    """
    raw_core = [
        word[1:]
        if (
            len(word) >= 6
            and word.startswith("وال")
            and not word.startswith(("والد", "والي", "والا"))
        )
        else word
        for word in _core_words(item.isnad_raw, item.matn_raw, item.source_book_id)
    ]
    words = [
        word
        for word in raw_core
        if len(word) > 2 and word.translate(_FOLD) not in _COMMON and word not in _SAID | _ASKED
        # Editions differ over the conjunction and the spelling of hamza.
        and not word.startswith("و") and not re.search("[ءئؤ]", word)
    ]  # fmt: skip
    # A remark may follow the text, and an excerpt skip a part of it.
    part = max(2 * _LOOKUP_WORDS, -(-len(words) // _LOOKUPS))
    stretches = [words[at : at + part][: 4 * _LOOKUP_WORDS] for at in range(0, len(words), part)]
    if len(stretches) >= 2 and len(stretches[-1]) == 1:
        stretches[-2].extend(stretches.pop())
    ranked_per_stretch = [
        sorted(set(stretch), key=lambda word: (-len(word), word)) for stretch in stretches
    ]
    out: list[str] = [
        " ".join(ranked[:_LOOKUP_WORDS]) for ranked in ranked_per_stretch if len(ranked) > 1
    ]
    # For 1-2 stretch brief reports (4-16 telling words), one inflected word (`تلزمه` vs `يلزمه`, `يغسل` vs `يغسله`)
    # in the top-3 longest words would block FTS recall unless backup anchor combinations are queried.
    if len(out) <= 2 and ranked_per_stretch:
        for r_s in ranked_per_stretch:
            if len(r_s) < 3:
                continue
            for cand_words in (
                [r_s[0], r_s[1]],
                [r_s[0], r_s[2]],
                [r_s[1], r_s[2]],
                [r_s[0], r_s[1], *r_s[3:4]],
                [r_s[0], r_s[2], *r_s[3:4]],
                r_s[3:6],
            ):
                if len(cand_words) >= 2:
                    alt = " ".join(cand_words)
                    if alt not in out:
                        out.append(alt)
    return out


def _find_originals(
    db: Session, item: ReportItem, text: _Text, cited: Sequence[str]
) -> list[tuple[ReportItem, str]]:
    """The earliest report or standalone work that carries the text of `item`, then its own repeats."""
    hadith_ids: set[int] = set()
    staged_ids: set[int] = set()
    books = (*STAGE2_CHAINED_SOURCE_BOOK_IDS, *_STANDALONE_IDS)
    for telling in _lookups(item):
        hadith_ids.update(search_hadiths_fts(db, telling, source_book_ids=FOUR_BOOK_IDS, limit=_HITS))
        staged_ids.update(search_staged_reports_fts(db, telling, source_book_ids=books, limit=_HITS))
    found: list[tuple[Any, ReportItem, _Text, str]] = []
    for hit in load_report_items(db, hadith_ids=hadith_ids, staged_report_ids=staged_ids):
        if hit.origin_class == LATE_ORPHAN:
            continue
        other = _Text.of(hit)
        method = _compare(text, other)
        named = hit.source_book_id in cited
        # The early text must hold the late one, not only a sentence of it.
        if method == "excerpt" and len(other.words) < len(text.words):
            method = "opens_with_cited" if named and _opens_with(text, other) else None
        if method:
            key = (_ORIGIN_RANK[hit.origin_class], method == "excerpt", not named, _head_key(hit))
            hit = replace(hit, extra={**hit.extra, "recovered_by_orphan_probe": True})
            found.append((key, hit, other, method))
    if not found:
        return []
    found.sort(key=lambda entry: entry[0])
    first = found[0][2]
    # A sentence can stand in several reports; only repeats of the first are more witnesses to it.
    return [
        (hit, method)
        for at, (_, hit, other, method) in enumerate(found)
        if at == 0 or method != "excerpt" or _compare(first, other) in ("exact_core", "near_match")
    ]


def find_parallels(db: Session, item: ReportItem) -> ReportGroup:
    """Every held repeat of one report, its primary witnesses apart from the re-quotings."""
    hadith_ids: set[int] = set()
    staged_ids: set[int] = set()
    primary = (*STAGE2_CHAINED_SOURCE_BOOK_IDS, *_STANDALONE_IDS)
    # Each kind of book is asked apart, so that many re-quotings cannot crowd out an early witness.
    for telling in _lookups(item):
        for books in (FOUR_BOOK_IDS, (BIHAR,)):
            hadith_ids.update(search_hadiths_fts(db, telling, source_book_ids=books, limit=_HITS))
        for books in (primary, tuple(DERIVATIVE_COMPENDIUM_IDS)):
            staged_ids.update(search_staged_reports_fts(db, telling, source_book_ids=books, limit=_HITS))
    group = next(
        group
        for group in group_reports([*load_report_items(db, hadith_ids=hadith_ids, staged_report_ids=staged_ids), item])
        if any(member.uid == item.uid for member in (*group.primary_witnesses, *group.secondary_citations))
    )
    if group.origin_class == LATE_ORPHAN and not group.cited_sources:
        group.cited_sources = _source_of_entry_before(db, item)
    return group


def _recover_originals(db: Session, groups: list[ReportGroup]) -> list[ReportGroup]:
    """Attach what the first search missed, and join the groups that turn out to repeat one original."""
    holder = {item.uid: at for at, g in enumerate(groups) for item in (*g.primary_witnesses, *g.secondary_citations)}
    clusters = _Clusters(len(groups))
    recovered: dict[str, ReportItem] = {}
    for at, group in enumerate(groups):
        if group.origin_class == EARLY_PRIMARY:
            continue
        members = {_Text.of(item): item for item in group.secondary_citations}
        text = max(members, key=lambda t: (len(t.words), t.words))
        if len(text.telling) < _MIN_TELLING_EXACT:
            continue
        for item, method in _find_originals(db, members[text], text, group.cited_sources):
            if item.uid not in holder:
                holder[item.uid] = at
                recovered[item.uid] = item
            if holder[item.uid] == at and item.uid not in recovered:
                continue
            clusters.join(at, holder[item.uid], method)
            clusters.methods[clusters.root(at)].add("orphan_probe")
    joined: dict[int, list[int]] = defaultdict(list)
    for at in range(len(groups)):
        joined[clusters.root(at)].append(at)
    found_for: dict[int, list[ReportItem]] = defaultdict(list)
    for uid, item in recovered.items():
        found_for[clusters.root(holder[uid])].append(item)
    out = []
    for root, parts in joined.items():
        old = [groups[at] for at in parts]
        if len(parts) == 1 and not found_for[root]:
            out += old
            continue
        members = [item for g in old for item in (*g.primary_witnesses, *g.secondary_citations)] + found_for[root]
        methods = {m for g in old for m in g.match_methods if m != "too_short_to_match"} | clusters.methods[root]
        out.append(_group(members, (s for g in old for s in g.cited_sources), methods - {"single"}))
    for group in out:
        if group.origin_class == LATE_ORPHAN and not group.cited_sources:
            group.cited_sources = _source_of_entry_before(db, group.canonical_head)
            if group.cited_sources:
                group.match_methods.append("source_from_entry_before")
    return out


def _source_of_entry_before(db: Session, item: ReportItem) -> list[str]:
    """The book that «وعنه» or «وبإسناده» carries on from: the last one named above it."""
    if item.uid.startswith("collection:"):
        at = int(item.uid.rpartition(":")[2])
        rows = select(StagedReport.isnad_raw, StagedReport.matn_raw).where(
            StagedReport.source_book_id == item.source_book_id, StagedReport.volume == item.volume
        )
        rows = rows.where(StagedReport.id < at, StagedReport.id >= at - _LOOK_BACK).order_by(StagedReport.id.desc())
    else:
        this = db.execute(select(Hadith.id, Hadith.book_id).where(Hadith.public_id == item.uid)).first()
        if this is None:
            return []
        rows = select(Hadith.isnad_raw, Hadith.matn_raw).where(
            Hadith.book_id == this.book_id, Hadith.id < this.id, Hadith.id >= this.id - _LOOK_BACK
        )
        rows = rows.order_by(Hadith.id.desc())
    for isnad, matn in db.execute(rows):
        if sources := extract_cited_sources(isnad, "" if isnad else matn[:_OPENING], item.source_book_id):
            return sources
    return []


def group_reports(items: Sequence[ReportItem], *, verify_orphans_in_db: Session | None = None) -> list[ReportGroup]:
    """Group the repeats among `items`; the order of `items` makes no difference.

    `verify_orphans_in_db` (only read) looks for the original of every group
    without a primary witness. Without it, `late_compendium_orphan` means only
    that `items` hold no earlier witness. A text too short to be told apart is
    never joined and never looked up: its group says `too_short_to_match`, and
    its origin is unknown rather than late.
    """
    items = sorted({item.uid: item for item in items}.values(), key=lambda item: item.uid)
    texts = [_Text.of(item) for item in items]
    cited = [
        []
        if item.is_primary
        else extract_cited_sources(
            item.isnad_raw,
            "\n".join(filter(None, (item.matn_raw, item.extra.get("compiler_note")))),
            item.source_book_id,
        )
        for item in items
    ]
    clusters = _cluster(items, texts, cited)
    members: dict[int, list[int]] = defaultdict(list)
    for at in range(len(items)):
        members[clusters.root(at)].append(at)
    groups = []
    for root, ats in members.items():
        methods = clusters.methods[root]
        if len(ats) == 1:
            short = len(texts[ats[0]].telling) < _MIN_TELLING_EXACT
            methods = {"too_short_to_match" if short else "single"}
        groups.append(_group([items[at] for at in ats], (source for at in ats for source in cited[at]), methods))
    if verify_orphans_in_db is not None:
        groups = _recover_originals(verify_orphans_in_db, groups)
    groups.sort(key=lambda group: _head_key(group.canonical_head))
    for number, group in enumerate(groups, start=1):
        group.group_id = number
    return groups
