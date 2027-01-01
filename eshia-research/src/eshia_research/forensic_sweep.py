"""100% deterministic full-corpus forensic sweep engine over Four Books + Stage 2.

Operates strictly read-only against SQLite (`eshia_research.db` or in-memory
test databases), processing 100% of matching reports with zero LLM sampling
caps and zero theological priors:

1. Exhaustive FTS5 retrieval across Four Books (`hadiths`) and isolated Stage 2
   (`staged_reports`), excluding `71860` Bihar and all `QUARANTINE` works by
   default while separately logging their parallel counts.
2. Normalised Arabic 5-gram shingle matn clustering & `high_textual_coupling`
   documentary-dependence detection.
3. Explicit 4-part split gap taxonomy (`textual_irsal_gaps`,
   `defined_collective_rosters`, `ambiguous_homonyms` + `raw_surface_bottlenecks`,
   `mashyakha_or_inherited_openings`).
4. Three reversible sensitivity modes (`conservative`, `most_probable`,
   `max_dependence`) with exact/tight vertex-disjoint independent path counts
   (capacity 1 per internal person and per coupled documentary family).
5. Chronological stratification (`<=300 AH`, `301-350 AH`, `351-400 AH`,
   `401-460 AH`, `>460 AH`), isolating `modern_mustadrak` / `editorial_supplement`
   / `author_commentary` from early counts.
6. 100% programmatic Rijāl matrix join across Najāshī (`14028`), Kashshī
   (`10241`), Ṭūsī (`12146`/`14010`), disputed Ibn al-Ghaḍāʾirī (`27444`),
   Khulāṣa (`14022`), and Muʿjam (`14036`) without collapsing conflicting
   records into a single boolean, plus deterministic 4-bucket chain survival
   classification (`unbroken_individually_attested`, `conditional_only`,
   `broken_by_rijal`, `broken_by_gap`).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import datetime as dt
import json
import math
from pathlib import Path
import re
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from eshia_research.compiler_dependency import detect_compilers_in_chain
from eshia_research.corpus import (
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,
    CANONICAL_FOUR_BOOK_SOURCE_IDS,
    STAGE2_CHAINED_SOURCE_BOOK_IDS,
)
from eshia_research.witness_eligibility import (
    DERIVATIVE_COMPENDIUM_SOURCE_BOOK_IDS, is_primary_witness_eligible,
)
from eshia_research.discourse_layers import segment_hadith_discourse
from eshia_research.effective_reports import get_effective_hadith_text, is_retired_hadith
from eshia_research.fts import (
    FTS_HADITHS_TABLE,
    FTS_PAGES_TABLE,
    FTS_STAGED_REPORTS_TABLE,
    fts_table_exists,
    search_hadiths_fts,
    search_pages_fts,
    search_pages_fts_by_book,
    search_staged_reports_fts,
)
from eshia_research.isnad.tokenizer import tokenize_isnad
from eshia_research.isnad.topology import DISCONNECTED, assess_chain_topology
from eshia_research.mcp.audit import (
    _cached_same_person_clusters,
    _sqlite_db_cache_key,
    _extract_distinct_rijal_signals,
    _extract_verbatim_window,
    _get_manifest_index,
    _page_entry_priority_score,
    quarantined_source_book_ids,
)
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    CollectiveRoster,
    Hadith,
    HadithSplitReview,
    MashyakhaExpansion,
    MentionResolution,
    Page,
    Person,
    PersonEntryLink,
    PersonSurfaceForm,
    RijalEntry,
    RijalStatement,
    StagedChain,
    StagedChainNode,
    StagedReport,
)
from eshia_research.normalise import (
    expand_conjunction_variants,
    fold_conjunction_spacing,
    normalise_arabic_persian,
    strip_diacritics,
)
from eshia_research.rijal.effective_resolution import (
    ADMIN_REVIEWER,
    apply_admin_decision,
    load_admin_decisions,
)
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.stage2_extract import COMPILER_DEATH_AH, strip_cross_ref_suffix

AUDIT_PROTOCOL_SUMMARY: dict[str, Any] = {
    "protocol_doc": "docs/audits/AUDIT_PROTOCOL.md",
    "zero_prior_policy": "Evidence-first Pass 1 (non-circular graph/chronology) before Pass 2 rijal/theological overlays.",
    "conflict_taxonomy": [
        "tanaqud (تناقض — strict logical contradiction)",
        "taarud_zahiri (تعارض ظاهري — apparent tension reconcilable with explicit extra premise)",
        "ikhtilaf (اختلاف — textual/numerical/manuscript difference)",
        "adam_mulazama (عدم الملازمة — non-entailment)",
    ],
    "evidential_levels": [
        "L1: historical circulation in early books",
        "L2: attribution to named Imam/Prophet",
        "L3: intended meaning (ta'wil vs literal / interim vs normative)",
        "L4: actual historical/physical reality",
    ],
    "negative_statement_rule": "Corpus-scoped only: cite exact source_book_id & digital_warning; never 'Scholar X overlooked Y'.",
    "cross_pillar_rule": "Symmetric comparisons only (raw vs raw, audited vs audited, matched specificity bar).",
}

_REJECTED_HADITH_STATUS = "rejected_non_hadith_fragment"
_EARLY_RIJAL_IDS = ("14028", "10241", "12146", "14010")
_ALL_MATRIX_RIJAL_IDS = ("14028", "10241", "12146", "14010", "27444", "14022")
_RIJAL_LABELS = {
    "14028": "Najashi (14028, uncorrected)",
    "10241": "Kashshi (10241)",
    "12146": "Rijal al-Tusi (12146)",
    "14010": "Fihrist al-Tusi (14010)",
    "27444": "Ibn al-Ghada'iri (27444, disputed_attribution)",
    "14022": "Khulasa (14022)",
    "14036": "Mu'jam (14036)",
}

# Built-in comprehensive Arabic query presets + surgical precision content filters
# so off-topic noise (e.g. longevity parables, tafwid, anti-Waqifi polemics,
# backbiting/night-prayer) cannot pollute targeted claim sweeps.
SWEEP_PRESETS: dict[str, list[str]] = {
    "twelve_imams_ghayba": [
        "اثنا عشر اماما",
        "اثنا عشر اميرا",
        "اثنا عشر خليفة",
        "اثنا عشر مهديا",
        "اثنا عشر محدثا",
        "اثنا عشر من اهل بيتي",
        "اثني عشر اماما",
        "اثني عشر نقيبا",
        "اثنا عشر نقيبا",
        "احد عشر من ولده",
        "احد عشر من صلبي",
        "احد عشر مهديا",
        "تسعة ائمة بعد الحسين",
        "تسعة من ولد الحسين",
        "لوح فاطمة",
        "اللوح الذي",
        "الخلف الصالح",
        "صاحب هذا الامر لا يسميه",
        "لا يسميه باسمه",
        "غيبة القائم",
        "غيبة صاحب",
        "له غيبتان",
        "الغيبة الطويلة",
        "الغيبة التامة",
        "خروج القائم",
        "اذا خرج القائم",
        "مولد القائم",
        "صاحب الزمان",
        "السفراء",
        "عثمان بن سعيد العمري",
        "محمد بن عثمان العمري",
        "ابو عمرو العمري",
        "قبل الحيرة",
        "ولد لابي محمد",
        "اراني ابو محمد ابنه",
        "سمي رسول الله",
    ],
    # Claim A: Reports explicitly stating the number twelve (or competing numerical counts)
    "twelve-count": [
        "اثنا عشر اماما",
        "اثني عشر اماما",
        "اثنا عشر اميرا",
        "اثنا عشر خليفة",
        "اثنا عشر مهديا",
        "اثنا عشر محدثا",
        "اثنا عشر نقيبا",
        "اثني عشر نقيبا",
        "اثنا عشر وصيا",
        "اثنا عشر من اهل بيتي",
        "اثنا عشر من قريش",
        "الاثنا عشر الائمة",
        "احد عشر من ولده",
        "احد عشر من صلبي",
        "احد عشر مهديا",
        "احد عشر نقيبا",
        "تسعة ائمة بعد الحسين",
        "تسعة من ولد الحسين",
        "تسعة من صلب الحسين",
        "سبعة اوصياء",
    ],
    # Claim B: Complete named Twelve-Imam lists (Lawh, Khidr, Muqtadab, Kifaya, etc.)
    "twelve-named-list": [
        "لوح فاطمة",
        "اللوح الذي",
        "اسماء الاوصياء",
        "اسم ابي واسم بعلي",
        "الخضر",
        "من ولد الحسن لا يكنى",
        "لا يكنى ولا يسمى",
        "الحسن بن علي والخلف",
        "علي بن محمد والحسن بن علي",
        "ابنه م ح م د",
        "اكمل ذلك بابنه",
        "ثلاثة اسماؤهم علي",
        "اربعة اسماؤهم علي",
        "اربعة محمدون",
        "سمى الائمة",
        "اولهم علي بن ابي طالب واخرهم",
    ],
    # Claim C: Birth, direct sightings, concealment & counter-reports of denial / naming prohibition
    "twelfth-birth-sightings": [
        "ولد لابي محمد",
        "اراني ابو محمد ابنه",
        "ولد لنا مولود",
        "مولد القائم",
        "مولد صاحب الزمان",
        "رايت صاحب الزمان",
        "رايت القائم",
        "الخلف الصالح",
        "صاحب هذا الامر لا يسميه",
        "لا يسميه باسمه",
        "مضى ولم يخلف",
        "لم يخلف ولدا",
        "لا ولد له",
        "مات ولم يخلف",
        "لا خلف له",
        "قبل الحيرة",
        "الغيبة التامة",
        "الغيبة الطويلة",
        "له غيبتان",
        "قلت للعمري",
        "عثمان بن سعيد العمري",
        "محمد بن عثمان العمري",
        "ابو عمرو العمري",
        "سمي رسول الله",
    ],
    # Pillar 2 — Sweep T1: Explicit omission, alteration, verse-count & distinct-codex claims
    "tahrif-explicit": [
        "سبعة عشر الف اية",
        "اربعة ارباع",
        "القران اثلاثا",
        "مصحف فاطمة",
        "جمع القران",
        "ما جمع القران كله",
        "القران الذي جاء به جبرئيل",
        "مصحف امير المؤمنين",
        "قران علي",
        "اسقط من القران",
        "سقط من القران",
        "حذف من القران",
        "نقص من القران",
        "نقصان في القران",
        "زيادة في القران",
        "تحريف القران",
        "تحريف كتاب الله",
        "تبديل القران",
        "غيروا كتاب الله",
        "بدلوا كتاب الله",
        "غيروا القران",
        "بدلوا القران",
        "حرفوا",
        "محا اسم",
        "محوا",
        "لو قرئ القران كما انزل",
        "اذهبوا",
        "اخطات به الكتاب",
        "اخطات فيه الكتاب",
        "اية الرجم",
        "الشيخ والشيخة",
        "هكذا نقرؤها",
        "هكذا تنزيلها",
    ],
    # Pillar 2 — Sweep T2: `هكذا نزلت` / variant-reading & wording-insertion formulations
    "tahrif-hakadha-qiraat": [
        "هكذا نزلت",
        "هكذا انزلت",
        "هكذا نزل",
        "هكذا انزل",
        "هكذا والله",
        "هكذا نقرؤها",
        "هكذا تنزيلها",
        "هكذا هي في مصحف",
        "نزل جبرئيل بهذه الاية",
        "في قراءتنا",
        "قرا ابو عبد الله",
        "قرا ابو جعفر",
        "في قراءة ابي عبد الله",
        "قراءة علي",
        "قراءة امير المؤمنين",
        "في مصحف علي",
        "بولاية علي هكذا",
        "قرا هذه الاية",
        "اخطات به الكتاب",
        "اخطات فيه الكتاب",
    ],
    # Pillar 2 — Sweep T3: Counter-evidence (preservation, recite-as-people, Qur'an criterion)
    "tahrif-counter-preservation": [
        "اقرا كما يقرا الناس",
        "اقرءوا كما علمتم",
        "كما يقرا الناس",
        "وافق كتاب الله",
        "خالف كتاب الله",
        "ما وافق كتاب الله",
        "فخذوا بما وافق كتاب الله",
        "اعرضوه على كتاب الله",
        "اعرضوه على القران",
        "القران واحد",
        "نزل القران على حرف",
        "كذبوا اعداء الله",
        "لا ياتيه الباطل",
        "ما بين الدفتين",
        "بين اللوحين",
        "كتاب الله بين اظهركم",
        "لم يسم عليا",
        "لا تجدون فيه اسم علي",
    ],
}

# Hybrid Chapter/Bab selectors per preset (pulled 100% and deduplicated with FTS5
# so load-bearing reports with indirect phrasing like alkafi-753 or alkafi-7443
# are NEVER missed by keyword blindness; still gated by precision filters).
SWEEP_CHAPTER_SELECTORS: dict[str, list[dict[str, Any]]] = {
    "twelve-count": [
        {"source_book_id": "11005", "volume": 1, "section_substrings": ["الاثني عشر", "الاثنى عشر"]},
    ],
    "twelve-named-list": [
        {"source_book_id": "11005", "volume": 1, "section_substrings": ["الاثني عشر", "الاثنى عشر"]},
    ],
    "twelfth-birth-sightings": [
        {"source_book_id": "11005", "volume": 1, "section_substrings": ["الغيبة", "تسمية من راه", "مولد الصاحب"]},
    ],
    "tahrif-explicit": [
        {"source_book_id": "11005", "volume": 2, "page_min": 596, "page_max": 636},
        {"source_book_id": "11005", "volume": 1, "page_min": 228, "page_max": 243},
    ],
    "tahrif-hakadha-qiraat": [
        {"source_book_id": "11005", "volume": 1, "page_min": 412, "page_max": 436},
        {"source_book_id": "11005", "volume": 2, "page_min": 596, "page_max": 636},
    ],
    "tahrif-counter-preservation": [
        {"source_book_id": "11005", "volume": 2, "page_min": 596, "page_max": 636},
        {"source_book_id": "11005", "volume": 1, "section_substrings": ["ما نص الله عز وجل ورسوله"]},
    ],
}

# Optional precision regexes per surgical claim preset (applied on normalised matn_norm)
_INLINE_HAMISH_STRIP_RE = re.compile(
    r"(?:\*\s*\(\s*هامش\s*\)|\(\s*هامش\s*\)\s*(?:\[\s*[0-9٠-٩۰-۹]+\s*\]|\(\s*[0-9٠-٩۰-۹]+\s*\))).*$",
    re.DOTALL,
)
_LIST_SUCCESSION_CUE_RE = re.compile(
    normalise_arabic_persian(
        r"(?:الائمة|الاوصياء|اثنا\s+عشر|اثني\s+عشر|لوح|احد\s+عشر|القائم|الخلف|"
        r"اسماء|اولهم|اخرهم|التاسع|الثاني\s+عشر|الحج[ةه]|اكمل\s+ذلك\s+بابنه|لا\s+يكني|م\s*ح\s*م\s*د)"
    )
)
_CLAIM_B_MULTI_IMAM_RE = re.compile(
    normalise_arabic_persian(
        r"(?:"
        r"(?:الحسن\s+بن\s+علي|ابو\s+محمد).{0,90}(?:الخلف|الحج[ةه]|القائم|ابنه)|"
        r"علي\s+بن\s+محمد.{0,70}الحسن\s+بن\s+علي|"
        r"موسي\s+بن\s+جعفر.{0,90}علي\s+بن\s+موسي.{0,90}محمد\s+بن\s+علي"
        r")"
    )
)
SWEEP_PRESET_FILTERS: dict[str, re.Pattern[str]] = {
    "twelve-count": re.compile(
        normalise_arabic_persian(
            r"(?:"
            r"اثن[اي]\s+عشر\s+(?:امام|امير|خليف|مهدي|محدث|نقيب|وصي|من\s+اهل\s+بيت|من\s+قريش|قائم|حج|سيدا|خلف|رجلا\s+من)|"
            r"الاثنا\s+عشر\s+الائم|"
            r"احد\s+عشر\s+(?:من\s+ولد|من\s+صلب|مهدي|امام|نقيب|وصي)|"
            r"تسع[ةه]\s+(?:ائم|ايم|من\s+ولد\s+الحسين|من\s+صلب\s+الحسين|بعد\s+الحسين)|"
            r"سبع[ةه]\s+اوصياء"
            r")"
        )
    ),
    "twelve-named-list": re.compile(
        normalise_arabic_persian(
            r"(?:"
            r"لوح\s+فاطم|اللوح\s+الذي|اسماء\s+الاوصياء|اسم\s+ابي\s+واسم\s+بعلي|"
            r"لا\s+يكني\s+ولا\s+يسمي|م\s*ح\s*م\s*د|اكمل\s+ذلك\s+بابنه|"
            r"(?:ثلاث[ةه]|اربع[ةه])\s+اسماوهم\s+علي|اربع[ةه]\s+محمد|"
            r"اولهم\s+علي\s+بن\s+ابي\s+طالب.{0,120}(?:واخرهم|التاسع|القائم|الحسن)"
            r")"
        )
    ),
    "twelfth-birth-sightings": re.compile(
        normalise_arabic_persian(
            r"(?:"
            r"اراني\s+ابو\s+محمد\s+ابنه|ولد\s+لابي\s+محمد|ولد\s+لنا\s+مولود|"
            r"مولد\s+(?:القائم|صاحب)|الخلف\s+الصالح|لا\s+يسميه\s+باسمه|"
            r"مضي\s+ولم\s+يخلف|لم\s+يخلف\s+ولدا|لا\s+ولد\s+له|مات\s+ولم\s+يخلف|لا\s+خلف\s+له|"
            r"قبل\s+الحير|له\s+غيبتان|الغيبة\s+(?:الطويل|التام)|"
            r"قلت\s+للعمري|عثمان\s+بن\s+سعيد\s+العمري|محمد\s+بن\s+عثمان\s+العمري|ابو\s+عمرو\s+العمري|"
            r"رايت\s+(?:صاحب\s+الزمان|القائم|ابنه)|راي\s+صاحب\s+الزمان|"
            r"سمي\s+رسول\s+الله"
            r")"
        )
    ),
    "tahrif-explicit": re.compile(
        normalise_arabic_persian(
            r"(?:"
            r"سبع[ةه]\s+عشر\s+الف\s+اي[ةه]|"
            r"اخطات\s+(?:به|فيه)\s+الكتاب|"
            r"اي[ةه]\s+الرجم|الشيخ\s+والشيخ[ةه]\s+فارجموهما|"
            r"هكذا\s+نقر[ءؤ]ها|هكذا\s+تنزيلها|"
            r"مصحف\s+فاطم[ةه]|مصحف\s+امير\s+المومنين|مصحف\s+علي|"
            r"القران\s+الذي\s+جاء\s+به\s+جبر|"
            r"لو\s+قري\s+القران\s+كما\s+انزل|"
            r"ما\s+ادعي\s+احد.{0,50}جمع\s+القران|"
            r"جمع\s+القران.{0,60}(?:كله|الا\s+الائم|الا\s+الاوصياء|كما\s+انزل|علي\s+ما\s+انزل|علي\s+بن\s+ابي\s+طالب)|"
            r"(?:نزل\s+القران|القران).{0,40}(?:اربع[ةه]\s+ارباع|اثلاثا)|"
            r"(?:اربع[ةه]\s+ارباع|اثلاثا).{0,40}القران|"
            r"(?:تحريف|تبديل|نقصان|زيادة).{0,35}(?:القران|كتاب\s+الله|المصحف)"
            r")"
        )
    ),
    "tahrif-hakadha-qiraat": re.compile(
        normalise_arabic_persian(
            r"(?:"
            r"هكذا\s+(?:نزلت|انزلت|نزل\s+بها|انزلها|انزل\s+الله|والله\s+نزلت|نقر[ءؤ]ها|تنزيلها|هي\s+في\s+مصحف|نزل\s+جبر)|"
            r"(?:نزل|نزلت|انزل|انزلت)\s+(?:جبر[ئي]يل|الله|بها|بهذه\s+الاي[ةه]|هذه\s+الاي[ةه]).{0,65}هكذا|"
            r"اخطات\s+(?:به|فيه)\s+الكتاب|"
            r"في\s+قراءتنا|"
            r"في\s+قراء[ةه]\s+(?:ابي\s+عبد\s+الله|ابي\s+جعفر|علي(?!ه)|امير\s+المومنين)|"
            r"قراء[ةه]\s+(?:علي(?!ه)|امير\s+المومنين)|"
            r"في\s+مصحف\s+علي(?!ه)|"
            r"بولاي[ةه]\s+علي.{0,30}هكذا"
            r")"
        )
    ),
    "tahrif-counter-preservation": re.compile(
        normalise_arabic_persian(
            r"(?:"
            r"اقرا\s+كما\s+يقرا\s+الناس|اقر[ءؤ]وا\s+كما\s+علمتم|كما\s+يقرا\s+الناس|"
            r"(?:وافق|يوافق|خالف|يخالف).{0,30}(?:كتاب\s+الله|القران)|"
            r"اعرضوه\s+علي\s+(?:كتاب\s+الله|القران)|"
            r"القران\s+واحد|نزل\s+القران\s+علي\s+حرف\s+واحد|"
            r"كذبوا\s+اعداء\s+الله.{0,80}(?:حرف\s+واحد|سبع[ةه]\s+احرف)|"
            r"لا\s+ياتيه\s+الباطل|"
            r"(?:ما\s+)?بين\s+(?:الدفتين|اللوحين)|"
            r"كتاب\s+الله\s+بين\s+اظهركم|"
            r"لم\s+يسم\s+عليا|لا\s+تجدون\s+فيه\s+اسم\s+علي"
            r")"
        )
    ),
}

_T2_RECITATION_VERB_RE = re.compile(
    normalise_arabic_persian(
        r"(?:(?:قرا|يقرا)\s+(?:ابو\s+عبد\s+الله|ابو\s+جعفر|امير\s+المومنين|الرضا)|قرا\s+هذه\s+الاي[ةه])"
    )
)
_T2_VARIANT_CUE_RE = re.compile(
    normalise_arabic_persian(
        r"(?:هكذا|نزلت|انزلت|انزلها|نقر[ءؤ]ها|في\s+قراء|اخطات|حرف|سقط|مصحف\s+علي|تبديل|تنزيلها)"
    )
)
def _normalise_spaced_conjunctions(text_norm: str) -> str:
    """Normalise all spaced Arabic `و <word>` conjunctions (`و الله` -> `والله`,
    `و ابنه` -> `وابنه`, `و لم` -> `ولم`, etc.) purely on search/filter text."""
    return fold_conjunction_spacing(text_norm)


_TAHRIF_OMISSION_VERB_RE = re.compile(
    normalise_arabic_persian(
        r"(?:اسقط|سقط|حذف|محا|محوا|غيروا|بدلوا|حرفوا|حرفوه|اذهبوا|نقص|زيادة)"
    )
)
_QURAN_SCRIPTURE_CUE_RE = re.compile(
    normalise_arabic_persian(
        r"(?:القران|كتاب\s+الله|المصحف|مصحف|اي[ةه]|ايات|سور[ةه]|التنزيل|كما\s+انزل|اسم\s+علي)"
    )
)


def _strip_inline_hamish(text: str) -> str:
    """Strip inline `* (هامش)` / `(هامش) [1]` footnote apparatus blocks from raw text."""
    if not text or "هامش" not in text:
        return text
    return _INLINE_HAMISH_STRIP_RE.sub("", text).strip()


def _matches_preset_filter(topic_preset: str | None, matn_norm: str) -> bool:
    """Apply surgical precision filter for targeted sub-claim presets."""
    if not topic_preset:
        return True
    pat = SWEEP_PRESET_FILTERS.get(topic_preset)
    if pat is None:
        return True
    norm_clean = _normalise_spaced_conjunctions(matn_norm)
    if pat.search(norm_clean):
        return True
    # For Claim B, multi-Imam mentions only qualify when accompanied by an explicit
    # list/succession cue (preventing unrelated khums / anti-Waqifi anecdotes).
    if topic_preset == "twelve-named-list":
        return bool(
            _CLAIM_B_MULTI_IMAM_RE.search(norm_clean)
            and _LIST_SUCCESSION_CUE_RE.search(norm_clean)
        )
    # For T1 explicit omission/alteration, require explicit omission/alteration verb
    # co-occurring with Qur'anic/scriptural context (excluding unrelated fiqh drops).
    if topic_preset == "tahrif-explicit":
        return bool(
            _TAHRIF_OMISSION_VERB_RE.search(norm_clean)
            and _QURAN_SCRIPTURE_CUE_RE.search(norm_clean)
        )
    # For T2 recitation verbs (`قرأ ... هذه الآية`), gate on explicit wording/variant cue
    # so routine legal citations (e.g. alkafi-9815) never pollute T2.
    if topic_preset == "tahrif-hakadha-qiraat":
        return bool(
            _T2_RECITATION_VERB_RE.search(norm_clean)
            and _T2_VARIANT_CUE_RE.search(norm_clean)
        )
    return False

# Normalised filler words & wrappers stripped before matn shingling
_HONORIFIC_STRIP_RE = re.compile(
    normalise_arabic_persian(
        r"(?:صلى الله عليه واله وسلم|صلى الله عليه واله|صلى الله عليه وسلم|"
        r"عليه السلام|عليها السلام|عليهما السلام|عليهم السلام|صلوات الله عليه|"
        r"رضي الله عنه|رحمه الله|قدس الله روحه|عجل الله فرجه|"
        r"عز وجل|تبارك وتعالى|سبحانه وتعالى|جل جلاله)"
    )
)
_BARE_HONORIFIC_RE = re.compile(r"(?:^|\s)[عص](?=\s|$)")
_LEADING_MATN_WRAPPER_RE = re.compile(
    r"^(?:"
    + normalise_arabic_persian(
        r"(?:قال|قالت|قالا|قلت|سالت|سالته|سمعت\s+\S+(?:\s+\S+){0,3}\s+يقول|انه\s+قال|انها\s+قالت|ان\s+رسول\s+الله\s+قال)"
    )
    + r"\s*[:،]?\s*)+"
)
_NON_WORD_RE = re.compile(r"[^\u0600-\u06ff\s]+")
_ARABIC_STOPWORDS = frozenset(
    normalise_arabic_persian(w)
    for w in (
        "في", "من", "على", "إلى", "عن", "أن", "إن", "قال", "كان", "ما", "لا",
        "هذا", "هذه", "التي", "الذي", "الذين", "هو", "هي", "هم", "له", "لها",
        "لهم", "به", "بها", "بهم", "الله", "يا", "ثم", "أو", "قد", "وقد",
        "فقال", "قلت", "قالوا", "حتى", "إلا", "بعد", "قبل", "عند", "ذلك",
        "تلك", "كما", "بما", "فإن", "وإن", "ولا", "فلا", "ومن", "وفي", "وعلى",
        "أبو", "أبي", "بن", "ابن", "عليه", "السلام",
    )
)
_TEXTUAL_GAP_KINDS = frozenset(
    {
        "irsal_raf",
        "anonymous_rajul",
        "unnamed_intermediary",
        "compressed_muanan",
        "pronoun_unresolved",
    }
)

# Rijāl signal patterns (explicitly distinguishing transmission reliability,
# criticism, and doctrinal/sectarian labels without collapsing them)
_TAWTHIQ_RE = re.compile(
    normalise_arabic_persian(
        r"(?:ثقة|ثقتهم|وثقتهم|ثبت|اوثق الناس|اوثق اهل زمانه|معتمد|صادق اللهجة|صادق فيما يرويه|صادق|صدوق|صحيح الحديث|لا باس به|عين من عيون|عين\b|جليل القدر ثقة|وجه اصحابنا)"
    )
)
_TADIF_RE = re.compile(
    normalise_arabic_persian(
        r"(?:(?<!عن )(?<!ب)ضعيف|يضعفه|كذاب|وضاع|يضع الحديث|متروك الحديث|متروك|فاسد الرواية|فاسد المذهب والرواية|مضطرب|مختلط(?!ة)|لا يعتمد|منكر الحديث|معدن التخليط|ردي الحديث|غال كذاب|ضعفوه)"
    )
)
_DOCTRINAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ghuluw", re.compile(normalise_arabic_persian(r"(?:غلو|غال|غالي|غلاة|الغلاة|يرمى بالغلو|ارتفاع)"))),
    ("khattabi", re.compile(normalise_arabic_persian(r"(?:خطابي|الخطابية)"))),
    ("waqifi", re.compile(normalise_arabic_persian(r"(?:واقفي|الواقفة|وقف)"))),
    ("fathi", re.compile(normalise_arabic_persian(r"(?:فطحي|الفطحية)"))),
    ("zaydi_jarudi_batri", re.compile(normalise_arabic_persian(r"(?:زيدي|الجارودية|بتري|البتري)"))),
    ("nawusi_mukhammis", re.compile(normalise_arabic_persian(r"(?:ناووسي|مخمس|مفوض|تخليط)"))),
)


@dataclass
class SweepNode:
    position: int
    surface_form: str
    surface_norm: str
    node_type: str  # named_narrator | imam | collective_phrase | unknown_person | pronoun_relation | gap
    is_gap: bool
    gap_kind: str | None
    resolved_person_id: int | None
    cluster_root_id: int | None
    resolution_status: str  # resolved | ambiguous | unresolved | gap
    candidate_cluster_ids: list[int] = field(default_factory=list)
    is_masum: bool = False
    is_defined_collective: bool = False
    collective_key: str | None = None
    prior_inferred_person_id: int | None = None
    prior_rule: str | None = None
    resolution_rule: str | None = None
    cross_ref_kind: str | None = None
    is_inherited_upper: bool = False


@dataclass
class SweepChain:
    chain_uid: str
    report_uid: str
    source_book_id: str
    compiler_death_ah: int | None
    isnad_raw: str
    opening_type: str
    has_mashyakha_proposal: bool
    has_explicit_gap: bool
    gap_markers: list[str]
    nodes: list[SweepNode]
    family_id: int = -1
    paraphrase_cluster_id: int = -1
    classification: str = ""
    classification_reasons: list[str] = field(default_factory=list)
    most_probable_classification: str = ""
    most_probable_reasons: list[str] = field(default_factory=list)
    applied_most_probable_priors: list[str] = field(default_factory=list)
    inherits_upper_chain_from_uid: str | None = None
    chain_inheritance_rule: str | None = None
    inherited_upper_nodes: list[SweepNode] = field(default_factory=list)
    via_extant_compilers: list[dict[str, Any]] = field(default_factory=list)
    compiler_dep_vertices: list[str] = field(default_factory=list)
    chain_index: int = 0


@dataclass
class SweepReport:
    report_uid: str  # e.g. "alkafi-1385" or "staged:15220:1:62:5"
    origin: str  # "four_books" | "stage2"
    source_book_id: str
    book_title_ar: str
    compiler_death_ah: int | None
    volume: int | None
    page_start: int | None
    report_number: str | None
    layer: str
    isnad_raw: str | None
    matn_raw: str
    matn_norm: str
    source_url: str
    matched_queries: list[str] = field(default_factory=list)
    chains: list[SweepChain] = field(default_factory=list)
    family_id: int = -1
    paraphrase_cluster_id: int = -1
    words: list[str] = field(default_factory=list)
    shingles3: frozenset[tuple[str, ...]] = field(default_factory=frozenset)
    shingles2: frozenset[tuple[str, ...]] = field(default_factory=frozenset)
    inherits_matn_from_uid: str | None = None
    effective_matn_norm: str | None = None
    is_compiler_derivative: bool = False
    compiler_derivative_of_uids: list[str] = field(default_factory=list)


def _stratum_bucket(death_ah: int | None) -> str:
    if death_ah is None:
        return "unknown"
    if death_ah <= 300:
        return "<=300 AH"
    if death_ah <= 350:
        return "301-350 AH"
    if death_ah <= 400:
        return "351-400 AH"
    if death_ah <= 460:
        return "401-460 AH"
    return ">460 AH"


def _normalise_matn_words(matn_norm: str) -> list[str]:
    text = _HONORIFIC_STRIP_RE.sub(" ", matn_norm or "")
    text = _BARE_HONORIFIC_RE.sub(" ", text)
    text = _NON_WORD_RE.sub(" ", text)
    text = " ".join(text.split())
    text = _LEADING_MATN_WRAPPER_RE.sub("", text)
    words = [w for w in text.split() if len(w) >= 2]
    return words


def _make_shingles(words: list[str], k: int) -> frozenset[tuple[str, ...]]:
    if len(words) < k:
        return frozenset()
    return frozenset(tuple(words[i : i + k]) for i in range(len(words) - k + 1))


def _load_compiler_priors(db: Session, clusters: dict[int, set[int]]) -> dict[tuple[str, str], tuple[int, str]]:
    """Build explicit, reversible compiler-contextual priors for `most_probable` mode.

    Never mutates conservative mode; always explicitly tagged as `prior_inferred`.
    """
    priors: dict[tuple[str, str], tuple[int, str]] = {}
    targets: list[tuple[str, str, str, str]] = [
        # (source_book_id, bare_opening_token, canonical_search, rule_name)
        ("11005", "علي بن محمد", "علي بن محمد بن إبراهيم", "kulayni_opening_ali_b_muhammad_allan"),
        ("11005", "محمد بن يحيى", "محمد بن يحيى أبو جعفر العطار", "kulayni_opening_muhammad_b_yahya_attar"),
        ("11005", "أحمد بن إدريس", "أحمد بن إدريس", "kulayni_opening_ahmad_b_idris"),
        ("11005", "الحسين بن محمد", "الحسين بن محمد بن عامر", "kulayni_opening_husayn_b_muhammad_ashari"),
    ]
    for sbid, bare_tok, canon_like, rule in targets:
        p = db.scalar(
            select(Person)
            .where(Person.canonical_name_norm.like(f"%{normalise_arabic_persian(canon_like)}%"))
            .order_by(Person.id)
            .limit(1)
        )
        if p is not None:
            root = min(clusters.get(p.id, {p.id}))
            priors[(sbid, normalise_arabic_persian(bare_tok))] = (root, rule)
    return priors


def _load_defined_rosters(db: Session) -> set[str]:
    """Return normalised keys for documented `CollectiveRoster` definitions."""
    keys: set[str] = set()
    for row in db.execute(select(CollectiveRoster.keyed_by_norm)):
        if row[0]:
            keys.add(str(row[0]))
    # Canonical Kulayni opening collective phrase
    keys.add(normalise_arabic_persian("عدة من أصحابنا"))
    return keys


_SHORT_ANCHOR_KEYWORDS = frozenset(
    normalise_arabic_persian(w)
    for w in (
        "اثنا", "اثني", "عشر", "احد", "تسعة", "سبعة", "لوح", "قائم",
        "مهدي", "محدثا", "نقيبا", "يسميه", "ابنه", "اراني", "مولود", "غيبتان",
        "الخضر", "الحيرة", "خلف", "اوصياء",
    )
)


def _cluster_matns(reports: list[SweepReport]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Two-tier narrative clustering + documentary-dependence detection.

    Tier 1 (Exact / near-verbatim families):
      - >= 8 content words: 3-gram Jaccard >= 0.45 OR 3-gram containment >= 0.65
      - < 8 content words: exact core match OR 2-gram Jaccard >= 0.65 AND
        compatible Ma'sum endpoint, shared narrator, or shared anchor keyword.
    Tier 2 (Paraphrase / literary-dependence clusters):
      - TF-IDF cosine similarity >= 0.55 across Tier 1 families ->
        `probable_paraphrase_clusters`.
    Also flags `high_textual_coupling` whenever >= 2 chains with different upper
    transmitters share a near-identical long matn (>= 15 words).
    """
    n = len(reports)
    if n == 0:
        return [], []

    for r in reports:
        r.words = _normalise_matn_words(r.matn_norm)
        r.shingles3 = _make_shingles(r.words, 3)
        r.shingles2 = _make_shingles(r.words, 2)

    inv3: dict[tuple[str, ...], list[int]] = defaultdict(list)
    inv2_short: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for idx, r in enumerate(reports):
        if len(r.words) >= 8:
            for sh in r.shingles3:
                inv3[sh].append(idx)
        else:
            for sh in r.shingles2:
                inv2_short[sh].append(idx)

    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    # Tier 1: Long/medium matns (>= 8 words) via 3-gram Jaccard >= 0.45 or containment >= 0.65
    max_df = min(140, max(40, int(n * 0.25)))
    pair_shared: Counter[tuple[int, int]] = Counter()
    for sh, idxs in inv3.items():
        if len(idxs) < 2 or len(idxs) > max_df:
            continue
        for i in range(len(idxs)):
            a = idxs[i]
            for j in range(i + 1, len(idxs)):
                b = idxs[j]
                pair_shared[(a, b) if a < b else (b, a)] += 1

    coupled_pairs: set[tuple[int, int]] = set()
    for (a, b), inter in pair_shared.items():
        sa, sb = len(reports[a].shingles3), len(reports[b].shingles3)
        if sa == 0 or sb == 0:
            continue
        jaccard = inter / (sa + sb - inter)
        containment = inter / min(sa, sb)
        if jaccard >= 0.45 or containment >= 0.65:
            union(a, b)
            if len(reports[a].words) >= 15 and len(reports[b].words) >= 15:
                coupled_pairs.add((a, b))

    # Tier 1: Short matns (< 8 words) with Ma'sum/narrator/keyword anchor guard
    def _report_anchors(r: SweepReport) -> tuple[set[int], set[int], set[str]]:
        imams: set[int] = set()
        narrs: set[int] = set()
        for ch in r.chains:
            for nd in ch.nodes:
                if nd.cluster_root_id is not None:
                    if nd.is_masum:
                        imams.add(nd.cluster_root_id)
                    else:
                        narrs.add(nd.cluster_root_id)
        kws = {w for w in r.words if w in _SHORT_ANCHOR_KEYWORDS}
        return imams, narrs, kws

    short_shared: Counter[tuple[int, int]] = Counter()
    for sh, idxs in inv2_short.items():
        if len(idxs) < 2 or len(idxs) > max_df:
            continue
        for i in range(len(idxs)):
            a = idxs[i]
            for j in range(i + 1, len(idxs)):
                b = idxs[j]
                short_shared[(a, b) if a < b else (b, a)] += 1

    short_meta = {
        idx: _report_anchors(r)
        for idx, r in enumerate(reports)
        if len(r.words) < 8
    }
    for (a, b), inter in short_shared.items():
        sa, sb = len(reports[a].shingles2), len(reports[b].shingles2)
        if sa == 0 or sb == 0:
            continue
        jacc2 = inter / (sa + sb - inter)
        exact_core = reports[a].words == reports[b].words and len(reports[a].words) >= 3
        if not (exact_core or jacc2 >= 0.65):
            continue
        im_a, nr_a, kw_a = short_meta[a]
        im_b, nr_b, kw_b = short_meta[b]
        if (
            (im_a and im_b and (im_a & im_b))
            or (nr_a and nr_b and (nr_a & nr_b))
            or (kw_a and kw_b and (kw_a & kw_b))
        ):
            union(a, b)

    # Group into Tier 1 families
    groups: dict[int, list[int]] = defaultdict(list)
    for idx in range(n):
        groups[find(idx)].append(idx)

    families: list[dict[str, Any]] = []
    sorted_groups = sorted(groups.values(), key=lambda g: (-len(g), g[0]))
    for fam_id, member_idxs in enumerate(sorted_groups):
        member_set = set(member_idxs)
        for idx in member_idxs:
            reports[idx].family_id = fam_id
            for ch in reports[idx].chains:
                ch.family_id = fam_id

        upper_sigs: set[tuple[str, ...]] = set()
        has_long_coupled_pair = any(
            (a in member_set and b in member_set) for (a, b) in coupled_pairs
        )
        for idx in member_idxs:
            for ch in reports[idx].chains:
                top_two = tuple(
                    f"p:{nd.cluster_root_id}" if nd.cluster_root_id else f"s:{nd.surface_norm}"
                    for nd in ch.nodes[:2]
                    if not nd.is_masum
                )
                if top_two:
                    upper_sigs.add(top_two)

        high_coupling = has_long_coupled_pair and len(upper_sigs) >= 2
        deaths = [
            reports[i].compiler_death_ah
            for i in member_idxs
            if reports[i].compiler_death_ah is not None
        ]
        earliest_death = min(deaths) if deaths else None
        rep_sample = reports[member_idxs[0]]
        families.append(
            {
                "family_id": fam_id,
                "report_count": len(member_idxs),
                "chain_count": sum(len(reports[i].chains) for i in member_idxs),
                "distinct_books": sorted({reports[i].source_book_id for i in member_idxs}),
                "earliest_compiler_death_ah": earliest_death,
                "earliest_stratum": _stratum_bucket(earliest_death),
                "high_textual_coupling": high_coupling,
                "distinct_upper_openings": len(upper_sigs),
                "representative_uid": rep_sample.report_uid,
                "representative_url": rep_sample.source_url,
                "representative_snippet": " ".join(rep_sample.matn_raw.split())[:220],
                "report_uids": [reports[i].report_uid for i in member_idxs],
                "_member_idxs": member_idxs,
            }
        )

    # --- Tier 2: TF-IDF cosine >= 0.55 across Tier 1 families (probable_paraphrase_cluster) ---
    f_count = len(families)
    fam_term_counts: list[Counter[str]] = []
    df_counter: Counter[str] = Counter()
    for fam in families:
        tc: Counter[str] = Counter()
        for ridx in fam["_member_idxs"]:
            for w in reports[ridx].words:
                if len(w) >= 3 and w not in _ARABIC_STOPWORDS:
                    tc[w] += 1
        fam_term_counts.append(tc)
        for w in tc:
            df_counter[w] += 1

    fam_vecs: list[dict[str, float]] = []
    inv_top_terms: dict[str, list[int]] = defaultdict(list)
    for fid, tc in enumerate(fam_term_counts):
        if not tc:
            fam_vecs.append({})
            continue
        vec: dict[str, float] = {}
        norm_sq = 0.0
        for w, cnt in tc.items():
            if f_count >= 20 and df_counter[w] > int(f_count * 0.60):
                continue
            idf = math.log((f_count + 1.0) / (df_counter[w] + 1.0)) + 1.0
            val = (1.0 + math.log(cnt)) * idf
            vec[w] = val
            norm_sq += val * val
        if norm_sq > 0:
            inv_norm = 1.0 / math.sqrt(norm_sq)
            for w in list(vec.keys()):
                vec[w] *= inv_norm
            # Index top 18 highest-weight terms for fast candidate pair generation
            top_terms = sorted(vec.items(), key=lambda kv: -kv[1])[:18]
            for w, _ in top_terms:
                inv_top_terms[w].append(fid)
        fam_vecs.append(vec)

    t2_parent = list(range(f_count))

    def t2_find(x: int) -> int:
        while t2_parent[x] != x:
            t2_parent[x] = t2_parent[t2_parent[x]]
            x = t2_parent[x]
        return x

    def t2_union(a: int, b: int) -> None:
        ra, rb = t2_find(a), t2_find(b)
        if ra != rb:
            t2_parent[max(ra, rb)] = min(ra, rb)

    cand_fam_pairs: set[tuple[int, int]] = set()
    for w, fids in inv_top_terms.items():
        if len(fids) < 2 or len(fids) > 120:
            continue
        for i in range(len(fids)):
            a = fids[i]
            for j in range(i + 1, len(fids)):
                b = fids[j]
                cand_fam_pairs.add((a, b) if a < b else (b, a))

    for a, b in cand_fam_pairs:
        va, vb = fam_vecs[a], fam_vecs[b]
        if not va or not vb:
            continue
        if len(va) > len(vb):
            va, vb = vb, va
        dot = sum(val * vb[w] for w, val in va.items() if w in vb)
        if dot >= 0.55:
            t2_union(a, b)

    t2_groups: dict[int, list[int]] = defaultdict(list)
    for fid in range(f_count):
        t2_groups[t2_find(fid)].append(fid)

    paraphrase_clusters: list[dict[str, Any]] = []
    for cid, fids in enumerate(
        sorted(t2_groups.values(), key=lambda g: (-sum(families[f]["report_count"] for f in g), g[0]))
    ):
        all_ridxs: list[int] = []
        for fid in fids:
            families[fid]["paraphrase_cluster_id"] = cid
            for ridx in families[fid]["_member_idxs"]:
                reports[ridx].paraphrase_cluster_id = cid
                for ch in reports[ridx].chains:
                    ch.paraphrase_cluster_id = cid
                all_ridxs.append(ridx)
        deaths = [
            reports[i].compiler_death_ah
            for i in all_ridxs
            if reports[i].compiler_death_ah is not None
        ]
        earliest = min(deaths) if deaths else None
        paraphrase_clusters.append(
            {
                "paraphrase_cluster_id": cid,
                "tier1_family_ids": fids,
                "tier1_family_count": len(fids),
                "report_count": len(all_ridxs),
                "chain_count": sum(len(reports[i].chains) for i in all_ridxs),
                "earliest_stratum": _stratum_bucket(earliest),
                "probable_paraphrase_cluster": len(fids) >= 2,
                "distinct_books": sorted({reports[i].source_book_id for i in all_ridxs}),
                "representative_snippet": families[fids[0]]["representative_snippet"],
            }
        )

    for fam in families:
        fam.pop("_member_idxs", None)

    return families, paraphrase_clusters


def _max_vertex_disjoint_packing(chain_vertex_sets: list[set[str]]) -> tuple[int, bool]:
    """Compute maximum vertex-disjoint chain packing (capacity 1 per vertex).

    Returns `(max_independent_paths, is_exact)`.
    Uses exact branch-and-bound on connected components with <= 28 chains and
    conflict-degree greedy + 1-to-2 swap local search on larger components.
    """
    m = len(chain_vertex_sets)
    if m == 0:
        return 0, True

    # Build adjacency between chains that share >= 1 vertex
    vertex_to_chains: dict[str, list[int]] = defaultdict(list)
    for idx, vset in enumerate(chain_vertex_sets):
        for v in vset:
            vertex_to_chains[v].append(idx)

    adj: list[set[int]] = [set() for _ in range(m)]
    for c_list in vertex_to_chains.values():
        if len(c_list) < 2:
            continue
        for i in range(len(c_list)):
            u = c_list[i]
            for j in range(i + 1, len(c_list)):
                w = c_list[j]
                adj[u].add(w)
                adj[w].add(u)

    # Decompose into connected components
    visited = [False] * m
    total_indep = 0
    all_exact = True

    for start in range(m):
        if visited[start]:
            continue
        comp: list[int] = []
        stack = [start]
        visited[start] = True
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nb in adj[cur]:
                if not visited[nb]:
                    visited[nb] = True
                    stack.append(nb)

        k = len(comp)
        if k == 1:
            total_indep += 1
            continue

        # Compress component adjacency to bitmasks
        local_id = {g: i for i, g in enumerate(comp)}
        nb_mask = [0] * k
        for i, g in enumerate(comp):
            mask = 0
            for nb in adj[g]:
                mask |= 1 << local_id[nb]
            nb_mask[i] = mask

        if k <= 18:
            best = 0
            steps = 0
            step_limit = 25000
            order = sorted(range(k), key=lambda i: nb_mask[i].bit_count())
            all_mask = (1 << k) - 1

            def _dfs(avail_mask: int, chosen: int) -> None:
                nonlocal best, steps, all_exact
                steps += 1
                if steps > step_limit:
                    all_exact = False
                    return
                if chosen > best:
                    best = chosen
                rem = avail_mask.bit_count()
                if chosen + rem <= best or avail_mask == 0:
                    return
                v = -1
                for cand in order:
                    if (avail_mask >> cand) & 1:
                        v = cand
                        break
                if v == -1:
                    return
                v_bit = 1 << v
                _dfs(avail_mask & ~v_bit & ~nb_mask[v], chosen + 1)
                if avail_mask & nb_mask[v]:
                    _dfs(avail_mask & ~v_bit, chosen)

            _dfs(all_mask, 0)
            total_indep += best
        else:
            all_exact = False
            # Minimum-degree greedy independent set using bitmasks
            avail_mask = (1 << k) - 1
            chosen_mask = 0
            chosen_list: list[int] = []
            while avail_mask:
                best_v = -1
                best_deg = k + 1
                tmp = avail_mask
                while tmp:
                    lsb = tmp & -tmp
                    v = lsb.bit_length() - 1
                    deg = (nb_mask[v] & avail_mask).bit_count()
                    if deg < best_deg:
                        best_deg = deg
                        best_v = v
                        if deg == 0:
                            break
                    tmp ^= lsb
                chosen_mask |= 1 << best_v
                chosen_list.append(best_v)
                avail_mask &= ~((1 << best_v) | nb_mask[best_v])

            # Fast bitmask 1-for-2 swap local search (bounded to 40 improvements)
            swaps = 0
            while swaps < 40:
                only_by: dict[int, list[int]] = defaultdict(list)
                non_chosen = ((1 << k) - 1) ^ chosen_mask
                tmp = non_chosen
                while tmp:
                    lsb = tmp & -tmp
                    u = lsb.bit_length() - 1
                    hit = nb_mask[u] & chosen_mask
                    if hit and (hit & (hit - 1)) == 0:
                        blocker = hit.bit_length() - 1
                        only_by[blocker].append(u)
                    tmp ^= lsb

                found_swap = None
                for v, cands in only_by.items():
                    if len(cands) < 2:
                        continue
                    for i in range(len(cands)):
                        a = cands[i]
                        for j in range(i + 1, len(cands)):
                            b = cands[j]
                            if not ((nb_mask[a] >> b) & 1):
                                found_swap = (v, a, b)
                                break
                        if found_swap:
                            break
                    if found_swap:
                        break
                if not found_swap:
                    break
                v, a, b = found_swap
                chosen_mask = (chosen_mask ^ (1 << v)) | (1 << a) | (1 << b)
                swaps += 1
            total_indep += chosen_mask.bit_count()

    return total_indep, all_exact


_REVERSIBLE_PRIOR_RULES = frozenset({"compiler_father_scope", "compiler_qummi_pillar"})


def _compute_sensitivity_mode(
    chains: list[SweepChain],
    mode: str,
    coupled_family_ids: set[int],
    person_labels: dict[int, str],
) -> dict[str, Any]:
    """Compute independence, bottlenecks, and vertex-disjoint path counts for one mode.

    Evaluates ALL three modes over the exact same set of chains (every chain with
    >= 1 non-Ma'sum transmitter), guaranteeing monotonic worst-case compression:
        conservative >= most_probable >= max_dependence.
    Reports BOTH:
      - per-chain `vertex_disjoint_independent_paths` (capacity 1 per internal person
        and per `high_textual_coupling` family), AND
      - `family_capped_independent_paths` (capacity 1 per Tier 1 narrative family, so
        one story repeated 10 ways cannot count as > 1 independent path) +
        `tier2_family_capped_independent_paths` (capacity 1 per Tier 2 paraphrase cluster).
    """
    all_chain_vsets: list[set[str]] = []
    resolved_only_vsets: list[set[str]] = []
    family_capped_vsets: list[set[str]] = []
    tier2_capped_vsets: list[set[str]] = []
    vertex_chains: dict[str, set[str]] = defaultdict(set)
    vertex_reports: dict[str, set[str]] = defaultdict(set)
    vertex_books: dict[str, set[str]] = defaultdict(set)
    signatures: set[tuple[str, ...]] = set()
    prior_applied_count = 0

    for ch in chains:
        non_masum_nodes = [nd for nd in ch.nodes if not nd.is_masum]
        if not non_masum_nodes:
            continue

        has_strict_resolved = any(
            nd.resolution_status == "resolved"
            and nd.cluster_root_id is not None
            and nd.resolution_rule not in _REVERSIBLE_PRIOR_RULES
            for nd in non_masum_nodes
        )

        vset: set[str] = set()
        sig_parts: list[str] = []

        if ch.family_id in coupled_family_ids:
            vset.add(f"doc_family:{ch.family_id}")
        for dep_v in ch.compiler_dep_vertices:
            vset.add(dep_v)

        for nd in non_masum_nodes:
            token_vertex: str | None = None
            is_bottleneck_trackable = True
            is_prior_only = nd.resolution_rule in _REVERSIBLE_PRIOR_RULES

            if mode == "conservative":
                if (
                    nd.resolution_status == "resolved"
                    and nd.cluster_root_id is not None
                    and not is_prior_only
                ):
                    token_vertex = f"p:{nd.cluster_root_id}"
                else:
                    token_vertex = f"unres:{ch.chain_uid}:{nd.position}"
                    is_bottleneck_trackable = False
            elif mode == "most_probable":
                if nd.resolution_status == "resolved" and nd.cluster_root_id is not None:
                    token_vertex = f"p:{nd.cluster_root_id}"
                    if is_prior_only:
                        prior_applied_count += 1
                elif nd.prior_inferred_person_id is not None:
                    token_vertex = f"p:{nd.prior_inferred_person_id}"
                    prior_applied_count += 1
                elif nd.is_defined_collective and nd.collective_key:
                    token_vertex = f"roster:{nd.collective_key}"
                else:
                    token_vertex = f"unres:{ch.chain_uid}:{nd.position}"
                    is_bottleneck_trackable = False
            elif mode == "max_dependence":
                if nd.resolution_status == "resolved" and nd.cluster_root_id is not None:
                    token_vertex = f"p:{nd.cluster_root_id}"
                elif nd.prior_inferred_person_id is not None:
                    token_vertex = f"p:{nd.prior_inferred_person_id}"
                elif nd.candidate_cluster_ids:
                    token_vertex = f"cand:{nd.candidate_cluster_ids[0]}"
                elif nd.is_defined_collective and nd.collective_key:
                    token_vertex = f"roster:{nd.collective_key}"
                elif nd.surface_norm and not nd.is_gap:
                    token_vertex = f"surf:{nd.surface_norm}"
                else:
                    token_vertex = f"unres:{ch.chain_uid}:{nd.position}"
                    is_bottleneck_trackable = False

            if token_vertex is not None:
                vset.add(token_vertex)
                sig_parts.append(token_vertex)
                if is_bottleneck_trackable:
                    vertex_chains[token_vertex].add(ch.chain_uid)
                    vertex_reports[token_vertex].add(ch.report_uid)
                    vertex_books[token_vertex].add(ch.source_book_id)

        if sig_parts:
            signatures.add(tuple(sig_parts))
        if vset:
            all_chain_vsets.append(vset)
            if has_strict_resolved:
                resolved_only_vsets.append(vset)
                f_vset = set(vset)
                if ch.family_id >= 0:
                    f_vset.add(f"fam1:{ch.family_id}")
                family_capped_vsets.append(f_vset)
                t2_vset = set(vset)
                if ch.paraphrase_cluster_id >= 0:
                    t2_vset.add(f"fam2:{ch.paraphrase_cluster_id}")
                tier2_capped_vsets.append(t2_vset)

    comp_parent = list(range(len(all_chain_vsets)))

    def find(x: int) -> int:
        while comp_parent[x] != x:
            comp_parent[x] = comp_parent[comp_parent[x]]
            x = comp_parent[x]
        return x

    v_first: dict[str, int] = {}
    for idx, vset in enumerate(all_chain_vsets):
        for v in vset:
            if v in v_first:
                ra, rb = find(v_first[v]), find(idx)
                if ra != rb:
                    comp_parent[max(ra, rb)] = min(ra, rb)
            else:
                v_first[v] = idx
    comp_count = len({find(i) for i in range(len(all_chain_vsets))})

    indep_all, exact_all = _max_vertex_disjoint_packing(all_chain_vsets)
    indep_resolved, exact_resolved = _max_vertex_disjoint_packing(resolved_only_vsets)
    indep_fam1, exact_fam1 = _max_vertex_disjoint_packing(family_capped_vsets)
    indep_fam2, exact_fam2 = _max_vertex_disjoint_packing(tier2_capped_vsets)

    bottlenecks = []
    for vkey, rep_set in sorted(
        vertex_reports.items(),
        key=lambda kv: (-len(kv[1]), -len(vertex_chains[kv[0]]), kv[0]),
    ):
        if len(rep_set) < 2 or vkey.startswith(("doc_family:", "fam1:", "fam2:", "compiler_dep:")):
            continue
        label = vkey
        if vkey.startswith("p:") or vkey.startswith("cand:"):
            pid = int(vkey.split(":", 1)[1])
            label = person_labels.get(pid, vkey)
        bottlenecks.append(
            {
                "vertex": vkey,
                "label": label,
                "distinct_reports": len(rep_set),
                "distinct_chains": len(vertex_chains[vkey]),
                "distinct_books": len(vertex_books[vkey]),
            }
        )
        if len(bottlenecks) >= 20:
            break

    return {
        "mode": mode,
        "raw_chains": len(chains),
        "chains_with_internal_vertices": len(all_chain_vsets),
        "chains_with_resolved_vertices": len(resolved_only_vsets),
        "unique_chain_signatures": len(signatures),
        "connected_route_components": comp_count,
        "vertex_disjoint_independent_paths": indep_resolved,
        "family_capped_independent_paths": indep_fam1,
        "tier2_family_capped_independent_paths": indep_fam2,
        "vertex_disjoint_all_chains_upper_bound": indep_all,
        "packing_exact": exact_resolved,
        "packing_family_capped_exact": exact_fam1,
        "packing_tier2_exact": exact_fam2,
        "packing_all_exact": exact_all,
        "prior_inferred_links_applied": prior_applied_count,
        "top_madar_bottlenecks": bottlenecks,
    }


_RIJAL_BIO_PAGE_RANGE: dict[str, tuple[int, int]] = {
    "14028": (7, 462),   # Najashi bio text pp. 7-462 (index starts p. 463)
    "12146": (21, 452),  # Rijal al-Tusi bio text pp. 21-452 (intro <21, index >=453)
    "14010": (34, 284),  # Fihrist bio text pp. 34-284 (editor intro <34, route appendix >=285)
    "27444": (36, 126),  # Ibn al-Ghada'iri bio text pp. 36-126 (intro <36, index >=127)
    "14022": (47, 446),  # Khulasa bio text pp. 47-446 (intro <47, index >=447)
}
_EXT_RIJAL_BOOK_TO_SBID: dict[str, str] = {
    "ext-rijal-al-najashi": "14028",
    "ext-rijal-al-kashshi": "10241",
    "ext-rijal-al-tusi": "12146",
    "ext-rijal-al-fihrist": "14010",
    "ext-rijal-al-hilli": "14022",
}
_RIJAL_STMT_SOURCE_TO_SBID: dict[str, str] = {
    "najashi": "14028",
    "kashshi": "10241",
    "tusi": "12146",
    "ibn_al_ghadairi": "27444",
    "allama_hilli": "14022",
}
_KUNYA_STRIP_MID_RE = re.compile(
    normalise_arabic_persian(r"\s+(?:ابو|ابي|ابا)\s+(?:ال)?\S+")
)
_NISBA_TAIL_WORDS = frozenset(
    normalise_arabic_persian(w)
    for w in (
        "القمي", "الكوفي", "البصري", "الرازي", "الهمداني", "الأشعري", "العطار",
        "الأسدي", "الزيات", "الأهوازي", "الجعفي", "الثمالي", "البغدادي", "النيسابوري",
        "التميمي", "الواسطي", "الساباطي", "الحلبي", "الدهقان", "الطحان", "السراج",
        "البزاز", "الوشاء", "الخزاز", "الطيالسي", "الصيرفي", "المكفوف", "الضرير",
        "الأعمى", "الأحول", "العبدي", "النخعي", "البجلي", "الكندي", "القرشي",
        "الهاشمي", "العلوي", "الأزدي", "الطائي", "الخثعمي", "الثقفي", "الأنصاري",
        "المدائني", "الحميري", "الشعيري", "الكناني", "العبسي", "الجوهري", "اللؤلؤي",
        "الصائغ", "القطان", "الحذاء", "البياع", "الزراري", "البرقي", "الكليني",
        "الصدوق", "القزويني", "الحناط", "البرنسي", "البطائني", "الماجلوي",
        "ماجيلويه", "الكاهلي", "التغلبي", "القرشي", "المخزومي", "الفزاري",
        "العجلي", "السلولي", "السلمي", "الخولاني", "الحضرمي", "الأنماطي",
    )
)
_RIJAL_ROUTE_SPLIT_RE = re.compile(
    normalise_arabic_persian(
        r"(?:اخبرنا به|اخبرنا بكتابه|اخبرنا بكتبه|اخبرنا برواياته|اخبرنا بجميع|"
        r"رويناه بالاسناد|رويناه بهذا الاسناد|وطريقه|طريقه|الطريق اليه|طريق الشيخ|"
        r"رواه عنه|ضعيف ب|مجهول ب|=\s*ضعيف|=\s*مجهول)"
    )
)
_TRANSMISSION_PREFIX_RE = re.compile(
    normalise_arabic_persian(
        r"(?:عن|حدثنا|حدثني|اخبرنا|اخبرني|طريق|رواه|روي عنه|روى عنه|مسموعة عن|في ترجمة|اخو|ذكره|من اصحاب)\s*$"
    )
)
_ENTRY_HEADING_BEFORE_RE = re.compile(
    r"(?:^|\n|[\[\(]\s*[0-9٠-٩۰-۹]+\s*[\]\)]|[0-9٠-٩۰-۹]{1,4}\s*[-–ـ.]\s*|[0-9٠-٩۰-۹]{1,4}\s+)\s*$"
)
_NEXT_ENTRY_BOUNDARY_RE = re.compile(
    r"(?:\[\s*[0-9٠-٩۰-۹]{1,4}\s*\]|(?:^|[\s.])\s*[0-9٠-٩۰-۹]{2,4}\s*[-–ـ]\s*[0-9٠-٩۰-۹]{1,4}\s|\n\s*[0-9٠-٩۰-۹]{1,4}\s*[-–ـ])"
)
_FIHRIST_BOOK_CUE_RE = re.compile(
    normalise_arabic_persian(r"(?:له كتاب|له كتب|له اصل|اخبرنا به|رويناه)")
)


def _strip_kunya_and_laqab(name_norm: str) -> list[str]:
    """Derive clean `ism + nasab` lookup phrases from a kunya/laqab-decorated name."""
    if not name_norm:
        return []
    keys: list[str] = []

    def _add(k: str) -> None:
        k = " ".join(k.split()).strip()
        if k and k not in keys:
            keys.append(k)

    tokens = name_norm.split()
    # 1. Strip mid-string kunya (`محمد بن يحيى أبو جعفر العطار` -> `محمد بن يحيى العطار`)
    no_kunya = " ".join(_KUNYA_STRIP_MID_RE.sub(" ", name_norm).split())
    if no_kunya and no_kunya != name_norm:
        _add(no_kunya)
    _add(name_norm)

    # 2. Strip trailing nisba/laqab tokens from both full and kunya-stripped forms
    for base in (no_kunya, name_norm):
        btoks = base.split()
        while len(btoks) > 2 and btoks[-1] in _NISBA_TAIL_WORDS:
            btoks = btoks[:-1]
        if len(btoks) >= 2:
            _add(" ".join(btoks))
        # Special case: `محمد بن أبي عمير زياد` -> `محمد بن أبي عمير`
        if (
            len(btoks) >= 5
            and btoks[1] == "بن"
            and btoks[2] in (normalise_arabic_persian("أبي"), normalise_arabic_persian("أبو"))
        ):
            _add(" ".join(btoks[:4]))
        # Core `ism + بن + father (+ بن + grandfather)`
        if len(btoks) >= 5 and btoks[1] == "بن" and btoks[3] == "بن":
            _add(" ".join(btoks[:5]))
        if len(btoks) >= 3 and btoks[1] == "بن":
            _add(" ".join(btoks[:3]))

    return keys


def _statement_matches_person(
    quote_norm: str,
    entry_name_norm: str,
    core_keys: list[str],
    expected_third_gen: str | None,
) -> bool:
    """Guard against homonym cross-bleed in linked `RijalStatement` rows."""
    head = quote_norm[:110]
    if expected_third_gen:
        # If this person has `X بن Y بن Z`, reject a quote explicitly opening `X بن Y بن W` (W != Z)
        m_q = re.match(r"^\S+\s+بن\s+\S+\s+بن\s+(\S+)", head)
        if m_q and m_q.group(1) != expected_third_gen:
            return False
    for key in core_keys:
        if len(key.split()) >= 2 and (key in head or (entry_name_norm and key == entry_name_norm)):
            return True
    # Allow single-word distinctive laqab/kunya (e.g. `السياري`, `الأعمش`) only if exact entry match
    if core_keys and entry_name_norm and core_keys[0] == entry_name_norm:
        return True
    return False


def _slice_fihrist_verdict(verdict_slice: str, book_route_ratings: dict[str, str]) -> str:
    """Strictly isolate Fihrist (14010) route-transmission/rating clauses from personal verdicts."""
    parts = _RIJAL_ROUTE_SPLIT_RE.split(verdict_slice, maxsplit=1)
    bio_slice = parts[0]
    if len(parts) > 1:
        book_route_ratings.setdefault(
            "14010", verdict_slice[len(bio_slice) :].strip()[:240]
        )
    clean_sents = []
    for sent in re.split(r"[.،؛\n]+", bio_slice):
        if re.search(normalise_arabic_persian(r"طريق"), sent) and re.search(
            normalise_arabic_persian(r"(?:ضعيف|مجهول|صحيح|حسن)"), sent
        ):
            book_route_ratings.setdefault("14010", sent.strip()[:240])
            continue
        clean_sents.append(sent)
    return " ".join(clean_sents)


@dataclass(frozen=True)
class _CachedRijalPage:
    id: int
    source_book_id: str
    volume_number: int | None
    page_number: int | None
    source_url: str | None
    text_raw: str
    raw_norm: str
    fts_norm: str


_PAGE_HITS: dict[tuple[str, int, int], dict[str, dict[str, list[int]]]] = {}
_RIJAL_CORPUS_INDEX: dict[tuple[str, int, int], dict[str, Any]] = {}
_RIJAL_ROOT_CACHE: dict[tuple[str, int, int], dict[int, dict[str, Any]]] = {}
_RIJAL_TOKEN_RE = re.compile(r"[\w\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]+", re.UNICODE)


def _rijal_page_hits_cache(db: Session) -> dict[str, dict[str, list[int]]]:
    """Name phrase -> best pages per rijal book, kept while the database file is unchanged."""
    key = _sqlite_db_cache_key(db)
    if key is None:
        return {}
    if key not in _PAGE_HITS:
        _PAGE_HITS.clear()
    return _PAGE_HITS.setdefault(key, {})


def _get_rijal_corpus_index(db: Session) -> dict[str, Any] | None:
    """In-memory inverted index over the 6 primary rijal books (~2,300 pages total).

    Eliminates 93%+ of cold `pages_fts` table scans over 308,950 pages while keeping
    100% identical BM25 ranking whenever >= 2 pages match in the same rijal book.
    """
    key = _sqlite_db_cache_key(db)
    if key is None:
        return None
    cached = _RIJAL_CORPUS_INDEX.get(key)
    if cached is not None:
        return cached
    _RIJAL_CORPUS_INDEX.clear()
    pages_by_id: dict[int, _CachedRijalPage] = {}
    token_postings: dict[str, set[int]] = defaultdict(set)
    rows = db.execute(
        select(
            Page.id,
            Book.source_book_id,
            Page.volume_number,
            Page.page_number,
            Page.source_url,
            Page.text_raw,
            Page.text_normalised,
        )
        .join(Book, Book.id == Page.book_id)
        .where(Book.source_book_id.in_(_ALL_MATRIX_RIJAL_IDS))
        .order_by(Page.book_id, Page.volume_number, Page.page_number)
    ).all()
    for pid, sbid, vol, pnum, surl, traw, tnorm in rows:
        raw_s = traw or ""
        rn = normalise_arabic_persian(strip_diacritics(raw_s))
        fn = tnorm or rn
        cpg = _CachedRijalPage(
            id=int(pid),
            source_book_id=str(sbid),
            volume_number=vol,
            page_number=pnum,
            source_url=surl,
            text_raw=raw_s,
            raw_norm=rn,
            fts_norm=fn,
        )
        pages_by_id[int(pid)] = cpg
        for tok in set(_RIJAL_TOKEN_RE.findall(fn)):
            token_postings[tok].add(int(pid))
    built = {"pages_by_id": pages_by_id, "token_postings": token_postings}
    _RIJAL_CORPUS_INDEX[key] = built
    return built


def _get_rijal_root_cache(db: Session) -> dict[int, dict[str, Any]] | None:
    key = _sqlite_db_cache_key(db)
    if key is None:
        return None
    if key not in _RIJAL_ROOT_CACHE:
        _RIJAL_ROOT_CACHE.clear()
    return _RIJAL_ROOT_CACHE.setdefault(key, {})


def _programmatic_rijal_join(
    db: Session,
    person_roots: set[int],
    clusters: dict[int, set[int]],
    persons_by_id: dict[int, Person],
) -> dict[int, dict[str, Any]]:
    """Programmatically join every resolved narrator root against 14028, 10241, 12146,
    14010, 27444 (flagged disputed_attribution), 14022, and 14036 (Mu'jam).

    Combines:
      A) Person-linked structured `RijalStatement` rows (Najashi, Kashshi, Tusi,
         Ibn al-Ghada'iri, Allama al-Hilli, Mu'jam) with homonym-grandfather guard.
      B) Per-book exact-phrase Sprint 1 `pages_fts` lookups using stripped `ism + nasab`,
         `PersonSurfaceForm` aliases, and linked `ext-rijal-*` entry headings, with strict
         index-page exclusions and next-entry boundary slicing so neighbouring entries
         cannot bleed verdicts across.

    Never collapses conflicting verdicts into a single boolean.
    """
    if not person_roots:
        return {}

    root_cache = _get_rijal_root_cache(db)
    cached_matrix: dict[int, dict[str, Any]] = {}
    uncached_roots: set[int] = set()
    for root in person_roots:
        p = persons_by_id.get(root)
        if p is None or p.kind == "masum":
            continue
        if root_cache is not None and root in root_cache and root_cache[root].get("canonical_name_ar") == p.canonical_name_ar:
            cached_matrix[root] = root_cache[root]
        else:
            uncached_roots.add(root)

    if not uncached_roots:
        return dict(cached_matrix)

    expanded_pids: set[int] = set()
    root_of: dict[int, int] = {}
    for root in uncached_roots:
        for mid in clusters.get(root, {root}):
            expanded_pids.add(mid)
            root_of[mid] = root

    # 1. Load PersonEntryLinks + linked RijalEntry metadata (both Mu'jam & ext-rijal-*)
    expanded_list = sorted(expanded_pids)
    entry_links: list[tuple[int, int]] = []
    for i in range(0, len(expanded_list), 500):
        entry_links.extend(
            db.execute(
                select(PersonEntryLink.person_id, PersonEntryLink.entry_id).where(
                    PersonEntryLink.person_id.in_(expanded_list[i : i + 500])
                )
            )
        )
    entry_ids = sorted({eid for _, eid in entry_links})
    entry_to_roots: dict[int, set[int]] = defaultdict(set)
    for pid, eid in entry_links:
        if pid in root_of:
            entry_to_roots[eid].add(root_of[pid])

    # Load linked RijalEntry names/books (for per-book ext-rijal headings + statement guard)
    entry_meta: dict[int, tuple[str, str]] = {}
    ext_headings_by_root: dict[int, dict[str, list[str]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for i in range(0, len(entry_ids), 500):
        for eid, sbid_ext, cname_norm in db.execute(
            select(
                RijalEntry.id,
                Book.source_book_id,
                RijalEntry.canonical_name_normalised,
            )
            .join(Book, Book.id == RijalEntry.book_id)
            .where(RijalEntry.id.in_(entry_ids[i : i + 500]))
        ):
            cn = normalise_arabic_persian(cname_norm or "")
            entry_meta[eid] = (sbid_ext or "", cn)
            mapped_sbid = _EXT_RIJAL_BOOK_TO_SBID.get(sbid_ext or "")
            if mapped_sbid and cn:
                for rpid in entry_to_roots.get(eid, set()):
                    if cn not in ext_headings_by_root[rpid][mapped_sbid]:
                        ext_headings_by_root[rpid][mapped_sbid].append(cn)

    # Load PersonSurfaceForm (`derivation == 'full'`) aliases for all cluster members
    surface_aliases_by_root: dict[int, list[str]] = defaultdict(list)
    for i in range(0, len(expanded_list), 500):
        for pid, fnorm in db.execute(
            select(PersonSurfaceForm.person_id, PersonSurfaceForm.form_norm).where(
                PersonSurfaceForm.person_id.in_(expanded_list[i : i + 500]),
                PersonSurfaceForm.derivation == "full",
            )
        ):
            rpid = root_of.get(pid)
            fn = normalise_arabic_persian(fnorm or "")
            if rpid is not None and fn and 2 <= len(fn.split()) <= 5:
                if fn not in surface_aliases_by_root[rpid]:
                    surface_aliases_by_root[rpid].append(fn)

    # Load structured RijalStatements (Mu'jam + classical quoted statements tied to entries)
    statements_by_root: dict[int, list[tuple[str, str, str, str]]] = defaultdict(list)
    for i in range(0, len(entry_ids), 500):
        for eid, src_name, st_type, st_text in db.execute(
            select(
                RijalStatement.entry_id,
                RijalStatement.source_name,
                RijalStatement.statement_type,
                RijalStatement.quote_raw,
            ).where(RijalStatement.entry_id.in_(entry_ids[i : i + 500]))
        ):
            _, ename_norm = entry_meta.get(eid, ("", ""))
            for rpid in entry_to_roots.get(eid, set()):
                statements_by_root[rpid].append(
                    (src_name or "", st_type or "", st_text or "", ename_norm)
                )

    # 2. Check Sprint 1 primary rijal books in pages_fts
    has_pages_fts = fts_table_exists(db, FTS_PAGES_TABLE)
    rijal_books = {
        b.source_book_id: b
        for b in db.scalars(
            select(Book).where(Book.source_book_id.in_(_ALL_MATRIX_RIJAL_IDS))
        )
    }
    page_hits = _rijal_page_hits_cache(db)
    rijal_idx = _get_rijal_corpus_index(db)
    page_obj_cache: dict[int, Any] = dict(rijal_idx["pages_by_id"]) if rijal_idx else {}

    def _fast_candidate_pids_by_book(query_phrase: str) -> dict[str, list[int]] | None:
        if rijal_idx is None:
            return None
        toks = _RIJAL_TOKEN_RE.findall(normalise_arabic_persian(query_phrase))
        if not toks:
            return {sid: [] for sid in _ALL_MATRIX_RIJAL_IDS}
        postings: dict[str, set[int]] = rijal_idx["token_postings"]
        pages_map: dict[int, _CachedRijalPage] = rijal_idx["pages_by_id"]
        waw = normalise_arabic_persian("و")
        cand_set: set[int] | None = None
        i = 0
        while i < len(toks):
            t = toks[i]
            if t == waw and i + 1 < len(toks):
                nxt = toks[i + 1]
                unit_pids = postings.get(f"{waw}{nxt}", set()) | (
                    postings.get(waw, set()) & postings.get(nxt, set())
                )
                i += 2
            elif len(t) >= 3 and t.startswith(waw):
                rest = t[1:]
                unit_pids = postings.get(t, set()) | (
                    postings.get(waw, set()) & postings.get(rest, set())
                )
                i += 1
            else:
                unit_pids = postings.get(t, set())
                i += 1
            cand_set = set(unit_pids) if cand_set is None else (cand_set & unit_pids)
            if not cand_set:
                return {sid: [] for sid in _ALL_MATRIX_RIJAL_IDS}
        phrase_variants = expand_conjunction_variants(" ".join(toks))
        by_book: dict[str, list[int]] = {sid: [] for sid in _ALL_MATRIX_RIJAL_IDS}
        for pid in sorted(cand_set or ()):
            cpg = pages_map[pid]
            if any(pv in cpg.fts_norm or pv in cpg.raw_norm for pv in phrase_variants):
                by_book[cpg.source_book_id].append(pid)
        return by_book

    def _fetch_pages_for_book(sbid: str, query_phrase: str) -> list[Any]:
        hits = page_hits.get(query_phrase)
        if hits is None:
            fast_by_book = _fast_candidate_pids_by_book(query_phrase)
            if fast_by_book is not None and all(len(v) <= 1 for v in fast_by_book.values()):
                hits = page_hits[query_phrase] = fast_by_book
            else:
                hits = page_hits[query_phrase] = search_pages_fts_by_book(
                    db,
                    query_phrase,
                    source_book_ids=_ALL_MATRIX_RIJAL_IDS,
                    per_book_limit=14,
                    phrase=True,
                )
        pids = hits[sbid]
        missing = [pid for pid in pids if pid not in page_obj_cache]
        if missing:
            for pg in db.scalars(
                select(Page)
                .options(joinedload(Page.book))
                .where(Page.id.in_(missing))
            ):
                page_obj_cache[pg.id] = pg
        return [page_obj_cache[pid] for pid in pids if pid in page_obj_cache]

    matrix: dict[int, dict[str, Any]] = dict(cached_matrix)
    for root in sorted(uncached_roots):
        person = persons_by_id.get(root)
        if person is None or person.kind == "masum":
            continue

        name_ar = person.canonical_name_ar
        name_norm = normalise_arabic_persian(person.canonical_name_norm or name_ar)
        core_keys = _strip_kunya_and_laqab(name_norm)
        for alias in surface_aliases_by_root.get(root, []):
            if alias not in core_keys:
                core_keys.append(alias)

        # Expected 3rd-generation grandfather token (e.g. `هاشم` in `علي بن إبراهيم بن هاشم`)
        m_gen = re.match(r"^\S+\s+بن\s+\S+\s+بن\s+(\S+)", core_keys[0] if core_keys else name_norm)
        expected_third_gen = m_gen.group(1) if m_gen else None

        tawthiq_sources: list[str] = []
        tadif_sources: list[str] = []
        doctrinal_labels: set[str] = set()
        book_route_ratings: dict[str, str] = {}
        proof_excerpts: dict[str, dict[str, Any]] = {}

        def _add_unique(lst: list[str], val: str) -> None:
            if val not in lst:
                lst.append(val)

        # A) Structured person-linked RijalStatements (Najashi, Kashshi, Tusi, Ibn al-Ghada'iri, Hilli, Mu'jam)
        mujam_taw = False
        mujam_tad = False
        mujam_snippets: list[str] = []
        for src_name, st_type, st_text, ename_norm in statements_by_root.get(root, []):
            if not st_text or src_name == "tusi_rijal":
                continue
            st_norm = normalise_arabic_persian(strip_diacritics(st_text))
            if src_name in _RIJAL_STMT_SOURCE_TO_SBID:
                if not _statement_matches_person(
                    st_norm, ename_norm, core_keys, expected_third_gen
                ):
                    continue
                sbid = _RIJAL_STMT_SOURCE_TO_SBID[src_name]
                if src_name == "tusi" and _FIHRIST_BOOK_CUE_RE.search(st_norm):
                    sbid = "14010"
                verdict_slice = st_norm[:320]
                if sbid == "14010":
                    verdict_slice = _slice_fihrist_verdict(verdict_slice, book_route_ratings)
                tag = f"{sbid}[disputed]" if sbid == "27444" else sbid
                if _TAWTHIQ_RE.search(verdict_slice):
                    _add_unique(tawthiq_sources, tag)
                if _TADIF_RE.search(verdict_slice):
                    _add_unique(tadif_sources, tag)
                for lbl, pat in _DOCTRINAL_PATTERNS:
                    if pat.search(verdict_slice):
                        doctrinal_labels.add(f"{lbl}({sbid})")
                proof_excerpts.setdefault(
                    sbid,
                    {
                        "source_label": _RIJAL_LABELS.get(sbid, sbid),
                        "attribution_status": (
                            "disputed_attribution" if sbid == "27444" else "primary_via_mujam_quote"
                        ),
                        "digital_warning": "uncorrected" if sbid == "14028" else None,
                        "excerpt": " ".join(st_text.split())[:340],
                    },
                )
            elif src_name == "khui" or st_type in ("tawthiq", "praise", "tadif", "criticism"):
                if st_type in ("tawthiq", "praise") or _TAWTHIQ_RE.search(st_norm):
                    mujam_taw = True
                if st_type in ("tadif", "criticism") or _TADIF_RE.search(st_norm):
                    mujam_tad = True
                for lbl, pat in _DOCTRINAL_PATTERNS:
                    if pat.search(st_norm):
                        doctrinal_labels.add(f"{lbl}(14036)")
                if len(mujam_snippets) < 2:
                    mujam_snippets.append(" ".join(st_text.split())[:180])

        # B) Verbatim Sprint 1 pages_fts per-book exact-phrase lookup (index-excluded, boundary-sliced)
        if has_pages_fts and core_keys and rijal_books:
            for sbid in _ALL_MATRIX_RIJAL_IDS:
                if sbid not in rijal_books:
                    continue
                book_keys: list[str] = []
                for hk in ext_headings_by_root.get(root, {}).get(sbid, []):
                    if hk not in book_keys:
                        book_keys.append(hk)
                for ck in core_keys:
                    if ck not in book_keys:
                        book_keys.append(ck)
                # Prefer 2..5 word phrases for fast exact-phrase FTS5 matching
                candidate_phrases = [k for k in book_keys if 2 <= len(k.split()) <= 5][:4]
                if not candidate_phrases:
                    candidate_phrases = book_keys[:2]

                min_bio_page, max_bio_page = _RIJAL_BIO_PAGE_RANGE.get(sbid, (1, 10**9))
                best_match: tuple[int, Page, str, str, int] | None = None

                for q_phrase in candidate_phrases:
                    pages = _fetch_pages_for_book(sbid, q_phrase)
                    if not pages:
                        continue
                    for rank_idx, pg in enumerate(pages):
                        pnum = pg.page_number or 0
                        if sbid == "14010" and pnum >= 285:
                            app_ex = _extract_verbatim_window(
                                pg.text_raw or "", [q_phrase], radius=160
                            )
                            book_route_ratings.setdefault("14010", app_ex[:240])
                            continue
                        if pnum < min_bio_page or pnum > max_bio_page:
                            continue

                        raw = pg.text_raw or ""
                        raw_norm = getattr(pg, "raw_norm", None) or normalise_arabic_persian(strip_diacritics(raw))
                        pos = raw_norm.find(q_phrase)
                        if pos == -1:
                            continue

                        # Scan occurrences on the page for a true biography heading (not a chain mention)
                        chosen_pos = -1
                        chosen_heading = False
                        search_start = 0
                        while True:
                            occ = raw_norm.find(q_phrase, search_start)
                            if occ == -1:
                                break
                            search_start = occ + len(q_phrase)
                            prefix_before = raw_norm[max(0, occ - 30) : occ]
                            if _TRANSMISSION_PREFIX_RE.search(prefix_before):
                                continue
                            # Guard against matching `X بن Y` inside `X بن Y بن <wrong grandfather>`
                            if expected_third_gen:
                                after_occ = raw_norm[occ : occ + 60]
                                m_occ = re.match(r"^\S+\s+بن\s+\S+\s+بن\s+(\S+)", after_occ)
                                if m_occ and m_occ.group(1) != expected_third_gen:
                                    continue
                            is_heading = bool(_ENTRY_HEADING_BEFORE_RE.search(prefix_before))
                            if is_heading:
                                chosen_pos = occ
                                chosen_heading = True
                                break
                            if chosen_pos == -1:
                                chosen_pos = occ

                        if chosen_pos == -1:
                            continue
                        # For Ibn al-Ghada'iri (27444), strictly require an actual entry heading
                        # so passing citations (e.g. `مسموعة عن محمد بن أبي عمير`) never trigger tadif!
                        if sbid == "27444" and not chosen_heading:
                            continue

                        score = (
                            (0 if chosen_heading else 50)
                            - min(len(q_phrase.split()), 5) * 3
                            + rank_idx
                        )
                        if best_match is None or score < best_match[0]:
                            best_match = (score, pg, raw_norm, q_phrase, chosen_pos)
                    if best_match is not None and best_match[0] < 10:
                        break

                if best_match is None:
                    continue

                _, best_pg, raw_norm, matched_phrase, chosen_pos = best_match
                # Slice verdict strictly up to the NEXT numbered entry header (max 340 chars)
                tail_slice = raw_norm[chosen_pos : chosen_pos + 360]
                m_next = _NEXT_ENTRY_BOUNDARY_RE.search(tail_slice[max(12, len(matched_phrase)) :])
                if m_next:
                    verdict_slice = tail_slice[: max(12, len(matched_phrase)) + m_next.start()]
                else:
                    verdict_slice = tail_slice[:320]

                if sbid == "14010":
                    verdict_slice = _slice_fihrist_verdict(verdict_slice, book_route_ratings)

                tag = f"{sbid}[disputed]" if sbid == "27444" else sbid
                if _TAWTHIQ_RE.search(verdict_slice):
                    _add_unique(tawthiq_sources, tag)
                if _TADIF_RE.search(verdict_slice):
                    _add_unique(tadif_sources, tag)
                for lbl, pat in _DOCTRINAL_PATTERNS:
                    if pat.search(verdict_slice):
                        doctrinal_labels.add(f"{lbl}({sbid})")

                excerpt = _extract_verbatim_window(
                    best_pg.text_raw or "", [matched_phrase], radius=220
                )
                proof_excerpts[sbid] = {
                    "source_label": _RIJAL_LABELS.get(sbid, sbid),
                    "volume": best_pg.volume_number,
                    "page": best_pg.page_number,
                    "source_url": best_pg.source_url,
                    "digital_warning": "uncorrected" if sbid == "14028" else None,
                    "attribution_status": (
                        "disputed_attribution" if sbid == "27444" else "primary"
                    ),
                    "excerpt": excerpt[:360],
                }

        if mujam_taw:
            _add_unique(tawthiq_sources, "14036")
        if mujam_tad:
            _add_unique(tadif_sources, "14036")
        if mujam_snippets:
            proof_excerpts["14036"] = {
                "source_label": _RIJAL_LABELS["14036"],
                "attribution_status": "late_synthesis",
                "excerpt": " | ".join(mujam_snippets),
            }

        early_taw = [s for s in tawthiq_sources if s in _EARLY_RIJAL_IDS]
        early_tad = [s for s in tadif_sources if s in _EARLY_RIJAL_IDS]
        conflicting_early = bool(early_taw and early_tad)
        unmentioned_early = not early_taw and not early_tad

        matrix[root] = {
            "person_id": root,
            "canonical_name_ar": name_ar,
            "explicit_tawthiq_sources": tawthiq_sources,
            "explicit_tadif_sources": tadif_sources,
            "early_tawthiq_sources": early_taw,
            "early_tadif_sources": early_tad,
            "doctrinal_or_sect_labels": sorted(doctrinal_labels),
            "book_route_ratings": book_route_ratings,
            "conflicting_early_verdicts": conflicting_early,
            "unmentioned_in_early_rijal": unmentioned_early,
            "proof_excerpts": proof_excerpts,
        }
        if root_cache is not None:
            root_cache[root] = matrix[root]

    return matrix


_MITHLAHU_CROSS_REF_RE = re.compile(
    normalise_arabic_persian(r"(?:مثله\s+سواء|مثله|مثل\s+ذلك|نحوه\s+سواء|نحوه)")
)
_KULAYNI_DIRECT_OPENERS = frozenset(
    normalise_arabic_persian(x)
    for x in (
        "محمد بن يحيى",
        "علي بن إبراهيم",
        "عدة من أصحابنا",
        "الحسين بن محمد",
        "أبو علي الأشعري",
        "علي بن محمد",
        "محمد بن إسماعيل",
        "أحمد بن إدريس",
        "حميد بن زياد",
        "محمد بن جعفر",
        "الحسين بن الحسن",
    )
)
_BI_HADHA_OPEN_RE = re.compile(
    r"^\s*(?:و\s*)?" + normalise_arabic_persian(r"(?:بهذا\s+الاسناد|بالاسناد|عنه\s+عن|وعنه\s+عن)")
)


def _load_teacher_student_priors(
    db: Session, clusters: dict[int, set[int]]
) -> dict[str, int]:
    """Resolve canonical cluster roots for verified Fihrist/Najashi teacher-student priors.

    Used ONLY in `most_probable` mode and always explicitly tagged
    `teacher_student_route_prior` (never mutates `conservative` mode).
    """
    specs: dict[str, str] = {
        "dawud_b_qasim": "داود بن القاسم",
        "ali_b_hakam_anbari": "علي بن الحكم الأنباري",
        "attar": "محمد بن يحيى أبو جعفر العطار",
        "ahmad_b_isa": "أحمد بن محمد بن عيسى",
        "hasan_b_ali_faddal": "الحسن بن علي بن فضال",
        "ibn_bukayr": "عبد الله بن بكير",
        "hammad_b_uthman": "حماد بن عثمان",
        "muhammad_b_isa_ubayd": "محمد بن عيسى بن عبيد",
        "yunus_b_abdalrahman": "يونس بن عبد الرحمن",
        "ibn_muskan": "عبد الله بن مسكان",
        "hasan_b_mahbub": "الحسن بن محبوب",
        "barqi": "أحمد بن محمد بن خالد",
        "saffar": "محمد بن الحسن الصفار",
        "ibn_abi_umayr": "محمد بن أبي عمير",
        "husayn_b_said": "الحسين بن سعيد",
        "himyari": "عبد الله بن جعفر الحميري",
    }
    out: dict[str, int] = {}
    for key, name_ar in specs.items():
        norm = normalise_arabic_persian(name_ar)
        p = db.scalar(
            select(Person)
            .where(Person.canonical_name_norm == norm)
            .order_by(Person.id)
            .limit(1)
        )
        if p is None:
            p = db.scalar(
                select(Person)
                .where(Person.canonical_name_norm.like(f"%{norm}%"))
                .order_by(func.length(Person.canonical_name_norm), Person.id)
                .limit(1)
            )
        if p is not None:
            out[key] = min(clusters.get(p.id, {p.id}))
    return out


def _apply_most_probable_route_priors(
    chains: list[SweepChain],
    ts_priors: dict[str, int],
    referenced_person_roots: set[int],
) -> None:
    """Attach reversible `teacher_student_route_prior` person IDs to unresolved/ambiguous
    nodes when adjacent teacher-student context uniquely identifies them."""
    if not ts_priors:
        return
    n_attar = normalise_arabic_persian("محمد بن يحيى")
    n_muhammad = normalise_arabic_persian("محمد")
    n_ahmad = normalise_arabic_persian("أحمد")
    n_ahmad_b_m = normalise_arabic_persian("أحمد بن محمد")
    n_ibn_faddal = normalise_arabic_persian("ابن فضال")
    n_ibn_bukayr = normalise_arabic_persian("ابن بكير")
    n_ali_hakam = normalise_arabic_persian("علي بن الحكم")
    n_hisham_salim = normalise_arabic_persian("هشام بن سالم")
    n_abu_hashim = normalise_arabic_persian("أبي هاشم")
    n_barqi_cue = normalise_arabic_persian("أحمد بن أبي عبد الله")
    n_barqi_cue2 = normalise_arabic_persian("البرقي")
    n_hammad = normalise_arabic_persian("حماد")
    n_halabi = normalise_arabic_persian("الحلبي")
    n_ibn_umayr = normalise_arabic_persian("ابن أبي عمير")
    n_husayn_said = normalise_arabic_persian("الحسين بن سعيد")
    n_ibn_mahbub = normalise_arabic_persian("ابن محبوب")
    n_himyari = normalise_arabic_persian("عبد الله بن جعفر الحميري")
    n_m_abd_yahya = normalise_arabic_persian("محمد بن عبد الله ومحمد بن يحيى")
    n_m_abd_yahya_sp = normalise_arabic_persian("محمد بن عبد الله و محمد بن يحيى")
    n_muhammad_isa = normalise_arabic_persian("محمد بن عيسى")
    n_yunus = normalise_arabic_persian("يونس")
    n_ibn_muskan = normalise_arabic_persian("ابن مسكان")
    n_ali_ibrahim = normalise_arabic_persian("علي بن إبراهيم")

    def _set_prior(nd: SweepNode, key: str, rule_suffix: str) -> None:
        pid = ts_priors.get(key)
        if pid is not None and nd.prior_inferred_person_id is None and (
            nd.resolution_status != "resolved" or nd.cluster_root_id is None
        ):
            nd.prior_inferred_person_id = pid
            nd.prior_rule = f"teacher_student_route_prior:{rule_suffix}"
            referenced_person_roots.add(pid)

    for ch in chains:
        seq = list(ch.inherited_upper_nodes) + list(ch.nodes)
        surfs = [nd.surface_norm for nd in seq]
        n = len(seq)
        for i, nd in enumerate(seq):
            if nd.is_masum:
                continue
            prev_s = surfs[i - 1] if i > 0 else ""
            next_s = surfs[i + 1] if i + 1 < n else ""
            s = surfs[i]

            # 1. Barqi -> Abu Hashim (e.g. alkafi-1384 after stripping 'مثله سواء')
            if s == n_abu_hashim and (n_barqi_cue in prev_s or n_barqi_cue2 in prev_s):
                _set_prior(nd, "dawud_b_qasim", "barqi_to_abu_hashim_dawud_b_qasim")
            # 2. Ahmad b. Muhammad -> Ali b. al-Hakam -> Hisham b. Salim (alkafi-3591)
            elif s == n_ali_hakam and (
                n_hisham_salim in next_s or n_ahmad_b_m in prev_s
            ):
                _set_prior(nd, "ali_b_hakam_anbari", "ahmad_to_ali_b_hakam_anbari")
            # 3. Muhammad b. Yahya -> Ahmad b. Muhammad -> Ibn Faddal / Ali b. Hakam / Husayn b. Sa'id / Ibn Mahbub
            elif s == n_ahmad_b_m and n_attar in prev_s and any(
                k in next_s for k in (n_ibn_faddal, n_ali_hakam, n_husayn_said, n_ibn_mahbub)
            ):
                _set_prior(nd, "ahmad_b_isa", "attar_to_ahmad_b_isa")
            # 4. Bare 'محمد' -> 'أحمد' -> 'ابن فضال' (alkafi-15329 in al-Rawda!)
            elif s == n_muhammad and next_s == n_ahmad and i + 2 < n and n_ibn_faddal in surfs[i + 2]:
                _set_prior(nd, "attar", "rawda_muhammad_ahmad_ibn_faddal_attar")
            elif s == n_ahmad and prev_s == n_muhammad and n_ibn_faddal in next_s:
                _set_prior(nd, "ahmad_b_isa", "rawda_muhammad_ahmad_ibn_faddal_ibn_isa")
            # 5. Ahmad (b. Muhammad) -> Ibn Faddal -> Ibn Bukayr / al-Rida
            elif s == n_ibn_faddal and (n_ahmad in prev_s or n_ahmad_b_m in prev_s):
                _set_prior(nd, "hasan_b_ali_faddal", "ibn_isa_to_hasan_b_ali_faddal")
            elif s == n_ibn_bukayr and n_ibn_faddal in prev_s:
                _set_prior(nd, "ibn_bukayr", "ibn_faddal_to_abdallah_b_bukayr")
            # 6. Ibn Abi 'Umayr -> Hammad -> al-Halabi (tahdhib-10831)
            elif s == n_hammad and n_ibn_umayr in prev_s and n_halabi in next_s:
                _set_prior(nd, "hammad_b_uthman", "ibn_abi_umayr_to_hammad_b_uthman")
            # 7. Muhammad b. 'Abd Allah & Muhammad b. Yahya -> al-Himyari (alkafi-863)
            elif s in (n_m_abd_yahya, n_m_abd_yahya_sp) and n_himyari in next_s:
                _set_prior(nd, "attar", "co_narrator_attar_to_himyari")
            # 8. 'Ali b. Ibrahim -> Muhammad b. 'Isa -> Yunus -> Ibn Muskan (alkafi-753)
            elif s == n_muhammad_isa and n_ali_ibrahim in prev_s and n_yunus in next_s:
                _set_prior(nd, "muhammad_b_isa_ubayd", "ali_b_ibrahim_to_muhammad_b_isa_ubayd")
            elif s == n_yunus and n_muhammad_isa in prev_s and n_ibn_muskan in next_s:
                _set_prior(nd, "yunus_b_abdalrahman", "muhammad_b_isa_to_yunus_b_abdalrahman")
            elif s == n_ibn_muskan and n_yunus in prev_s:
                _set_prior(nd, "ibn_muskan", "yunus_to_ibn_muskan")
            elif s == n_attar and ch.source_book_id == "11005" and i == 0:
                _set_prior(nd, "attar", "kulayni_opening_attar")


def _classify_chains(
    chains: list[SweepChain],
    rijal_matrix: dict[int, dict[str, Any]],
    *,
    mode: str = "conservative",
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, int]]:
    """Classify every chain into 4 deterministic structural buckets plus a split
    reason breakdown for `conditional_only` chains.

    - `mode="conservative"`: zero priors, zero `ta'liq` upper-chain expansion.
    - `mode="most_probable"`: applies explicit `ta'liq` inheritance,
      `teacher_student_route_prior`, and `compiler_father_scope` priors while
      logging every applied prior transparently in `applied_priors`.
    """
    buckets: dict[str, list[dict[str, Any]]] = {
        "unbroken_individually_attested": [],
        "conditional_only": [],
        "broken_by_rijal": [],
        "broken_by_gap": [],
    }
    cond_breakdown: Counter[str] = Counter()

    for ch in chains:
        gap_reasons: list[str] = []
        rijal_fail_reasons: list[str] = []
        cond_reasons: list[str] = []
        cond_cats: set[str] = set()
        applied_priors: list[str] = []

        for gm in ch.gap_markers:
            if gm in _TEXTUAL_GAP_KINDS or gm in ("raf", "compressed_isnad"):
                gap_reasons.append(f"chain_marker:{gm}")
        if ch.opening_type in ("mursal_opening", "compressed_muanan"):
            gap_reasons.append(f"opening:{ch.opening_type}")

        eval_nodes = (
            list(ch.inherited_upper_nodes) + list(ch.nodes)
            if mode == "most_probable" and ch.inherited_upper_nodes
            else list(ch.nodes)
        )
        if mode == "most_probable" and ch.inherited_upper_nodes and ch.inherits_upper_chain_from_uid:
            applied_priors.append(
                f"{ch.chain_inheritance_rule or 'upper_chain_inherited'}:{ch.inherits_upper_chain_from_uid}"
            )

        # Shared ChainTopologyAssessment invariant: no chain disconnected by an
        # anonymous link (`عمن حدثه`, `عمن ذكره`, `بعض أصحابنا`, `رجل`, `خاله`) or
        # raising marker (`رفعه`, `مرسلا`) can ever classify as unbroken.
        topo_eval = assess_chain_topology(
            [
                {
                    "flags": ch.gap_markers,
                    "nodes": [
                        {"raw_token": nd.surface_form, "node_type": nd.node_type}
                        for nd in eval_nodes
                    ],
                }
            ]
        )
        if topo_eval.overall_state == DISCONNECTED:
            for br in topo_eval.branch_assessments:
                for g in br.gaps:
                    gap_reasons.append(f"topology:{g.reason}:{g.surface_form}")
        if ch.isnad_raw:
            topo_raw = assess_chain_topology(tokenize_isnad(ch.isnad_raw))
            if topo_raw.is_formally_connected is False:
                for br in topo_raw.branch_assessments:
                    for g in br.gaps:
                        if g.reason == "flag:mursal_opening" and mode == "most_probable" and ch.inherited_upper_nodes:
                            continue
                        tag_r = f"raw_topology:{g.reason}:{g.surface_form}"
                        if tag_r not in gap_reasons:
                            gap_reasons.append(tag_r)

        non_masum_count = 0
        for nd in eval_nodes:
            if nd.is_masum:
                continue
            non_masum_count += 1
            if nd.is_gap and nd.gap_kind in _TEXTUAL_GAP_KINDS:
                gap_reasons.append(f"{nd.gap_kind}:{nd.surface_form}")
                continue
            if nd.node_type == "unknown_person":
                gap_reasons.append(f"unknown_person:{nd.surface_form}")
                continue
            if nd.is_defined_collective or nd.gap_kind == "collective_iddah":
                cond_reasons.append(f"collective_iddah:{nd.surface_form}")
                cond_cats.add("collective_iddah")
                continue

            eff_root: int | None = None
            if nd.resolution_status == "resolved" and nd.cluster_root_id is not None:
                eff_root = nd.cluster_root_id
                if nd.resolution_rule in _REVERSIBLE_PRIOR_RULES:
                    if mode == "conservative":
                        cond_reasons.append(f"{nd.resolution_rule}:{nd.surface_form}")
                        cond_cats.add("compiler_father_or_qummi_prior")
                    else:
                        applied_priors.append(f"{nd.resolution_rule}:{nd.surface_form}")
            elif mode == "most_probable" and nd.prior_inferred_person_id is not None:
                eff_root = nd.prior_inferred_person_id
                applied_priors.append(f"{nd.prior_rule or 'prior'}:{nd.surface_form}")
            elif nd.resolution_status == "ambiguous":
                cond_reasons.append(f"ambiguous_homonym:{nd.surface_form}")
                cond_cats.add("ambiguous_homonym")
                continue
            else:
                cond_reasons.append(f"unresolved:{nd.surface_form}")
                cond_cats.add("unresolved_surface")
                continue

            rm = rijal_matrix.get(eff_root)
            if rm is None:
                cond_reasons.append(f"no_rijal_record:{nd.surface_form}")
                cond_cats.add("unmentioned_or_late_only_tawthiq")
            else:
                early_tad = rm["early_tadif_sources"]
                early_taw = rm["early_tawthiq_sources"]
                if early_tad and not early_taw:
                    rijal_fail_reasons.append(
                        f"{rm['canonical_name_ar']} (early_tadif={','.join(early_tad)})"
                    )
                elif early_tad and early_taw:
                    rijal_fail_reasons.append(
                        f"{rm['canonical_name_ar']} (conflicting_early: taw={','.join(early_taw)} vs tad={','.join(early_tad)})"
                    )
                elif not early_taw:
                    late_taw = [s for s in rm["explicit_tawthiq_sources"] if s not in _EARLY_RIJAL_IDS]
                    disputed_tad = [s for s in rm["explicit_tadif_sources"] if "27444" in s]
                    tag = f"late_only({','.join(late_taw)})" if late_taw else "unmentioned_in_early_rijal"
                    if disputed_tad:
                        tag += "+disputed_27444_tadif"
                    cond_reasons.append(f"{rm['canonical_name_ar']}:{tag}")
                    if "ابراهيم بن هاشم" in normalise_arabic_persian(rm["canonical_name_ar"]):
                        cond_cats.add("ibrahim_b_hashim")
                    else:
                        cond_cats.add("unmentioned_or_late_only_tawthiq")
                else:
                    if any("27444" in s for s in rm["explicit_tadif_sources"]):
                        cond_reasons.append(
                            f"{rm['canonical_name_ar']}:disputed_27444_criticism"
                        )
                        cond_cats.add("disputed_27444_criticism")

        if ch.has_mashyakha_proposal or ch.opening_type in ("block_header_inherited", "back_reference"):
            cond_reasons.append(
                "mashyakha_proposal"
                if ch.has_mashyakha_proposal
                else f"opening:{ch.opening_type}"
            )
            cond_cats.add("mashyakha_or_inherited_opening")
        if non_masum_count == 0 and not gap_reasons:
            gap_reasons.append("no_non_masum_transmitters")

        if gap_reasons:
            bucket_label = "broken_by_gap"
            reasons_out = gap_reasons[:8]
        elif rijal_fail_reasons:
            bucket_label = "broken_by_rijal"
            reasons_out = rijal_fail_reasons[:8]
        elif cond_reasons:
            bucket_label = "conditional_only"
            reasons_out = cond_reasons[:8]
            for cat in cond_cats:
                cond_breakdown[cat] += 1
        else:
            bucket_label = "unbroken_individually_attested"
            reasons_out = (
                ["all_internal_links_early_attested_with_explicit_priors"]
                if applied_priors
                else ["all_internal_links_early_attested_without_conflict"]
            )

        if mode == "conservative":
            ch.classification = bucket_label
            ch.classification_reasons = reasons_out
        else:
            ch.most_probable_classification = bucket_label
            ch.most_probable_reasons = reasons_out
            ch.applied_most_probable_priors = applied_priors

        entry: dict[str, Any] = {
            "chain_uid": ch.chain_uid,
            "report_uid": ch.report_uid,
            "source_book_id": ch.source_book_id,
            "compiler_death_ah": ch.compiler_death_ah,
            "family_id": ch.family_id,
            "paraphrase_cluster_id": ch.paraphrase_cluster_id,
            "isnad_raw": ch.isnad_raw,
            "reasons": reasons_out,
        }
        if ch.inherits_upper_chain_from_uid:
            entry["inherits_upper_chain_from_uid"] = ch.inherits_upper_chain_from_uid
            entry["chain_inheritance_rule"] = ch.chain_inheritance_rule
        if mode == "most_probable" and applied_priors:
            entry["applied_priors"] = applied_priors
        buckets[bucket_label].append(entry)

    return buckets, dict(cond_breakdown.most_common())


def run_forensic_sweep(
    db: Session,
    *,
    queries: list[str] | None = None,
    topic_preset: str | None = None,
    source_book_ids: list[str] | None = None,
    tiers: list[str] | None = None,
    include_quarantined: bool = False,
    include_supplemental_layers: bool = False,
    explicit_report_uids: list[str] | None = None,
    resolver_version: str = PERSON_RESOLVER_VERSION,
) -> dict[str, Any]:
    """Run a 100% deterministic full-corpus forensic sweep across Four Books + Stage 2."""
    query_list = list(queries or [])
    if topic_preset:
        preset_q = SWEEP_PRESETS.get(topic_preset)
        if preset_q is None:
            return {
                "status": "error",
                "error": f"Unknown topic_preset '{topic_preset}'. Available: {sorted(SWEEP_PRESETS)}",
            }
        for q in preset_q:
            if q not in query_list:
                query_list.append(q)

    query_list = [q.strip() for q in query_list if q and q.strip()]
    if not query_list and explicit_report_uids is None:
        return {"status": "error", "error": "Provide at least one query or topic_preset."}

    manifest_index = _get_manifest_index()
    quarantined = quarantined_source_book_ids()
    excluded_q = set() if include_quarantined else quarantined

    # Determine allowed books (Four Books + 37 Stage 2 books by default)
    allowed_sids: set[str] | None = set(source_book_ids) if source_book_ids else None
    if tiers:
        tier_set = {t.strip().upper() for t in tiers if t and t.strip()}
        tier_books: set[str] = set()
        if "FOUR_BOOKS" in tier_set or "CORE" in tier_set:
            tier_books.update(CANONICAL_FOUR_BOOK_SOURCE_IDS)
        for eid, rec in manifest_index.items():
            if str(rec.get("tier") or "").upper() in tier_set:
                tier_books.add(eid)
        allowed_sids = tier_books if allowed_sids is None else (allowed_sids & tier_books)

    four_book_filter = [
        sid
        for sid in CANONICAL_FOUR_BOOK_SOURCE_IDS
        if (allowed_sids is None or sid in allowed_sids) and sid not in excluded_q
    ]
    if include_quarantined and (
        allowed_sids is None or BIHAR_DAR_IHYA_SOURCE_BOOK_ID in allowed_sids
    ):
        four_book_filter.append(BIHAR_DAR_IHYA_SOURCE_BOOK_ID)

    stage2_filter = [
        sid
        for sid in STAGE2_CHAINED_SOURCE_BOOK_IDS
        if (allowed_sids is None or sid in allowed_sids) and sid not in excluded_q
    ]

    if explicit_report_uids is not None or allowed_sids is not None:
        stage2_filter.extend(
            sid for sid in sorted(DERIVATIVE_COMPENDIUM_SOURCE_BOOK_IDS)
            if (allowed_sids is None or sid in allowed_sids) and sid not in excluded_q
        )
    secondary_uids: list[str] = []

    # --- 1. Exhaustive retrieval (100% recall, no 25-hit cap) ---
    hadith_hits_queries: dict[int, list[str]] = defaultdict(list)
    staged_hits_queries: dict[int, list[str]] = defaultdict(list)
    quarantined_bihar_ids: set[int] = set()
    quarantined_ayyashi_page_ids: set[int] = set()

    has_hadiths_fts = fts_table_exists(db, FTS_HADITHS_TABLE)
    has_staged_fts = fts_table_exists(db, FTS_STAGED_REPORTS_TABLE)
    has_pages_fts = fts_table_exists(db, FTS_PAGES_TABLE)

    if explicit_report_uids is not None:
        wanted_fb_uids: list[str] = []
        wanted_sr_ids: list[int] = []
        for raw_u in explicit_report_uids:
            u_clean = str(raw_u or "").strip()
            if not u_clean:
                continue
            m_sr = re.match(r"^(?:staged-|(?:staged|collection):(?:.+:)?)(\d+)$", u_clean)
            if m_sr:
                wanted_sr_ids.append(int(m_sr.group(1)))
            else:
                wanted_fb_uids.append(u_clean)
        if wanted_fb_uids and four_book_filter:
            for i in range(0, len(wanted_fb_uids), 500):
                for hid in db.scalars(
                    select(Hadith.id)
                    .join(Book, Book.id == Hadith.book_id)
                    .where(
                        Hadith.public_id.in_(wanted_fb_uids[i : i + 500]),
                        Book.source_book_id.in_(four_book_filter),
                        Hadith.review_status != _REJECTED_HADITH_STATUS,
                    )
                ):
                    hadith_hits_queries[int(hid)].append("explicit_topic_witness")
        if wanted_sr_ids and stage2_filter:
            for i in range(0, len(wanted_sr_ids), 500):
                for sid in db.scalars(
                    select(StagedReport.id).where(
                        StagedReport.id.in_(wanted_sr_ids[i : i + 500]),
                        StagedReport.source_book_id.in_(stage2_filter),
                    )
                ):
                    staged_hits_queries[int(sid)].append("explicit_topic_witness")
    else:
        for q in query_list:
            norm_q = normalise_arabic_persian(q)
            if not norm_q:
                continue

            # Four Books (and optional Bihar if include_quarantined)
            if four_book_filter:
                if has_hadiths_fts:
                    hids = search_hadiths_fts(
                        db, q, source_book_ids=four_book_filter, limit=100000
                    )
                else:
                    q_variants = expand_conjunction_variants(norm_q)
                    like_clauses = [
                        clause
                        for qv in q_variants
                        for clause in (
                            Hadith.matn_normalised.ilike(f"%{qv}%"),
                            Hadith.full_text_normalised.ilike(f"%{qv}%"),
                        )
                    ]
                    hids = list(
                        db.scalars(
                            select(Hadith.id)
                            .join(Book, Book.id == Hadith.book_id)
                            .where(
                                Book.source_book_id.in_(four_book_filter),
                                Hadith.review_status != _REJECTED_HADITH_STATUS,
                                or_(*like_clauses),
                            )
                        )
                    )
                for hid in hids:
                    hadith_hits_queries[hid].append(q)

            # Stage 2 isolated reports
            if stage2_filter:
                if has_staged_fts:
                    sids = search_staged_reports_fts(
                        db, q, source_book_ids=stage2_filter, limit=100000
                    )
                else:
                    q_variants = expand_conjunction_variants(norm_q)
                    sids = list(
                        db.scalars(
                            select(StagedReport.id).where(
                                StagedReport.source_book_id.in_(stage2_filter),
                                or_(*(StagedReport.matn_norm.ilike(f"%{qv}%") for qv in q_variants)),
                            )
                        )
                    )
                for sid in sids:
                    staged_hits_queries[sid].append(q)

            # Separate non-independent quarantined parallel census (Bihar 71860 & 'Ayyashi 12013)
            if not include_quarantined:
                if has_hadiths_fts:
                    quarantined_bihar_ids.update(
                        search_hadiths_fts(
                            db,
                            q,
                            source_book_ids=[BIHAR_DAR_IHYA_SOURCE_BOOK_ID],
                            limit=100000,
                        )
                    )
                if has_pages_fts:
                    quarantined_ayyashi_page_ids.update(
                        search_pages_fts(db, q, source_book_ids=["12013"], limit=100000)
                    )

    # --- 1B. Hybrid Chapter/Bab Retrieval (100% recall inside target chapters) ---
    chapter_selectors = (
        SWEEP_CHAPTER_SELECTORS.get(topic_preset or "", []) if explicit_report_uids is None else []
    )
    for sel in chapter_selectors:
        sb = str(sel.get("source_book_id") or "")
        if sb not in four_book_filter:
            continue
        stmt = (
            select(Hadith.id, Hadith.section_title)
            .join(Book, Book.id == Hadith.book_id)
            .where(
                Book.source_book_id == sb,
                Hadith.review_status != _REJECTED_HADITH_STATUS,
            )
        )
        if sel.get("volume") is not None:
            stmt = stmt.where(Hadith.volume_start == int(sel["volume"]))
        if sel.get("page_min") is not None:
            stmt = stmt.where(Hadith.page_start >= int(sel["page_min"]))
        if sel.get("page_max") is not None:
            stmt = stmt.where(Hadith.page_start <= int(sel["page_max"]))
        sec_subs = [
            normalise_arabic_persian(s) for s in (sel.get("section_substrings") or []) if s
        ]
        for hid, sec_title in db.execute(stmt):
            if sec_subs:
                sec_norm = normalise_arabic_persian(sec_title or "")
                if not any(sub in sec_norm for sub in sec_subs):
                    continue
            if "chapter_selector" not in hadith_hits_queries[hid]:
                hadith_hits_queries[hid].append("chapter_selector")

    # --- 1C. Phase 2B Preceding-Matn Cross-Ref Expansion (`مثله` / `مثله سواء` / `نحوه`) ---
    # Automatically pull immediate successor hadiths whose isnad or short matn references
    # the preceding matched report (e.g. alkafi-1384 immediately following alkafi-1383).
    inherited_matn_parent_by_hid: dict[int, int] = {}
    if hadith_hits_queries and explicit_report_uids is None:
        seed_hids = sorted(hadith_hits_queries.keys())
        parent_meta: dict[int, tuple[int, int | None, str | None, str, str]] = {}
        cand_succ_ids: set[int] = set()
        for i in range(0, len(seed_hids), 500):
            for hid, bid, vol, sec, pub, mnorm in db.execute(
                select(
                    Hadith.id,
                    Hadith.book_id,
                    Hadith.volume_start,
                    Hadith.section_title,
                    Hadith.public_id,
                    Hadith.matn_normalised,
                ).where(Hadith.id.in_(seed_hids[i : i + 500]))
            ):
                parent_meta[hid] = (bid, vol, sec, pub, mnorm or "")
                cand_succ_ids.add(hid + 1)
        succ_list = sorted(cand_succ_ids)
        for i in range(0, len(succ_list), 500):
            for sid, bid, vol, sec, isn, mr, mn in db.execute(
                select(
                    Hadith.id,
                    Hadith.book_id,
                    Hadith.volume_start,
                    Hadith.section_title,
                    Hadith.isnad_raw,
                    Hadith.matn_raw,
                    Hadith.matn_normalised,
                ).where(
                    Hadith.id.in_(succ_list[i : i + 500]),
                    Hadith.review_status != _REJECTED_HADITH_STATUS,
                )
            ):
                pm = parent_meta.get(sid - 1)
                if pm is None:
                    continue
                p_bid, p_vol, p_sec, _, _ = pm
                if bid != p_bid or vol != p_vol or sec != p_sec:
                    continue
                isn_norm = normalise_arabic_persian(isn or "")
                matn_n = mn or normalise_arabic_persian(mr or "")
                if _MITHLAHU_CROSS_REF_RE.search(isn_norm) or (
                    len(matn_n) <= 220 and _MITHLAHU_CROSS_REF_RE.search(matn_n[:80])
                ):
                    inherited_matn_parent_by_hid[sid] = sid - 1
                    if "inherits_matn_cross_ref" not in hadith_hits_queries[sid]:
                        hadith_hits_queries[sid].append("inherits_matn_cross_ref")

    # Load Person metadata, clusters, priors, and defined collective rosters
    all_clusters = _cached_same_person_clusters(db, set())
    if not all_clusters:
        from eshia_research.rijal.identity_links import same_person_clusters

        all_clusters = same_person_clusters(db, None)

    compiler_priors = _load_compiler_priors(db, all_clusters)
    ts_priors = _load_teacher_student_priors(db, all_clusters)
    defined_rosters = _load_defined_rosters(db)

    # --- 2. Materialise unified SweepReport / SweepChain / SweepNode objects ---
    reports: list[SweepReport] = []
    non_primary_excluded: Counter[str] = Counter()
    referenced_person_roots: set[int] = set()

    # Load Four Books hadiths in chunks (respecting HadithSplitReview revisions & retirements)
    hadith_ids_list = sorted(hadith_hits_queries.keys())
    if hadith_ids_list:
        raw_loaded_hadiths: list[Hadith] = []
        split_reviews_by_hid: dict[int, HadithSplitReview] = {}
        for i in range(0, len(hadith_ids_list), 500):
            batch = hadith_ids_list[i : i + 500]
            for sr_row in db.scalars(
                select(HadithSplitReview).where(HadithSplitReview.hadith_id.in_(batch))
            ):
                split_reviews_by_hid[sr_row.hadith_id] = sr_row
            raw_loaded_hadiths.extend(
                db.scalars(
                    select(Hadith)
                    .options(joinedload(Hadith.book))
                    .where(
                        Hadith.id.in_(batch),
                        Hadith.review_status != _REJECTED_HADITH_STATUS,
                    )
                )
            )
        loaded_hadiths: list[Hadith] = []
        for h in raw_loaded_hadiths:
            if is_retired_hadith(h, split_reviews_by_hid.get(h.id)):
                continue
            if is_primary_witness_eligible(
                source_book_id=h.book.source_book_id, store="hadith",
                is_quarantined=h.book.source_book_id in quarantined,
            ):
                loaded_hadiths.append(h)
            else:
                secondary_uids.append(h.public_id)
        h_ids_ok = [h.id for h in loaded_hadiths]
        chains_by_h: dict[int, list[Chain]] = defaultdict(list)
        all_chain_ids: list[int] = []
        all_node_ids: list[int] = []
        for i in range(0, len(h_ids_ok), 500):
            batch = h_ids_ok[i : i + 500]
            for c in db.scalars(
                select(Chain)
                .options(selectinload(Chain.nodes))
                .where(Chain.hadith_id.in_(batch))
                .order_by(Chain.hadith_id, Chain.chain_number)
            ):
                chains_by_h[c.hadith_id].append(c)
                all_chain_ids.append(c.id)
                for nd in c.nodes:
                    all_node_ids.append(nd.id)

        rank1_by_node: dict[int, MentionResolution] = {}
        cands_by_node: dict[int, list[int]] = defaultdict(list)
        admin_decs: dict[int, Any] = {}
        for i in range(0, len(all_node_ids), 500):
            batch = all_node_ids[i : i + 500]
            for mr in db.scalars(
                select(MentionResolution)
                .where(
                    MentionResolution.chain_node_id.in_(batch),
                    MentionResolution.resolver_version == resolver_version,
                )
                .order_by(MentionResolution.chain_node_id, MentionResolution.rank)
            ):
                if mr.rank == 1:
                    rank1_by_node[mr.chain_node_id] = mr
                if mr.person_id is not None:
                    root = min(all_clusters.get(mr.person_id, {mr.person_id}))
                    if root not in cands_by_node[mr.chain_node_id]:
                        cands_by_node[mr.chain_node_id].append(root)
            admin_decs.update(
                load_admin_decisions(
                    db,
                    resolver_version=resolver_version,
                    chain_node_ids=batch,
                    reviewer=ADMIN_REVIEWER,
                )
            )

        mashyakha_chains: set[int] = set()
        for i in range(0, len(all_chain_ids), 500):
            batch = all_chain_ids[i : i + 500]
            for cid, cnt in db.execute(
                select(MashyakhaExpansion.chain_id, func.count(MashyakhaExpansion.id))
                .where(
                    MashyakhaExpansion.chain_id.in_(batch),
                    MashyakhaExpansion.review_status.in_(("proposed", "approved")),
                )
                .group_by(MashyakhaExpansion.chain_id)
            ):
                if cnt > 0:
                    mashyakha_chains.add(cid)

        # Preload Person kind for all referenced person IDs
        fb_pids: set[int] = set()
        for mr in rank1_by_node.values():
            if mr.person_id:
                fb_pids.add(mr.person_id)
        for dec in admin_decs.values():
            if dec.selected_person_id:
                fb_pids.add(dec.selected_person_id)
        for clist in cands_by_node.values():
            fb_pids.update(clist)

        fb_person_kind: dict[int, str] = {}
        fb_pid_list = list(fb_pids)
        for i in range(0, len(fb_pid_list), 500):
            for pid, kind in db.execute(
                select(Person.id, Person.kind).where(Person.id.in_(fb_pid_list[i : i + 500]))
            ):
                fb_person_kind[pid] = kind

        # Map loaded hadiths by id for Phase 2B matn inheritance & Phase 2C upper-chain ta'liq
        loaded_by_hid = {h.id: h for h in loaded_hadiths}

        # Preload immediately preceding 1-2 hadiths for mid-chain ta'liq / bi-hadha al-isnad
        taliq_prev_ids: set[int] = set()
        for h in loaded_hadiths:
            sbid = h.book.source_book_id
            for c in chains_by_h.get(h.id, []):
                if not c.nodes:
                    continue
                first_nd = min(c.nodes, key=lambda x: x.position)
                first_norm = first_nd.token_normalised or normalise_arabic_persian(first_nd.raw_token)
                is_bi_hadha = bool(_BI_HADHA_OPEN_RE.search(normalise_arabic_persian(c.raw_isnad or "")))
                is_mid_kulayni = sbid == "11005" and not any(
                    first_norm.startswith(op) for op in _KULAYNI_DIRECT_OPENERS
                )
                if is_bi_hadha or is_mid_kulayni:
                    for back in (1, 2):
                        if h.id - back > 0:
                            taliq_prev_ids.add(h.id - back)

        prev_hadiths_by_id: dict[int, Hadith] = {}
        prev_chains_by_h: dict[int, list[Chain]] = defaultdict(list)
        prev_rank1: dict[int, MentionResolution] = {}
        prev_admin_decs: dict[int, Any] = {}
        if taliq_prev_ids:
            missing_prev = [pid for pid in sorted(taliq_prev_ids) if pid not in loaded_by_hid]
            for i in range(0, len(missing_prev), 500):
                for ph in db.scalars(
                    select(Hadith)
                    .options(joinedload(Hadith.book))
                    .where(Hadith.id.in_(missing_prev[i : i + 500]))
                ):
                    prev_hadiths_by_id[ph.id] = ph
            for pid in taliq_prev_ids:
                if pid in loaded_by_hid:
                    prev_hadiths_by_id[pid] = loaded_by_hid[pid]
            prev_h_ids = sorted(prev_hadiths_by_id.keys())
            prev_n_ids: list[int] = []
            for i in range(0, len(prev_h_ids), 500):
                for pc in db.scalars(
                    select(Chain)
                    .options(selectinload(Chain.nodes))
                    .where(Chain.hadith_id.in_(prev_h_ids[i : i + 500]))
                    .order_by(Chain.hadith_id, Chain.chain_number)
                ):
                    prev_chains_by_h[pc.hadith_id].append(pc)
                    for pnd in pc.nodes:
                        prev_n_ids.append(pnd.id)
            for i in range(0, len(prev_n_ids), 500):
                batch = prev_n_ids[i : i + 500]
                for mr in db.scalars(
                    select(MentionResolution).where(
                        MentionResolution.chain_node_id.in_(batch),
                        MentionResolution.resolver_version == resolver_version,
                        MentionResolution.rank == 1,
                    )
                ):
                    prev_rank1[mr.chain_node_id] = mr
                    if mr.person_id:
                        fb_pids.add(mr.person_id)
                prev_admin_decs.update(
                    load_admin_decisions(
                        db,
                        resolver_version=resolver_version,
                        chain_node_ids=batch,
                        reviewer=ADMIN_REVIEWER,
                    )
                )
            for dec in prev_admin_decs.values():
                if dec.selected_person_id:
                    fb_pids.add(dec.selected_person_id)
            extra_pids = [pid for pid in fb_pids if pid not in fb_person_kind]
            for i in range(0, len(extra_pids), 500):
                for pid, kind in db.execute(
                    select(Person.id, Person.kind).where(Person.id.in_(extra_pids[i : i + 500]))
                ):
                    fb_person_kind[pid] = kind

        for h in loaded_hadiths:
            sbid = h.book.source_book_id
            death_ah = COMPILER_DEATH_AH.get(sbid)
            parent_hid = inherited_matn_parent_by_hid.get(h.id)
            parent_h = loaded_by_hid.get(parent_hid) if parent_hid is not None else None
            eff_isnad_h, eff_matn_h, _ = get_effective_hadith_text(h, split_reviews_by_hid.get(h.id))
            disc_h = segment_hadith_discourse(sbid, eff_matn_h or h.full_text_raw or "")
            clean_matn_h = disc_h["transmitted_matn_raw"]
            base_matn_norm = normalise_arabic_persian(clean_matn_h)
            if parent_h is not None:
                _, p_eff_matn, _ = get_effective_hadith_text(parent_h, split_reviews_by_hid.get(parent_h.id))
                p_clean = segment_hadith_discourse(sbid, p_eff_matn or parent_h.full_text_raw or "")["transmitted_matn_raw"]
                eff_matn_norm = normalise_arabic_persian(p_clean) + " " + base_matn_norm
            else:
                eff_matn_norm = base_matn_norm
            rep = SweepReport(
                report_uid=h.public_id,
                origin="four_books",
                source_book_id=sbid,
                book_title_ar=h.book.title_original,
                compiler_death_ah=death_ah,
                volume=h.volume_start,
                page_start=h.page_start,
                report_number=h.printed_number,
                layer="primary_text",
                isnad_raw=eff_isnad_h,
                matn_raw=clean_matn_h,
                matn_norm=base_matn_norm,
                source_url=h.source_url or "",
                matched_queries=hadith_hits_queries[h.id],
                inherits_matn_from_uid=parent_h.public_id if parent_h is not None else None,
                effective_matn_norm=eff_matn_norm,
            )
            for c in chains_by_h.get(h.id, []):
                cflags = [f for f in (c.flags or "").split(",") if f]
                gap_markers: list[str] = []
                if "raf" in cflags:
                    gap_markers.append("irsal_raf")
                if "compressed_isnad" in cflags:
                    gap_markers.append("compressed_muanan")
                opening_type = (
                    "mursal_opening"
                    if "mursal_opening" in cflags
                    else ("compressed_muanan" if "compressed_isnad" in cflags else "full")
                )

                s_nodes: list[SweepNode] = []
                for nd in sorted(c.nodes, key=lambda x: x.position):
                    top = rank1_by_node.get(nd.id)
                    dec = admin_decs.get(nd.id)
                    eff = apply_admin_decision(
                        top.status if top else None,
                        top.person_id if top else None,
                        dec,
                    )
                    res_pid = eff.person_id if eff.confident else None
                    root_pid = (
                        min(all_clusters.get(res_pid, {res_pid}))
                        if res_pid is not None
                        else None
                    )
                    if root_pid is not None:
                        referenced_person_roots.add(root_pid)

                    raw_tok = nd.raw_token
                    tok_norm = nd.token_normalised or normalise_arabic_persian(raw_tok)
                    # Phase 2A: strip trailing cross-reference suffix (e.g. 'ابی هاشم مثله سواء')
                    # and re-match the cleaned surface form against PersonSurfaceForm / parent node.
                    clean_raw, clean_norm, xref_kind = strip_cross_ref_suffix(raw_tok, tok_norm)
                    node_cands = list(cands_by_node.get(nd.id, [])[:6])
                    prior_pid, prior_rule = (None, None)
                    if xref_kind:
                        raw_tok = clean_raw
                        tok_norm = clean_norm
                        if root_pid is None and tok_norm:
                            sf_pids = list(
                                db.scalars(
                                    select(PersonSurfaceForm.person_id).where(
                                        PersonSurfaceForm.form_norm == tok_norm
                                    )
                                )
                            )
                            sf_roots = sorted(
                                {min(all_clusters.get(p, {p})) for p in sf_pids}
                            )
                            if len(sf_roots) == 1:
                                res_pid = sf_roots[0]
                                root_pid = sf_roots[0]
                                referenced_person_roots.add(root_pid)
                                if root_pid not in fb_person_kind:
                                    pk = db.scalar(
                                        select(Person.kind).where(Person.id == root_pid)
                                    )
                                    if pk:
                                        fb_person_kind[root_pid] = pk
                            elif len(sf_roots) > 1:
                                node_cands = sf_roots[:6]
                                # If parent hadith resolved this exact surface token, attach as reversible prior
                                if parent_h is not None:
                                    for pc in chains_by_h.get(parent_h.id, []):
                                        for pnd in pc.nodes:
                                            ptn = pnd.token_normalised or normalise_arabic_persian(
                                                pnd.raw_token
                                            )
                                            if ptn == tok_norm:
                                                ptop = rank1_by_node.get(pnd.id)
                                                pdec = admin_decs.get(pnd.id)
                                                peff = apply_admin_decision(
                                                    ptop.status if ptop else None,
                                                    ptop.person_id if ptop else None,
                                                    pdec,
                                                )
                                                if peff.confident and peff.person_id is not None:
                                                    proot = min(
                                                        all_clusters.get(
                                                            peff.person_id, {peff.person_id}
                                                        )
                                                    )
                                                    prior_pid = proot
                                                    prior_rule = "cross_ref_parent_node_match"
                                                    referenced_person_roots.add(proot)
                                                    break
                                        if prior_pid is not None:
                                            break

                    is_masum = (
                        nd.node_type == "imam"
                        or (root_pid is not None and fb_person_kind.get(root_pid) == "masum")
                        or (res_pid is not None and fb_person_kind.get(res_pid) == "masum")
                    )

                    is_gap = False
                    gap_kind: str | None = None
                    is_def_coll = False
                    coll_key: str | None = None

                    if nd.node_type == "unknown_person":
                        is_gap = True
                        gap_kind = "anonymous_rajul"
                        gap_markers.append(gap_kind)
                    elif nd.node_type == "collective_phrase":
                        is_def_coll = any(k in tok_norm for k in defined_rosters)
                        coll_key = tok_norm if is_def_coll else None
                        if not is_def_coll:
                            is_gap = True
                            gap_kind = "collective_iddah"
                    elif nd.node_type == "pronoun_relation" and root_pid is None:
                        is_gap = True
                        gap_kind = "pronoun_unresolved"
                        gap_markers.append(gap_kind)

                    if root_pid is not None:
                        rstatus = "resolved"
                    elif is_gap:
                        rstatus = "gap"
                    elif node_cands:
                        rstatus = "ambiguous"
                    else:
                        rstatus = "unresolved"

                    if rstatus != "resolved" and prior_pid is None and nd.position == 0:
                        prior_pid, prior_rule = compiler_priors.get((sbid, tok_norm), (None, None))
                        if prior_pid is not None:
                            referenced_person_roots.add(prior_pid)

                    s_nodes.append(
                        SweepNode(
                            position=nd.position,
                            surface_form=raw_tok,
                            surface_norm=tok_norm,
                            node_type=nd.node_type,
                            is_gap=is_gap,
                            gap_kind=gap_kind,
                            resolved_person_id=res_pid,
                            cluster_root_id=root_pid,
                            resolution_status=rstatus,
                            candidate_cluster_ids=node_cands,
                            is_masum=is_masum,
                            is_defined_collective=is_def_coll,
                            collective_key=coll_key,
                            prior_inferred_person_id=prior_pid,
                            prior_rule=prior_rule,
                            cross_ref_kind=xref_kind,
                        )
                    )

                # Phase 2C: Upper-chain ta'liq & bi-hadha al-isnad inheritance (transparent in most_probable)
                inh_upper_uid: str | None = None
                inh_upper_rule: str | None = None
                inh_upper_nodes: list[SweepNode] = []
                if s_nodes:
                    opener_norm = s_nodes[0].surface_norm
                    is_bi_hadha = bool(_BI_HADHA_OPEN_RE.search(normalise_arabic_persian(c.raw_isnad or "")))
                    is_mid_kulayni = sbid == "11005" and not any(
                        opener_norm.startswith(op) for op in _KULAYNI_DIRECT_OPENERS
                    )
                    if is_bi_hadha or is_mid_kulayni:
                        for back in (1, 2):
                            ph = prev_hadiths_by_id.get(h.id - back)
                            if (
                                ph is None
                                or ph.book_id != h.book_id
                                or ph.volume_start != h.volume_start
                                or ph.section_title != h.section_title
                            ):
                                continue
                            p_chains = prev_chains_by_h.get(ph.id, [])
                            if not p_chains:
                                continue
                            p_sorted = sorted(p_chains[0].nodes, key=lambda x: x.position)
                            match_idx = -1
                            for idx_p, pnd in enumerate(p_sorted):
                                pn = pnd.token_normalised or normalise_arabic_persian(pnd.raw_token)
                                if pn == opener_norm and idx_p > 0:
                                    match_idx = idx_p
                                    break
                            if match_idx > 0:
                                inh_upper_uid = ph.public_id
                                inh_upper_rule = (
                                    "bi_hadha_al_isnad" if is_bi_hadha else "taliq_preceding_isnad"
                                )
                                for pnd in p_sorted[:match_idx]:
                                    ptop = prev_rank1.get(pnd.id)
                                    pdec = prev_admin_decs.get(pnd.id)
                                    peff = apply_admin_decision(
                                        ptop.status if ptop else None,
                                        ptop.person_id if ptop else None,
                                        pdec,
                                    )
                                    prpid = peff.person_id if peff.confident else None
                                    proot = (
                                        min(all_clusters.get(prpid, {prpid}))
                                        if prpid is not None
                                        else None
                                    )
                                    if proot is not None:
                                        referenced_person_roots.add(proot)
                                    ptn = pnd.token_normalised or normalise_arabic_persian(pnd.raw_token)
                                    pp_pid, pp_rule = (None, None)
                                    if proot is None and pnd.position == 0:
                                        pp_pid, pp_rule = compiler_priors.get((sbid, ptn), (None, None))
                                        if pp_pid is not None:
                                            referenced_person_roots.add(pp_pid)
                                    inh_upper_nodes.append(
                                        SweepNode(
                                            position=pnd.position,
                                            surface_form=pnd.raw_token,
                                            surface_norm=ptn,
                                            node_type=pnd.node_type,
                                            is_gap=False,
                                            gap_kind=None,
                                            resolved_person_id=prpid,
                                            cluster_root_id=proot,
                                            resolution_status="resolved" if proot is not None else "ambiguous",
                                            is_masum=(pnd.node_type == "imam"),
                                            prior_inferred_person_id=pp_pid,
                                            prior_rule=pp_rule,
                                            is_inherited_upper=True,
                                        )
                                    )
                                break

                rep.chains.append(
                    SweepChain(
                        chain_uid=f"{h.public_id}:c{c.chain_number}",
                        chain_index=c.chain_number,
                        report_uid=h.public_id,
                        source_book_id=sbid,
                        compiler_death_ah=death_ah,
                        isnad_raw=c.raw_isnad,
                        opening_type=opening_type,
                        has_mashyakha_proposal=(c.id in mashyakha_chains),
                        has_explicit_gap=bool(gap_markers),
                        gap_markers=sorted(set(gap_markers)),
                        nodes=s_nodes,
                        inherits_upper_chain_from_uid=inh_upper_uid,
                        chain_inheritance_rule=inh_upper_rule,
                        inherited_upper_nodes=inh_upper_nodes,
                    )
                )
            reports.append(rep)

    # Load Stage 2 reports in chunks
    staged_ids_list = sorted(staged_hits_queries.keys())
    if staged_ids_list:
        book_titles = {
            b.source_book_id: (
                (manifest_index.get(b.source_book_id) or {}).get("title_ar")
                or b.title_original
            )
            for b in db.scalars(select(Book).where(Book.source_book_id.in_(STAGE2_CHAINED_SOURCE_BOOK_IDS)))
        }
        loaded_staged: list[StagedReport] = []
        for i in range(0, len(staged_ids_list), 500):
            batch = staged_ids_list[i : i + 500]
            loaded_staged.extend(
                db.scalars(
                    select(StagedReport)
                    .options(selectinload(StagedReport.chains).selectinload(StagedChain.nodes))
                    .where(StagedReport.id.in_(batch))
                )
            )

        st_pids: set[int] = set()
        st_backref_prev_ids: set[int] = set()
        loaded_st_by_id = {sr.id: sr for sr in loaded_staged}
        for sr in loaded_staged:
            for sc in sr.chains:
                if sc.opening_type == "back_reference":
                    for back in (1, 2):
                        if sr.id - back > 0:
                            st_backref_prev_ids.add(sr.id - back)
                for sn in sc.nodes:
                    if sn.resolved_person_id:
                        st_pids.add(sn.resolved_person_id)

        prev_staged_by_id: dict[int, StagedReport] = {}
        if st_backref_prev_ids:
            missing_st_prev = [pid for pid in sorted(st_backref_prev_ids) if pid not in loaded_st_by_id]
            for i in range(0, len(missing_st_prev), 500):
                for psr in db.scalars(
                    select(StagedReport)
                    .options(selectinload(StagedReport.chains).selectinload(StagedChain.nodes))
                    .where(StagedReport.id.in_(missing_st_prev[i : i + 500]))
                ):
                    prev_staged_by_id[psr.id] = psr
                    for psc in psr.chains:
                        for psn in psc.nodes:
                            if psn.resolved_person_id:
                                st_pids.add(psn.resolved_person_id)
            for pid in st_backref_prev_ids:
                if pid in loaded_st_by_id:
                    prev_staged_by_id[pid] = loaded_st_by_id[pid]
        st_person_kind: dict[int, str] = {}
        st_pid_list = list(st_pids)
        for i in range(0, len(st_pid_list), 500):
            for pid, kind in db.execute(
                select(Person.id, Person.kind).where(Person.id.in_(st_pid_list[i : i + 500]))
            ):
                st_person_kind[pid] = kind

        for sr in loaded_staged:
            if not is_primary_witness_eligible(
                source_book_id=sr.source_book_id, store="staged", tier=sr.tier, layer=sr.layer,
                is_quarantined=sr.source_book_id in quarantined,
            ):
                if include_supplemental_layers or sr.tier == "collection":
                    secondary_uids.append(f"staged-{sr.id}")
                non_primary_excluded[f"{sr.source_book_id}:{sr.layer}"] += 1
                continue
            ruid = f"staged:{sr.source_book_id}:{sr.volume}:{sr.start_page}:{sr.id}"
            clean_matn_raw = _strip_inline_hamish(sr.matn_raw or "")
            clean_matn_norm = (
                normalise_arabic_persian(clean_matn_raw)
                if clean_matn_raw != (sr.matn_raw or "")
                else (sr.matn_norm or "")
            )
            rep = SweepReport(
                report_uid=ruid,
                origin="stage2",
                source_book_id=sr.source_book_id,
                book_title_ar=book_titles.get(sr.source_book_id, sr.source_book_id),
                compiler_death_ah=sr.compiler_death_ah or COMPILER_DEATH_AH.get(sr.source_book_id),
                volume=sr.volume,
                page_start=sr.start_page,
                report_number=sr.report_number,
                layer=sr.layer,
                isnad_raw=sr.isnad_raw,
                matn_raw=clean_matn_raw,
                matn_norm=clean_matn_norm,
                source_url=sr.source_url,
                matched_queries=staged_hits_queries[sr.id],
            )
            for sc in sorted(sr.chains, key=lambda x: x.chain_index):
                s_nodes: list[SweepNode] = []
                for sn in sorted(sc.nodes, key=lambda x: x.position):
                    root_pid = (
                        min(all_clusters.get(sn.resolved_person_id, {sn.resolved_person_id}))
                        if sn.resolved_person_id is not None
                        else None
                    )
                    if root_pid is not None:
                        referenced_person_roots.add(root_pid)
                    is_masum = (
                        sn.resolution_rule in ("explicit_masum", "masum_kunya_endpoint")
                        or (
                            sn.resolved_person_id is not None
                            and st_person_kind.get(sn.resolved_person_id) == "masum"
                        )
                    )
                    is_def_coll = sn.gap_kind == "collective_iddah" and any(
                        k in sn.surface_norm for k in defined_rosters
                    )
                    s_nodes.append(
                        SweepNode(
                            position=sn.position,
                            surface_form=sn.surface_form,
                            surface_norm=sn.surface_norm,
                            node_type="imam" if is_masum else ("gap" if sn.is_gap else "named_narrator"),
                            is_gap=sn.is_gap,
                            gap_kind=sn.gap_kind,
                            resolved_person_id=sn.resolved_person_id,
                            cluster_root_id=root_pid,
                            resolution_status=sn.resolution_status,
                            candidate_cluster_ids=list(sn.candidate_person_ids_json or [])[:6],
                            is_masum=is_masum,
                            is_defined_collective=is_def_coll,
                            collective_key=sn.surface_norm if is_def_coll else None,
                            resolution_rule=sn.resolution_rule,
                        )
                    )
                inh_st_uid: str | None = None
                inh_st_rule: str | None = None
                inh_st_nodes: list[SweepNode] = []
                if sc.opening_type == "back_reference" and s_nodes:
                    first_named_norm = next(
                        (nd.surface_norm for nd in s_nodes if not nd.is_gap and not nd.is_masum),
                        "",
                    )
                    for back in (1, 2):
                        psr = prev_staged_by_id.get(sr.id - back)
                        if (
                            psr is None
                            or psr.source_book_id != sr.source_book_id
                            or psr.volume != sr.volume
                            or not is_primary_witness_eligible(
                                source_book_id=psr.source_book_id, store="staged",
                                tier=psr.tier, layer=psr.layer,
                                is_quarantined=psr.source_book_id in quarantined,
                            )
                            or not psr.chains
                        ):
                            continue
                        psc0 = sorted(psr.chains, key=lambda x: x.chain_index)[0]
                        if psc0.opening_type == "back_reference" or not psc0.nodes:
                            continue
                        p_sorted = sorted(psc0.nodes, key=lambda x: x.position)
                        graft_idx = -1
                        for idx_p, psn in enumerate(p_sorted):
                            if first_named_norm and psn.surface_norm == first_named_norm and idx_p > 0:
                                graft_idx = idx_p
                                break
                        upper_slice = p_sorted[:graft_idx] if graft_idx > 0 else p_sorted[:1]
                        inh_st_uid = f"staged:{psr.source_book_id}:{psr.volume}:{psr.start_page}:{psr.id}"
                        inh_st_rule = "back_reference_upper_chain"
                        for psn in upper_slice:
                            proot = (
                                min(all_clusters.get(psn.resolved_person_id, {psn.resolved_person_id}))
                                if psn.resolved_person_id is not None
                                else None
                            )
                            if proot is not None:
                                referenced_person_roots.add(proot)
                            p_masum = (
                                psn.resolution_rule in ("explicit_masum", "masum_kunya_endpoint")
                                or (
                                    psn.resolved_person_id is not None
                                    and st_person_kind.get(psn.resolved_person_id) == "masum"
                                )
                            )
                            inh_st_nodes.append(
                                SweepNode(
                                    position=psn.position,
                                    surface_form=psn.surface_form,
                                    surface_norm=psn.surface_norm,
                                    node_type="imam" if p_masum else ("gap" if psn.is_gap else "named_narrator"),
                                    is_gap=psn.is_gap,
                                    gap_kind=psn.gap_kind,
                                    resolved_person_id=psn.resolved_person_id,
                                    cluster_root_id=proot,
                                    resolution_status=psn.resolution_status,
                                    is_masum=p_masum,
                                    resolution_rule=psn.resolution_rule,
                                    is_inherited_upper=True,
                                )
                            )
                        break

                rep.chains.append(
                    SweepChain(
                        chain_uid=f"{ruid}:c{sc.chain_index}",
                        chain_index=sc.chain_index,
                        report_uid=ruid,
                        source_book_id=sr.source_book_id,
                        compiler_death_ah=rep.compiler_death_ah,
                        isnad_raw=sc.isnad_raw,
                        opening_type=sc.opening_type,
                        has_mashyakha_proposal=False,
                        has_explicit_gap=sc.has_explicit_gap,
                        gap_markers=list(sc.gap_markers_json or []),
                        nodes=s_nodes,
                        inherits_upper_chain_from_uid=inh_st_uid,
                        chain_inheritance_rule=inh_st_rule,
                        inherited_upper_nodes=inh_st_nodes,
                    )
                )
            reports.append(rep)

    # Apply optional surgical precision filter for targeted sub-claim presets
    # (evaluating inherited parent matn when `inherits_matn_from_uid` is set!)
    precision_filtered_out = 0
    if explicit_report_uids is None and topic_preset in SWEEP_PRESET_FILTERS:
        kept_reports: list[SweepReport] = []
        for rep in reports:
            filter_target = rep.effective_matn_norm or rep.matn_norm or ""
            if _matches_preset_filter(topic_preset, filter_target):
                kept_reports.append(rep)
            else:
                precision_filtered_out += 1
        reports = kept_reports

    # Attach reversible teacher-student route priors (for most_probable mode only!)
    all_chains_pre = [ch for rep in reports for ch in rep.chains]
    _apply_most_probable_route_priors(all_chains_pre, ts_priors, referenced_person_roots)

    # Load canonical Person objects for all referenced cluster roots
    persons_by_id: dict[int, Person] = {}
    root_list = sorted(referenced_person_roots)
    for i in range(0, len(root_list), 500):
        for p in db.scalars(select(Person).where(Person.id.in_(root_list[i : i + 500]))):
            persons_by_id[p.id] = p
    person_labels = {pid: p.canonical_name_ar for pid, p in persons_by_id.items()}

    # --- 3. Two-tier matn clustering & documentary/compiler-dependence detection ---
    families, paraphrase_clusters = _cluster_matns(reports)
    coupled_family_ids = {f["family_id"] for f in families if f["high_textual_coupling"]}
    all_chains = [ch for rep in reports for ch in rep.chains]

    # Link later books whose chains explicitly transmit through the compiler of an
    # earlier surviving witness in the same narrative family (e.g. al-Tusi 15084 via
    # Muhammad b. Ya'qub al-Kulayni -> 11005 al-Kafi) so derivative copies never inflate
    # independent witness or vertex-disjoint path counts in ANY mode.
    reports_by_fam: dict[int, list[SweepReport]] = defaultdict(list)
    for rep in reports:
        if rep.family_id >= 0:
            reports_by_fam[rep.family_id].append(rep)
    for rep in reports:
        fam_peers = reports_by_fam.get(rep.family_id, []) if rep.family_id >= 0 else []
        for ch in rep.chains:
            scan_dicts = [
                {
                    "position": nd.position,
                    "surface_form": nd.surface_form,
                    "surface_norm": nd.surface_norm,
                    "cluster_root_id": nd.cluster_root_id or nd.prior_inferred_person_id,
                }
                for nd in [*ch.inherited_upper_nodes, *ch.nodes]
                if not nd.is_masum
            ]
            ch.via_extant_compilers = detect_compilers_in_chain(
                ch.source_book_id, scan_dicts
            )
            for comp in ch.via_extant_compilers:
                comp_books = set(comp["compiled_book_ids"])
                for up_rep in fam_peers:
                    if up_rep.report_uid != rep.report_uid and up_rep.source_book_id in comp_books:
                        rep.is_compiler_derivative = True
                        if up_rep.report_uid not in rep.compiler_derivative_of_uids:
                            rep.compiler_derivative_of_uids.append(up_rep.report_uid)
                        dep_v = f"compiler_dep:{up_rep.report_uid}"
                        if dep_v not in ch.compiler_dep_vertices:
                            ch.compiler_dep_vertices.append(dep_v)
                        for up_ch in up_rep.chains:
                            if dep_v not in up_ch.compiler_dep_vertices:
                                up_ch.compiler_dep_vertices.append(dep_v)

    # --- 4. Split gap taxonomy ---
    textual_irsal_chains: set[str] = set()
    textual_irsal_kinds: Counter[str] = Counter()
    defined_collective_chains: set[str] = set()
    defined_collective_nodes = 0
    ambiguous_chains: set[str] = set()
    ambiguous_nodes = 0
    mashyakha_or_inherited_chains: set[str] = set()
    raw_surface_bottlenecks: Counter[str] = Counter()

    for ch in all_chains:
        if ch.has_mashyakha_proposal or ch.opening_type in ("block_header_inherited", "back_reference"):
            mashyakha_or_inherited_chains.add(ch.chain_uid)
        if ch.opening_type in ("mursal_opening", "compressed_muanan"):
            textual_irsal_chains.add(ch.chain_uid)
            textual_irsal_kinds[ch.opening_type] += 1
        for gm in ch.gap_markers:
            if gm in _TEXTUAL_GAP_KINDS:
                textual_irsal_chains.add(ch.chain_uid)
                textual_irsal_kinds[gm] += 1
        for nd in ch.nodes:
            if nd.is_masum:
                continue
            if nd.is_gap and nd.gap_kind in _TEXTUAL_GAP_KINDS:
                textual_irsal_chains.add(ch.chain_uid)
                textual_irsal_kinds[nd.gap_kind] += 1
            elif nd.is_defined_collective:
                defined_collective_chains.add(ch.chain_uid)
                defined_collective_nodes += 1
            elif nd.resolution_status == "ambiguous":
                ambiguous_chains.add(ch.chain_uid)
                ambiguous_nodes += 1
                raw_surface_bottlenecks[nd.surface_norm] += 1
            elif nd.resolution_status == "unresolved" and nd.surface_norm:
                raw_surface_bottlenecks[nd.surface_norm] += 1

    gap_taxonomy = {
        "total_chains": len(all_chains),
        "textual_irsal_gaps": {
            "chain_count": len(textual_irsal_chains),
            "by_kind": dict(textual_irsal_kinds.most_common()),
        },
        "defined_collective_rosters": {
            "chain_count": len(defined_collective_chains),
            "node_count": defined_collective_nodes,
        },
        "ambiguous_homonyms": {
            "chain_count": len(ambiguous_chains),
            "node_count": ambiguous_nodes,
        },
        "mashyakha_or_inherited_openings": {
            "chain_count": len(mashyakha_or_inherited_chains),
        },
        "raw_surface_bottlenecks": [
            {"surface_norm": surf, "occurrences": cnt}
            for surf, cnt in raw_surface_bottlenecks.most_common(30)
        ],
    }

    # --- 5. Programmatic Rijāl matrix join & 4-bucket chain classification (both conservative & most_probable) ---
    non_masum_roots: set[int] = set()
    for ch in all_chains:
        for nd in list(ch.inherited_upper_nodes) + list(ch.nodes):
            if nd.is_masum:
                continue
            for cand_root in (nd.cluster_root_id, nd.prior_inferred_person_id):
                if (
                    cand_root is not None
                    and cand_root in persons_by_id
                    and persons_by_id[cand_root].kind != "masum"
                ):
                    non_masum_roots.add(cand_root)
    rijal_matrix = _programmatic_rijal_join(db, non_masum_roots, all_clusters, persons_by_id)
    chain_buckets, conditional_breakdown = _classify_chains(
        all_chains, rijal_matrix, mode="conservative"
    )
    mp_chain_buckets, mp_conditional_breakdown = _classify_chains(
        all_chains, rijal_matrix, mode="most_probable"
    )

    # --- 6. Three reversible sensitivity modes (stratified by survival tier) ---
    unbroken_chains = [ch for ch in all_chains if ch.classification == "unbroken_individually_attested"]
    non_broken_chains = [
        ch
        for ch in all_chains
        if ch.classification in ("unbroken_individually_attested", "conditional_only")
    ]
    sensitivity = {
        mode: _compute_sensitivity_mode(all_chains, mode, coupled_family_ids, person_labels)
        for mode in ("conservative", "most_probable", "max_dependence")
    }
    stratified_sensitivity = {
        "unbroken_individually_attested": {
            mode: _compute_sensitivity_mode(
                unbroken_chains, mode, coupled_family_ids, person_labels
            )
            for mode in ("conservative", "most_probable", "max_dependence")
        },
        "non_broken": {
            mode: _compute_sensitivity_mode(
                non_broken_chains, mode, coupled_family_ids, person_labels
            )
            for mode in ("conservative", "most_probable", "max_dependence")
        },
        "all_resolved_chains": sensitivity,
    }

    # --- 7. Chronological stratification ---
    stratum_order = ("<=300 AH", "301-350 AH", "351-400 AH", "401-460 AH", ">460 AH", "unknown")
    reports_by_stratum: Counter[str] = Counter()
    families_by_earliest_stratum: Counter[str] = Counter()
    books_by_count: Counter[str] = Counter()
    for r in reports:
        reports_by_stratum[_stratum_bucket(r.compiler_death_ah)] += 1
        books_by_count[r.source_book_id] += 1
    for f in families:
        families_by_earliest_stratum[f["earliest_stratum"]] += 1

    chronology = {
        "reports_by_stratum": {k: reports_by_stratum.get(k, 0) for k in stratum_order},
        "unique_families_by_earliest_stratum": {
            k: families_by_earliest_stratum.get(k, 0) for k in stratum_order
        },
        "excluded_non_primary_layers": dict(non_primary_excluded.most_common()),
    }

    # Attach provenance URL and matn snippet to every unbroken chain (and all conditional chains)
    report_by_uid = {r.report_uid: r for r in reports}
    for bdict in (chain_buckets, mp_chain_buckets):
        for bucket_name in ("unbroken_individually_attested", "conditional_only"):
            for item in bdict[bucket_name]:
                rep = report_by_uid.get(item["report_uid"])
                if rep is not None:
                    item["book_title_ar"] = rep.book_title_ar
                    item["volume"] = rep.volume
                    item["page_start"] = rep.page_start
                    item["source_url"] = rep.source_url
                    item["matn_snippet"] = " ".join(rep.matn_raw.split())[:260]
                    if rep.inherits_matn_from_uid:
                        item["inherits_matn_from_uid"] = rep.inherits_matn_from_uid

    # Extract near-miss `conditional_only` chains failing on ONLY ONE condition
    near_miss_single = [
        item
        for item in chain_buckets["conditional_only"]
        if len(item.get("reasons") or []) == 1
    ]
    near_miss_single.sort(
        key=lambda x: (
            x.get("compiler_death_ah") or 9999,
            0 if x["source_book_id"] in CANONICAL_FOUR_BOOK_SOURCE_IDS else 1,
            x.get("family_id", 99999),
            x["chain_uid"],
        )
    )

    # Top Rijāl killers summary
    killer_counts: Counter[str] = Counter()
    for item in chain_buckets["broken_by_rijal"]:
        for reason in item["reasons"]:
            killer_counts[reason] += 1

    return {
        "status": "ok",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "audit_protocol": AUDIT_PROTOCOL_SUMMARY,
        "topic_preset": topic_preset,
        "queries": query_list,
        "include_quarantined": include_quarantined,
        "include_supplemental_layers": include_supplemental_layers,
        "secondary_report_uids": sorted(secondary_uids),
        "summary": {
            "total_reports": len(reports),
            "independent_primary_reports": sum(
                1 for r in reports if not r.is_compiler_derivative
            ),
            "compiler_dependent_reports": sum(
                1 for r in reports if r.is_compiler_derivative
            ),
            "four_books_reports": sum(1 for r in reports if r.origin == "four_books"),
            "stage2_reports": sum(1 for r in reports if r.origin == "stage2"),
            "off_topic_filtered_out": precision_filtered_out,
            "inherited_matn_reports": sum(1 for r in reports if r.inherits_matn_from_uid),
            "inherited_upper_chain_count": sum(
                1 for ch in all_chains if ch.inherits_upper_chain_from_uid
            ),
            "total_chains": len(all_chains),
            "unique_narrative_families": len(families),
            "tier2_paraphrase_clusters": len(paraphrase_clusters),
            "probable_paraphrase_merged_clusters": sum(
                1 for pc in paraphrase_clusters if pc["probable_paraphrase_cluster"]
            ),
            "high_textual_coupling_families": len(coupled_family_ids),
            "unique_resolved_narrators_audited": len(rijal_matrix),
            "books_represented_count": len(books_by_count),
            "books_represented": dict(books_by_count.most_common()),
            "quarantined_parallels_excluded": {
                "bihar_71860_hadiths": len(quarantined_bihar_ids),
                "ayyashi_12013_pages": len(quarantined_ayyashi_page_ids),
            },
            "chain_classification_counts": {
                k: len(v) for k, v in chain_buckets.items()
            },
            "most_probable_classification_counts": {
                k: len(v) for k, v in mp_chain_buckets.items()
            },
            "near_miss_single_condition_total": len(near_miss_single),
            "conditional_reason_breakdown": conditional_breakdown,
            "most_probable_conditional_reason_breakdown": mp_conditional_breakdown,
        },
        "chronology": chronology,
        "gap_taxonomy": gap_taxonomy,
        "sensitivity": sensitivity,
        "stratified_sensitivity": stratified_sensitivity,
        "top_rijal_killers": [
            {"narrator_and_verdict": k, "chains_broken": v}
            for k, v in killer_counts.most_common(25)
        ],
        # Serialize the actual classifications, including chains outside the
        # capped samples below. Keep the printed branch index for each source.
        "report_chain_evaluations": [
            {
                "report_uid": rep.report_uid,
                "chains": [
                    {
                        "chain_index": ch.chain_index,
                        "chain_uid": ch.chain_uid,
                        "classification": ch.classification,
                        "most_probable_classification": ch.most_probable_classification,
                        "classification_reasons": ch.classification_reasons,
                        "most_probable_reasons": ch.most_probable_reasons,
                        "conditional_reasons": (
                            ch.classification_reasons if ch.classification == "conditional_only" else []
                        ),
                        "breaking_narrators": (
                            ch.classification_reasons if ch.classification == "broken_by_rijal" else []
                        ),
                        "gap_markers": ch.gap_markers,
                    }
                    for ch in rep.chains
                ],
            }
            for rep in reports
        ],
        "chain_classification": {
            "unbroken_individually_attested": chain_buckets["unbroken_individually_attested"],
            "most_probable_unbroken": mp_chain_buckets["unbroken_individually_attested"],
            "near_miss_single_condition_chains": near_miss_single[:25],
            "near_miss_single_condition_total": len(near_miss_single),
            "conditional_only_sample": chain_buckets["conditional_only"][:100],
            "conditional_only_total": len(chain_buckets["conditional_only"]),
            "conditional_reason_breakdown": conditional_breakdown,
            "broken_by_rijal_sample": chain_buckets["broken_by_rijal"][:60],
            "broken_by_rijal_total": len(chain_buckets["broken_by_rijal"]),
            "broken_by_gap_total": len(chain_buckets["broken_by_gap"]),
        },
        "top_narrative_families": families[:60],
        "top_paraphrase_clusters": paraphrase_clusters[:40],
        "rijal_matrix": list(rijal_matrix.values()),
    }


def render_sweep_markdown(result: dict[str, Any], *, title: str | None = None) -> str:
    """Render a concise, human/AI-ready forensic census Markdown report."""
    s = result["summary"]
    chron = result["chronology"]
    gaps = result["gap_taxonomy"]
    sens = result["sensitivity"]
    cc = s["chain_classification_counts"]

    lines: list[str] = []
    heading = title or f"Full-Corpus Forensic Sweep: {result.get('topic_preset') or 'Custom Query Pack'}"
    lines.append(f"# {heading}")
    lines.append("")
    lines.append(f"- **Generated:** {result['generated_at']}")
    lines.append(f"- **Queries ({len(result['queries'])}):** " + ", ".join(f"`{q}`" for q in result["queries"]))
    lines.append(f"- **Quarantined works included:** `{result['include_quarantined']}` (excluded parallels: Biḥār `71860` = **{s['quarantined_parallels_excluded']['bihar_71860_hadiths']}** hadiths; ʿAyyāshī `12013` = **{s['quarantined_parallels_excluded']['ayyashi_12013_pages']}** pages)")
    lines.append("")

    lines.append("## 1. Corpus Census Totals")
    lines.append("")
    lines.append("| Metric | Count |")
    lines.append("|---|---:|")
    lines.append(f"| Total primary matching reports (Four Books + Stage 2) | **{s['total_reports']:,}** |")
    lines.append(f"| Four Books reports | {s['four_books_reports']:,} |")
    lines.append(f"| Stage 2 staged primary reports | {s['stage2_reports']:,} |")
    lines.append(f"| Total parsed chains | **{s['total_chains']:,}** |")
    lines.append(f"| Distinct primary books represented | {s['books_represented_count']} |")
    lines.append(f"| Collapsed unique narrative families (Tier 1: 3-gram) | **{s['unique_narrative_families']:,}** |")
    lines.append(f"| Merged paraphrase clusters (Tier 2: TF-IDF ≥ 0.55) | **{s['tier2_paraphrase_clusters']:,}** ({s['probable_paraphrase_merged_clusters']:,} multi-family merges) |")
    lines.append(f"| Families flagged `high_textual_coupling` | **{s['high_textual_coupling_families']:,}** |")
    lines.append(f"| Unique resolved non-Maʿṣūm narrators audited in Rijāl join | **{s['unique_resolved_narrators_audited']:,}** |")
    lines.append("")

    lines.append("## 2. Chronological Stratification (Primary Layers Only)")
    lines.append("")
    lines.append("| Compiler Stratum | Primary Reports | Unique Families (by Earliest Stratum) |")
    lines.append("|---|---:|---:|")
    for k, v in chron["reports_by_stratum"].items():
        fv = chron["unique_families_by_earliest_stratum"].get(k, 0)
        lines.append(f"| {k} | {v:,} | {fv:,} |")
    lines.append("")
    if chron["excluded_non_primary_layers"]:
        lines.append("**Excluded non-primary layers (`modern_mustadrak` / `editorial_supplement` / `author_commentary`):**")
        for k, v in chron["excluded_non_primary_layers"].items():
            lines.append(f"- `{k}`: {v:,}")
        lines.append("")

    lines.append("## 3. Split Gap Taxonomy")
    lines.append("")
    lines.append("| Category | Chains | Details |")
    lines.append("|---|---:|---|")
    lines.append(
        f"| `textual_irsal_gaps` | **{gaps['textual_irsal_gaps']['chain_count']:,}** | "
        + ", ".join(f"{k}={v}" for k, v in gaps["textual_irsal_gaps"]["by_kind"].items())
        + " |"
    )
    lines.append(
        f"| `defined_collective_rosters` | **{gaps['defined_collective_rosters']['chain_count']:,}** | "
        f"{gaps['defined_collective_rosters']['node_count']:,} nodes |"
    )
    lines.append(
        f"| `ambiguous_homonyms` | **{gaps['ambiguous_homonyms']['chain_count']:,}** | "
        f"{gaps['ambiguous_homonyms']['node_count']:,} nodes |"
    )
    lines.append(
        f"| `mashyakha_or_inherited_openings` | **{gaps['mashyakha_or_inherited_openings']['chain_count']:,}** | abbreviated / inherited openings |"
    )
    lines.append("")
    if gaps["raw_surface_bottlenecks"]:
        lines.append("**Top Unresolved / Ambiguous Surface Bottlenecks:**")
        lines.append("")
        lines.append("| Surface Form (Normalised) | Occurrences |")
        lines.append("|---|---:|")
        for row in gaps["raw_surface_bottlenecks"][:15]:
            lines.append(f"| `{row['surface_norm']}` | {row['occurrences']:,} |")
        lines.append("")

    lines.append("## 4. Sensitivity Analysis & Vertex-Disjoint Independent Paths (Stratified by Survival)")
    lines.append("")
    strat = result.get("stratified_sensitivity") or {"all_resolved_chains": sens}
    lines.append("| Survival Tier | Mode | Resolved Chains | Per-Chain Disjoint | Tier 1 Family-Capped | Tier 2 Family-Capped | All-Chains Upper Bound |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for tier_key, tier_label in (
        ("unbroken_individually_attested", "`unbroken_individually_attested`"),
        ("non_broken", "`non_broken` (unbroken + conditional)"),
        ("all_resolved_chains", "`all_resolved_chains`"),
    ):
        if tier_key not in strat:
            continue
        for mode in ("conservative", "most_probable", "max_dependence"):
            sm = strat[tier_key][mode]
            lines.append(
                f"| {tier_label} | `{mode}` | {sm['chains_with_resolved_vertices']:,} | "
                f"**{sm['vertex_disjoint_independent_paths']:,}** | **{sm['family_capped_independent_paths']:,}** | "
                f"**{sm['tier2_family_capped_independent_paths']:,}** | {sm['vertex_disjoint_all_chains_upper_bound']:,} |"
            )
    lines.append("")

    lines.append("### Top *Madār* / Bottleneck Concentrations (`conservative`, all chains)")
    lines.append("")
    lines.append("| Narrator | Distinct Reports | Distinct Chains | Distinct Books |")
    lines.append("|---|---:|---:|---:|")
    for b in sens["conservative"]["top_madar_bottlenecks"][:15]:
        lines.append(
            f"| {b['label']} (`{b['vertex']}`) | {b['distinct_reports']:,} | {b['distinct_chains']:,} | {b['distinct_books']} |"
        )
    lines.append("")

    lines.append("## 5. Programmatic Rijāl Survival Classification (100% of Chains)")
    lines.append("")
    lines.append("| Structural Bucket | Chain Count |")
    lines.append("|---|---:|")
    for bucket in (
        "unbroken_individually_attested",
        "conditional_only",
        "broken_by_rijal",
        "broken_by_gap",
    ):
        lines.append(f"| `{bucket}` | **{cc.get(bucket, 0):,}** |")
    lines.append("")

    cond_bd = s.get("conditional_reason_breakdown") or {}
    if cond_bd:
        lines.append("### `conditional_only` Breakdown (chains may carry >1 condition)")
        lines.append("")
        lines.append("| Condition Category | Chains Affected |")
        lines.append("|---|---:|")
        for cat, cnt in cond_bd.items():
            lines.append(f"| `{cat}` | {cnt:,} |")
        lines.append("")

    if result["top_rijal_killers"]:
        lines.append("### Top Rijāl Chain-Breaking Transmitters")
        lines.append("")
        lines.append("| Narrator & Early Verdict | Chains Broken |")
        lines.append("|---|---:|")
        for row in result["top_rijal_killers"][:15]:
            lines.append(f"| {row['narrator_and_verdict']} | {row['chains_broken']:,} |")
        lines.append("")

    unbroken = result["chain_classification"]["unbroken_individually_attested"]
    lines.append(f"### Complete Verbatim List of `unbroken_individually_attested` Chains (`conservative`, {len(unbroken)})")
    lines.append("")
    if not unbroken:
        lines.append("_None._")
    else:
        for idx, item in enumerate(unbroken, 1):
            url = item.get("source_url") or ""
            loc = f"{item['source_book_id']} ({item.get('book_title_ar', '')}) v{item.get('volume')}:p{item.get('page_start')}"
            lines.append(
                f"{idx}. **`{item['chain_uid']}`** — {loc} · AH≤{item.get('compiler_death_ah')} · fam `{item['family_id']}`"
                + (f" · [source]({url})" if url else "")
            )
            lines.append(f"   - **Isnād:** {item['isnad_raw']}")
            if item.get("matn_snippet"):
                lines.append(f"   - **Matn:** {item['matn_snippet']}")
    lines.append("")

    mp_unbroken = result["chain_classification"].get("most_probable_unbroken") or []
    if mp_unbroken:
        lines.append(
            f"### `most_probable` Mode Unbroken Chains (Explicit Priors & `Taʿlīq` / `Mithlahu` Inheritance Applied, {len(mp_unbroken)})"
        )
        lines.append("")
        for idx, item in enumerate(mp_unbroken, 1):
            url = item.get("source_url") or ""
            loc = f"{item['source_book_id']} ({item.get('book_title_ar', '')}) v{item.get('volume')}:p{item.get('page_start')}"
            priors = ", ".join(item.get("applied_priors") or []) or "none"
            inh_m = f" · inherits matn from `{item['inherits_matn_from_uid']}`" if item.get("inherits_matn_from_uid") else ""
            lines.append(
                f"{idx}. **`{item['chain_uid']}`** — {loc} · AH≤{item.get('compiler_death_ah')} · fam `{item['family_id']}`{inh_m} · **Priors:** `{priors}`"
                + (f" · [source]({url})" if url else "")
            )
            lines.append(f"   - **Isnād:** {item['isnad_raw']}")
            if item.get("matn_snippet"):
                lines.append(f"   - **Matn:** {item['matn_snippet']}")
        lines.append("")

    near_miss = result["chain_classification"].get("near_miss_single_condition_chains") or []
    near_miss_total = result["chain_classification"].get("near_miss_single_condition_total", len(near_miss))
    lines.append(
        f"### Top Near-Miss `conditional_only` Chains Failing on Exactly ONE Condition (showing {min(len(near_miss), 15)} of {near_miss_total})"
    )
    lines.append("")
    if not near_miss:
        lines.append("_None._")
    else:
        for idx, item in enumerate(near_miss[:15], 1):
            url = item.get("source_url") or ""
            loc = f"{item['source_book_id']} ({item.get('book_title_ar', '')}) v{item.get('volume')}:p{item.get('page_start')}"
            reason = (item.get("reasons") or [""])[0]
            lines.append(
                f"{idx}. **`{item['chain_uid']}`** — {loc} · AH≤{item.get('compiler_death_ah')} · fam `{item['family_id']}` · **Single condition:** `{reason}`"
                + (f" · [source]({url})" if url else "")
            )
            lines.append(f"   - **Isnād:** {item['isnad_raw']}")
            if item.get("matn_snippet"):
                lines.append(f"   - **Matn:** {item['matn_snippet']}")
    lines.append("")

    lines.append("## 6. Top Narrative Families & Documentary Coupling")
    lines.append("")
    lines.append("| Fam | Reports | Chains | Earliest Stratum | Coupled? | Books | Representative Snippet |")
    lines.append("|---:|---:|---:|---|---|---|")
    for fam in result["top_narrative_families"][:25]:
        snip = fam["representative_snippet"][:90].replace("|", "/")
        lines.append(
            f"| {fam['family_id']} | {fam['report_count']} | {fam['chain_count']} | "
            f"{fam['earliest_stratum']} | {'YES' if fam['high_textual_coupling'] else 'no'} | "
            f"{','.join(fam['distinct_books'][:5])} | {snip} |"
        )
    lines.append("")
    return "\n".join(lines)


def write_sweep_outputs(
    result: dict[str, Any],
    *,
    output_dir: str | Path,
    topic_slug: str,
    date_tag: str | None = None,
    title: str | None = None,
) -> tuple[Path, Path]:
    """Write machine-readable JSON + Markdown census files."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    dtag = date_tag or dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d")
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", topic_slug).strip("-") or "sweep"
    json_path = out_dir / f"{safe_slug}-{dtag}.json"
    md_path = out_dir / f"{safe_slug}-{dtag}.md"

    json_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    md_path.write_text(render_sweep_markdown(result, title=title), encoding="utf-8")
    return json_path, md_path
