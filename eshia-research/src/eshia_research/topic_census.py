"""Full-shelf belief & fiqh topic census across all split Shia hadith books.

Searches 100% of split hadith reports in `eshia_research.db` (Four Books +
45 early Stage 2 chained works + Bihar al-Anwar + 57 fiqh/aqida/tafsir
compendia such as Wasa'il al-Shi'a, Mustadrak al-Wasa'il, Jami' Ahadith
al-Shi'a, al-Wafi, al-Burhan, Nur al-Thaqalayn, Ithbat al-Hudat, Nahj
al-Balagha, Kitab Sulaym, al-Ihtijaj, Tuhaf al-'Uqul, etc.) in strictly
read-only mode (`mode=ro` + `PRAGMA query_only = ON`).

Design principles:
1. Imam-first, scholar-free primary evidence: surfaces the attributed words of
   the Prophet and Imams directly, keeping later scholarly gradings (Majlisi,
   Behbudi) as labelled metadata rather than hiding weak or opposing reports.
2. Multi-channel retrieval: combines normalised Arabic FTS5 text queries with
   chapter/bab heading sweeps across `hadiths.section_title`, structured
   `topics`, `thaqalayn_structure_maps`, and `staged_reports.metadata_json`
   (`$.chapter`), plus ditto-matn (`مثله`/`نحوه`) resolution.
3. Cross-compendium deduplication & orphan detection (via `report_groups.py`):
   collapses secondary re-quotes in Wasa'il / Wafi / Jami' / Bihar / Burhan /
   Nur under their earliest surviving primary witness so witness/chain counts
   are never inflated, while surfacing late-only orphan reports alongside the
   sources those late compendia cite.
4. Transparent coverage & empirical blind chapter-recall benchmark: every
   response reports exact books/reports searched and supports blind recall
   testing (masking chapter titles to measure how much text-only + parallel
   search recovers).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
import hashlib
import json
import re
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session, joinedload

from eshia_research.corpus import (
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,
    CANONICAL_FOUR_BOOK_SOURCE_IDS,
    STAGE2_CHAINED_SOURCE_BOOK_IDS,
)
from eshia_research.discourse_layers import (
    extract_transmitted_matn_norm,
    segment_hadith_discourse,
)
from eshia_research.effective_reports import get_effective_hadith_text, is_retired_hadith
from eshia_research.fts import (
    FTS_HADITHS_TABLE,
    FTS_STAGED_REPORTS_TABLE,
    _expand_definite_proclitics,
    _hadiths_fts_has_compiler_col,
    fts_table_exists,
    is_sqlite,
    search_hadiths_fts,
    search_staged_reports_fts,
)
from eshia_research.mcp.audit import quarantined_source_book_ids
from eshia_research.models import (
    Book,
    Chain,
    Hadith,
    HadithGrading,
    HadithSplitReview,
    HadithTopicAssignment,
    HadithTranslation,
    StagedChain,
    StagedReport,
    ThaqalaynStructureMap,
    Topic,
)
from eshia_research.normalise import (
    expand_conjunction_variants,
    fold_conjunction_spacing,
    normalise_arabic_persian,
    strip_diacritics,
)
from eshia_research.stage2_extract import COMPILER_DEATH_AH

_REJECTED_HADITH_STATUS = "rejected_non_hadith_fragment"
_SUPPLEMENTAL_LAYERS = frozenset(
    {"modern_mustadrak", "editorial_supplement", "author_commentary"}
)
_DITTO_MATN_RE = re.compile(
    r"^\W*(?:مثله|نحوه|مثل ذلك|بمثل ذلك|مثله سواء|بمعناه)\W*$"
)

# Ordered most-specific first so "أبو الحسن الثالث" matches al-Hadi before generic "أبو الحسن".
_SPEAKER_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = tuple(
    (key, label, re.compile(normalise_arabic_persian(pattern)))
    for key, label, pattern in (
        (
            "prophet",
            "Prophet Muḥammad (ص)",
            r"(?:رسول الله|النبي|نبي الله)",
        ),
        (
            "fatima",
            "Fāṭima al-Zahrāʾ (ع)",
            r"(?:فاطمة الزهراء|فاطمة بنت رسول الله|سيدة نساء العالمين)",
        ),
        (
            "ali",
            "Imam ʿAlī Amīr al-Muʾminīn (ع)",
            r"(?:امير المؤمنين|علي بن ابي طالب|(?:ابو|ابي) الحسن علي(?!\s+بن\s+(?!ابي\s+طالب)))",
        ),
        (
            "hasan",
            "Imam al-Ḥasan b. ʿAlī (ع)",
            r"(?:الحسن بن علي بن ابي طالب|(?:ابو|ابي) محمد الحسن\s+بن\s+علي(?!\s+العسكري))",
        ),
        (
            "mahdi",
            "Twelfth Imam / Ṣāḥib al-Zamān (ع)",
            r"(?:صاحب الزمان|صاحب الدار|الناحية المقدسة|الحجة بن الحسن|توقيعا نسخته)",
        ),
        (
            "husayn",
            "Imam al-Ḥusayn b. ʿAlī (ع)",
            r"(?:الحسين بن علي|ابي عبد الله الحسين|ابو عبد الله الحسين)",
        ),
        (
            "sajjad",
            "Imam ʿAlī b. al-Ḥusayn al-Sajjād (ع)",
            r"(?:علي بن الحسين|زين العابدين|السجاد)",
        ),
        (
            "jawad",
            "Imam Muḥammad al-Jawād (ع)",
            r"(?:ابي جعفر الثاني|ابو جعفر الثاني|محمد بن علي الجواد|الجواد)",
        ),
        (
            "hadi",
            "Imam ʿAlī al-Hādī (ع)",
            r"(?:ابي الحسن الثالث|ابو الحسن الثالث|ابي الحسن العسكري|علي بن محمد الهادي|الهادي)",
        ),
        (
            "askari",
            "Imam al-Ḥasan al-ʿAskarī (ع)",
            r"(?:ابي محمد العسكري|ابو محمد العسكري|الحسن العسكري)",
        ),
        (
            "rida",
            "Imam ʿAlī al-Riḍā (ع)",
            r"(?:ابي الحسن الرضا|ابو الحسن الرضا|الرضا|ابي الحسن الثاني|ابو الحسن الثاني|علي بن موسى)",
        ),
        (
            "kazim",
            "Imam Mūsā al-Kāẓim (ع)",
            r"(?:ابي الحسن الاول|ابو الحسن الاول|ابي الحسن موسى|ابو الحسن موسى|موسى بن جعفر|الكاظم|العبد الصالح)",
        ),
        (
            "baqir_or_sadiq",
            "Imam al-Bāqir or al-Ṣādiq (`أحدهما` ع)",
            r"(?:عن احدهما|قال احدهما|سالت احدهما)",
        ),
        (
            "sadiq",
            "Imam Jaʿfar al-Ṣādiq (ع)",
            r"(?:ابي عبد الله|ابو عبد الله|ابا عبد الله|جعفر بن محمد|الصادق)",
        ),
        (
            "baqir",
            "Imam Muḥammad al-Bāqir (ع)",
            r"(?:ابي جعفر|ابو جعفر|ابا جعفر|محمد بن علي الباقر|الباقر)",
        ),
        (
            "abu_hasan_unspecified",
            "Abū al-Ḥasan (al-Kāẓim / al-Riḍā / al-Hādī ع)",
            r"(?:ابي الحسن|ابو الحسن|ابا الحسن)",
        ),
    )
)


def infer_attributed_speaker(
    isnad_raw: str | None,
    matn_raw: str | None,
) -> dict[str, str]:
    """Identify the attributed Prophet/Imam speaker from chain terminal & matn opening."""
    tail_isnad = normalise_arabic_persian(strip_diacritics((isnad_raw or "")[-220:]))
    head_matn = normalise_arabic_persian(strip_diacritics((matn_raw or "")[:240]))
    # Check chain terminal first, then matn opening
    for window in (tail_isnad, head_matn):
        if not window:
            continue
        for key, label, pat in _SPEAKER_PATTERNS:
            if pat.search(window):
                return {"speaker_key": key, "speaker_label": label}
    return {"speaker_key": "unattributed", "speaker_label": "Unattributed / unspecified"}


def _fallback_classify_stratum(
    source_book_id: str,
    tier: str | None = None,
    layer: str | None = None,
) -> str:
    if layer in _SUPPLEMENTAL_LAYERS:
        return "editorial_or_supplement"
    if source_book_id in CANONICAL_FOUR_BOOK_SOURCE_IDS:
        return "four_books"
    q_ids = quarantined_source_book_ids()
    if (
        source_book_id in STAGE2_CHAINED_SOURCE_BOOK_IDS
        and source_book_id not in q_ids
        and source_book_id != BIHAR_DAR_IHYA_SOURCE_BOOK_ID
    ):
        return "stage2_primary"
    if tier in ("1B", "1C") and source_book_id not in q_ids:
        return "stage2_primary"
    return "secondary_collection"


def _get_report_groups_api():
    """Import `report_groups` when present, falling back cleanly during bootstrap."""
    try:
        from eshia_research import report_groups as rg

        return rg
    except ImportError:
        return None


@dataclass
class FallbackReportItem:
    uid: str
    source_book_id: str
    book_title_ar: str = ""
    stratum: str = "secondary_collection"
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


@dataclass
class FallbackReportGroup:
    group_id: int
    origin_class: str
    canonical_head: Any
    primary_witnesses: list[Any]
    secondary_citations: list[Any]
    cited_sources: list[str] = field(default_factory=list)
    match_methods: list[str] = field(default_factory=list)


def _fallback_group_reports(items: Sequence[Any]) -> list[FallbackReportGroup]:
    """Minimal normalized fingerprint grouper used only if `report_groups.py` is absent."""
    buckets: dict[str, list[Any]] = defaultdict(list)
    for it in items:
        norm = normalise_arabic_persian(strip_diacritics(it.matn_norm or it.matn_raw or ""))
        norm = re.sub(r"[^\w\s]", " ", norm)
        words = [w for w in norm.split() if len(w) > 1]
        fp = " ".join(words[:40]) if len(words) >= 6 else f"__short__{it.uid}"
        buckets[fp].append(it)

    groups: list[FallbackReportGroup] = []
    for idx, members in enumerate(buckets.values(), start=1):
        prim = [m for m in members if m.stratum in ("four_books", "stage2_primary")]
        sec = [m for m in members if m.stratum not in ("four_books", "stage2_primary")]
        ordered = sorted(
            prim or members,
            key=lambda m: (
                0 if m.stratum == "four_books" else (1 if m.stratum == "stage2_primary" else 2),
                m.compiler_death_ah or 9999,
                m.uid,
            ),
        )
        origin = "early_primary" if prim else "late_compendium_orphan"
        groups.append(
            FallbackReportGroup(
                group_id=idx,
                origin_class=origin,
                canonical_head=ordered[0],
                primary_witnesses=prim,
                secondary_citations=sec,
                cited_sources=[],
                match_methods=["fallback_fingerprint"],
            )
        )
    return groups


def compute_corpus_coverage_summary(db: Session) -> dict[str, Any]:
    """Return exact denominator counts of split books, split reports, and reference books."""
    fb_rows = db.execute(
        select(Book.source_book_id, func.count(Hadith.id))
        .join(Hadith, Hadith.book_id == Book.id)
        .where(func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS)
        .group_by(Book.source_book_id)
    ).all()
    hadith_books = {str(sbid): int(cnt) for sbid, cnt in fb_rows}

    sr_rows = db.execute(
        select(StagedReport.source_book_id, StagedReport.tier, func.count(StagedReport.id))
        .group_by(StagedReport.source_book_id, StagedReport.tier)
    ).all()
    stage2_primary_books: dict[str, int] = {}
    collection_books: dict[str, int] = {}
    q_ids = quarantined_source_book_ids()
    for sbid, tier, cnt in sr_rows:
        sbid_s = str(sbid)
        if tier in ("1B", "1C") and sbid_s not in q_ids:
            stage2_primary_books[sbid_s] = stage2_primary_books.get(sbid_s, 0) + int(cnt)
        else:
            collection_books[sbid_s] = collection_books.get(sbid_s, 0) + int(cnt)

    four_books_only = {
        k: v for k, v in hadith_books.items() if k in CANONICAL_FOUR_BOOK_SOURCE_IDS
    }
    bihar_count = hadith_books.get(BIHAR_DAR_IHYA_SOURCE_BOOK_ID, 0)

    all_split_book_ids = (
        set(hadith_books.keys())
        | set(stage2_primary_books.keys())
        | set(collection_books.keys())
    )
    total_split_reports = (
        sum(hadith_books.values())
        + sum(stage2_primary_books.values())
        + sum(collection_books.values())
    )
    books_with_pages = int(
        db.scalar(
            text("SELECT COUNT(DISTINCT book_id) FROM pages")
        )
        or 0
    )

    return {
        "total_split_hadith_books": len(all_split_book_ids),
        "total_split_reports": total_split_reports,
        "four_books": {
            "books": len(four_books_only),
            "reports": sum(four_books_only.values()),
        },
        "stage2_early_primary": {
            "books": len(stage2_primary_books),
            "reports": sum(stage2_primary_books.values()),
        },
        "bihar_al_anwar": {
            "books": 1 if bihar_count else 0,
            "reports": bihar_count,
        },
        "other_split_collections": {
            "books": len(collection_books),
            "reports": sum(collection_books.values()),
        },
        "total_books_with_pages_in_library": books_with_pages,
        "unsplit_books_note": (
            "Unsplit books in `pages` are biographical rijāl dictionaries, kalām/uṣūl "
            "monographs, qirāʾāt controls, and general library reference works (searchable "
            "via `search_reference_texts`), not primary hadith collections."
        ),
    }


def _match_hadiths_fts_matn_isnad_only(
    db: Session,
    query: str,
    *,
    source_book_ids: Sequence[str] | None,
    exclude_source_book_ids: Sequence[str] | None,
    limit: int,
    phrase: bool,
) -> list[int]:
    """Search `hadiths_fts` strictly on `isnad_norm` and `matn_norm` (no `section_norm` leak)."""
    from eshia_research.fts import build_fts_match_expression

    expr = build_fts_match_expression(
        query, phrase=phrase, column="{isnad_norm matn_norm}"
    )
    if not expr or not fts_table_exists(db, FTS_HADITHS_TABLE):
        return []
    params: dict[str, object] = {"match_expr": expr, "limit": max(1, limit)}
    where_parts = [f"{FTS_HADITHS_TABLE} MATCH :match_expr"]
    if source_book_ids:
        placeholders = []
        for idx, sid in enumerate(source_book_ids):
            key = f"sb_{idx}"
            placeholders.append(f":{key}")
            params[key] = sid
        where_parts.append(f"source_book_id IN ({', '.join(placeholders)})")
    if exclude_source_book_ids:
        placeholders = []
        for idx, sid in enumerate(exclude_source_book_ids):
            key = f"ex_{idx}"
            placeholders.append(f":{key}")
            params[key] = sid
        where_parts.append(f"source_book_id NOT IN ({', '.join(placeholders)})")
    bm25_weights = (
        "1.0, 2.0, 0.0, 0.0" if _hadiths_fts_has_compiler_col(db) else "1.0, 2.0, 0.0"
    )
    sql = (
        f"SELECT hadith_id FROM {FTS_HADITHS_TABLE} "
        f"WHERE {' AND '.join(where_parts)} "
        f"ORDER BY bm25({FTS_HADITHS_TABLE}, {bm25_weights}) "
        f"LIMIT :limit"
    )
    return [int(r[0]) for r in db.execute(text(sql), params).fetchall()]


def _match_hadiths_sql_fallback(
    db: Session,
    norm_q: str,
    *,
    source_book_ids: Sequence[str] | None,
    limit: int,
) -> list[int]:
    q_variants = expand_conjunction_variants(norm_q)
    like_clauses = [
        clause
        for qv in q_variants
        for clause in (
            Hadith.matn_normalised.like(f"%{qv}%"),
            Hadith.full_text_normalised.like(f"%{qv}%"),
        )
    ]
    stmt = (
        select(Hadith.id, Book.source_book_id, Hadith.isnad_normalised, Hadith.matn_raw)
        .join(Book, Book.id == Hadith.book_id)
        .where(
            func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS,
            or_(*like_clauses),
        )
        .limit(limit * 2)
    )
    if source_book_ids:
        stmt = stmt.where(Book.source_book_id.in_(list(source_book_ids)))
    out: list[int] = []
    for hid, sbid, isnad_n, m_raw in db.execute(stmt):
        trans_n = extract_transmitted_matn_norm(str(sbid or ""), m_raw)
        hay = f"{isnad_n or ''} {trans_n}"
        if any(qv in hay for qv in q_variants):
            out.append(int(hid))
            if len(out) >= limit:
                break
    return out


def _match_staged_sql_fallback(
    db: Session,
    norm_q: str,
    *,
    source_book_ids: Sequence[str] | None,
    limit: int,
) -> list[int]:
    q_variants = expand_conjunction_variants(norm_q)
    stmt = (
        select(StagedReport.id)
        .where(or_(*(StagedReport.matn_norm.like(f"%{qv}%") for qv in q_variants)))
        .limit(limit)
    )
    if source_book_ids:
        stmt = stmt.where(StagedReport.source_book_id.in_(list(source_book_ids)))
    return [int(r) for r in db.scalars(stmt)]


def _norm_chapter_text(text_val: str | None) -> str:
    if not text_val:
        return ""
    norm = normalise_arabic_persian(strip_diacritics(text_val)).replace("\u200c", "")
    return fold_conjunction_spacing(" ".join(norm.split())).lower()


def _matching_hadith_section_titles(
    db: Session,
    cues: Sequence[str],
    *,
    allowed_sbids: Sequence[str] | None = None,
    excluded_sbids: Sequence[str] | None = None,
) -> dict[str, set[str]]:
    """Map raw `Hadith.section_title` -> matched cue tags using diacritic-stripped matching."""
    norm_cues = [(c, _norm_chapter_text(c)) for c in cues if _norm_chapter_text(c)]
    if not norm_cues:
        return {}
    stmt = (
        select(Hadith.section_title)
        .join(Book, Book.id == Hadith.book_id)
        .where(
            Hadith.section_title.isnot(None),
            func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS,
        )
        .distinct()
    )
    if allowed_sbids:
        stmt = stmt.where(Book.source_book_id.in_(list(allowed_sbids)))
    if excluded_sbids:
        stmt = stmt.where(Book.source_book_id.notin_(list(excluded_sbids)))
    matched: dict[str, set[str]] = defaultdict(set)
    for (raw_sec,) in db.execute(stmt):
        if not raw_sec:
            continue
        nsec = _norm_chapter_text(str(raw_sec))
        for raw_cue, ncue in norm_cues:
            if ncue in nsec:
                matched[str(raw_sec)].add(f"chapter:{raw_cue}")
    return matched


def _matching_staged_chapters(
    db: Session,
    cues: Sequence[str],
    *,
    allowed_sbids: Sequence[str] | None = None,
    excluded_sbids: Sequence[str] | None = None,
) -> dict[str, set[str]]:
    """Map raw `StagedReport.metadata_json['$.chapter']` -> matched cue tags (diacritic-stripped)."""
    if not is_sqlite(db):
        return {}
    norm_cues = [(c, _norm_chapter_text(c)) for c in cues if _norm_chapter_text(c)]
    if not norm_cues:
        return {}
    ch_expr = func.json_extract(StagedReport.metadata_json, "$.chapter")
    stmt = select(ch_expr).where(ch_expr.isnot(None)).distinct()
    if allowed_sbids:
        stmt = stmt.where(StagedReport.source_book_id.in_(list(allowed_sbids)))
    if excluded_sbids:
        stmt = stmt.where(StagedReport.source_book_id.notin_(list(excluded_sbids)))
    matched: dict[str, set[str]] = defaultdict(set)
    for (raw_ch,) in db.execute(stmt):
        if not raw_ch:
            continue
        nch = _norm_chapter_text(str(raw_ch))
        for raw_cue, ncue in norm_cues:
            if ncue in nch:
                matched[str(raw_ch)].add(f"chapter:{raw_cue}")
    return matched


def _is_masked_chapter(
    chapter_text: str | None,
    blind_masks: Sequence[str] | None,
) -> bool:
    if not blind_masks or not chapter_text:
        return False
    norm_ch = _norm_chapter_text(chapter_text)
    for mask in blind_masks:
        m_norm = _norm_chapter_text(mask)
        if m_norm and m_norm in norm_ch:
            return True
    return False


def retrieve_topic_items(
    db: Session,
    *,
    queries: Sequence[str],
    chapter_cues: Sequence[str] | None = None,
    source_book_ids: Sequence[str] | None = None,
    include_collections: bool = True,
    include_supplemental_layers: bool = False,
    use_chapter_channel: bool = True,
    blind_exclude_chapter_patterns: Sequence[str] | None = None,
    per_query_fts_limit: int = 5000,
) -> tuple[list[Any], dict[str, Any]]:
    """Retrieve all matching reports across all 107 split books (text + chapter channels)."""
    rg = _get_report_groups_api()
    ItemCls = rg.ReportItem if rg is not None else FallbackReportItem
    classify_fn = (
        rg.classify_book_stratum if rg is not None else _fallback_classify_stratum
    )
    coll_deaths: dict[str, int] = (
        dict(getattr(rg, "COLLECTION_DEATH_AH", {})) if rg is not None else {}
    )

    clean_queries = [q.strip() for q in queries if q and q.strip()]
    raw_cues = chapter_cues if chapter_cues is not None else clean_queries
    clean_cues = (
        [c.strip() for c in raw_cues if c and c.strip()]
        if use_chapter_channel
        else []
    )

    allowed_sbids = list(source_book_ids) if source_book_ids else None
    excluded_sbids: list[str] = []
    if not include_collections:
        q_ids = set(quarantined_source_book_ids()) | {BIHAR_DAR_IHYA_SOURCE_BOOK_ID}
        excluded_sbids = sorted(q_ids)

    hadith_channels: dict[int, set[str]] = defaultdict(set)
    staged_channels: dict[int, set[str]] = defaultdict(set)

    has_h_fts = fts_table_exists(db, FTS_HADITHS_TABLE)
    has_sr_fts = fts_table_exists(db, FTS_STAGED_REPORTS_TABLE)

    # Channel 1: Text search (FTS5 when available, SQL LIKE fallback for in-memory tests)
    allow_topic_lexical_fallback = chapter_cues is None or len(clean_cues) > 0
    _STOP_PARTICLES_NORM = frozenset(
        normalise_arabic_persian(x)
        for x in ("من", "في", "على", "عن", "إلى", "و", "أو", "ما", "لا", "إلا", "أن", "إن")
    )

    _poss_suffixes = tuple(
        normalise_arabic_persian(s) for s in ("نا", "كم", "هم", "هن", "ها", "ي", "ه", "ك")
    )
    _neg_proclitic_map: dict[str, tuple[str, ...]] = {
        normalise_arabic_persian(k): tuple(normalise_arabic_persian(v) for v in vals)
        for k, vals in {
            "لا": ("لا", "ولا", "فلا", "ألا"),
            "ولا": ("ولا", "لا", "فلا"),
            "فلا": ("فلا", "لا", "ولا"),
            "لم": ("لم", "ولم", "فلم", "ألم"),
            "ولم": ("ولم", "لم", "فلم"),
            "لن": ("لن", "ولن", "فلن"),
            "ليس": ("ليس", "وليس", "فليس"),
            "فليس": ("فليس", "ليس", "وليس"),
            "وليس": ("وليس", "ليس", "فليس"),
        }.items()
    }
    _imperfect_ya = normalise_arabic_persian("ي")
    _imperfect_ta = normalise_arabic_persian("ت")
    _al_pref = normalise_arabic_persian("ال")
    _ist_ta = normalise_arabic_persian("تست")
    _ist_ya = normalise_arabic_persian("يست")

    def _imperfect_verb_alternates(word: str) -> list[str]:
        """Generate bounded 2nd/3rd-person imperfect verb prefix variants (`تنقض` <-> `ينقض`)."""
        if len(word) < 3 or len(word) > 6 or word.startswith(_al_pref):
            return []
        first = word[0]
        if first not in (_imperfect_ta, _imperfect_ya):
            return []
        # Exclude `تفعيل` (`توقيع`, `تفسير`, `تحريم`) and `تفاعل` (`تعارض`, `تنافي`) verbal nouns
        if first == _imperfect_ta and len(word) >= 5:
            if word[-2] == _imperfect_ya or word[2] == normalise_arabic_persian("ا"):
                return []
        other_pref = _imperfect_ya if first == _imperfect_ta else _imperfect_ta
        eligible = (
            len(word) in (3, 4)
            or (len(word) == 5 and word[2] == _imperfect_ta)
            or (len(word) == 6 and word.startswith((_ist_ta, _ist_ya)))
        )
        if not eligible:
            return []
        swapped = other_pref + word[1:]
        alts = [swapped]
        if len(word) == 4:
            hu = normalise_arabic_persian("ه")
            alts.extend([word + hu, swapped + hu])
        return alts

    def _token_variants(tok: str) -> list[str]:
        if tok in _neg_proclitic_map:
            return list(_neg_proclitic_map[tok])
        variants: list[str] = [tok]
        variants.extend(_expand_definite_proclitics(tok))
        # Strip leading proclitics `و/ف/ب/ك/ل`
        base = tok
        if len(base) >= 5 and base.startswith(normalise_arabic_persian("لل")):
            base = _al_pref + base[2:]
            variants.append(base)
            variants.extend(_expand_definite_proclitics(base))
        elif len(base) >= 4 and base[0] in tuple(normalise_arabic_persian(c) for c in ("و", "ف", "ب", "ك", "ل")):
            stripped_p = base[1:]
            if len(stripped_p) >= 3 and (stripped_p.startswith(_al_pref) or len(base) >= 5):
                variants.append(stripped_p)
                variants.extend(_expand_definite_proclitics(stripped_p))
                base = stripped_p
        # Imperfect verb prefix alternation (`تنقض` <-> `ينقض`, `تبطل` <-> `يبطل`)
        for v_alt in _imperfect_verb_alternates(base):
            variants.append(v_alt)
        # Strip trailing possessive/object pronouns (`شفاعتنا` -> `شفاعة`; `ينقضه` -> `ينقض`/`تنقض`)
        for suf in _poss_suffixes:
            if len(base) >= len(suf) + 3 and base.endswith(suf):
                stem = base[: -len(suf)]
                for alt_suf in _poss_suffixes:
                    variants.append(stem + alt_suf)
                if stem.endswith(normalise_arabic_persian("ت")):
                    ta_stem = stem[:-1] + normalise_arabic_persian("ة")
                    variants.append(ta_stem)
                    variants.append(_al_pref + ta_stem)
                else:
                    variants.append(stem)
                    variants.append(_al_pref + stem)
                    for v_alt in _imperfect_verb_alternates(stem):
                        variants.append(v_alt)
                break
        return list(dict.fromkeys(v for v in variants if len(v) >= 2))

    def _query_needs_morphological_union(raw_q: str) -> bool:
        norm_toks = re.findall(
            r"[\u0621-\u064a\u06a9\u06cc]+",
            normalise_arabic_persian(strip_diacritics(raw_q)),
        )
        if len(norm_toks) < 2:
            return False
        if norm_toks[0] in _neg_proclitic_map:
            return True
        return any(bool(_imperfect_verb_alternates(t)) for t in norm_toks if t not in _STOP_PARTICLES_NORM)

    def _expand_possessive_and_proclitic_fts_expr(raw_q: str, col_scope: str | None) -> str:
        norm_toks = [
            t.replace('"', "")
            for t in re.findall(r"[\u0621-\u064a\u06a9\u06cc]+", normalise_arabic_persian(strip_diacritics(raw_q)))
        ]
        content_toks = [t for t in norm_toks if len(t) >= 3 and t not in _STOP_PARTICLES_NORM]
        has_neg = any(t in _neg_proclitic_map for t in norm_toks)
        if len(content_toks) < 3 and not (len(content_toks) == 2 and (has_neg or _query_needs_morphological_union(raw_q))):
            return ""
        unit_exprs: list[str] = []
        if len(content_toks) == 2 and has_neg:
            neg_forms = list(dict.fromkeys(
                normalise_arabic_persian(x)
                for x in ("لا", "ولا", "فلا", "ألا", "ليس", "فليس", "وليس", "لم", "ولم", "فلم")
            ))
            unit_exprs.append("(" + " OR ".join(f'"{v}"' for v in neg_forms) + ")")
        for tok in content_toks:
            uniq_v = [v for v in _token_variants(tok) if len(v) >= 3][:12]
            if not uniq_v:
                continue
            if len(uniq_v) == 1:
                unit_exprs.append(f'"{uniq_v[0]}"')
            else:
                unit_exprs.append("(" + " OR ".join(f'"{v}"' for v in uniq_v) + ")")
        if len(unit_exprs) < 2:
            return ""
        joined = " AND ".join(unit_exprs)
        return f"{col_scope} : ({joined})" if col_scope else joined

    for q in clean_queries:
        norm_q = normalise_arabic_persian(strip_diacritics(q))
        if not norm_q:
            continue
        is_multi_word = len(fold_conjunction_spacing(norm_q).split()) >= 2

        def _run_hadith_fts_for_q(use_phrase: bool) -> list[int]:
            if not has_h_fts:
                return _match_hadiths_sql_fallback(
                    db, norm_q, source_book_ids=allowed_sbids, limit=per_query_fts_limit
                )
            if not use_chapter_channel or blind_exclude_chapter_patterns:
                return _match_hadiths_fts_matn_isnad_only(
                    db,
                    q,
                    source_book_ids=allowed_sbids,
                    exclude_source_book_ids=excluded_sbids or None,
                    limit=per_query_fts_limit,
                    phrase=use_phrase,
                )
            return search_hadiths_fts(
                db,
                q,
                source_book_ids=allowed_sbids,
                exclude_source_book_ids=excluded_sbids or None,
                limit=per_query_fts_limit,
                phrase=use_phrase,
            )

        def _run_staged_fts_for_q(use_phrase: bool) -> list[int]:
            if not has_sr_fts:
                return _match_staged_sql_fallback(
                    db, norm_q, source_book_ids=allowed_sbids, limit=per_query_fts_limit
                )
            return search_staged_reports_fts(
                db,
                q,
                source_book_ids=allowed_sbids,
                exclude_source_book_ids=excluded_sbids or None,
                limit=per_query_fts_limit,
                phrase=use_phrase,
            )

        h_ids = _run_hadith_fts_for_q(is_multi_word)
        sr_ids = _run_staged_fts_for_q(is_multi_word)

        # Tier 1 fallback: non-phrase multi-word AND when strict phrase order yielded 0 primary hadiths
        if is_multi_word and allow_topic_lexical_fallback and not h_ids and (has_h_fts or has_sr_fts):
            h_ids = list(dict.fromkeys([*h_ids, *_run_hadith_fts_for_q(False)]))
            if not sr_ids:
                sr_ids = _run_staged_fts_for_q(False)

        base_h_set = set(h_ids)
        base_sr_set = set(sr_ids)
        morph_only_h: set[int] = set()
        morph_only_sr: set[int] = set()

        # Tier 2 expansion: morphological (2nd/3rd-person imperfect verb `تنقض` <-> `ينقض`),
        # proclitic (`لا` <-> `ولا`/`فلا`, `بالشك` <-> `الشك`), and possessive variants.
        # Runs whenever primary hits are sparse (<5) or the query carries an inflected verb/negation particle.
        needs_morph = _query_needs_morphological_union(q)
        was_totally_empty = not h_ids and not sr_ids
        if is_multi_word and allow_topic_lexical_fallback and (
            was_totally_empty or needs_morph or len(h_ids) < 5
        ):
            if has_h_fts:
                has_comp_col = _hadiths_fts_has_compiler_col(db)
                h_scope = (
                    "{isnad_norm matn_norm}"
                    if (not use_chapter_channel or blind_exclude_chapter_patterns)
                    else ("{isnad_norm matn_norm section_norm}" if has_comp_col else None)
                )
                expr_h = _expand_possessive_and_proclitic_fts_expr(q, h_scope)
                if expr_h:
                    p_h: dict[str, Any] = {"m": expr_h, "lim": max(1, per_query_fts_limit)}
                    w_h = [f"{FTS_HADITHS_TABLE} MATCH :m"]
                    if allowed_sbids:
                        phs = [f":sb_{i}" for i in range(len(allowed_sbids))]
                        p_h.update({f"sb_{i}": s for i, s in enumerate(allowed_sbids)})
                        w_h.append(f"source_book_id IN ({', '.join(phs)})")
                    if excluded_sbids:
                        phs = [f":ex_{i}" for i in range(len(excluded_sbids))]
                        p_h.update({f"ex_{i}": s for i, s in enumerate(excluded_sbids)})
                        w_h.append(f"source_book_id NOT IN ({', '.join(phs)})")
                    extra_h = [
                        int(r[0])
                        for r in db.execute(
                            text(f"SELECT hadith_id FROM {FTS_HADITHS_TABLE} WHERE {' AND '.join(w_h)} LIMIT :lim"),
                            p_h,
                        ).fetchall()
                    ]
                    if not was_totally_empty:
                        morph_only_h.update(x for x in extra_h if x not in base_h_set)
                    h_ids = list(dict.fromkeys([*h_ids, *extra_h]))
            if has_sr_fts and (not sr_ids or needs_morph):
                expr_s = _expand_possessive_and_proclitic_fts_expr(q, None)
                if expr_s:
                    p_s: dict[str, Any] = {"m": expr_s, "lim": max(1, per_query_fts_limit)}
                    w_s = [f"{FTS_STAGED_REPORTS_TABLE} MATCH :m"]
                    if allowed_sbids:
                        phs = [f":sb_{i}" for i in range(len(allowed_sbids))]
                        p_s.update({f"sb_{i}": s for i, s in enumerate(allowed_sbids)})
                        w_s.append(f"source_book_id IN ({', '.join(phs)})")
                    if excluded_sbids:
                        phs = [f":ex_{i}" for i in range(len(excluded_sbids))]
                        p_s.update({f"ex_{i}": s for i, s in enumerate(excluded_sbids)})
                        w_s.append(f"source_book_id NOT IN ({', '.join(phs)})")
                    extra_sr = [
                        int(r[0])
                        for r in db.execute(
                            text(f"SELECT staged_report_id FROM {FTS_STAGED_REPORTS_TABLE} WHERE {' AND '.join(w_s)} LIMIT :lim"),
                            p_s,
                        ).fetchall()
                    ]
                    if not was_totally_empty:
                        morph_only_sr.update(x for x in extra_sr if x not in base_sr_set)
                    sr_ids = list(dict.fromkeys([*sr_ids, *extra_sr]))
            if not has_h_fts and not has_sr_fts and needs_morph:
                # SQL fallback morphological support for in-memory test DBs without FTS5
                norm_toks_fb = re.findall(r"[\u0621-\u064a\u06a9\u06cc]+", norm_q)
                content_fb = [t for t in norm_toks_fb if len(t) >= 3 and t not in _STOP_PARTICLES_NORM]
                if len(content_fb) >= 2:
                    anchor_alts = [v for v in _token_variants(content_fb[-1]) if len(v) >= 3][:4]
                    for anc in anchor_alts:
                        extra_h_fb = _match_hadiths_sql_fallback(db, anc, source_book_ids=allowed_sbids, limit=per_query_fts_limit)
                        extra_sr_fb = _match_staged_sql_fallback(db, anc, source_book_ids=allowed_sbids, limit=per_query_fts_limit)
                        morph_only_h.update(x for x in extra_h_fb if x not in base_h_set)
                        morph_only_sr.update(x for x in extra_sr_fb if x not in base_sr_set)
                        h_ids = list(dict.fromkeys([*h_ids, *extra_h_fb]))
                        sr_ids = list(dict.fromkeys([*sr_ids, *extra_sr_fb]))

        for hid in h_ids:
            hadith_channels[hid].add(f"text_morph:{q}" if hid in morph_only_h else f"text:{q}")
        for srid in sr_ids:
            staged_channels[srid].add(f"text_morph:{q}" if srid in morph_only_sr else f"text:{q}")

    # Channel 2: Chapter / Bab / Structured Topic sweep (diacritic-normalised)
    if use_chapter_channel and clean_cues:
        matched_h_secs = _matching_hadith_section_titles(
            db,
            clean_cues,
            allowed_sbids=allowed_sbids,
            excluded_sbids=excluded_sbids,
        )
        unmasked_h_secs = [
            sec
            for sec in matched_h_secs
            if not _is_masked_chapter(sec, blind_exclude_chapter_patterns)
        ]
        for i in range(0, len(unmasked_h_secs), 400):
            batch_secs = unmasked_h_secs[i : i + 400]
            h_ch_stmt = (
                select(Hadith.id, Hadith.section_title)
                .join(Book, Book.id == Hadith.book_id)
                .where(
                    func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS,
                    Hadith.section_title.in_(batch_secs),
                )
            )
            if allowed_sbids:
                h_ch_stmt = h_ch_stmt.where(Book.source_book_id.in_(allowed_sbids))
            if excluded_sbids:
                h_ch_stmt = h_ch_stmt.where(Book.source_book_id.notin_(excluded_sbids))
            for hid, sec_title in db.execute(h_ch_stmt):
                hadith_channels[int(hid)].update(matched_h_secs.get(str(sec_title), set()))

        matched_sr_chs = _matching_staged_chapters(
            db,
            clean_cues,
            allowed_sbids=allowed_sbids,
            excluded_sbids=excluded_sbids,
        )
        unmasked_sr_chs = [
            ch
            for ch in matched_sr_chs
            if not _is_masked_chapter(ch, blind_exclude_chapter_patterns)
        ]
        if is_sqlite(db) and unmasked_sr_chs:
            ch_expr = func.json_extract(StagedReport.metadata_json, "$.chapter")
            for i in range(0, len(unmasked_sr_chs), 400):
                batch_chs = unmasked_sr_chs[i : i + 400]
                sr_ch_stmt = select(StagedReport.id, ch_expr).where(
                    ch_expr.in_(batch_chs)
                )
                if allowed_sbids:
                    sr_ch_stmt = sr_ch_stmt.where(StagedReport.source_book_id.in_(allowed_sbids))
                if excluded_sbids:
                    sr_ch_stmt = sr_ch_stmt.where(
                        StagedReport.source_book_id.notin_(excluded_sbids)
                    )
                for srid, ch_val in db.execute(sr_ch_stmt):
                    staged_channels[int(srid)].update(
                        matched_sr_chs.get(str(ch_val), set())
                    )

        for cue in clean_cues:
            norm_cue = normalise_arabic_persian(strip_diacritics(cue))
            cue_low = cue.lower()

            # 2b. Structured Topics & ThaqalaynStructureMap (Arabic + English titles/slugs)
            top_stmt = (
                select(HadithTopicAssignment.hadith_id, Topic.name_en, Topic.name_ar, Topic.slug)
                .join(Topic, Topic.id == HadithTopicAssignment.topic_id)
                .join(Hadith, Hadith.id == HadithTopicAssignment.hadith_id)
                .join(Book, Book.id == Hadith.book_id)
                .where(
                    func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS,
                    or_(
                        func.lower(Topic.name_en).like(f"%{cue_low}%"),
                        func.lower(Topic.slug).like(f"%{cue_low}%"),
                        Topic.name_ar.like(f"%{cue}%"),
                        Topic.search_text.like(f"%{norm_cue}%"),
                    ),
                )
            )
            if allowed_sbids:
                top_stmt = top_stmt.where(Book.source_book_id.in_(allowed_sbids))
            if excluded_sbids:
                top_stmt = top_stmt.where(Book.source_book_id.notin_(excluded_sbids))
            for hid, t_en, t_ar, t_slug in db.execute(top_stmt):
                label = " ".join(x for x in (t_en, t_ar, t_slug) if x)
                if not _is_masked_chapter(label, blind_exclude_chapter_patterns):
                    hadith_channels[int(hid)].add(f"topic:{cue}")

            tsm_stmt = (
                select(ThaqalaynStructureMap.hadith_id, ThaqalaynStructureMap.chapter_name_en)
                .join(Hadith, Hadith.id == ThaqalaynStructureMap.hadith_id)
                .join(Book, Book.id == Hadith.book_id)
                .where(
                    func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS,
                    func.lower(ThaqalaynStructureMap.chapter_name_en).like(f"%{cue_low}%"),
                )
            )
            if allowed_sbids:
                tsm_stmt = tsm_stmt.where(Book.source_book_id.in_(allowed_sbids))
            if excluded_sbids:
                tsm_stmt = tsm_stmt.where(Book.source_book_id.notin_(excluded_sbids))
            for hid, ch_en in db.execute(tsm_stmt):
                if not _is_masked_chapter(ch_en, blind_exclude_chapter_patterns):
                    hadith_channels[int(hid)].add(f"structure:{cue}")

    # Materialize Hadith items (with effective split reviews, ditto-matn resolution, gradings & English translations)
    items: list[Any] = []
    h_ids_sorted = sorted(hadith_channels.keys())
    loaded_hadiths: dict[int, Hadith] = {}
    split_reviews_by_hid: dict[int, HadithSplitReview] = {}
    for i in range(0, len(h_ids_sorted), 500):
        batch = h_ids_sorted[i : i + 500]
        for sr_row in db.scalars(
            select(HadithSplitReview).where(HadithSplitReview.hadith_id.in_(batch))
        ):
            split_reviews_by_hid[sr_row.hadith_id] = sr_row
        for h in db.scalars(
            select(Hadith)
            .options(joinedload(Hadith.book))
            .where(
                Hadith.id.in_(batch),
                func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS,
            )
        ):
            if is_retired_hadith(h, split_reviews_by_hid.get(h.id)):
                continue
            sbid = h.book.source_book_id
            if not include_collections and sbid == BIHAR_DAR_IHYA_SOURCE_BOOK_ID:
                continue
            loaded_hadiths[h.id] = h

    # Resolve ditto-matn ("مثله" / "نحوه") from immediately preceding hadith in same book
    ditto_prev_ids = [
        hid - 1
        for hid, h in loaded_hadiths.items()
        if hid > 1
        and _DITTO_MATN_RE.match(strip_diacritics((h.matn_raw or "").strip()))
        and (hid - 1) not in loaded_hadiths
    ]
    prev_hadith_matn: dict[int, tuple[str, str]] = {}
    for i in range(0, len(ditto_prev_ids), 500):
        for ph in db.scalars(
            select(Hadith).where(Hadith.id.in_(ditto_prev_ids[i : i + 500]))
        ):
            prev_hadith_matn[ph.id] = (
                ph.matn_raw or ph.full_text_raw or "",
                ph.public_id,
            )

    # Batch load gradings & active English translations for matched hadiths
    gradings_by_hid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    trans_by_hid: dict[int, str] = {}
    active_hids = sorted(loaded_hadiths.keys())
    for i in range(0, len(active_hids), 500):
        batch = active_hids[i : i + 500]
        for gr in db.scalars(
            select(HadithGrading)
            .where(HadithGrading.hadith_id.in_(batch))
            .order_by(HadithGrading.hadith_id, HadithGrading.display_order)
        ):
            gradings_by_hid[gr.hadith_id].append(
                {
                    "grader_key": gr.grader_key,
                    "author": gr.author_name_en,
                    "grade_ar": gr.grade_ar,
                    "grade_en": gr.grade_en,
                    "reference": gr.reference_en,
                }
            )
        for tr in db.scalars(
            select(HadithTranslation).where(
                HadithTranslation.hadith_id.in_(batch),
                HadithTranslation.language == "en",
                HadithTranslation.status.in_(
                    ("published", "human_reviewed", "machine_verified")
                ),
            )
        ):
            txt_en = (tr.matn_translation or tr.full_translation or "").strip()
            if txt_en and tr.hadith_id not in trans_by_hid:
                trans_by_hid[tr.hadith_id] = txt_en

    def _split_commentary_and_apparatus(seg_disc: dict[str, Any]) -> tuple[str, str]:
        comm_parts: list[str] = []
        app_parts: list[str] = []
        for turn in seg_disc.get("compiler_commentary") or ():
            txt_t = turn.get("text_raw") or ""
            if not txt_t:
                continue
            if turn.get("layer_type") == "editorial_apparatus":
                app_parts.append(txt_t)
            else:
                comm_parts.append(txt_t)
        return " ".join(comm_parts), " ".join(app_parts)

    def _all_groups_within_window(word_list: list[str], alternatives: list[set[str]], window: int = 18) -> bool:
        if not word_list or not alternatives:
            return False
        if len(word_list) <= window:
            wset = set(word_list)
            return all(bool(alts & wset) for alts in alternatives)
        relevant = [
            (idx, [g_i for g_i, alts in enumerate(alternatives) if w in alts])
            for idx, w in enumerate(word_list)
        ]
        hits = [(idx, gs) for idx, gs in relevant if gs]
        if len(hits) < len(alternatives):
            return False
        k = len(alternatives)
        for start_i in range(len(hits)):
            base_pos = hits[start_i][0]
            covered: set[int] = set()
            for j in range(start_i, len(hits)):
                if hits[j][0] - base_pos > window:
                    break
                covered.update(hits[j][1])
                if len(covered) == k:
                    return True
        return False

    def _infer_matched_fields(
        channels: set[str],
        isnad_raw_val: str | None,
        matn_norm_val: str,
        chapter_val: str | None,
        compiler_commentary_raw: str | None = None,
        editorial_apparatus_raw: str | None = None,
    ) -> list[str]:
        fields: set[str] = set()
        if any(ch.startswith(("chapter:", "topic:", "structure:")) for ch in channels):
            fields.add("chapter")
        text_qs = [
            (
                ch.startswith("text_morph:"),
                fold_conjunction_spacing(
                    normalise_arabic_persian(
                        strip_diacritics(ch.split(":", 1)[1])
                    )
                ),
            )
            for ch in channels
            if ch.startswith(("text:", "text_morph:"))
        ]
        if text_qs:
            isn_n = fold_conjunction_spacing(normalise_arabic_persian(strip_diacritics(isnad_raw_val or "")))
            mtn_n = fold_conjunction_spacing(matn_norm_val or "")
            ch_n = fold_conjunction_spacing(normalise_arabic_persian(strip_diacritics(chapter_val or "")))
            commentary_n = fold_conjunction_spacing(
                normalise_arabic_persian(strip_diacritics(compiler_commentary_raw or ""))
            )
            apparatus_n = fold_conjunction_spacing(
                normalise_arabic_persian(strip_diacritics(editorial_apparatus_raw or ""))
            )
            texts = {
                "matn": mtn_n,
                "isnad": isn_n,
                "chapter": ch_n,
                "compiler_commentary": commentary_n,
                "editorial_apparatus": apparatus_n,
            }
            for is_morph_only, tq in text_qs:
                tokens = re.findall(r"[\u0621-\u064a\u06a9\u06cc0-9٠-٩۰-۹]+", tq)
                if not is_morph_only:
                    direct = {
                        name for name, value in texts.items()
                        if value and ((tq and tq in value) or (tokens and all(t in value for t in tokens)))
                    }
                    if direct:
                        fields.update(direct)
                        continue
                else:
                    direct_contig = {
                        name for name, value in texts.items()
                        if value and tq and tq in value
                    }
                    if direct_contig:
                        fields.update(direct_contig)
                        continue
                content = [t for t in tokens if len(t) >= 3 and t not in _STOP_PARTICLES_NORM]
                alternatives = []
                for tok in content:
                    variants = set(_token_variants(tok)) | set(_expand_definite_proclitics(tok))
                    variants.update(v[2:] for v in tuple(variants) if len(v) >= 5 and v.startswith("ال"))
                    alternatives.append(variants)
                for name, value in texts.items():
                    if not value or not alternatives:
                        continue
                    word_list = re.findall(r"\w+", value)
                    if is_morph_only:
                        win = max(18, len(alternatives) * 5)
                        if _all_groups_within_window(word_list, alternatives, window=win):
                            fields.add(name)
                    else:
                        words = set(word_list)
                        if all(variants & words for variants in alternatives):
                            fields.add(name)
            if not fields:
                fields.add("unclassified_fts_match")
        return sorted(fields)

    commentary_only_uids: list[str] = []
    apparatus_bleed_excluded_uids: list[str] = []

    for hid in active_hids:
        h = loaded_hadiths[hid]
        sbid = h.book.source_book_id
        eff_isnad_h, eff_matn_h, _ = get_effective_hadith_text(h, split_reviews_by_hid.get(hid))
        matn_raw = eff_matn_h or h.full_text_raw or ""
        inherits_from: str | None = None
        if _DITTO_MATN_RE.match(strip_diacritics(matn_raw.strip())):
            if (hid - 1) in loaded_hadiths:
                ph = loaded_hadiths[hid - 1]
                if ph.book_id == h.book_id:
                    _, p_eff_matn, _ = get_effective_hadith_text(ph, split_reviews_by_hid.get(ph.id))
                    matn_raw = f"{p_eff_matn or ph.full_text_raw or ''} [{matn_raw.strip()}]"
                    inherits_from = ph.public_id
            elif (hid - 1) in prev_hadith_matn:
                p_txt, p_uid = prev_hadith_matn[hid - 1]
                matn_raw = f"{p_txt} [{matn_raw.strip()}]"
                inherits_from = p_uid

        seg_disc = segment_hadith_discourse(sbid, matn_raw)
        clean_matn = seg_disc["transmitted_matn_raw"]
        clean_matn_norm = normalise_arabic_persian(strip_diacritics(clean_matn))
        comm_only_raw, app_only_raw = _split_commentary_and_apparatus(seg_disc)
        m_fields = _infer_matched_fields(
            hadith_channels[hid], eff_isnad_h, clean_matn_norm, h.section_title,
            comm_only_raw, app_only_raw,
        )
        is_morph_only_h = all(ch.startswith("text_morph:") for ch in hadith_channels[hid])
        if is_morph_only_h and m_fields == ["unclassified_fts_match"]:
            continue
        if m_fields == ["editorial_apparatus"]:
            apparatus_bleed_excluded_uids.append(h.public_id)
            continue
        if not include_supplemental_layers:
            if set(m_fields) <= {"compiler_commentary", "editorial_apparatus"}:
                commentary_only_uids.append(h.public_id)
                continue
            if not has_h_fts and m_fields == ["unclassified_fts_match"]:
                continue
            if seg_disc["has_inline_compiler_commentary"] and m_fields == ["unclassified_fts_match"]:
                commentary_only_uids.append(h.public_id)
                continue
        stratum = classify_fn(sbid, "FOUR_BOOKS" if sbid in CANONICAL_FOUR_BOOK_SOURCE_IDS else "2/3", "primary_text")
        speaker = infer_attributed_speaker(eff_isnad_h, clean_matn)
        items.append(
            ItemCls(
                uid=h.public_id,
                source_book_id=sbid,
                book_title_ar=h.book.title_original,
                stratum=stratum,
                compiler_death_ah=COMPILER_DEATH_AH.get(sbid) or coll_deaths.get(sbid),
                volume=h.volume_start,
                page=h.page_start,
                report_number=h.printed_number,
                source_url=h.source_url,
                isnad_raw=eff_isnad_h,
                matn_raw=clean_matn,
                matn_norm=clean_matn_norm,
                chapter=h.section_title,
                layer="primary_text",
                extra={
                    "channels": sorted(hadith_channels[hid]),
                    "matched_fields": m_fields,
                    "gradings": gradings_by_hid.get(hid, []),
                    "english_translation": trans_by_hid.get(hid),
                    "inherits_matn_from": inherits_from,
                    "compiler_commentary": seg_disc["compiler_commentary"],
                    **speaker,
                },
            )
        )

    # Materialize StagedReport items (Stage 2 primary + 57 collections)
    sr_ids_sorted = sorted(staged_channels.keys())
    loaded_staged: list[StagedReport] = []
    for i in range(0, len(sr_ids_sorted), 500):
        batch = sr_ids_sorted[i : i + 500]
        for sr in db.scalars(select(StagedReport).where(StagedReport.id.in_(batch))):
            if not include_supplemental_layers and sr.layer in _SUPPLEMENTAL_LAYERS:
                continue
            if not include_collections and sr.tier == "collection":
                continue
            loaded_staged.append(sr)

    st_sbids = sorted({sr.source_book_id for sr in loaded_staged})
    book_titles: dict[str, str] = {}
    if st_sbids:
        for sbid, title in db.execute(
            select(Book.source_book_id, Book.title_original).where(
                Book.source_book_id.in_(st_sbids)
            )
        ):
            book_titles[str(sbid)] = title or str(sbid)

    for sr in sorted(loaded_staged, key=lambda r: r.id):
        meta = sr.metadata_json if isinstance(sr.metadata_json, dict) else {}
        ch_title = meta.get("chapter") if isinstance(meta, dict) else None
        stratum = classify_fn(sr.source_book_id, sr.tier, sr.layer)
        uid_prefix = "staged" if sr.tier in ("1B", "1C") else "collection"
        uid = f"{uid_prefix}:{sr.source_book_id}:{sr.volume}:{sr.start_page}:{sr.id}"
        sr_disc = segment_hadith_discourse(sr.source_book_id, sr.matn_raw or "")
        sr_clean_matn = (
            sr_disc["transmitted_matn_raw"]
            if sr_disc["has_inline_compiler_commentary"]
            else (sr.matn_raw or "")
        )
        sr_clean_norm = (
            normalise_arabic_persian(strip_diacritics(sr_clean_matn))
            if sr_disc["has_inline_compiler_commentary"]
            else (sr.matn_norm or normalise_arabic_persian(strip_diacritics(sr_clean_matn)))
        )
        sr_comm_raw, sr_app_raw = _split_commentary_and_apparatus(sr_disc)
        sr_m_fields = _infer_matched_fields(
            staged_channels[sr.id], sr.isnad_raw,
            sr_clean_norm, ch_title,
            sr_comm_raw, sr_app_raw,
        )
        is_morph_only_sr = all(ch.startswith("text_morph:") for ch in staged_channels[sr.id])
        if is_morph_only_sr and sr_m_fields == ["unclassified_fts_match"]:
            continue
        if sr_m_fields == ["editorial_apparatus"]:
            apparatus_bleed_excluded_uids.append(uid)
            continue
        if not include_supplemental_layers:
            if set(sr_m_fields) <= {"compiler_commentary", "editorial_apparatus"}:
                commentary_only_uids.append(uid)
                continue
            if not has_sr_fts and sr_m_fields == ["unclassified_fts_match"]:
                continue
            if sr_disc["has_inline_compiler_commentary"] and sr_m_fields == ["unclassified_fts_match"]:
                commentary_only_uids.append(uid)
                continue
        speaker = infer_attributed_speaker(sr.isnad_raw, sr_clean_matn)
        low_conf = sr.parser_confidence is not None and sr.parser_confidence <= 0.35
        items.append(
            ItemCls(
                uid=uid,
                source_book_id=sr.source_book_id,
                book_title_ar=book_titles.get(sr.source_book_id, sr.source_book_id),
                stratum=stratum,
                compiler_death_ah=(
                    sr.compiler_death_ah
                    or COMPILER_DEATH_AH.get(sr.source_book_id)
                    or coll_deaths.get(sr.source_book_id)
                ),
                volume=sr.volume,
                page=sr.start_page,
                report_number=sr.report_number,
                source_url=sr.source_url,
                isnad_raw=sr.isnad_raw,
                matn_raw=sr_clean_matn,
                matn_norm=sr_clean_norm,
                chapter=ch_title,
                layer=sr.layer,
                extra={
                    "staged_report_id": sr.id,
                    "tier": sr.tier,
                    "parser_confidence": sr.parser_confidence,
                    "low_parser_confidence": low_conf,
                    "channels": sorted(staged_channels[sr.id]),
                    "matched_fields": sr_m_fields,
                    "compiler_note": meta.get("compiler_note") if isinstance(meta, dict) else None,
                    "compiler_commentary": sr_disc["compiler_commentary"],
                    **speaker,
                },
            )
        )

    retrieval_stats = {
        "queries": clean_queries,
        "chapter_cues": clean_cues,
        "use_chapter_channel": use_chapter_channel,
        "commentary_only_count": len(commentary_only_uids),
        "commentary_only_sample_uids": commentary_only_uids[:20],
        "apparatus_bleed_excluded_count": len(apparatus_bleed_excluded_uids),
        "raw_total_items": len(items),
        "raw_by_stratum": dict(Counter(it.stratum for it in items)),
        "distinct_books_matched": len({it.source_book_id for it in items}),
    }
    return items, retrieval_stats


def _classify_topic_strength(
    *,
    early_primary_group_count: int,
    disjoint_non_broken_paths: int,
    unbroken_chain_count: int,
    most_probable_unbroken_count: int,
    orphan_only_group_count: int,
) -> dict[str, str]:
    """Descriptive, non-dogmatic summary tier of the primary hadith evidence."""
    best_unbroken = max(unbroken_chain_count, most_probable_unbroken_count)
    if early_primary_group_count == 0 and orphan_only_group_count > 0:
        return {
            "tier": "late_compendium_only",
            "explanation": (
                "No surviving Four Books or early Stage 2 primary witness matched; "
                "all found reports appear only in unchained or later secondary compendia."
            ),
        }
    if disjoint_non_broken_paths >= 3 and best_unbroken >= 1:
        return {
            "tier": "core_convergent_early",
            "explanation": (
                f"{disjoint_non_broken_paths} separate non-broken primary transmission paths "
                f"including {best_unbroken} unbroken chain(s) across early collections."
            ),
        }
    if best_unbroken >= 1 or disjoint_non_broken_paths >= 2:
        return {
            "tier": "supported_early",
            "explanation": (
                f"{early_primary_group_count} early primary hadith group(s) with "
                f"{disjoint_non_broken_paths} separate non-broken route(s) "
                f"({best_unbroken} unbroken)."
            ),
        }
    if early_primary_group_count >= 1:
        return {
            "tier": "thin_or_weak_chains",
            "explanation": (
                f"{early_primary_group_count} early primary hadith group(s) found, "
                "all carrying chain gaps, unresolved links, or primary rijāl criticisms."
            ),
        }
    return {
        "tier": "no_hadiths_matched",
        "explanation": "Zero reports matched the supplied queries across the 107 split books.",
    }


def query_topic_hadiths(
    db: Session,
    *,
    queries: Sequence[str],
    chapter_cues: Sequence[str] | None = None,
    source_book_ids: Sequence[str] | None = None,
    include_collections: bool = True,
    include_supplemental_layers: bool = False,
    verify_orphans: bool = True,
    evaluate_primary_chains: bool = True,
    max_groups_returned: int = 200,
) -> dict[str, Any]:
    """Search all 107 split books for a topic, group repeats, and score primary chains."""
    if not queries or not any(q.strip() for q in queries):
        return {"status": "error", "error": "Provide at least one non-empty query string."}

    coverage_denom = compute_corpus_coverage_summary(db)
    items, retrieval_stats = retrieve_topic_items(
        db,
        queries=queries,
        chapter_cues=chapter_cues,
        source_book_ids=source_book_ids,
        include_collections=include_collections,
        include_supplemental_layers=include_supplemental_layers,
        use_chapter_channel=True,
    )

    rg = _get_report_groups_api()
    # Cap expensive per-orphan FTS probes when a very broad query matches >1,200 raw reports
    run_orphan_probe = bool(verify_orphans and len(items) <= 1200)
    if rg is not None:
        groups = rg.group_reports(
            items,
            verify_orphans_in_db=db if run_orphan_probe else None,
        )
    else:
        groups = _fallback_group_reports(items)

    # Primary attribution firewall: never allow a secondary compendium item that matched
    # solely on `text:...` inside unshared compendium spillover/commentary to promote an
    # upstream primary report (`recovered_by_orphan_probe=True`) whose own text/chapter
    # shares zero content tokens with any query!
    _stop_fw = frozenset(
        normalise_arabic_persian(x)
        for x in ("من", "في", "على", "عن", "إلى", "و", "أو", "ما", "لا", "إلا", "أن", "إن", "ولا", "فلا")
    )
    query_content_vocab: set[str] = set()
    for q_str in queries:
        for t in re.findall(r"[\u0621-\u064a\u06a9\u06cc]{3,}", normalise_arabic_persian(strip_diacritics(q_str))):
            if t in _stop_fw:
                continue
            query_content_vocab.add(t)
            query_content_vocab.update(_expand_definite_proclitics(t))
            if len(t) >= 5 and t.startswith(normalise_arabic_persian("ال")):
                query_content_vocab.add(t[2:])
            if len(t) in (3, 4) and t[0] in (normalise_arabic_persian("ت"), normalise_arabic_persian("ي")):
                other = (
                    normalise_arabic_persian("ي")
                    if t[0] == normalise_arabic_persian("ت")
                    else normalise_arabic_persian("ت")
                )
                query_content_vocab.add(other + t[1:])

    if query_content_vocab:
        filtered_groups: list[Any] = []
        for g in groups:
            if not g.primary_witnesses or not all(
                bool((getattr(pw, "extra", None) or {}).get("recovered_by_orphan_probe"))
                for pw in g.primary_witnesses
            ):
                filtered_groups.append(g)
                continue
            sec_channels = {
                ch
                for sc in g.secondary_citations
                for ch in ((getattr(sc, "extra", None) or {}).get("channels") or ())
            }
            has_chapter_channel_hit = any(
                ch.startswith(("chapter:", "topic:", "structure:")) for ch in sec_channels
            )
            if has_chapter_channel_hit:
                filtered_groups.append(g)
                continue
            any_pw_shares_query = False
            for pw in g.primary_witnesses:
                pw_blob = normalise_arabic_persian(
                    strip_diacritics(f"{pw.matn_raw or ''} {pw.isnad_raw or ''} {pw.chapter or ''}")
                )
                pw_words = set(re.findall(r"[\u0621-\u064a\u06a9\u06cc]+", pw_blob))
                if pw_words & query_content_vocab or any(qt in pw_blob for qt in query_content_vocab):
                    any_pw_shares_query = True
                    break
            if any_pw_shares_query or not g.secondary_citations:
                filtered_groups.append(g)
            else:
                # Demote back to secondary-only group without falsely crediting the primary witness
                sec_sorted = sorted(
                    g.secondary_citations,
                    key=lambda m: (m.compiler_death_ah or 9999, m.uid),
                )
                g.primary_witnesses = []
                g.canonical_head = sec_sorted[0]
                g.origin_class = getattr(sec_sorted[0], "origin_class", "late_compendium_orphan")
                g.match_methods = [
                    *(m for m in (g.match_methods or []) if m != "orphan_probe"),
                    "compendium_addition_firewall",
                ]
                filtered_groups.append(g)
        groups = filtered_groups

    # Collect all primary witness UIDs (including any recovered by verify_orphans_in_db!)
    primary_uids: list[str] = []
    seen_p_uids: set[str] = set()
    for g in groups:
        for pw in g.primary_witnesses:
            if pw.uid not in seen_p_uids:
                seen_p_uids.add(pw.uid)
                primary_uids.append(pw.uid)

    # Evaluate primary chains via `witness_ledger` + `forensic_sweep` if primary witnesses exist
    chain_by_uid: dict[str, dict[str, Any]] = {}
    sweep_summary: dict[str, Any] | None = None
    ledger_summary: dict[str, Any] | None = None

    if evaluate_primary_chains and primary_uids:
        from eshia_research.witness_ledger import compute_witness_ledger

        # Witness ledger gives exact distinct endpoints, dual-role overlaps, and applied priors
        ledger_mp = compute_witness_ledger(
            db, witness_ids=primary_uids[:400], mode="most_probable"
        )
        if ledger_mp.get("status") == "ok":
            ledger_summary = {
                "evaluated_primary_witnesses": ledger_mp["total_witnesses"],
                "independent_primary_witnesses": ledger_mp["independent_witness_count"],
                "derivative_or_duplicate_witnesses_collapsed": ledger_mp[
                    "derivative_or_duplicate_witness_count"
                ],
                "independent_primary_books": ledger_mp["independent_book_count"],
                "distinct_companion_endpoints": ledger_mp["distinct_endpoint_count"],
                "independent_companion_endpoints": ledger_mp["independent_endpoint_count"],
                "top_endpoints": ledger_mp["independent_endpoints"][:15]
                or ledger_mp["distinct_endpoints"][:15],
                "source_dependencies": ledger_mp.get("source_dependencies", [])[:20],
                "dual_role_lower_links": [
                    lnk for lnk in ledger_mp["shared_lower_links"] if lnk.get("dual_role")
                ],
                "top_shared_transmitters": ledger_mp["shared_lower_links"][:12],
            }
            for w in ledger_mp.get("witnesses", []):
                chain_by_uid[w["witness_uid"]] = {
                    "is_independent_witness": w.get("is_independent_witness", True),
                    "source_dependency": w.get("source_dependency"),
                    "via_extant_compilers": w.get("via_extant_compilers", []),
                    "endpoint": w.get("endpoint"),
                    "embedded_sub_narrations": w.get("embedded_sub_narrations", []),
                    "applied_priors": w.get("applied_priors", []),
                    "mashyakha_proposal_count": w.get("mashyakha_proposal_count", 0),
                    "matn_sha256_short": w.get("matn_sha256_short"),
                }

        # Run forensic_sweep over the exact frozen primary witnesses discovered by topic retrieval
        from eshia_research.forensic_sweep import run_forensic_sweep

        sw = run_forensic_sweep(
            db,
            queries=list(queries),
            source_book_ids=list(source_book_ids) if source_book_ids else None,
            include_quarantined=False,
            include_supplemental_layers=include_supplemental_layers,
            explicit_report_uids=primary_uids,
        )
        if sw.get("status") == "ok":
            s = sw["summary"]
            cc = s["chain_classification_counts"]
            strat = sw.get("stratified_sensitivity", {})
            sweep_summary = {
                "chained_primary_reports_evaluated": s["total_reports"],
                "independent_chained_primary_reports": s.get(
                    "independent_primary_reports", s["total_reports"]
                ),
                "compiler_dependent_reports_collapsed": s.get(
                    "compiler_dependent_reports", 0
                ),
                "total_parsed_chains": s["total_chains"],
                "chain_survival_counts_conservative": cc,
                "most_probable_unbroken_chains": s.get("most_probable_classification_counts", {}).get(
                    "unbroken_individually_attested", 0
                ),
                "chronological_strata": sw.get("chronology"),
                "stratified_disjoint_paths": strat,
            }
            for rep_dict in sw.get("report_chain_evaluations", []):
                chain_by_uid.setdefault(rep_dict["report_uid"], {})["chains"] = rep_dict["chains"]

    # Format grouped output sorted by earliest primary strength first, then orphans
    def _group_sort_key(g: Any) -> tuple[int, int, int, str]:
        origin_rank = {
            "early_primary": 0,
            "unchained_monograph": 1,
            "late_compendium_orphan": 2,
        }.get(g.origin_class, 3)
        # Check if any primary witness has an unbroken chain or sahih/muwaththaq grading
        has_unbroken = 1
        for pw in g.primary_witnesses:
            cinfo = chain_by_uid.get(pw.uid, {})
            for ch in cinfo.get("chains", []):
                if (
                    ch.get("classification") == "unbroken_individually_attested"
                    or ch.get("most_probable_classification") == "unbroken_individually_attested"
                ):
                    has_unbroken = 0
                    break
        earliest_ah = g.canonical_head.compiler_death_ah or 9999
        return (origin_rank, has_unbroken, earliest_ah, g.canonical_head.uid)

    sorted_groups = sorted(groups, key=_group_sort_key)
    origin_counts = Counter(g.origin_class for g in sorted_groups)
    speaker_counts: Counter[str] = Counter()

    serialized_groups: list[dict[str, Any]] = []
    for rank_idx, g in enumerate(sorted_groups[: max(1, max_groups_returned)], start=1):
        head = g.canonical_head
        head_extra = head.extra if isinstance(getattr(head, "extra", None), dict) else {}
        head_matched_fields = head_extra.get("matched_fields") or []
        isnad_only_match = head_matched_fields == ["isnad"]
        sp_label = (
            "Matched narrator name in isnad only (not matn speech)"
            if isnad_only_match
            else (
                head_extra.get("speaker_label")
                or infer_attributed_speaker(head.isnad_raw, head.matn_raw)["speaker_label"]
            )
        )
        speaker_counts[sp_label] += 1

        prim_out: list[dict[str, Any]] = []
        for pw in g.primary_witnesses:
            pw_extra = pw.extra if isinstance(getattr(pw, "extra", None), dict) else {}
            cinfo = chain_by_uid.get(pw.uid, {})
            prim_out.append(
                {
                    "uid": pw.uid,
                    "source_book_id": pw.source_book_id,
                    "book_title_ar": pw.book_title_ar,
                    "compiler_death_ah": pw.compiler_death_ah,
                    "volume": pw.volume,
                    "page": pw.page,
                    "report_number": pw.report_number,
                    "source_url": pw.source_url,
                    "chapter": pw.chapter,
                    "isnad_raw": pw.isnad_raw,
                    "matched_fields": pw_extra.get("matched_fields", []),
                    "gradings_labelled": pw_extra.get("gradings", []),
                    "english_translation": pw_extra.get("english_translation"),
                    "recovered_by_orphan_probe": bool(
                        pw_extra.get("recovered_by_orphan_probe")
                    ),
                    "chain_evaluation": cinfo or None,
                }
            )

        sec_out: list[dict[str, Any]] = [
            {
                "uid": sc.uid,
                "source_book_id": sc.source_book_id,
                "book_title_ar": sc.book_title_ar,
                "volume": sc.volume,
                "page": sc.page,
                "report_number": sc.report_number,
                "source_url": sc.source_url,
                "chapter": sc.chapter,
                "matched_fields": (sc.extra if isinstance(getattr(sc, "extra", None), dict) else {}).get("matched_fields", []),
                "parser_confidence": (sc.extra if isinstance(getattr(sc, "extra", None), dict) else {}).get("parser_confidence"),
                "low_parser_confidence": bool((sc.extra if isinstance(getattr(sc, "extra", None), dict) else {}).get("low_parser_confidence")),
            }
            for sc in g.secondary_citations
        ]

        matn_sha = hashlib.sha256((head.matn_raw or "").encode("utf-8")).hexdigest()[:12]
        methods_list = list(getattr(g, "match_methods", []) or [])
        too_short = "too_short_to_match" in methods_list
        fw_blocked = "compendium_addition_firewall" in methods_list
        serialized_groups.append(
            {
                "rank": rank_idx,
                "group_id": g.group_id,
                "origin_class": g.origin_class,
                "origin_caveat": (
                    "query_matched_only_in_compendium_addition_not_upstream_witness"
                    if fw_blocked
                    else (
                        "too_short_to_match_origin_uncertain"
                        if too_short and g.origin_class != "early_primary"
                        else (
                            "no_early_witness_found_in_held_books"
                            if g.origin_class == "late_compendium_orphan"
                            else None
                        )
                    )
                ),
                "attributed_speaker": sp_label,
                "earliest_compiler_death_ah": head.compiler_death_ah,
                "canonical_head": {
                    "uid": head.uid,
                    "source_book_id": head.source_book_id,
                    "book_title_ar": head.book_title_ar,
                    "volume": head.volume,
                    "page": head.page,
                    "report_number": head.report_number,
                    "source_url": head.source_url,
                    "chapter": head.chapter,
                    "isnad_raw": head.isnad_raw,
                    "matn_raw": head.matn_raw,
                    "matn_sha256_short": matn_sha,
                    "matched_fields": head_matched_fields,
                    "parser_confidence": head_extra.get("parser_confidence"),
                    "low_parser_confidence": bool(head_extra.get("low_parser_confidence")),
                    "match_provenance_note": "matched_in_isnad_only" if isnad_only_match else None,
                    "english_translation": head_extra.get("english_translation"),
                },
                "primary_witness_count": len(prim_out),
                "primary_witnesses": prim_out,
                "secondary_citation_count": len(sec_out),
                "secondary_citations": sec_out[:25],
                "cited_sources_in_compendia": list(getattr(g, "cited_sources", []) or []),
                "match_methods": methods_list,
            }
        )

    # Extract disjoint path numbers for summary tier classification
    unbroken_cnt = 0
    mp_unbroken_cnt = 0
    non_broken_vdp = 0
    if sweep_summary:
        cc = sweep_summary.get("chain_survival_counts_conservative") or {}
        unbroken_cnt = int(cc.get("unbroken_individually_attested", 0))
        mp_unbroken_cnt = int(sweep_summary.get("most_probable_unbroken_chains", 0))
        nb_tier = (sweep_summary.get("stratified_disjoint_paths") or {}).get("non_broken") or {}
        mp_nb = nb_tier.get("most_probable") or {}
        non_broken_vdp = int(
            mp_nb.get("family_capped_independent_paths")
            or mp_nb.get("vertex_disjoint_independent_paths")
            or 0
        )

    if not evaluate_primary_chains:
        strength = {
            "tier": "not_evaluated",
            "explanation": (
                "Primary chain evaluation was disabled (`evaluate_primary_chains=False`); "
                f"matched {len(sorted_groups)} hadith group(s) ({origin_counts.get('early_primary', 0)} early primary)."
            ),
        }
    else:
        strength = _classify_topic_strength(
            early_primary_group_count=origin_counts.get("early_primary", 0),
            disjoint_non_broken_paths=non_broken_vdp,
            unbroken_chain_count=unbroken_cnt,
            most_probable_unbroken_count=mp_unbroken_cnt,
            orphan_only_group_count=(
                origin_counts.get("late_compendium_orphan", 0)
                + origin_counts.get("unchained_monograph", 0)
            ),
        )

    queried_sbids = sorted({str(s).strip() for s in (source_book_ids or []) if str(s).strip()})
    queried_scope = {
        "is_restricted_book_filter": bool(queried_sbids) or not include_collections,
        "queried_source_book_ids": queried_sbids if queried_sbids else "all_eligible_split_books",
        "include_collections": include_collections,
        "include_supplemental_layers": include_supplemental_layers,
        "queried_books_count": (
            len(queried_sbids)
            if queried_sbids
            else (
                coverage_denom["total_split_hadith_books"]
                if include_collections
                else (
                    coverage_denom["four_books"]["books"]
                    + coverage_denom["stage2_early_primary"]["books"]
                )
            )
        ),
    }

    return {
        "status": "ok",
        "coverage_ledger": {
            **coverage_denom,
            "queried_scope": queried_scope,
            "retrieval": retrieval_stats,
            "deduplication": {
                "raw_matched_reports": len(items),
                "unique_hadith_groups": len(sorted_groups),
                "groups_returned": len(serialized_groups),
                "groups_by_origin_class": dict(origin_counts),
                "too_short_to_match_groups": sum(
                    1
                    for g in sorted_groups
                    if "too_short_to_match" in (getattr(g, "match_methods", []) or [])
                ),
                "secondary_requotes_collapsed": sum(
                    len(g.secondary_citations) for g in sorted_groups
                ),
            },
        },
        "evidence_overview": {
            **strength,
            "attributed_speakers_top": dict(speaker_counts.most_common(12)),
            "primary_witness_ledger": ledger_summary,
            "primary_chain_sweep": sweep_summary,
        },
        "hadith_groups": serialized_groups,
    }


@dataclass(frozen=True)
class RecallBenchmarkCase:
    """One blind chapter-recall test case."""

    slug: str
    description: str
    source_book_id: str
    chapter_substring: str
    text_queries: tuple[str, ...]


DEFAULT_RECALL_BENCHMARK_CASES: tuple[RecallBenchmarkCase, ...] = (
    RecallBenchmarkCase(
        slug="alkafi_bada",
        description="Uṣūl al-Kāfī — Bāb al-Badāʾ (16 reports)",
        source_book_id="11005",
        chapter_substring="باب البداء",
        text_queries=("البداء", "بدا لله", "ما بدا لله", "يمحو الله ما يشاء"),
    ),
    RecallBenchmarkCase(
        slug="alkafi_twelve_imams",
        description="Uṣūl al-Kāfī — Bāb mā jāʾa fī al-Ithnay ʿAshar wa-l-Naṣṣ ʿalayhim (20 reports)",
        source_book_id="11005",
        chapter_substring="باب ما جاء في الاثني عشر",
        text_queries=(
            "اثنا عشر",
            "اثني عشر",
            "تسعة من ولد الحسين",
            "احد عشر",
            "الاوصياء",
            "لوح",
            "الخضر",
        ),
    ),
    RecallBenchmarkCase(
        slug="alkafi_sahw_rakatayn",
        description="Furūʿ al-Kāfī — Bāb al-Sahw fī al-Rakʿatayn al-Awwalatayn (4 reports)",
        source_book_id="11005",
        chapter_substring="باب السهو في الركعتين الاولتين",
        text_queries=("ذي الشمالين", "ذا اليدين", "سلم في ركعتين", "في الركعتين الاولتين", "سجدتا السهو"),
    ),
    RecallBenchmarkCase(
        slug="wasail_qismat_khums",
        description="Wasāʾil al-Shīʿa — Abwāb Qismat al-Khums (26 reports)",
        source_book_id="11025",
        chapter_substring="أبواب قسمة الخمس",
        text_queries=("الخمس", "في الخمس", "اليتامى والمساكين", "نصفه لله", "سهم الامام"),
    ),
    RecallBenchmarkCase(
        slug="wasail_muta",
        description="Wasāʾil al-Shīʿa — Abwāb al-Mutʿa (123 reports)",
        source_book_id="11025",
        chapter_substring="أبواب المتعة",
        text_queries=("المتعة", "تمتع", "استمتعتم", "متعة النساء", "تزوجها الى اجل", "نكاح المتعة"),
    ),
)


def _load_ground_truth_chapter_uids(
    db: Session,
    *,
    source_book_id: str,
    chapter_substring: str,
    volume_filter: int | None = None,
) -> list[str]:
    """Load exact ground-truth report UIDs belonging to a known chapter (diacritic-stripped)."""
    if source_book_id in CANONICAL_FOUR_BOOK_SOURCE_IDS or source_book_id == BIHAR_DAR_IHYA_SOURCE_BOOK_ID:
        matched_secs = list(
            _matching_hadith_section_titles(
                db, [chapter_substring], allowed_sbids=[source_book_id]
            ).keys()
        )
        if not matched_secs:
            return []
        stmt = (
            select(Hadith.public_id)
            .join(Book, Book.id == Hadith.book_id)
            .where(
                Book.source_book_id == source_book_id,
                func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS,
                Hadith.section_title.in_(matched_secs),
            )
            .order_by(Hadith.id)
        )
        if volume_filter is not None:
            stmt = stmt.where(Hadith.volume_start == volume_filter)
        return [str(uid) for (uid,) in db.execute(stmt)]

    if is_sqlite(db):
        matched_chs = list(
            _matching_staged_chapters(
                db, [chapter_substring], allowed_sbids=[source_book_id]
            ).keys()
        )
        if not matched_chs:
            return []
        ch_expr = func.json_extract(StagedReport.metadata_json, "$.chapter")
        sr_stmt = (
            select(StagedReport.id, StagedReport.tier, StagedReport.volume, StagedReport.start_page)
            .where(
                StagedReport.source_book_id == source_book_id,
                ch_expr.in_(matched_chs),
            )
            .order_by(StagedReport.id)
        )
        if volume_filter is not None:
            sr_stmt = sr_stmt.where(StagedReport.volume == volume_filter)
        out: list[str] = []
        for srid, tier, vol, page in db.execute(sr_stmt):
            pref = "staged" if tier in ("1B", "1C") else "collection"
            out.append(f"{pref}:{source_book_id}:{vol}:{page}:{srid}")
        return out
    return []


@dataclass(frozen=True)
class ScatteredRecallBenchmarkCase:
    """Independent cross-chapter recall test case for evidence buried outside topical chapters."""

    slug: str
    description: str
    ground_truth_uids: tuple[str, ...]
    standard_queries: tuple[str, ...]
    standard_chapter_cues: tuple[str, ...]


DEFAULT_SCATTERED_RECALL_CASES: tuple[ScatteredRecallBenchmarkCase, ...] = (
    ScatteredRecallBenchmarkCase(
        slug="scattered_ghayba_qaim_in_fiqh_and_rawda",
        description=(
            "Occultation & Qāʾim reports buried in Zakāt, Fasting, Ḥajj Nawādir, "
            "Bequests (Waṣāyā), Jihād Nawādir, and al-Rawḍa (incl. oblique phrasing)"
        ),
        ground_truth_uids=(
            "alkafi-5901",
            "tahdhib-4325",
            "tahdhib-4590",
            "tahdhib-4688",
            "tahdhib-4861",
            "tahdhib-5222",
            "tahdhib-7321",
            "faqih-3110",
            "faqih-5551",
            "alkafi-14758",
            "alkafi-15039",
            "alkafi-15042",
            "alkafi-15186",
        ),
        standard_queries=(
            "القائم",
            "غيبة",
            "الغيبة",
            "صاحب هذا الامر",
            "صاحب الزمان",
            "لا تخلو الارض من حجة",
        ),
        standard_chapter_cues=("الغيبة", "القائم"),
    ),
    ScatteredRecallBenchmarkCase(
        slug="scattered_bada_in_prophethood_fasting_food_inheritance",
        description=(
            "Badāʾ & divine-decree reports buried in Prophetic Birth, Laylat al-Qadr "
            "(Fasting), Slaughter/Food (Dhabāʾiḥ), and Inheritance (Mīrāth)"
        ),
        ground_truth_uids=(
            "alkafi-656",
            "alkafi-853",
            "alkafi-1209",
            "alkafi-1210",
            "alkafi-6602",
            "tahdhib-11799",
            "tahdhib-12512",
        ),
        standard_queries=("البداء", "بدا لله", "ما بدا لله", "يمحو الله ما يشاء"),
        standard_chapter_cues=("البداء",),
    ),
    ScatteredRecallBenchmarkCase(
        slug="scattered_quran_preservation_and_variants_outside_quran_chapters",
        description=(
            "Qurʾānic preservation & variant-reading reports buried in Marriage (Nikāḥ), "
            "Divorce (Ṭalāq), Ḥajj Nawādir, Uṣūl Nawādir, and Sunna methodology"
        ),
        ground_truth_uids=(
            "tahdhib-9346",
            "faqih-4745",
            "alkafi-200",
            "alkafi-1089",
            "alkafi-1142",
            "alkafi-3586",
            "alkafi-3591",
            "alkafi-7441",
            "alkafi-7443",
        ),
        standard_queries=(
            "هكذا نزلت",
            "سبعة عشر الف",
            "اقرا كما يقرا الناس",
            "وافق كتاب الله",
            "خالف كتاب الله",
            "اخطات به الكتاب",
            "تحريف",
        ),
        standard_chapter_cues=("فضل القران", "القران"),
    ),
    ScatteredRecallBenchmarkCase(
        slug="scattered_taqiyya_in_prayer_hajj_usury_inheritance",
        description=(
            "Taqiyya reports buried in ʿĪd Prayer, Funeral Prayer, Ḥajj, Martyrs, "
            "Usury (Ribā), Slaughter, and Spousal/Interfaith Inheritance"
        ),
        ground_truth_uids=(
            "tahdhib-3418",
            "tahdhib-4113",
            "tahdhib-6706",
            "tahdhib-7189",
            "tahdhib-7308",
            "tahdhib-11652",
            "tahdhib-12381",
            "tahdhib-12637",
            "faqih-4004",
        ),
        standard_queries=("التقية", "تقية", "للتقية", "اتقوا عليهم"),
        standard_chapter_cues=("التقية", "الكتمان"),
    ),
)


def measure_scattered_evidence_recall(
    db: Session,
    *,
    cases: Sequence[ScatteredRecallBenchmarkCase] | None = None,
) -> dict[str, Any]:
    """Measure retrieval recall on theological/legal evidence scattered across unrelated chapters.

    Unlike `measure_blind_chapter_recall` (which masks topical chapters whose headings
    would otherwise recover 100%), none of the ground-truth reports here sit under
    chapters named after the doctrine under investigation, testing true unassisted
    cross-chapter recall.
    """
    selected = list(cases or DEFAULT_SCATTERED_RECALL_CASES)
    rg = _get_report_groups_api()

    all_requested_uids = sorted({u for c in selected for u in c.ground_truth_uids})
    present_uids: set[str] = set()
    if all_requested_uids:
        for (pub_id,) in db.execute(
            select(Hadith.public_id).where(
                Hadith.public_id.in_(all_requested_uids),
                func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS,
            )
        ):
            present_uids.add(str(pub_id))

    case_results: list[dict[str, Any]] = []
    tot_gt = 0
    tot_text = 0
    tot_grouped = 0
    tot_hybrid = 0

    for case in selected:
        gt_uids = [u for u in case.ground_truth_uids if u in present_uids]
        if not gt_uids:
            case_results.append(
                {
                    "slug": case.slug,
                    "description": case.description,
                    "ground_truth_count": 0,
                    "skipped": True,
                }
            )
            continue
        gt_set = set(gt_uids)

        text_items, _ = retrieve_topic_items(
            db,
            queries=case.standard_queries,
            use_chapter_channel=False,
            include_collections=True,
        )
        direct_found = gt_set & {it.uid for it in text_items}

        grouped_uids = {it.uid for it in text_items}
        if rg is not None and text_items:
            probe_db = db if len(text_items) <= 1200 else None
            for g in rg.group_reports(text_items, verify_orphans_in_db=probe_db):
                for pw in g.primary_witnesses:
                    grouped_uids.add(pw.uid)
                for sc in g.secondary_citations:
                    grouped_uids.add(sc.uid)
        grouped_found = gt_set & grouped_uids

        hybrid_items, _ = retrieve_topic_items(
            db,
            queries=case.standard_queries,
            chapter_cues=case.standard_chapter_cues,
            use_chapter_channel=True,
            include_collections=True,
        )
        hybrid_uids = grouped_uids | {it.uid for it in hybrid_items}
        hybrid_found = gt_set & hybrid_uids

        n_gt = len(gt_uids)
        tot_gt += n_gt
        tot_text += len(direct_found)
        tot_grouped += len(grouped_found)
        tot_hybrid += len(hybrid_found)
        missed = [u for u in gt_uids if u not in hybrid_found]
        case_results.append(
            {
                "slug": case.slug,
                "description": case.description,
                "ground_truth_count": n_gt,
                "text_only_found": len(direct_found),
                "text_plus_grouping_found": len(grouped_found),
                "hybrid_with_chapter_cues_found": len(hybrid_found),
                "scattered_recall_rate": round(len(hybrid_found) / n_gt, 4),
                "missed_uids": missed,
            }
        )

    return {
        "methodology_note": (
            "Manually curated theological and legal reports buried inside unrelated "
            "chapters (inheritance, marriage, divorce, usury, slaughter, fasting, zakat, "
            "prayer, and miscellaneous Nawadir/Rawda sections) where chapter headings do "
            "NOT name the doctrine under investigation."
        ),
        "cases_evaluated": sum(1 for c in case_results if not c.get("skipped")),
        "total_scattered_ground_truth_reports": tot_gt,
        "text_only_recovered": tot_text,
        "text_plus_grouping_recovered": tot_grouped,
        "hybrid_with_chapter_cues_recovered": tot_hybrid,
        "scattered_text_only_recall_rate": round(tot_text / tot_gt, 4) if tot_gt else 0.0,
        "scattered_with_grouping_recall_rate": round(tot_grouped / tot_gt, 4) if tot_gt else 0.0,
        "scattered_hybrid_recall_rate": round(tot_hybrid / tot_gt, 4) if tot_gt else 0.0,
        "cases": case_results,
    }


def measure_blind_chapter_recall(
    db: Session,
    *,
    cases: Sequence[RecallBenchmarkCase] | None = None,
    scattered_cases: Sequence[ScatteredRecallBenchmarkCase] | None = None,
) -> dict[str, Any]:
    """Measure both blind topical-chapter recall and independent scattered cross-chapter recall."""
    selected = list(cases or DEFAULT_RECALL_BENCHMARK_CASES)
    rg = _get_report_groups_api()

    case_results: list[dict[str, Any]] = []
    total_gt = 0
    total_direct = 0
    total_with_grouping = 0
    total_with_chapter_channel = 0

    for case in selected:
        vol_filter = 2 if case.slug == "alkafi_tahrif_fadael_quran" else None
        gt_uids = _load_ground_truth_chapter_uids(
            db,
            source_book_id=case.source_book_id,
            chapter_substring=case.chapter_substring,
            volume_filter=vol_filter,
        )
        if not gt_uids:
            case_results.append(
                {
                    "slug": case.slug,
                    "description": case.description,
                    "ground_truth_count": 0,
                    "skipped": True,
                }
            )
            continue

        gt_set = set(gt_uids)

        # 1. Blind run: chapter channel completely OFF (`use_chapter_channel=False`)
        blind_items, _ = retrieve_topic_items(
            db,
            queries=case.text_queries,
            use_chapter_channel=False,
            include_collections=True,
        )
        direct_found = gt_set & {it.uid for it in blind_items}

        # Check additional ground-truth primary reports recovered via cross-compendium orphan probing
        grouped_uids = {it.uid for it in blind_items}
        if rg is not None and blind_items and case.source_book_id in CANONICAL_FOUR_BOOK_SOURCE_IDS:
            probe_db = db if len(blind_items) <= 1200 else None
            blind_groups = rg.group_reports(blind_items, verify_orphans_in_db=probe_db)
            for g in blind_groups:
                for pw in g.primary_witnesses:
                    grouped_uids.add(pw.uid)
                for sc in g.secondary_citations:
                    grouped_uids.add(sc.uid)
        grouped_found = gt_set & grouped_uids

        # 2. Full production run: chapter channel ON (proving hybrid retrieval catches the rest)
        full_items, _ = retrieve_topic_items(
            db,
            queries=case.text_queries,
            chapter_cues=(case.chapter_substring, *case.text_queries),
            use_chapter_channel=True,
            include_collections=True,
        )
        full_found = gt_set & {it.uid for it in full_items}

        n_gt = len(gt_uids)
        total_gt += n_gt
        total_direct += len(direct_found)
        total_with_grouping += len(grouped_found)
        total_with_chapter_channel += len(full_found)

        missed_blind = [u for u in gt_uids if u not in grouped_found]
        case_results.append(
            {
                "slug": case.slug,
                "description": case.description,
                "source_book_id": case.source_book_id,
                "ground_truth_count": n_gt,
                "blind_text_only_found": len(direct_found),
                "blind_text_plus_grouping_found": len(grouped_found),
                "blind_recall_rate": round(len(grouped_found) / n_gt, 4),
                "hybrid_with_chapters_found": len(full_found),
                "hybrid_recall_rate": round(len(full_found) / n_gt, 4),
                "blind_missed_uids": missed_blind[:20],
            }
        )

    scattered_benchmark = measure_scattered_evidence_recall(
        db, cases=scattered_cases
    )

    return {
        "status": "ok",
        "cases_evaluated": sum(1 for c in case_results if not c.get("skipped")),
        "total_ground_truth_reports": total_gt,
        "blind_text_only_recovered": total_direct,
        "blind_text_plus_grouping_recovered": total_with_grouping,
        "overall_blind_recall_rate": round(total_with_grouping / total_gt, 4) if total_gt else 0.0,
        "overall_hybrid_recall_rate": round(total_with_chapter_channel / total_gt, 4)
        if total_gt
        else 0.0,
        "cases": case_results,
        "scattered_cross_chapter_benchmark": scattered_benchmark,
    }
