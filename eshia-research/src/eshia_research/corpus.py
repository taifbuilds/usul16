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

# Sprint 3/4 remaining eShia works (Tier 1A encyclopaedic rijal, Tier 1B
# remaining musnad, Tier 1C classical tafsir/qira'at controls, Tier 1D early &
# late kalam/usul + explicitly requested Baghdad works 10040 & 15171).
SPRINT34_REMAINING_RIJAL_SOURCE_BOOK_IDS = (
    "11789",  # Majma' al-Rijal (al-Qahpa'i)
    "27185",  # Naqd al-Rijal (al-Tafrishi)
    "12156",  # Mustadrakat Ilm Rijal al-Hadith (al-Namazi)
    "14021",  # Jami' al-Ruwat (al-Ardabili)
    "14008",  # al-Fawa'id al-Rijaliyya (Bahr al-'Ulum)
    "11011",  # Khatimat Mustadrak al-Wasa'il (al-Nuri)
    "27486",  # Sharh Turuq al-Shaykh al-Tusi
    "10508",  # Qamus al-Rijal (al-Tustari)
    "27184",  # Manhaj al-Maqal (al-Astarabadi)
)

SPRINT4_TIER1B_SOURCE_BOOK_IDS = (
    "10267",  # Misbah al-Mutahajjid (al-Tusi)
    "15032",  # Amali al-Murtada
    "27197",  # Bisharat al-Mustafa (al-Tabari al-Amuli)
    "27025",  # Qisas al-Anbiya' (al-Rawandi)
    "15015",  # al-Arba'un Hadithan (Muntajab al-Din / al-Shahid)
    "27788",  # al-Mazar al-Kabir (Ibn al-Mashhadi)
    "15249",  # Mustatrafat al-Sara'ir (Ibn Idris)
)

SPRINT34_TAFSIR_QIRAAT_SOURCE_BOOK_IDS = (
    "41851",  # al-Hujja fi al-Qira'at al-Sab' (Ibn Khalawayh)
    "86666",  # Ta'wil al-Ayat al-Zahira (al-Astarabadi)
    "86469",  # al-Tibyan fi Tafsir al-Qur'an (al-Tusi)
    "12023",  # Majma' al-Bayan fi Tafsir al-Qur'an (al-Tabrisi)
)

SPRINT34_KALAM_USUL_SOURCE_BOOK_IDS = (
    "15089",  # al-Fusul al-Mukhtara (al-Mufid / al-Murtada)
    "15176",  # Rasa'il fi al-Ghayba (al-Mufid)
    "10040",  # al-Masa'il al-Sarawiyya (al-Mufid)
    "15171",  # Rasa'il al-Sharif al-Murtada
    "10431",  # Tanzih al-Anbiya' (al-Sharif al-Murtada)
    "15202",  # 'Adam Sahw al-Nabi (al-Shaykh al-Mufid)
    "71402",  # Kashf al-Murad fi Sharh Tajrid al-I'tiqad (al-'Allama al-Hilli)
    "27005",  # Mabadi' al-Wusul ila 'Ilm al-Usul (al-'Allama al-Hilli)
    "27782",  # al-Fawa'id al-Madaniyya (al-Astarabadi)
    "13031",  # Durus fi 'Ilm al-Usul (al-Sadr)
    "13056",  # Fara'id al-Usul (al-Ansari)
    "27004",  # Kifayat al-Usul (al-Khurasani)
)

TIER23_QUARANTINE_ESHIA_SOURCE_BOOK_IDS = (
    "15139",  # Tuhaf al-'Uqul (QUARANTINE)
    "10412",  # al-Ihtijaj (QUARANTINE)
    "15224",  # Kitab Sulaym b. Qays (QUARANTINE)
    "10419",  # Nahj al-Balagha (QUARANTINE)
    "12008",  # al-Tafsir al-Mansub ila al-Imam al-'Askari (QUARANTINE)
    "11001",  # al-Ikhtisas (QUARANTINE)
    "71546",  # Sahifat al-Rida (QUARANTINE)
    "71525",  # al-Ja'fariyyat / al-Ash'athiyyat (QUARANTINE)
    "71404",  # Tawhid al-Mufaddal (QUARANTINE)
    "10112",  # Fiqh al-Rida (QUARANTINE)
    "15255",  # Misbah al-Shari'a (QUARANTINE)
    "86423",  # Ithbat al-Wasiyya (QUARANTINE)
    "86907",  # Muntakhab al-Anwar (QUARANTINE)
    "27046",  # Mukhtasar al-Basa'ir (QUARANTINE)
    "71542",  # Da'a'im al-Islam (QUARANTINE)
    "16045",  # Sharh al-Akhbar (QUARANTINE)
    "15052",  # al-Khara'ij wa-l-Jara'ih (QUARANTINE)
    "16066",  # Manaqib Al Abi Talib (QUARANTINE)
    "15047",  # al-Thaqib fi al-Manaqib (QUARANTINE)
    "15056",  # al-Da'awat (QUARANTINE)
)

AB_LIBRARY_SOURCE_BOOK_IDS = (
    "ab:9347",   # Firaq al-Shi'a (al-Nawbakhti)
    "ab:9461",   # al-Maqalat wa-l-Firaq (Sa'd b. 'Abd Allah al-Qummi)
    "ab:3087",   # al-Idah (al-Fadl b. Shadhan)
    "ab:4860",   # al-Nawadir (al-Rawandi)
    "ab:2820",   # al-Gharat (al-Thaqafi)
    "ab:6590",   # Waq'at Siffin (Ibn Muzahim)
    "ab:13367",  # al-Ayat al-Nasikha / al-Muhkam wa-l-Mutashabih (QUARANTINE)
    "ab:2975",   # al-Hidaya al-Kubra (al-Khasibi, QUARANTINE)
)

EXTERNAL_LOCAL_AUDIT_SOURCE_BOOK_IDS = (
    "sayyari:qiraat",  # Kitab al-Qira'at / al-Tanzil wa-l-Tahrif (al-Sayyari)
)

# All chained primary books eligible for isolated Stage 2 parsing
# (explicitly excludes all QUARANTINE works and kalam/usul/tafsir treatises).
STAGE2_CHAINED_SOURCE_BOOK_IDS = (
    *SPRINT2_HADITH_GHAYBA_SOURCE_BOOK_IDS,
    "12015",  # Tafsir al-Qummi
    "27170",  # Tafsir Furat al-Kufi
    "86698",  # Tafsir al-Hibari
    *SPRINT3_TIER1B_SOURCE_BOOK_IDS,
    "10267",
    "15032",
    "27197",
    "27025",
    "15015",
    "27788",
    "ab:4860",
    "sayyari:qiraat",
)

ALL_RIJAL_SPINE_SOURCE_BOOK_IDS = (
    *SPRINT1_RIJAL_SPINE_SOURCE_BOOK_IDS,
    *SPRINT2_RIJAL_SPINE_SOURCE_BOOK_IDS,
    *SPRINT34_REMAINING_RIJAL_SOURCE_BOOK_IDS,
)

STAGED_AUDIT_SOURCE_BOOK_IDS = (
    *SPRINT1_RIJAL_SPINE_SOURCE_BOOK_IDS,
    *SPRINT1_KALAM_USUL_SOURCE_BOOK_IDS,
    *SPRINT2_AUDIT_SOURCE_BOOK_IDS,
    *SPRINT3_TIER1B_SOURCE_BOOK_IDS,
    *SPRINT34_REMAINING_RIJAL_SOURCE_BOOK_IDS,
    *SPRINT4_TIER1B_SOURCE_BOOK_IDS,
    *SPRINT34_TAFSIR_QIRAAT_SOURCE_BOOK_IDS,
    *SPRINT34_KALAM_USUL_SOURCE_BOOK_IDS,
    *TIER23_QUARANTINE_ESHIA_SOURCE_BOOK_IDS,
    *AB_LIBRARY_SOURCE_BOOK_IDS,
    *EXTERNAL_LOCAL_AUDIT_SOURCE_BOOK_IDS,
)

# Sunni biographical dictionaries, held only to identify the Sunni transmitters
# in Shiʿi chains. Not audit sources: sweeps of the Imami rijal spine skip them.
SUNNI_RIJAL_SOURCE_BOOK_IDS = (
    "40205",  # al-Jarh wa-l-Ta'dil (Ibn Abi Hatim)
    "40341",  # Tahdhib al-Tahdhib (Ibn Hajar)
    "22013",  # Ta'rikh Baghdad (al-Khatib al-Baghdadi)
    "40424",  # Lisan al-Mizan (Ibn Hajar)
    "40200",  # al-Thiqat (Ibn Hibban)
    "40173",  # al-Isaba (Ibn Hajar)
)

BIHAR_DAR_IHYA_SOURCE_BOOK_ID = "71860"

# All 102 segmented Stage-2 hadith & classical report collections in `staged_reports`
# (45 Tier 1B/1C chained classical collections + 57 segmented collections/compendia).
SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS: tuple[str, ...] = (
    "10050", "10107", "10112", "10267", "10412", "10414", "10419", "10565",
    "11001", "11012", "11013", "11015", "11025", "12008", "12013", "12015",
    "12024", "12538", "13244", "14032", "15015", "15032", "15033", "15035",
    "15046", "15047", "15052", "15056", "15078", "15084", "15101", "15102",
    "15107", "15126", "15136", "15139", "15151", "15165", "15191", "15197",
    "15213", "15220", "15224", "15226", "15235", "15249", "15253", "15254",
    "15255", "15257", "15269", "15339", "16007", "16013", "16028", "16045",
    "16054", "16063", "16066", "27013", "27025", "27033", "27035", "27036",
    "27040", "27041", "27045", "27046", "27047", "27049", "27083", "27170",
    "27186", "27197", "27725", "27788", "70349", "71401", "71404", "71405",
    "71423", "71525", "71542", "71546", "71551", "71561", "71576", "71659",
    "71660", "71664", "86022", "86423", "86532", "86593", "86666", "86698",
    "86805", "86827", "86840", "86907", "ab:4860", "sayyari:qiraat",
)

ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS: tuple[str, ...] = (
    *CANONICAL_FOUR_BOOK_SOURCE_IDS,
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,
    *SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS,
)

_SEGMENTED_STAGED_SET = frozenset(SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS)

# Non-hadith reference books (rijal spine, kalam/usul treatises, qira'at grammars)
# remain isolated from the public hadith library catalogue, whereas all 107
# segmented hadith collections are published with clickable chains & lineage.
NON_PUBLIC_STAGED_REFERENCE_SOURCE_BOOK_IDS: tuple[str, ...] = tuple(
    sid for sid in STAGED_AUDIT_SOURCE_BOOK_IDS if sid not in _SEGMENTED_STAGED_SET
)

# Every source id hidden from readers, for whatever reason. The catalogue, the
# book pages, search and the stat tiles must all agree: a book the catalogue
# refuses to list should not be reachable by searching for it either.
HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS = (
    *CATALOG_EXCLUDED_SOURCE_BOOK_IDS,
    *UNPUBLISHED_SOURCE_BOOK_IDS,
    *EXTERNAL_RIJAL_SOURCE_BOOK_IDS,
    *NON_PUBLIC_STAGED_REFERENCE_SOURCE_BOOK_IDS,
    *SUNNI_RIJAL_SOURCE_BOOK_IDS,
)

# Quarantined works excluded by default from audit_claim_cluster, MCP search_library,
# and full-corpus forensic sweeps unless `include_quarantined=True` is explicitly set.
QUARANTINED_SOURCE_BOOK_IDS: tuple[str, ...] = (
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,  # Bihar al-Anwar (late Safavid compendium)
    "12013",  # Tafsir al-'Ayyashi (QUARANTINE: stripped chains, text-only)
    "ab:13367",
    "ab:2975",
    *TIER23_QUARANTINE_ESHIA_SOURCE_BOOK_IDS,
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
