"""Stage 2 offline report & chain extraction for Sprint 2 + Sprint 3 chained books.

Reads verbatim `pages` from the local SQLite database and populates ONLY the
isolated Stage 2 research tables (`staged_reports`, `staged_chains`,
`staged_chain_nodes`, and `staged_reports_fts`).

Hard invariants:
- NEVER writes to production `hadiths`, `chains`, `chain_nodes`, or
  `mention_resolutions`.
- Explicitly refuses `12013` (Tafsir al-'Ayyashi) and any manifest
  `action == "QUARANTINE"` book.
- Enforces book-aware structural traps from `docs/corpus/Usul16-Blueprint.md`
  (70349 Mustadrak >= p.97, 86022 sub-book routes & apparatus markers,
  27041 Qurb block headers, 12015 Abu al-Jarud vs. Ali b. Ibrahim strata,
  15046/27045 author commentary & embedded letters, 15151 Thawab/Iqab reset,
  15033/15035/27725 Amali majlis headers, 27047/86698 supplements).
- Pipes extracted isnads through `isnad.tokenizer.tokenize_isnad` and resolves
  against our canonical `persons` + `same_person_as` clusters without ever
  bridging gaps or silently collapsing ambiguous homonyms.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from eshia_research.collection_split import RULES, read_volumes, split_volume
from eshia_research.corpus import (
    QUARANTINED_SOURCE_BOOK_IDS,
    STAGE2_CHAINED_SOURCE_BOOK_IDS,
)
from eshia_research.corpus_ingest import load_manifest_records_by_eshia_id
from eshia_research.fts import rebuild_staged_reports_fts
from eshia_research.isnad.tokenizer import (
    COLLECTIVE,
    COMPRESSED_ISNAD_CORE_PATTERN,
    IMAM,
    NAMED,
    PRONOUN,
    UNKNOWN,
    tokenize_isnad,
)
from eshia_research.models import (
    Book,
    Page,
    Person,
    StagedChain,
    StagedChainNode,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian, strip_diacritics
from eshia_research.rijal.identity_links import same_person_clusters
from eshia_research.rijal.person_resolver import (
    _APPOSITION,
    PersonLookup,
    _explicit_masum_person,
    build_person_lookup,
    resolve_surface_token,
)

# Curated compiler death years (AH) for chronological stratification across
# all 41 chained primary works (Four Books + 37 Stage 2 books).
COMPILER_DEATH_AH: dict[str, int] = {
    # Four Books
    "11005": 329,  # al-Kafi (al-Kulayni)
    "11021": 381,  # Man la yahduruhu al-Faqih (al-Saduq)
    "10083": 460,  # Tahdhib al-Ahkam (al-Tusi)
    "11002": 460,  # al-Istibsar (al-Tusi)
    # Sprint 2 (16 chained books)
    "27047": 220,  # Masa'il 'Ali b. Ja'far (early 3rd c., with later supplements)
    "86022": 250,  # al-Usul al-Sittata 'Ashar (multi-author 2nd-3rd c. compilation)
    "15101": 274,  # al-Mahasin (Ahmad b. Muhammad al-Barqi)
    "86698": 286,  # Tafsir al-Hibari
    "15136": 290,  # Basa'ir al-Darajat (al-Saffar)
    "27041": 300,  # Qurb al-Isnad (al-Himyari, fl. ~300 AH)
    "12015": 307,  # Tafsir al-Qummi ('Ali b. Ibrahim, fl. ~307 AH)
    "27170": 310,  # Tafsir Furat al-Kufi (fl. ~310 AH)
    "70349": 329,  # al-Imama wa-l-Tabsira (Ibn Babawayh Sr.)
    "15220": 360,  # al-Ghayba (al-Nu'mani)
    "86827": 368,  # Kamil al-Ziyarat (Ibn Qulawayh)
    "27045": 381,  # Kamal al-Din (al-Saduq)
    "15046": 381,  # al-Tawhid (al-Saduq)
    "16054": 400,  # Kifayat al-Athar (al-Khazzaz al-Qummi)
    "16063": 401,  # Muqtadab al-Athar (Ibn 'Ayyash al-Jawhari)
    "15084": 460,  # al-Ghayba (al-Tusi)
    # Sprint 3 Tier 1B (21 chained books)
    "10414": 240,  # al-Zuhd (al-Husayn b. Sa'id al-Ahwazi, 3rd c.)
    "27013": 240,  # al-Mu'min (attributed to al-Husayn b. Sa'id, 3rd c.)
    "15126": 274,  # al-Nawadir (attributed to Ahmad b. Muhammad b. 'Isa, 3rd c.)
    "16013": 320,  # al-Mustarshid (Imami Ibn Jarir al-Tabari, early 4th c.)
    "27036": 336,  # al-Tamhis (attributed to Ibn Hammam al-Iskafi)
    "14032": 381,  # 'Uyun Akhbar al-Rida (al-Saduq)
    "15257": 381,  # Ma'ani al-Akhbar (al-Saduq)
    "10107": 381,  # 'Ilal al-Shara'i' (al-Saduq)
    "15339": 381,  # al-Khisal (al-Saduq)
    "15151": 381,  # Thawab al-A'mal wa-'Iqab al-A'mal (al-Saduq)
    "15033": 381,  # al-Amali (al-Saduq)
    "27040": 381,  # Fada'il al-Ashhur al-Thalatha (al-Saduq)
    "15197": 381,  # Sifat al-Shi'a (al-Saduq)
    "15213": 381,  # Fada'il al-Shi'a (al-Saduq)
    "15254": 381,  # Musadaqat al-Ikhwan (al-Saduq)
    "15035": 413,  # al-Amali (al-Mufid)
    "27035": 413,  # al-Irshad (al-Mufid)
    "15107": 413,  # al-Mazar (al-Mufid)
    "15235": 420,  # Mi'at Manqaba (Ibn Shadhan al-Qummi, early 5th c.)
    "15165": 450,  # Dala'il al-Imama (attributed to younger Imami al-Tabari, 5th c.)
    "27725": 460,  # al-Amali (al-Tusi)
    # Sprint 4 Tier 1B + AB chained + al-Sayyari (Phase 1 completion)
    "sayyari:qiraat": 268,  # Kitab al-Qira'at / al-Tanzil wa-l-Tahrif (al-Sayyari, ~268 AH)
    "15032": 436,  # Amali al-Murtada (al-Sharif al-Murtada)
    "10267": 460,  # Misbah al-Mutahajjid (al-Tusi)
    "27197": 553,  # Bisharat al-Mustafa (al-Tabari al-Amuli, 6th c.)
    "27025": 573,  # Qisas al-Anbiya' (Qutb al-Din al-Rawandi)
    "ab:4860": 573,  # al-Nawadir (Fadl Allah al-Rawandi)
    "15015": 585,  # al-Arba'un Hadithan
    "27788": 610,  # al-Mazar al-Kabir (Ibn al-Mashhadi)
}

_AMALI_BOOK_IDS = frozenset({"15033", "15035", "27725"})
_SADUQ_BOOK_IDS = frozenset(
    {
        "11021",
        "10050",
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
)
_SADUQ_COMMENTARY_BOOK_IDS = frozenset({"15046", "27045", "14032", "15257", "10107", "15339"})
_QUMMI_COMPILATION_BOOK_IDS = frozenset(
    {
        "70349",
        "15220",
        "15084",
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
        "86827",
        "15136",
        "15101",
        "12015",
        "27041",
    }
)
# Divider-less footnote & editorial cross-reference lines (e.g. `2 عن الفقيه و الكمال`)
_DIVIDERLESS_FOOTNOTE_LINE_RE = re.compile(
    r"^\s*(?:"
    r"(?:\[\s*[0-9٠-٩۰-۹]+\s*\]|[0-9٠-٩۰-۹]{1,3})\s*(?:[-.)]?\s*)?"
    r"(?:عن\s+(?:الفقيه|الكمال|البحار|الكافي|التهذيب|الاستبصار|الغيبة|الخصال|العيون|الأمالي|حلية|تبصرة|إثبات|الإرشاد)|"
    r"في\s+(?:الفقيه|الكمال|البحار|الكافي|بعض\s+النسخ|المطبوعة|حلية|تبصرة|نسخة)|"
    r"أخرجه|رواه\s+المجلسي|راجع\s+|انظر\s+|تقدم\s+في|يأتي\s+في|و\s*في\s+حلية\s+الأبرار|و\s*تبصرة\s+الولي)"
    r"|این\s+صفحه\s+در\s+کتاب\s+اصلی"
    r"|هذه\s+الصفحة\s+فارغة"
    r")"
)
_EDITORIAL_ISNAD_JUNK_RE = re.compile(
    normalise_arabic_persian(
        r"(?:عن الفقيه|عن الكمال|عن البحار|عن الكافي|في حلية الابرار|تبصرة الولي|في بعض النسخ|هذه الصفحة فارغة|اين صفحه در كتاب اصلي|كتابنا هذا|مجمع الزوائد|الدر المنثور|شواهد التنزيل|تخريج الحديث|الحسين بن الحكم[-\s]+المولف)"
    )
)
_ARABIC_DIGITS_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_CHAR_NORM_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",
        "ئ": "ي",
        "ی": "ي",
        "ک": "ك",
        "ؤ": "و",
        "٠": "0",
        "١": "1",
        "٢": "2",
        "٣": "3",
        "٤": "4",
        "٥": "5",
        "٦": "6",
        "٧": "7",
        "٨": "8",
        "٩": "9",
        "۰": "0",
        "۱": "1",
        "۲": "2",
        "۳": "3",
        "۴": "4",
        "۵": "5",
        "۶": "6",
        "۷": "7",
        "۸": "8",
        "۹": "9",
    }
)
_DROP_CHARS = frozenset(
    "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0653\u0654\u0655\u0656\u0657\u0658\u065f\u0670\u200c\u200d\u200e\u200f"
)


def _n(s: str) -> str:
    return normalise_arabic_persian(s)


def _searchable_view(raw: str) -> tuple[str, list[int]]:
    """Build a 1-to-1 diacritic-free, alif/yeh/kaf/digit-normalised view with raw offset map."""
    out_chars: list[str] = []
    pos_map: list[int] = []
    trans = _CHAR_NORM_MAP
    drop = _DROP_CHARS
    for idx, ch in enumerate(raw):
        if ch in drop:
            continue
        out_chars.append(ch.translate(trans))
        pos_map.append(idx)
    pos_map.append(len(raw))
    return "".join(out_chars), pos_map


# Regexes executed on `_searchable_view` (diacritic-free, alif/yeh/kaf/digit normalised!)
# Structural headers (all diacritic-free normalised)
_CHAPTER_HEADER_RE = re.compile(
    r"(?:^|\n)\s*(?:[0-9]+\s*[-ـ–—.)]?\s*)?(?:باب\s+|الباب\s+|كتاب\s+|المجلس\s+|سوره\s+|سورة\s+|فصل\s+|ذكر\s+ما\s+روي|رجع\s+الي\s+روايه|رجع\s+الي\s+رواية)",
    re.MULTILINE,
)
_MAJLIS_RE = re.compile(r"(?:^|\n)\s*((?:\[\s*\d+\s*\]\s*(?:ال)?|ال)مجلس\s+[^\n]{1,100})", re.MULTILINE)
_USUL16_SUBBOOK_RE = re.compile(
    r"(?:^|\n)[\s<]*(?:فهرس\s+الموضوعات[\s>]*)?((?:كتاب|اصل|نسخه|نسخة|من\s+نوادر|المختار\s+من\s+كتاب)\s+[^\n<]{3,120})", re.MULTILINE
)
_IQAB_RESET_RE = re.compile(r"كتاب\s+عقاب\s+الاعمال|عقاب\s+الاعمال")
_QUMMI_JARUD_RE = re.compile(r"في\s+رواي[هة]\s+ابي\s+الجارود|حدثني\s+ابي\s+عن\s+ابي\s+الجارود")
_AUTHOR_COMMENTARY_RE = re.compile(
    r"^\s*(?:قال\s+مصنف\s+هذا\s+الكتاب|قال\s+محمد\s+بن\s+علي\s+بن\s+الحسين|قال\s+الشيخ\s+المفيد|قال\s+ابو\s+جعفر\s+الطوسي|قال\s+المولف)"
)
_EMBEDDED_LETTER_RE = re.compile(
    r"خرج\s+التوقيع|نسخ[هة]\s+التوقيع|ورد\s+[^\n]{0,80}كتاب|فخرج\s+الجواب|فوقع\s+عليه\s+السلام|كتب\s+اليه\s+بخطه"
)
_INDEX_PAGE_RE = re.compile(
    r"(?:^|\n)\s*(?:الفهرس|فهرس\s+|الفهارس|كشاف\s+|مصادر\s+التحقيق|المصادر\s+والمراجع|مقدم[هة]\s+المحقق|\(\s*[ابجدهوزحطيكلمنسعفصقرشتثخذضظغ]\s*\)\s*\n)"
)
_MUSTADRAK_HEAD_RE = re.compile(r"المستدرك|مستدركات|مستدرك\s+|الملحق|ملحق\s+")
_APPARATUS_SIGLUM_RE = re.compile(r"\(\s*(?:مج|ب|خ|ظ|ن|ك|ص|ط)\s*\)")

# Isnad/Matn split markers (all executed on `_searchable_view`)
_ISNAD_SIGNAL_RE = re.compile(
    r"(?:حدثن|اخبرن|عن\s|عنه|رفعه|يرفعه|رفعوه|بالاسناد|بهذا\s+الاسناد|روي|سمعت)"
)
# Crucial: NEVER split on `قال:` / `قالا:` / `قالت:` when followed by an isnad
# continuation verb (`حدثنا`, `أخبرنا`, `أنبأنا`, `عن `, `سمعت فلان بن ...`).
_ISNAD_CONTINUATION_LOOKAHEAD = (
    r"(?!\s*[:،]?\s*(?:و\s*)?(?:حدثن|اخبرن|انبان|روي|عن\s|عنه|سمعت\s+\S+\s+(?:بن|ابن|ابا|ابي)\s|قال\s+حدثن|قال\s+اخبرن|قال\s+ابو\s+محمد\s+الفضل))"
)
_MATN_SPLIT_RE = re.compile(
    r"(?:\s|^)(?:"
    r"(?:قال|قالت|قالا)\s*[:،]"
    + _ISNAD_CONTINUATION_LOOKAHEAD
    + r"|(?:قال|قالت|قالا)\s+(?:رسول|امير|ابو\s+عبد\s+الله\s+ع|ابو\s+جعفر\s+ع|ان|كان|كنت|دخلت|سالت|سالته|قلت|لما|اذا|من|لا|ما|يا|انما|نعم|رايت|خطب|خرج|جاء|اتي|بعث|كتب|نزلت|قوله|ياتي|يكون|نحن|الاي[م]ة|الائمة|اول|خلق)"
    r"|يقول\s*[:،]"
    + _ISNAD_CONTINUATION_LOOKAHEAD
    + r"|سيل\s+عن|سالت\s+|سالته\s+|كتب\s+الي|كتب\s+اليه|دخلت\s+علي|انه\s+قال|انها\s+قالت|ان\s+رسول|ان\s+ابا|ان\s+امير|"
    r"في\s+قول\s+الله|في\s+قوله\s+تعالي|في\s+قوله\s+عز"
    r")"
)
# «And I asked him about …»: the next question of one conversation names nobody.
_QUESTION_OPEN_RE = re.compile(r"^\W*(?:و\s*)?سال(?:ته|ناه)\s")
_COLON_AFTER_IMAM_RE = re.compile(
    r"(?:عليه\s+السلام|عليهم\s+السلام|صلي\s+الله\s+عليه\s+واله(?:\s+وسلم)?|\(\s*ع\s*\)|\(\s*ص\s*\)|\sع\s|\sص\s)\s*[:،]?\s*(?:قال|قالت|يقول|سيل|انه)?\s*[:،]"
)

# Gap detection patterns on raw/normalised isnad and tokens
_RAF_MARKER_RE = re.compile(
    _n(
        r"(?:(?:يرفع(?:ان|ون)?|رفع(?:ا|وا)?|يسند(?:ان|ون)?)\s+(?:(?:ال)?(?:حديث|خبر|اسناد|سند)|ذلك|الي)"
        r"|رفعه(?!\s+الله\b)|يرفعه|رفعوه|(?<!نبي\s)(?<!رسول\s)مرسلا?|(?:في|من)\s+المراسيل|مرفوعا?|مقطوعا?|معلقا|بلاغا|بلاغة)"
    )
)
_ANON_RAJUL_RE = re.compile(
    r"(?!.*" + _n(r"\b(?:يقال\s+له|يقال\s+لها|اسمه|اسمها)\s+\S") + r")(?:^|\s)"
    + _n(
        r"(?:رجل(?!\s+صالح\b)(?:\s+من)?|رجلين|رجلان|رجال\s+شتى|بعضهم|رجاله|مشايخه|مشيخته|شيوخه|أصحابه"
        r"|مولى\s+ل\S+|(?:اخ|صاحب|مولى)\s+له"
        r"|شيخ(?!\s+(?:بن|ابن|الطائفة|الطایفة|السنة)\b)|ثقة(?!\s+الاسلام\b)|الثقة|غير\s*واحد|غيرو\s+احد)"
    )
    + r"(?:\s|$)"
)
_UNNAMED_INTERM_RE = re.compile(
    r"(?!.*" + _n(r"\b(?:يقال\s+له|يقال\s+لها|اسمه|اسمها)\s+\S") + r")"
    + _n(
        r"(?:عمن ذكره|من ذكره|من حدثه|من حدثني|من رواه|عمن أخبره|عمن حدثه"
        r"|(?:من|ممن|عمن) (?:أثق به|يوثق به|يثق به|سمع|سمعه|رأى|حضر|شهد)"
        r"|بعض (?!الائمة\b|الصادقين\b)\S+|من أخبره|غير\s*واحد من أصحابنا)"
    )
)
_COLLECTIVE_IDDAH_RE = re.compile(
    _n(r"(?:عدة من أصحابنا|جماعة من أصحابنا|بعض أصحابنا|عدة من رجاله)")
)
_COMPRESSED_RE = re.compile(
    _n(
        rf"(?:معنعنا|في كتابه|(?:في\s+(?:اسناد|سند)|باسناده?|باسانيده?|بسنده?)\s+له"
        rf"|(?:^|[\s،.:؛()\[\]«»\-–—/])و?{COMPRESSED_ISNAD_CORE_PATTERN}(?=$|[\s،.:؛()\[\]«»\-–—/]))"
    )
)
_BACK_REF_RE = re.compile(
    r"^\s*(?:و\s*)?" + _n(r"(?:وعنه|عنه|وبه|وبهذا الإسناد|بهذا الإسناد|مثله|مثل ذلك)") + r"(?:\s|،|$)"
)
_MURSAL_OPEN_RE = re.compile(
    r"^\s*(?:و\s*)?" + _n(r"(?:روي عن|روى عن|عن النبي|عن رسول الله|عن أمير المؤمنين|عن أبي عبد الله|عن أبي جعفر|عن الصادق|عن الباقر|عن الرضا|قال الصادق|قال أبو عبد الله|قال رسول الله)")
)


@dataclass
class Stage2BookStats:
    source_book_id: str
    title_ar: str
    pages_scanned: int = 0
    reports_extracted: int = 0
    primary_reports: int = 0
    non_primary_reports: int = 0
    chains_extracted: int = 0
    nodes_extracted: int = 0
    nodes_resolved: int = 0
    nodes_ambiguous: int = 0
    nodes_unresolved: int = 0
    nodes_gap: int = 0
    layers: dict[str, int] = field(default_factory=dict)


@dataclass
class Stage2RunStats:
    books_processed: int = 0
    total_reports: int = 0
    total_chains: int = 0
    total_nodes: int = 0
    fts_indexed: int = 0
    per_book: list[Stage2BookStats] = field(default_factory=list)


_INLINE_HAMISH_RE = re.compile(r"\*\s*\(\s*هامش\s*\).*$", re.DOTALL)
_MID_HAMISH_NOTE_RE = re.compile(
    r"\(\s*هامش\s*\)\s*(?:\[\s*[0-9٠-٩۰-۹]+\s*\]|\(\s*[0-9٠-٩۰-۹]+\s*\)).*$",
    re.DOTALL,
)


def _strip_page_footnotes(raw: str) -> str:
    """Remove trailing apparatus footnote lines, inline `* (هامش)` blocks, and divider-less notes."""
    if not raw:
        return ""
    lines = raw.splitlines()
    # 1. Cut at explicit horizontal divider line (dashes/underscores)
    cut = len(lines)
    for idx, line in enumerate(lines):
        s = line.strip()
        if len(s) >= 8 and set(s) <= {"_", "-", "ـ", "—", "–", "="}:
            cut = idx
            break
    body_lines = lines[:cut]
    # 2. Drop stray divider-less footnote / blank-page editorial apparatus lines
    cleaned_lines: list[str] = []
    for line in body_lines:
        if _DIVIDERLESS_FOOTNOTE_LINE_RE.match(line):
            continue
        cleaned_lines.append(line)
    cleaned = "\n".join(cleaned_lines)
    # 3. Strip inline `* (هامش) ...` footnote blocks (e.g. al-Mazar 15107:1:152)
    cleaned = _INLINE_HAMISH_RE.sub("", cleaned)
    cleaned = _MID_HAMISH_NOTE_RE.sub("", cleaned)
    return cleaned.strip()


def _classify_page_layer(
    source_book_id: str,
    volume: int,
    page_number: int,
    max_page_in_vol: int,
    text_raw: str,
    state: dict[str, Any],
) -> str:
    """Apply book-aware layer classification per Usul16-Blueprint.md."""
    if volume == 0:
        return "editorial_supplement"

    search_txt, _ = _searchable_view(text_raw[:1000])
    head = search_txt[:500]

    # 1. 70349 al-Imama wa-l-Tabsira: pages >= 97 are modern Mustadrak
    if source_book_id == "70349":
        if page_number >= 97 or state.get("in_mustadrak"):
            state["in_mustadrak"] = True
            return "modern_mustadrak"
        if page_number < 15 and _INDEX_PAGE_RE.search(head):
            return "editorial_supplement"
        return "primary_text"

    # 2. 86022 al-Usul al-Sittata 'Ashar: front matter editorial intro before p. 116
    if source_book_id == "86022":
        if volume == 1 and page_number < 116:
            return "editorial_supplement"
        if page_number > int(max_page_in_vol * 0.85) and _INDEX_PAGE_RE.search(head):
            state["in_index"] = True
        if state.get("in_index") and not _ISNAD_SIGNAL_RE.search(search_txt):
            return "editorial_supplement"
        return "primary_text"

    # 3. 27047 Masa'il 'Ali b. Ja'far: modern supplements & alphabetical indexes
    if source_book_id == "27047":
        if _MUSTADRAK_HEAD_RE.search(head):
            state["in_mustadrak"] = True
        if page_number > int(max_page_in_vol * 0.75) and _INDEX_PAGE_RE.search(head):
            state["in_index"] = True
        if state.get("in_index") and not _ISNAD_SIGNAL_RE.search(search_txt):
            return "editorial_supplement"
        if state.get("in_mustadrak"):
            return "modern_mustadrak"
        if page_number < 20 and not _ISNAD_SIGNAL_RE.search(search_txt):
            return "editorial_supplement"
        return "primary_text"

    # 4. 86698 Tafsir al-Hibari: editorial introduction / supplements / indexes
    if source_book_id == "86698":
        if page_number < 45 and not _ISNAD_SIGNAL_RE.search(search_txt):
            return "editorial_supplement"
        if page_number > int(max_page_in_vol * 0.8) and _INDEX_PAGE_RE.search(head):
            state["in_index"] = True
        if state.get("in_index") and not _ISNAD_SIGNAL_RE.search(search_txt):
            return "editorial_supplement"
        return "primary_text"

    # General front/back editorial supplement detection (only lock in_index past 75% of volume)
    has_isnad = bool(_ISNAD_SIGNAL_RE.search(search_txt))
    if _INDEX_PAGE_RE.search(head) and not has_isnad:
        if max_page_in_vol >= 40 and page_number > int(max_page_in_vol * 0.75):
            state["in_index"] = True
        return "editorial_supplement"
    if state.get("in_index") and not has_isnad:
        return "editorial_supplement"
    if "مستدرك" in head and page_number > 50 and not state.get("primary_seen"):
        return "modern_mustadrak"

    state["primary_seen"] = True
    return "primary_text"


def _split_isnad_and_matn(report_text: str) -> tuple[str | None, str, float]:
    """Conservatively split a single report into `(isnad_raw, matn_raw, confidence)`.

    Runs all regex matching on the diacritic-free `_searchable_view` while
    slicing exact verbatim vocalised Arabic substrings via the offset map.
    """
    text = report_text.strip()
    if not text:
        return None, "", 0.0

    sv, pos_map = _searchable_view(text)
    lead_m = re.match(
        r"^(?:\[\s*[0-9]+\s*\]\s*)?(?:(?:[0-9]{1,4}\s*[/\-]\s*)?[0-9]{1,5}\s*[-ـ–—./)]\s*)?",
        sv,
    )
    body_start_sv = lead_m.end()
    body_sv = sv[body_start_sv:]
    body_raw = text[pos_map[body_start_sv] :].strip()
    if not body_raw:
        return None, "", 0.0

    # Re-align view to trimmed body_raw
    sv, pos_map = _searchable_view(body_raw)
    window = sv[:1000]

    if _QUESTION_OPEN_RE.match(window) or not _ISNAD_SIGNAL_RE.search(window[:450]):
        return None, body_raw, 0.2

    candidates: list[tuple[int, float]] = []
    for m in _MATN_SPLIT_RE.finditer(window):
        pos = m.start()
        if pos >= 6 and _ISNAD_SIGNAL_RE.search(window[: pos + 4]):
            candidates.append((pos, 0.9))
            break

    for m in _COLON_AFTER_IMAM_RE.finditer(window):
        end_pos = m.end()
        if end_pos >= 8 and _ISNAD_SIGNAL_RE.search(window[:end_pos]):
            candidates.append((end_pos, 0.85))
            break

    if not candidates:
        for cm in re.finditer(r":", window):
            cidx = cm.start()
            if cidx < 12 or cidx > 750:
                continue
            after_colon = window[cidx + 1 : cidx + 40].lstrip()
            if re.match(r"(?:و\s*)?(?:حدثن|اخبرن|انبان|روي|عن\s|عنه|قال\s*[:،]?\s*(?:حدثن|اخبرن))", after_colon):
                continue
            if _ISNAD_SIGNAL_RE.search(window[:cidx]):
                candidates.append((cidx + 1, 0.65))
                break

    if not candidates:
        return None, body_raw, 0.25

    split_sv, conf = min(candidates, key=lambda x: x[0])
    split_raw = pos_map[split_sv]
    isnad_raw = body_raw[:split_raw].strip(" ،:;-ـ")
    matn_raw = body_raw[split_raw:].strip()
    if not matn_raw or len(isnad_raw) < 6:
        return None, body_raw, 0.25
    return isnad_raw, matn_raw, conf


_CROSS_REF_SUFFIX_RE = re.compile(
    r"(?:\s+|،\s*)"
    + _n(
        r"(?:باسناده\s+مثله\s+سواء|باسناده\s+مثله|مثله\s+سواء|مثل\s+ذلك\s+سواء|"
        r"مثل\s+ذلك|مثله|نحوه\s+سواء|نحوه|الحديث(?:\s+بطوله)?|الي\s+اخره)"
    )
    + r"\s*[.،؛:]*\s*$"
)
_SHORT_CROSS_REF_MATN_RE = re.compile(
    r"^\s*"
    + _n(
        r"(?:قال\s*[:،]?\s*)?(?:مثله(?:\s+سواء)?|مثل\s+ذلك|نحوه(?:\s+سواء)?|"
        r"ذكر\s+مثله|و\s*ذكر\s+مثله|و\s*ساق\s+الحديث)"
    )
    + r"(?:\s|$|[.،؛])"
)


def strip_cross_ref_suffix(surface_form: str, surface_norm: str) -> tuple[str, str, str | None]:
    """Strip trailing cross-reference clauses (`مثله سواء`, `نحوه`, `مثل ذلك`, `الحديث`)
    from narrator surface tokens before person resolution, returning
    `(clean_surface_form, clean_surface_norm, cross_ref_kind)`."""
    m = _CROSS_REF_SUFFIX_RE.search(surface_norm or "")
    if not m:
        return surface_form, surface_norm, None
    clean_norm = surface_norm[: m.start()].strip(" ،؛.:-")
    if not clean_norm or len(clean_norm) < 2:
        return surface_form, surface_norm, None
    matched = m.group(0).strip()
    if _n("مثله سواء") in matched:
        kind = "mithlahu_sawa"
    elif _n("مثله") in matched or _n("مثل ذلك") in matched:
        kind = "mithlahu"
    elif _n("نحوه") in matched:
        kind = "nahwahu"
    else:
        kind = "al_hadith"
    # Trim approximate raw suffix while keeping verbatim raw text intact
    clean_raw = re.sub(
        r"[\s،]+(?:بإسناده\s+مثله(?:\s+سواء)?|مثله\s+سواء|مثل\s+ذلك|مثله|نحوه|الحديث(?:\s+بطوله)?)\s*[.،؛:]*\s*$",
        "",
        surface_form,
    ).strip() or surface_form
    return clean_raw, clean_norm, kind


def _classify_gap_for_token(
    raw: str,
    norm: str,
    node_type: str,
    phrase: str | None,
) -> tuple[bool, str | None]:
    """Return `(is_gap, gap_kind)` using the exact Phase 2 6-category taxonomy."""
    if phrase and _RAF_MARKER_RE.search(phrase):
        return True, "irsal_raf"
    if _RAF_MARKER_RE.search(norm):
        return True, "irsal_raf"
    if _UNNAMED_INTERM_RE.search(norm):
        return True, "unnamed_intermediary"
    if node_type == COLLECTIVE or _COLLECTIVE_IDDAH_RE.search(norm):
        return True, "collective_iddah"
    if node_type == UNKNOWN or _ANON_RAJUL_RE.search(norm):
        return True, "anonymous_rajul"
    if (phrase and _COMPRESSED_RE.search(phrase)) or _COMPRESSED_RE.search(norm):
        return True, "compressed_muanan"
    return False, None


def _detect_opening_type(
    isnad_raw: str,
    chain_flags: set[str],
    inherited_block_header: bool,
) -> str:
    norm = _n(isnad_raw)
    if inherited_block_header:
        return "block_header_inherited"
    if _BACK_REF_RE.search(norm):
        return "back_reference"
    if "compressed_isnad" in chain_flags or _COMPRESSED_RE.search(norm[:80]):
        return "compressed_muanan"
    if "mursal_opening" in chain_flags or _MURSAL_OPEN_RE.search(norm):
        return "mursal_opening"
    return "full"


@dataclass
class Stage2PillarContext:
    """Deterministic lookup for unanimous Stage 2 pillars, Ma'sum kunyas, and speaker fathers."""

    unanimous_pillars: dict[str, int] = field(default_factory=dict)
    qummi_pillars: dict[str, int] = field(default_factory=dict)
    compiler_fathers: dict[str, int] = field(default_factory=dict)  # source_book_id -> father cluster root
    narrator_fathers: dict[int, int] = field(default_factory=dict)  # narrator cluster root -> father cluster root
    masum_ids: dict[str, int] = field(default_factory=dict)  # key -> masum person_id


def _build_stage2_pillar_context(
    db: Session,
    clusters: dict[int, set[int]],
    *,
    strict: bool | None = None,
    lookup: PersonLookup | None = None,
) -> Stage2PillarContext:
    ctx = Stage2PillarContext()
    if strict is None:
        strict = int(db.scalar(select(func.count()).select_from(Person)) or 0) >= 1000
    if lookup is None and strict:
        lookup = build_person_lookup(db)

    def _find_person_root(target_ar: str, *, kind: str | None = None) -> int | None:
        norm = normalise_arabic_persian(target_ar)
        if kind is None and lookup is not None:
            ranked, matched_form, is_shared = lookup.isnad_candidates(norm)
            if ranked and not is_shared:
                dec = lookup.decisive(ranked, matched_form)
                if dec is not None:
                    dec_p = db.get(Person, int(dec))
                    if dec_p is not None and (
                        dec_p.canonical_name_norm == norm
                        or dec_p.canonical_name_norm.startswith(f"{norm} ")
                    ):
                        return min(clusters.get(dec_p.id, {dec_p.id}))
        exact_stmt = select(Person).where(Person.canonical_name_norm == norm)
        if kind:
            exact_stmt = exact_stmt.where(Person.kind == kind)
        p = db.scalar(
            exact_stmt.order_by(Person.origin != "mujam_entry", Person.id).limit(1)
        )
        if p is None:
            pref_stmt = select(Person).where(Person.canonical_name_norm.like(f"{norm} %"))
            if kind:
                pref_stmt = pref_stmt.where(Person.kind == kind)
            p = db.scalar(
                pref_stmt.order_by(
                    func.length(Person.canonical_name_norm),
                    Person.origin != "mujam_entry",
                    Person.id,
                ).limit(1)
            )
        if p is None:
            if strict:
                raise ValueError(
                    f"Unmatched Stage2PillarContext canonical person: {target_ar!r} (kind={kind!r})"
                )
            return None
        return min(clusters.get(p.id, {p.id}))

    # Ma'sum endpoints
    for key, pat in (
        ("prophet", "النبي محمد"),
        ("ali", "علي بن أبي طالب"),
        ("hasan", "الحسن بن علي المجتبى"),
        ("husayn", "الحسين بن علي"),
        ("sajjad", "علي بن الحسين زين العابدين"),
        ("baqir", "محمد بن علي الباقر"),
        ("sadiq", "جعفر بن محمد الصادق"),
        ("kazim", "موسى بن جعفر الكاظم"),
        ("rida", "علي بن موسى الرضا"),
        ("jawad", "محمد بن علي الجواد"),
        ("hadi", "علي بن محمد الهادي"),
        ("askari", "الحسن بن علي العسكري"),
        ("mahdi", "الحجة المهدي"),
    ):
        pid = _find_person_root(pat, kind="masum")
        if pid is not None:
            ctx.masum_ids[key] = pid

    # Unanimous classical pillars (avoiding false ambiguity from unmerged Mu'jam stubs)
    pillar_specs: list[tuple[tuple[str, ...], str]] = [
        (
            (
                "سعد بن عبد الله",
                "سعد بن عبد الله الاشعري",
                "سعد بن عبد الله القمي",
                "سعد بن عبد الله بن ابي خلف",
            ),
            "سعد بن عبد الله",
        ),
        (("احمد بن محمد بن عيسي", "احمد بن محمد بن عيسي الاشعري", "احمد بن محمد بن عيسي القمي"), "أحمد بن محمد بن عيسى الأشعري"),
        (("محمد بن ابي عمير", "ابن ابي عمير"), "محمد بن أبي عمير"),
        (("الحسن بن محبوب", "ابن محبوب"), "الحسن بن محبوب"),
        (("ابي حمزة الثمالي", "ابو حمزة الثمالي", "ابا حمزة الثمالي"), "ثابت بن دينار"),
        (("علي بن ابراهيم", "علي بن ابراهيم بن هاشم"), "علي بن إبراهيم بن هاشم"),
        (("عبد الله بن جعفر الحميري", "عبد الله بن جعفر"), "عبد الله بن جعفر الحميري"),
        (("محمد بن الحسن الصفار", "الصفار"), "محمد بن الحسن بن فروخ"),
        (("ابراهيم بن هاشم",), "إبراهيم بن هاشم أبو إسحاق"),
        (("الحسين بن سعيد", "الحسين بن سعيد الاهوازي"), "الحسين بن سعيد الأهوازي"),
        (("صفوان بن يحيي",), "صفوان بن يحيى"),
        (
            (
                "محمد بن الحسن بن احمد بن الوليد",
                "محمد بن الحسن بن الوليد",
                "ابن الوليد",
            ),
            "محمد بن الحسن بن الوليد",
        ),
        (("زرارة بن اعين", "زرارة"), "زرارة بن أعين"),
        # Canonical extant primary book compilers transmitted through by later books (e.g. 15084, 27035, 16054)
        (
            (
                "محمد بن يعقوب الكليني",
                "محمد بن يعقوب الكليني تعالي",
                "ابو جعفر محمد بن يعقوب الكليني",
                "ابي جعفر محمد بن يعقوب الكليني",
                "الكليني",
            ),
            "محمد بن یعقوب الکلینی",
        ),
        (
            (
                "محمد بن علي بن الحسين بن موسي بن بابويه",
                "محمد بن علي بن الحسين بن موسي بن بابويه القمي",
                "ابو جعفر محمد بن علي بن الحسين بن موسي بن بابويه",
                "ابي جعفر محمد بن علي بن الحسين بن موسي بن بابويه",
                "ابو جعفر محمد بن علي بن الحسين بن بابويه",
                "ابي جعفر محمد بن علي بن الحسين بن بابويه",
                "محمد بن علي بن بابويه",
                "الشيخ الصدوق",
            ),
            "محمد بن علي بن بابويه أبو جعفر",
        ),
        (
            (
                "علي بن الحسين بن موسي بن بابويه",
                "علي بن الحسين بن بابويه",
                "علي بن بابويه",
            ),
            "علي بن الحسين بن موسى بن بابويه",
        ),
        (
            (
                "جعفر بن محمد بن قولويه",
                "ابو القاسم جعفر بن محمد بن قولويه",
                "ابي القاسم جعفر بن محمد بن قولويه",
                "جعفر بن محمد بن قولويه القمي",
            ),
            "جعفر بن محمد بن قولويه",
        ),
        (
            (
                "محمد بن ابراهيم النعماني",
                "ابو عبد الله محمد بن ابراهيم النعماني",
                "ابي عبد الله محمد بن ابراهيم النعماني",
            ),
            "محمد بن إبراهيم النعماني",
        ),
        (
            (
                "محمد بن محمد بن النعمان",
                "ابو عبد الله محمد بن محمد بن النعمان",
                "المفيد ابو عبد الله محمد بن محمد بن النعمان",
                "الشيخ المفيد",
            ),
            "محمد بن محمد بن النعمان",
        ),
        (
            (
                "احمد بن محمد بن خالد",
                "احمد بن محمد بن خالد البرقي",
                "احمد بن ابي عبد الله البرقي",
            ),
            "أحمد بن محمد بن خالد البرقي",
        ),
    ]
    for forms, canon_like in pillar_specs:
        root = _find_person_root(canon_like)
        if root is not None:
            for f in forms:
                ctx.unanimous_pillars[_n(f)] = root

    # Compiler-scoped Qummi pillar (reversible in sensitivity modes)
    attar_root = _find_person_root("محمد بن يحيى أبو جعفر العطار") or _find_person_root("محمد بن يحيى العطار")
    if attar_root is not None:
        ctx.qummi_pillars[_n("محمد بن يحيى")] = attar_root

    # Speaker-scoped fathers (`compiler_father_scope`, reversible in sensitivity modes)
    ali_babawayh = _find_person_root("علي بن الحسين بن موسى بن بابويه")
    if ali_babawayh is not None:
        for sid in _SADUQ_BOOK_IDS:
            ctx.compiler_fathers[sid] = ali_babawayh

    muh_khalid_barqi = _find_person_root("محمد بن خالد البرقي")
    if muh_khalid_barqi is not None:
        ctx.compiler_fathers["15101"] = muh_khalid_barqi

    ibrahim_hashim = _find_person_root("إبراهيم بن هاشم أبو إسحاق") or _find_person_root("إبراهيم بن هاشم أبو إسحاق القمي")
    if ibrahim_hashim is not None:
        ctx.compiler_fathers["12015"] = ibrahim_hashim

    def _register_father(son_pid: int | None, father_pid: int | None) -> None:
        if son_pid is None or father_pid is None:
            return
        f_root = min(clusters.get(father_pid, {father_pid}))
        for member_pid in clusters.get(son_pid, {son_pid}):
            ctx.narrator_fathers[int(member_pid)] = int(f_root)

    # 1. Ma'sum father-son lineage (100% deterministic historical lineage)
    for child_k, parent_k in (
        ("hasan", "ali"),
        ("husayn", "ali"),
        ("sajjad", "husayn"),
        ("baqir", "sajjad"),
        ("sadiq", "baqir"),
        ("kazim", "sadiq"),
        ("rida", "kazim"),
        ("jawad", "rida"),
        ("hadi", "jawad"),
        ("askari", "hadi"),
        ("mahdi", "askari"),
    ):
        _register_father(ctx.masum_ids.get(child_k), ctx.masum_ids.get(parent_k))
    _register_father(_find_person_root("ابو عبد الله جعفر بن محمد"), ctx.masum_ids.get("baqir"))
    _register_father(_find_person_root("علي بن موسى الرضا"), ctx.masum_ids.get("kazim"))

    # 2. Unanimous classical father-son narrator pairs across all cluster members
    _register_father(_find_person_root("علي بن إبراهيم بن هاشم"), ibrahim_hashim)
    for barqi_son in ("أحمد بن محمد بن خالد البرقي", "البرقي", "أحمد بن أبي عبد الله"):
        _register_father(_find_person_root(barqi_son), muh_khalid_barqi)
    _register_father(
        _find_person_root("أحمد بن محمد بن الحسن بن الوليد"),
        _find_person_root("محمد بن الحسن بن الوليد"),
    )
    for attar_son in ("أحمد بن محمد بن يحيى العطار", "أحمد بن محمد بن يحيى العطار القمي"):
        _register_father(_find_person_root(attar_son), attar_root)
    for saduq_son in ("محمد بن علي بن بابويه أبو جعفر", "الصدوق"):
        _register_father(_find_person_root(saduq_son), ali_babawayh)
    _register_father(
        _find_person_root("جعفر بن محمد بن مسعود"),
        _find_person_root("محمد بن مسعود العياشي"),
    )
    _register_father(
        _find_person_root("الحسين بن أحمد بن إدريس"),
        _find_person_root("أحمد بن إدريس"),
    )
    _register_father(
        _find_person_root("جعفر بن محمد بن جعفر بن موسى"),
        _find_person_root("محمد بن جعفر بن موسى"),
    )
    _register_father(
        _find_person_root("عبيد بن زرارة"),
        _find_person_root("زرارة بن أعين"),
    )
    _register_father(
        _find_person_root("عمرو بن أبي المقدام"),
        _find_person_root("ثابت بن هرمز"),
    )
    ismail_kazim = _find_person_root("إسماعيل بن موسى بن جعفر")
    _register_father(ismail_kazim, ctx.masum_ids.get("kazim"))
    for musa_ismail in (
        "موسى بن إسماعيل بن موسى بن جعفر",
        "أبو الحسن موسى بن إسماعيل بن موسى بن جعفر",
    ):
        _register_father(_find_person_root(musa_ismail), ismail_kazim)

    return ctx


_MASUM_KUNYA_RULES: tuple[tuple[tuple[str, ...], str | None], ...] = (
    ((_n("ابي عبد الله"), _n("ابو عبد الله"), _n("ابا عبد الله")), "sadiq"),
    ((_n("ابي جعفر الثاني"), _n("ابو جعفر الثاني"), _n("ابا جعفر الثاني"), _n("ابي جعفر محمد بن علي")), "jawad"),
    ((_n("ابي جعفر"), _n("ابو جعفر"), _n("ابا جعفر")), "baqir"),
    ((_n("ابي الحسن الرضا"), _n("ابو الحسن الرضا"), _n("الرضا")), "rida"),
    ((_n("ابي الحسن الاول"), _n("ابي الحسن موسي"), _n("ابي الحسن الماضي"), _n("ابو الحسن موسي")), "kazim"),
    ((_n("ابي الحسن الثالث"), _n("ابي الحسن العسكري"), _n("ابي الحسن علي بن محمد")), "hadi"),
    ((_n("ابي محمد"), _n("ابو محمد"), _n("ابا محمد")), "askari"),
    # Bare Abu al-Hasan (c) is unambiguously a Ma'sum endpoint, though ambiguous between 7th/8th/10th
    ((_n("ابي الحسن"), _n("ابو الحسن"), _n("ابا الحسن")), None),
)


def _resolve_masum_kunya(norm: str, pillar_ctx: Stage2PillarContext) -> tuple[int | None, list[int] | None, bool]:
    """Return `(masum_person_id, candidate_masum_ids, is_masum_kunya)`."""
    for hints, key in _MASUM_KUNYA_RULES:
        if any(h in norm for h in hints):
            if key is not None:
                pid = pillar_ctx.masum_ids.get(key)
                if pid is not None:
                    return pid, [pid], True
            else:
                cands = [
                    pillar_ctx.masum_ids[k]
                    for k in ("kazim", "rida", "hadi")
                    if k in pillar_ctx.masum_ids
                ]
                return None, cands or None, True
    return None, None, False


_KIN_TRAIL_NOISE_RE = re.compile(
    r"(?:\s+|[-()،.[\]]+)+(?:"
    + _n(
        r"رحمه\s+الله(?:\s+تعالي)?|ره|رضي\s+الله\s+عنه(?:ما)?|رض|قدس\s+سره|"
        r"عليه\s+السلام|عليهما\s+السلام|عليهم\s+السلام|ع|خ\s+ل|خ|يب"
    )
    + r")(?:\s+|[-()،.[\]]+)*$"
)

_CITED_TITLE_TO_SOURCE_ID: dict[str, str] = {
    _n("التفسير"): "12015",
    _n("تفسير القمي"): "12015",
    _n("تفسير علي بن ابراهيم"): "12015",
    _n("المحاسن"): "15101",
    _n("العلل"): "10107",
    _n("علل الشرائع"): "10107",
    _n("الخصال"): "15339",
    _n("التوحيد"): "15046",
    _n("العيون"): "14032",
    _n("عيون اخبار الرضا"): "14032",
    _n("معاني الاخبار"): "15257",
    _n("ثواب الاعمال"): "15151",
    _n("كمال الدين"): "27045",
    _n("الفقيه"): "11021",
    _n("امالي الصدوق"): "15033",
}


def clean_kin_pronoun_token(norm: str | None) -> str | None:
    """Classify pure father/grandfather pronoun tokens even with trailing eulogies or variant tags."""
    s = (norm or "").strip(" ()[]-،.:؛")
    for _ in range(3):
        nxt = _KIN_TRAIL_NOISE_RE.sub("", s).strip(" ()[]-،.:؛")
        if nxt == s:
            break
        s = nxt
    if s in (_n("ابيه"), _n("ابوه"), _n("والده")):
        return "father"
    if s in (_n("ابي"), _n("والدي")):
        return "speaker_father"
    if s == _n("جده"):
        return "grandfather"
    return None


def resolve_cited_compiler_father(
    cited_sources: Sequence[str] | None,
    pillar_ctx: Stage2PillarContext,
) -> int | None:
    """Return unanimous compiler father if every cited source belongs to the same father-transmitting compiler."""
    if not cited_sources:
        return None
    fathers: set[int] = set()
    for raw_src in cited_sources:
        s = str(raw_src or "").strip()
        if not s:
            continue
        mapped = _CITED_TITLE_TO_SOURCE_ID.get(_n(s), s)
        f_pid = pillar_ctx.compiler_fathers.get(mapped)
        if f_pid is None:
            return None
        fathers.add(int(f_pid))
    return next(iter(fathers)) if len(fathers) == 1 else None


def resolve_kin_from_antecedent(
    kin_kind: str,
    prev_resolved_person_id: int | None,
    lookup: PersonLookup,
    clusters: dict[int, set[int]],
    pillar_ctx: Stage2PillarContext,
) -> tuple[int | None, str, list[int] | None, str]:
    """Deterministically resolve `'father'` or `'grandfather'` from a resolved antecedent `Person`."""
    from eshia_research.rijal.name_grammar import parse_name

    if prev_resolved_person_id is None:
        return None, "gap", None, "pronoun_unresolved"

    def _single_father(son_pid: int) -> tuple[int | None, list[int] | None, str | None]:
        son_root = min(clusters.get(son_pid, {son_pid}))
        for cand_son in (son_pid, son_root):
            if cand_son in pillar_ctx.narrator_fathers:
                f_root = pillar_ctx.narrator_fathers[cand_son]
                return f_root, [f_root], "compiler_father_scope"
        father_pid, father_name_norm = None, None
        for cand_son in (son_pid, son_root, *sorted(clusters.get(son_pid, ()))):
            fp, fn = lookup.father_of.get(cand_son, (None, None))
            if fp is not None:
                father_pid, father_name_norm = fp, fn
                break
            if fn and not father_name_norm:
                father_name_norm = fn
        if father_pid is not None:
            root = min(clusters.get(father_pid, {father_pid}))
            return root, [root], "father_relation"

        # Derive full nasab father name from the son's canonical name when `father_of` only stored a truncated form
        canon_norm = lookup.person_name.get(son_pid) or lookup.person_name.get(son_root) or ""
        parsed_canon = parse_name(canon_norm) if canon_norm else None
        canon_father = (
            parsed_canon.father_norm
            if parsed_canon and not parsed_canon.is_ibn_form and parsed_canon.father_norm
            else None
        )
        candidate_names: list[str] = []
        for nm in (canon_father, father_name_norm):
            if nm and nm not in candidate_names:
                candidate_names.append(nm)

        ambig_fallback: list[int] | None = None
        for fname in candidate_names:
            if fname in pillar_ctx.unanimous_pillars:
                p_root = pillar_ctx.unanimous_pillars[fname]
                if p_root != son_root:
                    return p_root, [p_root], "father_nasab"
            ranked, matched = lookup.candidates_for(fname)
            if not ranked:
                continue
            winner = lookup.decisive(ranked, matched)
            if winner is not None:
                w_root = min(clusters.get(winner, {winner}))
                if w_root != son_root:
                    return w_root, [w_root], "father_nasab"
            # Multi-word father nasab where all top-tier matches collapse to a single cluster root
            all_roots = list(
                dict.fromkeys(
                    min(clusters.get(pid, {pid}))
                    for pid, _d, _s in ranked
                    if min(clusters.get(pid, {pid})) != son_root
                )
            )
            if " " in fname and len(all_roots) == 1:
                return all_roots[0], [all_roots[0]], "father_nasab"
            if 1 < len(all_roots) <= 6 and ambig_fallback is None:
                ambig_fallback = all_roots
        return None, ambig_fallback, None

    if kin_kind == "father":
        f_pid, f_cands, f_rule = _single_father(prev_resolved_person_id)
        if f_pid is not None and f_rule is not None:
            return f_pid, "resolved", [f_pid], f_rule
        if f_cands:
            return None, "ambiguous", f_cands, "father_nasab_ambiguous"
        return None, "gap", None, "pronoun_unresolved"

    if kin_kind == "grandfather":
        f_pid, _, _ = _single_father(prev_resolved_person_id)
        if f_pid is not None:
            gp_pid, gp_cands, _ = _single_father(f_pid)
            if gp_pid is not None:
                return gp_pid, "resolved", [gp_pid], "father_relation"
            if gp_cands:
                return None, "ambiguous", gp_cands, "father_nasab_ambiguous"
        return None, "gap", None, "pronoun_unresolved"

    return None, "gap", None, "pronoun_unresolved"


def _resolve_alid_kin_apposition(
    norm: str,
    prev_resolved_person_id: int | None,
    lookup: PersonLookup,
    clusters: dict[int, set[int]],
    pillar_ctx: Stage2PillarContext,
) -> int | None:
    """Resolve `جده جعفر بن محمد`, `جده علي بن الحسين`, `أبيه موسى بن جعفر`, `أخيه موسى بن جعفر` in Alid chains."""
    m = _APPOSITION.match(norm)
    if not m:
        return None
    kin_word, tail_raw = m[1], m[2].strip()
    tail_clean = _KIN_TRAIL_NOISE_RE.sub("", tail_raw).strip(" ()[]-،.:؛")
    explicit_m = _explicit_masum_person(tail_clean, lookup)
    if explicit_m is not None:
        return min(clusters.get(explicit_m, {explicit_m}))
    if prev_resolved_person_id is None:
        return None
    # Walk up `narrator_fathers` from `prev_resolved_person_id` to verify the antecedent belongs to the Alid Ma'sum tree
    ancestors: list[int] = []
    cur = min(clusters.get(prev_resolved_person_id, {prev_resolved_person_id}))
    seen: set[int] = {cur}
    for _ in range(10):
        f = pillar_ctx.narrator_fathers.get(cur)
        if f is None:
            fp, _ = lookup.father_of.get(cur, (None, None))
            f = min(clusters.get(fp, {fp})) if fp is not None else None
        if f is None or f in seen:
            break
        ancestors.append(f)
        seen.add(f)
        cur = f
    if not ancestors:
        return None
    sadiq_id = pillar_ctx.masum_ids.get("sadiq")
    sajjad_id = pillar_ctx.masum_ids.get("sajjad")
    kazim_id = pillar_ctx.masum_ids.get("kazim")
    baqir_id = pillar_ctx.masum_ids.get("baqir")
    husayn_id = pillar_ctx.masum_ids.get("husayn")
    if tail_clean in (_n("جعفر بن محمد"), _n("ابي عبد الله جعفر بن محمد")) and sadiq_id in ancestors:
        return sadiq_id
    if tail_clean in (_n("علي بن الحسين"), _n("علي بن الحسين بن علي")) and sajjad_id in ancestors:
        return sajjad_id
    if tail_clean == _n("موسي بن جعفر") and (kazim_id in ancestors or (kin_word == _n("اخيه") and sadiq_id in ancestors)):
        return kazim_id
    if tail_clean == _n("محمد بن علي") and baqir_id in ancestors:
        return baqir_id
    if tail_clean == _n("الحسين بن علي") and husayn_id in ancestors:
        return husayn_id
    return None


def _resolve_node_against_persons(
    norm: str,
    node_type: str,
    relation_kind: str | None,
    prev_resolved_person_id: int | None,
    position: int,
    source_book_id: str,
    lookup: PersonLookup,
    clusters: dict[int, set[int]],
    pillar_ctx: Stage2PillarContext,
    cited_sources: Sequence[str] | None = None,
) -> tuple[int | None, str, list[int] | None, str | None, bool, str | None]:
    """Return `(person_id, status, candidate_ids, rule, is_gap, gap_kind)`.

    Never bridges genuine textual gaps and never silently collapses genuinely
    ambiguous non-Ma'sum homonyms. Speaker-scoped fathers and Qummi compiler
    pillars are explicitly tagged (`compiler_father_scope` / `compiler_qummi_pillar`)
    so sensitivity modes can toggle them reversibly.
    """
    kin_tok = clean_kin_pronoun_token(norm)
    if relation_kind in ("father", "grandfather") and kin_tok is None:
        kin_tok = relation_kind

    # 1. Position-0 speaker father (`حدثنا أبي` / `عن أبيه` quoting a single father-transmitting compiler)
    if position == 0 and kin_tok in ("speaker_father", "father"):
        if kin_tok == "speaker_father" and source_book_id in pillar_ctx.compiler_fathers:
            f_root = pillar_ctx.compiler_fathers[source_book_id]
            return f_root, "resolved", [f_root], "compiler_father_scope", False, None
        cited_father = resolve_cited_compiler_father(cited_sources, pillar_ctx)
        if cited_father is not None:
            return cited_father, "resolved", [cited_father], "cited_compiler_father_scope", False, None

    if node_type == PRONOUN or kin_tok is not None:
        eff_kin = "father" if kin_tok == "speaker_father" else kin_tok
        if eff_kin in ("father", "grandfather") and prev_resolved_person_id is not None:
            k_pid, k_status, k_cands, k_rule = resolve_kin_from_antecedent(
                eff_kin, prev_resolved_person_id, lookup, clusters, pillar_ctx
            )
            if k_status == "resolved" and k_pid is not None:
                return k_pid, "resolved", k_cands, k_rule, False, None
            if k_status == "ambiguous" and k_cands:
                return None, "ambiguous", k_cands, k_rule, False, None
        return None, "gap", None, "pronoun_unresolved", True, "pronoun_unresolved"

    # 2. Ma'sum endpoints (explicit names & honorific-marked Imam kunyas)
    if node_type == IMAM:
        explicit = _explicit_masum_person(norm, lookup)
        if explicit is not None:
            root = min(clusters.get(explicit, {explicit}))
            return root, "resolved", [root], "explicit_masum", False, None
        mpid, mcands, is_mk = _resolve_masum_kunya(norm, pillar_ctx)
        if is_mk:
            if mpid is not None:
                return mpid, "resolved", [mpid], "masum_kunya_endpoint", False, None
            return None, "resolved", mcands, "masum_kunya_endpoint", False, None

    # 3. Unanimous classical pillars & reversible Qummi compiler pillars
    if norm in pillar_ctx.unanimous_pillars:
        root = pillar_ctx.unanimous_pillars[norm]
        return root, "resolved", [root], "unanimous_pillar", False, None
    # Post-329 AH compilations opening with bare `محمد بن يعقوب` at upper link (pos <= 2)
    # are transmitting from al-Kulayni (compiler of al-Kafi, d. 329 AH).
    if (
        norm == _n("محمد بن يعقوب")
        and position <= 2
        and (COMPILER_DEATH_AH.get(source_book_id) or 0) > 329
        and _n("محمد بن يعقوب الكليني") in pillar_ctx.unanimous_pillars
    ):
        root = pillar_ctx.unanimous_pillars[_n("محمد بن يعقوب الكليني")]
        return root, "resolved", [root], "post_329_kulayni_compiler", False, None
    if norm in pillar_ctx.qummi_pillars and source_book_id in _QUMMI_COMPILATION_BOOK_IDS:
        root = pillar_ctx.unanimous_pillars.get(norm) or pillar_ctx.qummi_pillars[norm]
        return root, "resolved", [root], "compiler_qummi_pillar", False, None

    if _APPOSITION.match(norm):
        alid_kin = _resolve_alid_kin_apposition(
            norm, prev_resolved_person_id, lookup, clusters, pillar_ctx
        )
        if alid_kin is not None:
            return alid_kin, "resolved", [alid_kin], "kin_apposition", False, None
        surf = resolve_surface_token(
            lookup,
            norm,
            prev_person_id=prev_resolved_person_id,
            allow_nisba_strip=True,
        )
        if surf.method == "kin_apposition" and surf.person_id is not None:
            root = min(clusters.get(surf.person_id, {surf.person_id}))
            return root, "resolved", [root], "kin_apposition", False, None
        cands = [min(clusters.get(pid, {pid})) for pid in surf.candidate_person_ids]
        dedup_cands = list(dict.fromkeys(cands))[:10]
        if dedup_cands:
            return None, "ambiguous", dedup_cands, "ambiguous_homonym", False, None
        return None, "unresolved", None, "no_surface_match", False, None

    ranked, matched_form, is_shared = lookup.isnad_candidates(norm)
    if not ranked:
        surf = resolve_surface_token(
            lookup,
            norm,
            prev_person_id=prev_resolved_person_id,
            allow_nisba_strip=True,
        )
        if surf.person_id is not None:
            root = min(clusters.get(surf.person_id, {surf.person_id}))
            rule_name = "trailing_nisba_nasab" if surf.method == "nisba_strip" else "unique_cluster_match"
            return root, "resolved", [root], rule_name, False, None
        if surf.candidate_person_ids:
            dedup_cands = list(
                dict.fromkeys(min(clusters.get(pid, {pid})) for pid in surf.candidate_person_ids)
            )[:10]
            return None, "ambiguous", dedup_cands, "ambiguous_homonym", False, None
        return None, "unresolved", None, "no_surface_match", False, None

    # Collapse equivalent persons via same_person_as clusters before deciding ambiguity
    cluster_roots_ordered: list[int] = []
    seen_roots: set[int] = set()
    for pid, _deriv, _shared in ranked:
        root = min(clusters.get(pid, {pid}))
        if root not in seen_roots:
            seen_roots.add(root)
            cluster_roots_ordered.append(root)

    if not is_shared and len(cluster_roots_ordered) == 1:
        root = cluster_roots_ordered[0]
        return root, "resolved", [root], "unique_cluster_match", False, None

    # Check if top derivation tier (including Mu'jam title_verdict) has a single cluster winner
    if not is_shared:
        winner = lookup.decisive(ranked, matched_form)
        if winner is not None:
            root = min(clusters.get(winner, {winner}))
            return root, "resolved", [root], "decisive_tier_match", False, None

    return (
        None,
        "ambiguous",
        cluster_roots_ordered[:10],
        "ambiguous_homonym",
        False,
        None,
    )


def _extract_book_stage2(
    db: Session,
    book: Book,
    manifest_rec: dict[str, Any],
    lookup: PersonLookup,
    clusters: dict[int, set[int]],
    pillar_ctx: Stage2PillarContext,
) -> Stage2BookStats:
    sid = str(book.source_book_id)
    title_ar = manifest_rec.get("title_ar") or book.title_original
    tier = str(manifest_rec.get("tier") or "1B")
    death_ah = COMPILER_DEATH_AH.get(sid)
    traps_payload = {
        "action": manifest_rec.get("action"),
        "graph_partition": manifest_rec.get("graph_partition"),
        "digital_warning": manifest_rec.get("digital_warning"),
        "trap": manifest_rec.get("trap"),
        "edition_note": manifest_rec.get("edition_note"),
    }

    stats = Stage2BookStats(source_book_id=sid, title_ar=title_ar)
    layer_counts: Counter[str] = Counter()

    # Delete existing staged rows for this book (explicit child deletes because
    # SQLite does not enable ON DELETE CASCADE unless PRAGMA foreign_keys = ON).
    old_report_ids = list(
        db.scalars(select(StagedReport.id).where(StagedReport.source_book_id == sid))
    )
    if old_report_ids:
        old_chain_ids = list(
            db.scalars(
                select(StagedChain.id).where(
                    StagedChain.staged_report_id.in_(old_report_ids)
                )
            )
        )
        if old_chain_ids:
            for i in range(0, len(old_chain_ids), 500):
                db.execute(
                    delete(StagedChainNode).where(
                        StagedChainNode.staged_chain_id.in_(old_chain_ids[i : i + 500])
                    )
                )
            for i in range(0, len(old_report_ids), 500):
                db.execute(
                    delete(StagedChain).where(
                        StagedChain.staged_report_id.in_(old_report_ids[i : i + 500])
                    )
                )
        db.execute(delete(StagedReport).where(StagedReport.source_book_id == sid))
        db.flush()

    for vol_num, urls, vol_pages in read_volumes(db, book, RULES[sid]):
        stats.pages_scanned += len(vol_pages)
        book_state: dict[str, Any] = {
            "in_mustadrak": False,
            "in_index": False,
            "primary_seen": False,
            "sub_book_title": None,
            "sub_book_opening_route": None,
            "stratum": "ali_ibn_ibrahim" if sid == "12015" else None,
            "sub_work": "thawab_al_amal" if sid == "15151" else None,
            "majlis": None,
            "active_block_header": None,
        }

        max_page_in_vol = max(urls, default=0)
        layer_of: dict[int, str] = {}
        cleaned_pages: list[tuple[int, list[str]]] = []
        for number, paragraphs in vol_pages:
            cleaned = _strip_page_footnotes("\n".join(paragraphs))
            if not cleaned:
                continue
            layer_of[number] = _classify_page_layer(
                sid, vol_num, number, max_page_in_vol, cleaned, book_state
            )
            cleaned_pages.append((number, cleaned.splitlines()))

        before = ""  # end of the previous piece, where a header may still stand
        chapter = None
        for piece in split_volume(cleaned_pages, RULES[sid]):
            rep_num = None if piece.number is None else str(piece.number)
            chunk_text = piece.text
            headers = [before]
            if piece.chapter != chapter:
                chapter = piece.chapter
                headers.append(chapter or "")
            if not piece.marked:
                headers.append(chunk_text)
            gap_text = "\n".join(headers)
            before = chunk_text[-800:]
            gap_sv, _ = _searchable_view(gap_text)
            chunk_head_sv, _ = _searchable_view(chunk_text[:350])

            # Reset Qurb block header on chapter break
            if _CHAPTER_HEADER_RE.search(gap_sv):
                book_state["active_block_header"] = None

            # Book-specific state transitions in intervening header text + chunk head
            scan_ctx_sv = gap_sv + "\n" + chunk_head_sv
            if sid == "86022":
                sb_m = _USUL16_SUBBOOK_RE.search(gap_sv)
                if sb_m:
                    # Keep readable raw slice from gap_text
                    _, g_map = _searchable_view(gap_text)
                    raw_title = gap_text[g_map[sb_m.start(1)] : g_map[sb_m.end(1)]]
                    book_state["sub_book_title"] = " ".join(raw_title.split())[:200]
                    book_state["sub_book_opening_route"] = None
            elif sid == "12015":
                # Said of this report alone: the next one is 'Ali b. Ibrahim's own again.
                jarud = _QUMMI_JARUD_RE.search(chunk_head_sv[:120])
                book_state["stratum"] = "abu_al_jarud" if jarud else "ali_ibn_ibrahim"
            elif sid == "15151":
                if _IQAB_RESET_RE.search(scan_ctx_sv):
                    book_state["sub_work"] = "iqab_al_amal"
            elif sid in _AMALI_BOOK_IDS:
                mj_m = _MAJLIS_RE.search(gap_sv)
                if mj_m:
                    _, g_map = _searchable_view(gap_text)
                    raw_mj = gap_text[g_map[mj_m.start(1)] : g_map[mj_m.end(1)]]
                    book_state["majlis"] = " ".join(raw_mj.split())[:150]

            base_layer = layer_of[piece.start_page]
            if base_layer == "primary_text" and not piece.marked:
                base_layer = "unmarked_text"

            # Report-level layer overrides (author commentary, embedded letters, modern takhrij)
            layer = base_layer
            if layer in ("primary_text", "unmarked_text"):
                if sid in _SADUQ_COMMENTARY_BOOK_IDS and _AUTHOR_COMMENTARY_RE.search(chunk_head_sv):
                    layer = "author_commentary"
                elif sid == "86698" and _EDITORIAL_ISNAD_JUNK_RE.search(_n(chunk_text[:320])):
                    layer = "editorial_supplement"
                elif sid in ("27045", "15084", "15220") and _EMBEDDED_LETTER_RE.search(chunk_head_sv) and not _ISNAD_SIGNAL_RE.search(chunk_head_sv[:180]):
                    layer = "embedded_letter"

            isnad_raw, matn_raw, parser_conf = _split_isnad_and_matn(chunk_text)
            if layer in ("author_commentary", "editorial_supplement", "unmarked_text"):
                isnad_raw = None
            elif isnad_raw and _EDITORIAL_ISNAD_JUNK_RE.search(_n(isnad_raw)):
                isnad_raw = None
                layer = "editorial_supplement"

            # Record sub-book opening route for 86022 (first full isnad in sub-book)
            if (
                sid == "86022"
                and isnad_raw
                and book_state["sub_book_opening_route"] is None
                and len(isnad_raw) > 35
            ):
                book_state["sub_book_opening_route"] = isnad_raw[:500]

            # Handle Qurb al-Isnad (27041) block-header inheritance without rewriting isnad_raw
            inherited_block = False
            inherited_header_text: str | None = None
            if sid == "27041" and isnad_raw:
                isnad_n = _n(isnad_raw)
                if _BACK_REF_RE.search(isnad_n) or _COMPRESSED_RE.search(isnad_n[:50]):
                    if book_state["active_block_header"]:
                        inherited_block = True
                        inherited_header_text = book_state["active_block_header"]
                elif len(isnad_raw) >= 25:
                    book_state["active_block_header"] = isnad_raw[:400]

            meta: dict[str, Any] = {}
            if piece.chapter:
                meta["chapter"] = piece.chapter
            if piece.note:
                meta["compiler_note"] = piece.note
            if sid == "86022":
                if book_state["sub_book_title"]:
                    meta["sub_book_title"] = book_state["sub_book_title"]
                if book_state["sub_book_opening_route"]:
                    meta["sub_book_opening_route"] = book_state["sub_book_opening_route"]
                sigla = sorted(set(_APPARATUS_SIGLUM_RE.findall(chunk_text)))
                if sigla:
                    meta["apparatus_markers"] = sigla
            if sid == "12015" and book_state["stratum"]:
                meta["stratum"] = book_state["stratum"]
            if sid == "15151" and book_state["sub_work"]:
                meta["sub_work"] = book_state["sub_work"]
            if sid in _AMALI_BOOK_IDS and book_state["majlis"]:
                meta["majlis"] = book_state["majlis"]
            if inherited_header_text:
                meta["inherited_block_header"] = inherited_header_text
            if sid in ("27045", "15084", "15220") and _EMBEDDED_LETTER_RE.search(chunk_head_sv):
                meta["contains_embedded_letter"] = True

            matn_norm = normalise_arabic_persian(strip_diacritics(matn_raw))
            if not matn_norm:
                continue

            report_obj = StagedReport(
                source_book_id=sid,
                tier=tier,
                compiler_death_ah=death_ah,
                volume=vol_num,
                start_page=piece.start_page,
                end_page=piece.end_page,
                report_number=rep_num,
                layer=layer,
                isnad_raw=isnad_raw,
                matn_raw=matn_raw,
                matn_norm=matn_norm,
                source_url=urls[piece.start_page],
                parser_confidence=parser_conf,
                manifest_traps_json=traps_payload,
                metadata_json=meta or None,
            )

            stats.reports_extracted += 1
            layer_counts[layer] += 1
            if layer in ("primary_text", "embedded_letter"):
                stats.primary_reports += 1
            else:
                stats.non_primary_reports += 1

            # Parse chains for primary_text / modern_mustadrak / embedded_letter reports
            if isnad_raw and layer not in ("editorial_supplement", "author_commentary"):
                tok_chains = tokenize_isnad(isnad_raw)
                for c_idx, tchain in enumerate(tok_chains):
                    if not tchain.tokens:
                        continue
                    opening_type = _detect_opening_type(
                        isnad_raw, tchain.flags, inherited_block
                    )
                    gap_markers: list[str] = []
                    if "raf" in tchain.flags:
                        gap_markers.append("irsal_raf")
                    if "compressed_isnad" in tchain.flags:
                        gap_markers.append("compressed_muanan")

                    chain_obj = StagedChain(
                        chain_index=c_idx,
                        isnad_raw=isnad_raw,
                        has_explicit_gap=bool(gap_markers),
                        gap_markers_json=None,
                        opening_type=opening_type,
                    )
                    stats.chains_extracted += 1

                    prev_resolved_pid: int | None = None
                    chain_cross_ref_kinds: list[str] = []
                    for pos, tok in enumerate(tchain.tokens):
                        clean_raw, clean_norm, xref_kind = strip_cross_ref_suffix(
                            tok.raw, tok.norm
                        )
                        if xref_kind:
                            chain_cross_ref_kinds.append(xref_kind)
                        is_gap, gap_kind = _classify_gap_for_token(
                            clean_raw, clean_norm, tok.node_type, tok.phrase
                        )
                        if is_gap:
                            res_pid = None
                            res_status = "gap"
                            cand_ids = None
                            res_rule = gap_kind
                            if gap_kind and gap_kind not in gap_markers:
                                gap_markers.append(gap_kind)
                        else:
                            (
                                res_pid,
                                res_status,
                                cand_ids,
                                res_rule,
                                pron_gap,
                                pron_gap_kind,
                            ) = _resolve_node_against_persons(
                                clean_norm,
                                tok.node_type,
                                tok.relation_kind,
                                prev_resolved_pid,
                                pos,
                                sid,
                                lookup,
                                clusters,
                                pillar_ctx,
                            )
                            if pron_gap:
                                is_gap = True
                                gap_kind = pron_gap_kind
                                if gap_kind and gap_kind not in gap_markers:
                                    gap_markers.append(gap_kind)

                        prev_resolved_pid = res_pid if res_status == "resolved" else None
                        chain_obj.nodes.append(
                            StagedChainNode(
                                position=pos,
                                surface_form=clean_raw[:512],
                                surface_norm=clean_norm[:512],
                                transmission_mode=(tok.phrase or None),
                                is_gap=is_gap,
                                gap_kind=gap_kind,
                                resolved_person_id=res_pid,
                                resolution_status=res_status,
                                candidate_person_ids_json=cand_ids,
                                resolution_rule=res_rule,
                            )
                        )
                        stats.nodes_extracted += 1
                        if res_status == "resolved":
                            stats.nodes_resolved += 1
                        elif res_status == "ambiguous":
                            stats.nodes_ambiguous += 1
                        elif res_status == "gap":
                            stats.nodes_gap += 1
                        else:
                            stats.nodes_unresolved += 1

                    if chain_cross_ref_kinds:
                        meta = dict(report_obj.metadata_json or {})
                        meta["cross_ref_kinds"] = sorted(set(chain_cross_ref_kinds))
                        report_obj.metadata_json = meta
                    if gap_markers:
                        chain_obj.has_explicit_gap = True
                        chain_obj.gap_markers_json = gap_markers
                    report_obj.chains.append(chain_obj)

            db.add(report_obj)
            if stats.reports_extracted % 250 == 0:
                db.flush()

    stats.layers = dict(sorted(layer_counts.items()))
    db.commit()
    return stats


def extract_stage2_corpus(
    db: Session,
    *,
    source_book_ids: list[str] | None = None,
    rebuild_fts: bool = True,
) -> Stage2RunStats:
    """Extract Stage 2 isolated reports/chains across all 37 chained Sprint 2+3 books.

    Strictly refuses `12013` and any `QUARANTINE` book. Zero writes to
    production `hadiths`, `chains`, `chain_nodes`, or `mention_resolutions`.
    """
    manifest_by_id = load_manifest_records_by_eshia_id()
    quarantined = set(QUARANTINED_SOURCE_BOOK_IDS) | {
        eid for eid, rec in manifest_by_id.items() if rec.get("action") == "QUARANTINE"
    }

    target_ids = list(source_book_ids) if source_book_ids else list(STAGE2_CHAINED_SOURCE_BOOK_IDS)
    for sid in target_ids:
        if sid in quarantined:
            raise ValueError(
                f"Refused Stage 2 chain extraction on quarantined book {sid} "
                "(QUARANTINE works are strictly barred from chain extraction)."
            )

    lookup = build_person_lookup(db)
    clusters = same_person_clusters(db, None)
    pillar_ctx = _build_stage2_pillar_context(db, clusters)

    run_stats = Stage2RunStats()
    for sid in target_ids:
        book = db.scalar(select(Book).where(Book.source_book_id == sid))
        if book is None:
            continue
        manifest_rec = manifest_by_id.get(sid) or (
            (book.metadata_json or {}).get("usul16_manifest") or {}
        )
        bstats = _extract_book_stage2(db, book, manifest_rec, lookup, clusters, pillar_ctx)
        run_stats.books_processed += 1
        run_stats.total_reports += bstats.reports_extracted
        run_stats.total_chains += bstats.chains_extracted
        run_stats.total_nodes += bstats.nodes_extracted
        run_stats.per_book.append(bstats)

    if rebuild_fts:
        run_stats.fts_indexed = rebuild_staged_reports_fts(db, commit=True)

    return run_stats
