"""Corpus-level policy decisions.

Raw crawl rows are kept as source evidence. These constants define which
editions are treated as canonical for the research/indexing layer.
"""

AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID = "11005"
AL_KAFI_DAR_AL_HADITH_SOURCE_BOOK_ID = "27311"

CANONICAL_FOUR_BOOK_SOURCE_IDS = (
    AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    "11021",  # Man la yahduruhu al-faqih
    "10083",  # Tahdhib al-ahkam
    "11002",  # al-Istibsar
)

# Dar al-Hadith is a useful critical edition, but keeping both it and the
# classic Islamiyya/Dar al-Kutub al-Islamiyyah al-Kafi in the public corpus
# duplicates the same work and makes IDs/topics noisier.
CATALOG_EXCLUDED_SOURCE_BOOK_IDS = (AL_KAFI_DAR_AL_HADITH_SOURCE_BOOK_ID,)

# Works the crawler collected that Usul16 does not publish. These are not part
# of the hadith corpus or the rijal reference shelf — they arrived as crawl
# spill and appeared in the public library with no English title, no cover and
# no editorial stage. The crawl rows stay as source evidence; this constant
# only decides what the public surfaces show.
UNPUBLISHED_SOURCE_BOOK_IDS = (
    "10926",  # الوهّابيّون والبيوت المرفوعة
    "86645",  # إيمان أبي طالب وسيرته
    "10798",  # الي المجمع العلمي بدمشق
)

# Offline source-witness containers used only to enrich narrator profiles.
# They have no public book page and no runtime dependency on the source site.
EXTERNAL_RIJAL_SOURCE_BOOK_IDS = (
    "ext-rijal-al-najashi",
    "ext-rijal-al-kashshi",
    "ext-rijal-al-tusi",
    "ext-rijal-al-fihrist",
    "ext-rijal-al-hilli",
    "ext-rijal-al-khui",
)

# Staged primary audit/reference books from docs/corpus/Usul16-Manifest.json
# (Sprint 1: Tier 1A verbatim rijal/fihrist spine + Tier 1D core kalam/usul).
# Kept strictly isolated from public catalogue/search/stats surfaces and barred
# from writing into chain_nodes at ingest.
SPRINT1_RIJAL_SPINE_SOURCE_BOOK_IDS = (
    "14028",  # Rijal al-Najashi
    "10241",  # Ikhtiyar Ma'rifat al-Rijal (al-Kashshi / al-Tusi)
    "12146",  # Rijal al-Tusi
    "14010",  # al-Fihrist (al-Tusi)
    "86758",  # Rijal al-Barqi (al-Tabaqat)
    "86765",  # Risalat Abi Ghalib al-Zurari
    "27444",  # al-Rijal / al-Du'afa' (attributed to Ibn al-Ghadairi)
    "14005",  # al-Tahrir al-Tawusi
    "14022",  # Khulasat al-Aqwal (al-'Allama al-Hilli)
    "27181",  # Rijal Ibn Dawud
)

SPRINT1_KALAM_USUL_SOURCE_BOOK_IDS = (
    "71470",  # al-I'tiqadat (al-Saduq)
    "15141",  # Tashih I'tiqadat al-Imamiyya (al-Mufid)
    "13004",  # Mukhtasar al-Tadhkira bi-Usul al-Fiqh (al-Mufid / al-Karajaki)
)

# Sprint 2 (28 verified lib.eshia.ir works from docs/corpus/Usul16-Manifest.json):
# Tier 1A bibliographic extensions, Tier 1B early musnad/ghayba/nass, Tier 1C
# early tafsir/tahrif/qira'at (including 12013 QUARANTINE), Tier 1D kalam/usul.
SPRINT2_RIJAL_SPINE_SOURCE_BOOK_IDS = (
    "86879",  # Ma'alim al-'Ulama' (Ibn Shahrashub)
    "10888",  # Fihrist Muntajab al-Din
)

SPRINT2_HADITH_GHAYBA_SOURCE_BOOK_IDS = (
    "70349",  # al-Imama wa-l-Tabsira
    "15220",  # al-Ghayba (al-Nu'mani)
    "16054",  # Kifayat al-Athar
    "16063",  # Muqtadab al-Athar
    "15084",  # al-Ghayba (al-Tusi)
    "27045",  # Kamal al-Din (al-Saduq)
    "86022",  # al-Usul al-Sittata 'Ashar
    "27041",  # Qurb al-Isnad
    "27047",  # Masa'il 'Ali b. Ja'far
    "15136",  # Basa'ir al-Darajat
    "15101",  # al-Mahasin
    "15046",  # al-Tawhid (al-Saduq)
    "86827",  # Kamil al-Ziyarat
)

SPRINT2_TAFSIR_QIRAAT_SOURCE_BOOK_IDS = (
    "12015",  # Tafsir al-Qummi
    "27170",  # Tafsir Furat al-Kufi
    "86698",  # Tafsir al-Hibari
    "12013",  # Tafsir al-'Ayyashi (QUARANTINE, text-only)
    "41855",  # al-Sab'a fi al-Qira'at (Ibn Mujahid)
    "41882",  # al-Muhtasib (Ibn Jinni)
    "41895",  # al-Muqni' fi Rasm Masahif al-Amsar (al-Dani)
    "12010",  # al-Bayan fi Tafsir al-Qur'an (al-Khu'i)
)

SPRINT2_KALAM_USUL_SOURCE_BOOK_IDS = (
    "15133",  # Awa'il al-Maqalat (al-Mufid)
    "13072",  # al-Dhari'a ila Usul al-Shari'a (al-Murtada)
    "13087",  # al-'Udda fi Usul al-Fiqh (al-Tusi)
    "27101",  # al-Muqni' fi al-Ghayba (al-Murtada)
    "71825",  # al-Masa'il al-'Ashr fi al-Ghayba (al-Mufid)
)

SPRINT2_AUDIT_SOURCE_BOOK_IDS = (
    *SPRINT2_RIJAL_SPINE_SOURCE_BOOK_IDS,
    *SPRINT2_HADITH_GHAYBA_SOURCE_BOOK_IDS,
    *SPRINT2_TAFSIR_QIRAAT_SOURCE_BOOK_IDS,
    *SPRINT2_KALAM_USUL_SOURCE_BOOK_IDS,
)

# Sprint 3 Tier 1B (21 verified lib.eshia.ir early musnad works):
SPRINT3_TIER1B_SOURCE_BOOK_IDS = (
    "14032",  # 'Uyun Akhbar al-Rida (al-Saduq)
    "15257",  # Ma'ani al-Akhbar (al-Saduq)
    "10107",  # 'Ilal al-Shara'i' (al-Saduq)
    "15339",  # al-Khisal (al-Saduq)
    "15151",  # Thawab al-A'mal wa-'Iqab al-A'mal (al-Saduq)
    "15033",  # al-Amali (al-Saduq)
    "15035",  # al-Amali (al-Mufid)
    "27725",  # al-Amali (al-Tusi)
    "10414",  # al-Zuhd (al-Husayn b. Sa'id)
    "27013",  # al-Mu'min (attributed to al-Husayn b. Sa'id)
    "15126",  # al-Nawadir (attributed to Ahmad b. Muhammad b. 'Isa)
    "27036",  # al-Tamhis (attributed to Ibn Hammam)
    "27040",  # Fada'il al-Ashhur al-Thalatha (al-Saduq)
    "15197",  # Sifat al-Shi'a (al-Saduq)
    "15213",  # Fada'il al-Shi'a (al-Saduq)
    "15254",  # Musadaqat al-Ikhwan (al-Saduq)
    "27035",  # al-Irshad (al-Mufid)
    "15165",  # Dala'il al-Imama (attributed to younger Imami al-Tabari)
    "16013",  # al-Mustarshid (Imami Ibn Jarir al-Tabari)
    "15235",  # Mi'at Manqaba (Ibn Shadhan al-Qummi)
    "15107",  # al-Mazar (al-Mufid)
)

# All 37 chained Sprint 2 + Sprint 3 books eligible for isolated Stage 2 parsing
# (explicitly excludes 12013 Tafsir al-'Ayyashi which is QUARANTINE / text-only).
STAGE2_CHAINED_SOURCE_BOOK_IDS = (
    *SPRINT2_HADITH_GHAYBA_SOURCE_BOOK_IDS,
    "12015",  # Tafsir al-Qummi
    "27170",  # Tafsir Furat al-Kufi
    "86698",  # Tafsir al-Hibari
    *SPRINT3_TIER1B_SOURCE_BOOK_IDS,
)

ALL_RIJAL_SPINE_SOURCE_BOOK_IDS = (
    *SPRINT1_RIJAL_SPINE_SOURCE_BOOK_IDS,
    *SPRINT2_RIJAL_SPINE_SOURCE_BOOK_IDS,
)

STAGED_AUDIT_SOURCE_BOOK_IDS = (
    *SPRINT1_RIJAL_SPINE_SOURCE_BOOK_IDS,
    *SPRINT1_KALAM_USUL_SOURCE_BOOK_IDS,
    *SPRINT2_AUDIT_SOURCE_BOOK_IDS,
    *SPRINT3_TIER1B_SOURCE_BOOK_IDS,
)

# Every source id hidden from readers, for whatever reason. The catalogue, the
# book pages, search and the stat tiles must all agree: a book the catalogue
# refuses to list should not be reachable by searching for it either.
HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS = (
    *CATALOG_EXCLUDED_SOURCE_BOOK_IDS,
    *UNPUBLISHED_SOURCE_BOOK_IDS,
    *EXTERNAL_RIJAL_SOURCE_BOOK_IDS,
    *STAGED_AUDIT_SOURCE_BOOK_IDS,
)

BIHAR_DAR_IHYA_SOURCE_BOOK_ID = "71860"

# Quarantined works excluded by default from audit_claim_cluster, MCP search_library,
# and full-corpus forensic sweeps unless `include_quarantined=True` is explicitly set.
QUARANTINED_SOURCE_BOOK_IDS: tuple[str, ...] = (
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,  # Bihar al-Anwar (late Safavid compendium)
    "12013",  # Tafsir al-'Ayyashi (QUARANTINE: stripped chains, text-only)
)

# Books whose chains are resolved and *polished* enough to chart in the public
# transmission graph. This is the single seam that lights a book up across the
# graph, dossiers, path-finding and reliability (see the graph plan): once a
# book's chains are resolved + chain-indexed, add its id here and it inherits
# every feature — no schema change, no client rewrite. Faqih passed the chain,
# identity, bare-form, and reliable-generation gates on 2026-08-23. Tahdhib
# and Istibsar passed those gates independently after their shared Mashyakha
# proposal layer and retained-chain review were completed on 2026-10-05.
POLISHED_TRANSMISSION_BOOK_IDS: tuple[str, ...] = (
    AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    "11021",
    "10083",
    "11002",
)

# Human-readable slugs used in public hadith IDs («alkafi-2041») — the ID a
# reader cites should speak the tradition's language, not the crawler's.
BOOK_SLUGS = {
    AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID: "alkafi",
    "11021": "faqih",
    "10083": "tahdhib",
    "11002": "istibsar",
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID: "bihar",
}


def book_slug(source_book_id: str) -> str:
    """Slug for public hadith IDs; falls back to a neutral book-N form for
    books that don't have a curated slug yet."""
    return BOOK_SLUGS.get(source_book_id, f"book{source_book_id}")


# eShia's library is not only Arabic. Persian works are real books, but they
# are not what Usul16 publishes, and a reader searching «الصلاة» should not be
# handed a Persian fiqh primer. Titles are the signal we have.
# kaf/yeh are not used here as broad signals because eShia also uses those
# glyphs in many otherwise-Arabic titles (e.g. al-Kafi, al-Bayt editions).
PERSIAN_ONLY_LETTERS = ("\u067e", "\u0686", "\u0698", "\u06af")
PERSIAN_TITLE_MARKERS = (
    "\u0622\u0634\u0646\u0627\u06cc\u06cc",  # آشنایی
    "\u0627\u062d\u06a9\u0627\u0645",  # احکام (Persian kaf)
    "\u062e\u0627\u0646\u0648\u0627\u062f\u0647",  # خانواده
    "\u0646\u0645\u0627\u0632",  # نماز
    "\u0631\u0648\u0632\u0647",  # روزه
    "\u0628\u0627\u0646\u0648\u0627\u0646",  # بانوان
    "\u0628\u06cc\u0645\u0627\u0631\u0627\u0646",  # بیماران
    "\u0627\u0646\u062f\u06cc\u0634\u0647",  # اندیشه
    "\u0633\u06cc\u0627\u0633\u06cc",  # سیاسی
    "\u062a\u0631\u062c\u0645\u0647",  # ترجمه
    "\u0641\u0627\u0631\u0633",  # فارس/فارسی/فارسى
    "\u0634\u0646\u0627\u0633\u06cc",  # شناسی
    "\u06af\u0632\u06cc\u062f\u0647",  # گزیده
    "\u0645\u062c\u0645\u0648\u0639\u0647",  # مجموعه
    "\u062f\u0627\u0646\u0634",  # دانش...
    "\u0646\u06af\u0627\u0647",  # نگاه/نگاهی
)
PERSIAN_TITLE_PHRASES = (
    " \u062f\u0631 ",  # در
    " \u0628\u0627 ",  # با
)

PERSIAN_TITLE_EXCLUSION_MARKERS = (
    *PERSIAN_ONLY_LETTERS,
    *PERSIAN_TITLE_MARKERS,
    *PERSIAN_TITLE_PHRASES,
)


def public_catalog_filters():
    """What a reader is allowed to be shown, as SQLAlchemy clauses.

    The catalogue, the stat tiles and search must answer the same question
    the same way. When only the listing applied these, search happily
    returned books the library refused to name.
    """
    from eshia_research.models import Book

    clauses = []
    if HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS:
        clauses.append(~Book.source_book_id.in_(HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS))
    clauses.extend(
        ~Book.title_original.contains(marker)
        for marker in PERSIAN_TITLE_EXCLUSION_MARKERS
    )
    return clauses
