"""Read-only scholarly audit queries over the local eShia research database.

Every function here takes an explicit SQLAlchemy `Session` (read-only in
production MCP usage, or an in-memory session in tests) and returns plain,
JSON-serialisable dicts with verbatim source citations and explicit epistemic
uncertainty. Nothing here mutates the database, overwrites printed isnads, or
hides ambiguity behind a forced guess.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import os
import re
import threading
from typing import Any

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from eshia_research.commentary.sources import COMMENTARY_SOURCES
from eshia_research.corpus import (
    ALL_RIJAL_SPINE_SOURCE_BOOK_IDS,
    QUARANTINED_SOURCE_BOOK_IDS,
    STAGED_AUDIT_SOURCE_BOOK_IDS,
)
from eshia_research.discourse_layers import (
    COMPILER_SPEAKER_BY_BOOK,
    _norm_with_offsets,
    segment_hadith_discourse,
)
from eshia_research.corpus_ingest import load_manifest_records_by_eshia_id
from eshia_research.fts import (
    FTS_HADITHS_TABLE,
    FTS_PAGES_TABLE,
    fts_table_exists,
    search_hadiths_fts,
    search_pages_fts,
)
from eshia_research.witness_eligibility import is_primary_witness_eligible
from eshia_research.models import (
    Book,
    BookAuthor,
    Chain,
    ChainNode,
    Hadith,
    HadithCommentary,
    HadithGrading,
    HadithSplitReview,
    HadithTopicAssignment,
    HadithTranslation,
    MashyakhaExpansion,
    MashyakhaPath,
    MentionResolution,
    NarratorAlias,
    Page,
    Person,
    PersonEntryLink,
    PersonGeneration,
    PersonRelation,
    PersonSurfaceForm,
    RijalEntry,
    RijalOccurrence,
    RijalStatement,
    Topic,
)
from eshia_research.normalise import (
    expand_conjunction_variants,
    fold_conjunction_spacing,
    normalise_arabic_persian,
)
from eshia_research.rijal.effective_resolution import (
    ADMIN_REVIEWER,
    apply_admin_decision,
    load_admin_decisions,
)
from eshia_research.rijal.identity_links import same_person_clusters
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.translation.publication import (
    PUBLIC_TRANSLATION_VERSIONS,
    is_public_english_translation,
    public_english_translation_candidate_filters,
)

_REJECTED_HADITH_STATUS = "rejected_non_hadith_fragment"
_ARABIC_RE = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]")
_ANCHOR_GEN_METHODS = frozenset({"imam_fixed", "ashab_anchor", "anchor_and_propagated"})
_MASHYAKHA_STATUS_ORDER = {"approved": 0, "proposed": 1, "needs_review": 2, "rejected": 3}
_EXTERNAL_RESOLVED_LINK_TYPES = frozenset(
    {
        "external_exact_subject",
        "external_full_form_subject",
        "external_name_variant_subject",
        "external_source_number_subject",
        "external_text_witness_subject",
        "external_created_subject",
        "external_multi_subject",
    }
)

# Distinct non-collapsed signal markers scanned verbatim in primary rijal texts.
# Keeping doctrinal/sectarian labels, transmission evaluations, and book/route
# statements separate prevents collapsing classical rijal testimony into one
# reliability boolean.
_DOCTRINAL_SECTARIAN_MARKERS: tuple[tuple[str, str], ...] = (
    ("غلو", "ghuluw"),
    ("غالي", "ghali"),
    ("غال", "ghalin"),
    ("خطابية", "khattabiyya"),
    ("خطابي", "khattabi"),
    ("واقفي", "waqifi"),
    ("فطحي", "fathi"),
    ("زيدي", "zaydi"),
    ("ناووسي", "nawusi"),
    ("مفوض", "mufawwid"),
    ("فاسد المذهب", "fasid_al_madhhab"),
    ("مرتفع القول", "murtafi_al_qawl"),
    ("ملعون", "malun"),
)

_TRANSMISSION_EVALUATION_MARKERS: tuple[tuple[str, str], ...] = (
    ("ثقة", "thiqa"),
    ("ضعيف", "daif"),
    ("مضطرب", "mudtarib"),
    ("لا يعبأ به", "la_yuba_bihi"),
    ("لا يلتفت", "la_yultafat"),
    ("صحيح الحديث", "sahih_al_hadith"),
    ("ممدوح", "mamduh"),
    ("مذموم", "madhmum"),
    ("مجهول", "majhul"),
    ("كذاب", "kadhdhab"),
    ("وضاع", "wadda"),
    ("متهافت", "mutahafit"),
    ("قيل", "reported_qila"),
    ("يقال", "reported_yuqal"),
)

_BOOK_ROUTE_MARKERS: tuple[tuple[str, str], ...] = (
    ("له كتاب", "has_book"),
    ("له كتب", "has_books"),
    ("له أصل", "has_asl"),
    ("أخبرنا", "route_akhbarana"),
    ("حدثنا", "route_haddathana"),
    ("طريق", "route_tariq"),
    ("استثنى", "route_exception"),
    ("إلا كتاب", "book_exception"),
    ("روى عنه", "narrated_from_him"),
)

_MANIFEST_CACHE: dict[str, dict[str, Any]] | None = None


def _get_manifest_index() -> dict[str, dict[str, Any]]:
    """Return cached manifest records indexed by eShia source_book_id."""
    global _MANIFEST_CACHE
    if _MANIFEST_CACHE is None:
        _MANIFEST_CACHE = load_manifest_records_by_eshia_id()
    return _MANIFEST_CACHE


def _manifest_for_book(book: Book | None) -> dict[str, Any]:
    """Return authoritative manifest metadata for a book (DB metadata_json first)."""
    if book is not None and isinstance(book.metadata_json, dict):
        embedded = book.metadata_json.get("usul16_manifest")
        if isinstance(embedded, dict):
            return embedded
    manifest_idx = _get_manifest_index()
    if book is not None and book.source_book_id in manifest_idx:
        return manifest_idx[book.source_book_id]
    return {}


def _attribution_metadata(source_book_id: str, manifest_meta: dict[str, Any]) -> dict[str, Any]:
    """Explicit attribution, quarantine & digital-text warnings (never silently flattened)."""
    role = manifest_meta.get("role")
    action = manifest_meta.get("action")
    digital_warning = manifest_meta.get("digital_warning")
    trap = manifest_meta.get("trap")
    if source_book_id == "27444":
        return {
            "attribution_status": "attributed_excerpt",
            "disputed_attribution": True,
            "attribution_warning": (
                "Attributed to Ibn al-Ghadairi (reconstruction / attributed_excerpt). "
                "Exclude as direct testimony by default; store alongside competing witnesses."
            ),
            "role": role or "Attributed excerpts",
            "action": action or "REFERENCE",
            "digital_warning": digital_warning,
            "trap": trap,
        }
    if action == "QUARANTINE" or role == "QUARANTINE":
        return {
            "attribution_status": "quarantined_text_only",
            "disputed_attribution": False,
            "attribution_warning": (
                "QUARANTINE: searchable text only, zero graph/chain edges permitted."
            ),
            "role": role or "QUARANTINE",
            "action": "QUARANTINE",
            "digital_warning": digital_warning,
            "trap": trap,
        }
    if role == "Attributed excerpts":
        status = "attributed_excerpt"
    elif role == "Rijāl reports":
        status = "rijal_reports_selection"
    elif role == "Bibliography and strata":
        status = "primary_catalogue_and_strata"
    elif role in ("Mixed reports", "Verse reports", "Comparative reports"):
        status = "staged_reports_review_only"
    else:
        status = "reference_text"
    return {
        "attribution_status": status,
        "disputed_attribution": False,
        "attribution_warning": trap,
        "role": role,
        "action": action,
        "digital_warning": digital_warning,
        "trap": trap,
    }


def _extract_distinct_rijal_signals(text: str) -> dict[str, list[str]]:
    """Detect distinct doctrinal, transmission, and book/route markers verbatim."""
    norm = normalise_arabic_persian(text or "")
    if not norm:
        return {
            "doctrinal_sectarian_markers": [],
            "transmission_evaluation_markers": [],
            "book_route_markers": [],
        }

    def _scan(markers: tuple[tuple[str, str], ...]) -> list[str]:
        found: list[str] = []
        for ar, tag in markers:
            if normalise_arabic_persian(ar) in norm:
                found.append(f"{ar} ({tag})")
        return found

    return {
        "doctrinal_sectarian_markers": _scan(_DOCTRINAL_SECTARIAN_MARKERS),
        "transmission_evaluation_markers": _scan(_TRANSMISSION_EVALUATION_MARKERS),
        "book_route_markers": _scan(_BOOK_ROUTE_MARKERS),
    }


def _extract_verbatim_window(
    text_raw: str, query_terms: list[str], *, radius: int = 750
) -> str:
    """Return a clean verbatim Arabic window centered on the best matching term."""
    if not text_raw:
        return ""
    if len(text_raw) <= radius * 2:
        return text_raw

    # Try matching raw or normalised term to locate best offset in text_raw
    best_idx = -1
    for term in query_terms:
        if not term:
            continue
        idx = text_raw.find(term)
        if idx != -1:
            best_idx = idx
            break
    if best_idx == -1:
        # Approximate position via normalised text ratio (including conjunction spacing variants)
        norm_full = normalise_arabic_persian(text_raw)
        folded_full = fold_conjunction_spacing(norm_full)
        for term in query_terms:
            nt = normalise_arabic_persian(term)
            if not nt:
                continue
            nidx = norm_full.find(nt)
            if nidx != -1 and len(norm_full) > 0:
                best_idx = int((nidx / len(norm_full)) * len(text_raw))
                break
            ft = fold_conjunction_spacing(nt)
            fidx = folded_full.find(ft)
            if fidx != -1 and len(folded_full) > 0:
                best_idx = int((fidx / len(folded_full)) * len(text_raw))
                break
        if best_idx == -1:
            # Try individual words from first query term
            words = [w for w in query_terms[0].split() if len(w) >= 3] if query_terms else []
            for w in words:
                nidx = norm_full.find(normalise_arabic_persian(w))
                if nidx != -1 and len(norm_full) > 0:
                    best_idx = int((nidx / len(norm_full)) * len(text_raw))
                    break

    if best_idx == -1:
        return text_raw[: radius * 2].strip() + "…"

    start = max(0, best_idx - radius // 2)
    end = min(len(text_raw), best_idx + int(radius * 1.5))
    # Snap outward/inward to newline boundaries when nearby
    nl_before = text_raw.rfind("\n", max(0, start - 150), start + 1)
    if nl_before != -1:
        start = nl_before + 1
    nl_after = text_raw.find("\n", end, min(len(text_raw), end + 200))
    if nl_after != -1:
        end = nl_after
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(text_raw) else ""
    return f"{prefix}{text_raw[start:end].strip()}{suffix}"


def _core_nasab_queries(canonical_name_ar: str) -> list[str]:
    """Build ordered exact-phrase queries from canonical name down to `<ism> بن <father>`,
    including leading `الـ` / non-`الـ` variants used by classical rijal dictionaries."""
    cleaned = " ".join(canonical_name_ar.split()).strip()
    if not cleaned:
        return []
    base_forms: list[str] = [cleaned]
    tokens = cleaned.split()
    # e.g. "المفضل بن عمر الجعفي الكوفي" -> also query "المفضل بن عمر"
    if len(tokens) >= 3 and tokens[1] in ("بن", "ابن"):
        core = " ".join(tokens[:3])
        if core not in base_forms:
            base_forms.append(core)
    elif len(tokens) >= 4 and tokens[2] in ("بن", "ابن") and tokens[0] in ("أبو", "أبي", "عبد", "أبا"):
        core = " ".join(tokens[:4])
        if core not in base_forms:
            base_forms.append(core)

    queries: list[str] = []
    for form in base_forms:
        if form not in queries:
            queries.append(form)
        parts = form.split()
        if parts:
            first = parts[0]
            if first.startswith("ال") and len(first) > 3:
                alt = " ".join([first[2:], *parts[1:]])
                if alt not in queries:
                    queries.append(alt)
            elif not first.startswith("ال") and first not in ("أبو", "أبي", "أبا", "عبد", "ابن"):
                alt = " ".join([f"ال{first}", *parts[1:]])
                if alt not in queries:
                    queries.append(alt)
    return queries


_INDEX_LINE_RE = re.compile(r"^\s*[-–•]\s+.+[:：]\s*(?:ه\s*)?[\[\(]?[٠-٩\d]+")
_SUBJECT_HEADING_BEFORE_RE = re.compile(
    r"(?:\[\s*[٠-٩\d]+\s*\]\s*(?:[-–]\s*[٠-٩\d]+\s*[-–]\s*)?|[٠-٩\d]+\s*[-–]\s*|ما\s+روي\s+في\s+|ذكر\s+)$"
)


def _page_entry_priority_score(
    text_raw: str, query_terms: list[str], rank_idx: int
) -> tuple[int, int]:
    """Prefer actual biographical/chapter entries over cross-refs and index pages."""
    lines = [ln.strip() for ln in (text_raw or "").splitlines() if ln.strip()]
    index_lines = sum(1 for ln in lines if _INDEX_LINE_RE.match(ln))
    dash_lines = sum(1 for ln in lines if ln.startswith(("-", "–", "•")))
    is_index_page = (
        (index_lines >= 4 and (index_lines / max(len(lines), 1)) >= 0.2)
        or (dash_lines >= 8 and (dash_lines / max(len(lines), 1)) >= 0.35)
    )

    norm_terms = [normalise_arabic_persian(t) for t in query_terms if t]
    heading_hit = False
    norm_full = normalise_arabic_persian(text_raw or "")
    for nt in norm_terms:
        if not nt:
            continue
        pos = norm_full.find(nt)
        while pos != -1:
            # Collapse whitespace in the immediately preceding 30 chars so multi-line
            # headings like "[117]-\n2- المفضل بن عمر" match cleanly at the end.
            window_before = " ".join(norm_full[max(0, pos - 35) : pos].split())
            if _SUBJECT_HEADING_BEFORE_RE.search(window_before + " "):
                heading_hit = True
                break
            pos = norm_full.find(nt, pos + len(nt))
        if heading_hit:
            break

    if is_index_page:
        tier = 2
    elif heading_hit:
        tier = 0
    else:
        tier = 1
    return (tier, rank_idx)


def _query_primary_rijal_witnesses(
    db: Session,
    canonical_name_ar: str,
    *,
    extra_query_names: list[str] | None = None,
    max_per_book: int = 3,
    window_radius: int = 750,
) -> list[dict[str, Any]]:
    """Retrieve verbatim primary passages from Sprint 1 Tier 1A rijal books via FTS5."""
    query_terms = _core_nasab_queries(canonical_name_ar)
    for extra in extra_query_names or []:
        for q in _core_nasab_queries(extra):
            if q not in query_terms:
                query_terms.append(q)
    if not query_terms:
        return []

    use_fts = fts_table_exists(db, FTS_PAGES_TABLE)
    books_by_sid = {
        b.source_book_id: b
        for b in db.scalars(
            select(Book).where(Book.source_book_id.in_(ALL_RIJAL_SPINE_SOURCE_BOOK_IDS))
        )
    }
    present_sids = [sid for sid in ALL_RIJAL_SPINE_SOURCE_BOOK_IDS if sid in books_by_sid]
    if not present_sids:
        return []

    candidate_pool_size = max(max_per_book * 4, 12)
    # Batch FTS5 across all rijal spine books in ONE query per name variant
    # (instead of 12+ sequential per-book SQLite round trips) so parallel bursts
    # of get_narrator_dossier stay sub-second and never stall stdio MCP clients.
    page_ids_by_sid: dict[str, list[int]] = defaultdict(list)
    matched_term_by_page: dict[int, str] = {}

    if use_fts:
        all_found_pids: list[int] = []
        seen_pids: set[int] = set()
        for term in query_terms:
            pids = search_pages_fts(
                db,
                term,
                source_book_ids=present_sids,
                limit=candidate_pool_size * len(present_sids),
                phrase=True,
            )
            for pid in pids:
                if pid not in seen_pids:
                    seen_pids.add(pid)
                    all_found_pids.append(pid)
                    matched_term_by_page[pid] = term
        if not all_found_pids:
            return []
        order_map = {pid: idx for idx, pid in enumerate(all_found_pids)}
        pages_by_sid: dict[str, list[Page]] = defaultdict(list)
        for page in db.scalars(
            select(Page).options(joinedload(Page.book)).where(Page.id.in_(all_found_pids))
        ):
            pages_by_sid[page.book.source_book_id].append(page)
    else:
        order_map = {}
        pages_by_sid = defaultdict(list)
        for sid in present_sids:
            book = books_by_sid[sid]
            seen_book_pids: set[int] = set()
            for term in query_terms:
                norm_t = normalise_arabic_persian(term)
                rows = list(
                    db.scalars(
                        select(Page)
                        .where(
                            Page.book_id == book.id,
                            Page.text_normalised.ilike(f"%{norm_t}%"),
                        )
                        .order_by(Page.volume_number, Page.page_number)
                        .limit(candidate_pool_size)
                    )
                )
                for page in rows:
                    if page.id not in seen_book_pids:
                        seen_book_pids.add(page.id)
                        order_map[page.id] = len(order_map)
                        matched_term_by_page[page.id] = term
                        pages_by_sid[sid].append(page)
                if len(seen_book_pids) >= candidate_pool_size:
                    break

    witnesses: list[dict[str, Any]] = []
    for sid in present_sids:
        pages = pages_by_sid.get(sid, [])
        if not pages:
            continue
        book = books_by_sid[sid]
        manifest_meta = _manifest_for_book(book)
        attr = _attribution_metadata(sid, manifest_meta)
        pages.sort(
            key=lambda p: _page_entry_priority_score(
                p.text_raw or "", query_terms, order_map.get(p.id, 999)
            )
        )

        for page in pages[:max_per_book]:
            raw = page.text_raw or ""
            excerpt = _extract_verbatim_window(raw, query_terms, radius=window_radius)
            signals = _extract_distinct_rijal_signals(excerpt)
            witnesses.append(
                {
                    "eshia_id": sid,
                    "book_id": book.id,
                    "tier": manifest_meta.get("tier"),
                    "sprint": manifest_meta.get("sprint"),
                    "title_ar": manifest_meta.get("title_ar") or book.title_original,
                    "title_en": manifest_meta.get("title_en"),
                    "author_ah": manifest_meta.get("author_ah"),
                    "edition_note": manifest_meta.get("edition_note"),
                    "graph_partition": manifest_meta.get("graph_partition"),
                    **attr,
                    "volume_number": page.volume_number,
                    "page_number": page.page_number,
                    "source_url": page.source_url,
                    "matched_query": matched_term_by_page.get(page.id, query_terms[0]),
                    "page_char_count": len(raw),
                    "verbatim_excerpt": excerpt,
                    "distinct_signals": signals,
                }
            )

    return witnesses


def _normalise_tier_filter(tiers: list[str] | None) -> set[str] | None:
    if not tiers:
        return None
    out: set[str] = set()
    for t in tiers:
        cleaned = str(t).strip().upper()
        if cleaned.startswith("TIER"):
            cleaned = cleaned[4:].strip()
        if cleaned:
            out.add(cleaned)
    return out or None


def search_reference_texts(
    db: Session,
    query: str,
    *,
    source_book_ids: list[str] | None = None,
    tiers: list[str] | None = None,
    sprints: list[int] | None = None,
    actions: list[str] | None = None,
    include_mujam: bool = False,
    phrase: bool = False,
    limit: int = 20,
    window_radius: int = 750,
) -> dict[str, Any]:
    """Search staged primary reference texts (Sprints 1–2, optional Mu'jam) via FTS5.

    Supports filtering by `source_book_ids`, `tiers` (e.g. ["1A", "1C"]),
    `sprints` (e.g. [1, 2]), and `actions` (e.g. ["QUARANTINE", "STAGE_ONLY"]).
    Returns verbatim Arabic excerpts with full manifest provenance (`tier`,
    `sprint`, `action`, `graph_partition`, `digital_warning`, `trap`,
    `attribution_status`) and non-collapsed signal tags.
    """
    q = query.strip()
    if not q:
        return {"status": "error", "error": "Query must be non-empty.", "results": []}

    limit = max(1, min(limit, 100))
    if source_book_ids:
        target_sids = list(dict.fromkeys(str(s).strip() for s in source_book_ids if str(s).strip()))
    else:
        target_sids = list(STAGED_AUDIT_SOURCE_BOOK_IDS)
        if include_mujam and "14036" not in target_sids:
            target_sids.append("14036")

    tier_set = _normalise_tier_filter(tiers)
    sprint_set = {int(s) for s in sprints} if sprints else None
    action_set = {str(a).strip().upper() for a in actions if str(a).strip()} if actions else None

    if tier_set or sprint_set or action_set:
        books_by_sid = {
            b.source_book_id: b
            for b in db.scalars(select(Book).where(Book.source_book_id.in_(target_sids)))
        }
        filtered_sids: list[str] = []
        for sid in target_sids:
            meta = _manifest_for_book(books_by_sid.get(sid))
            if not meta:
                continue
            if tier_set and str(meta.get("tier") or "").strip().upper() not in tier_set:
                continue
            if sprint_set and meta.get("sprint") not in sprint_set:
                continue
            if action_set and str(meta.get("action") or "").strip().upper() not in action_set:
                continue
            filtered_sids.append(sid)
        target_sids = filtered_sids

    if not target_sids:
        return {
            "status": "ok",
            "query": q,
            "query_normalised": normalise_arabic_persian(q),
            "source_book_ids": [],
            "filters": {
                "tiers": sorted(tier_set) if tier_set else [],
                "sprints": sorted(sprint_set) if sprint_set else [],
                "actions": sorted(action_set) if action_set else [],
            },
            "retrieval_mode": "filtered_empty",
            "count": 0,
            "results": [],
        }

    use_fts = fts_table_exists(db, FTS_PAGES_TABLE)
    if use_fts:
        page_ids = search_pages_fts(
            db, q, source_book_ids=target_sids, limit=limit, phrase=phrase
        )
        retrieval_mode = "pages_fts5_phrase" if phrase else "pages_fts5"
    else:
        norm_q = normalise_arabic_persian(q)
        q_variants = expand_conjunction_variants(norm_q)
        page_ids = [
            int(pid)
            for (pid,) in db.execute(
                select(Page.id)
                .join(Book, Book.id == Page.book_id)
                .where(
                    Book.source_book_id.in_(target_sids),
                    or_(*(Page.text_normalised.ilike(f"%{qv}%") for qv in q_variants)),
                )
                .order_by(Book.id, Page.volume_number, Page.page_number)
                .limit(limit)
            )
        ]
        retrieval_mode = "pages_ilike_fallback"

    if not page_ids:
        return {
            "status": "ok",
            "query": q,
            "query_normalised": normalise_arabic_persian(q),
            "source_book_ids": target_sids,
            "filters": {
                "tiers": sorted(tier_set) if tier_set else [],
                "sprints": sorted(sprint_set) if sprint_set else [],
                "actions": sorted(action_set) if action_set else [],
            },
            "retrieval_mode": retrieval_mode,
            "count": 0,
            "results": [],
        }

    order_map = {pid: idx for idx, pid in enumerate(page_ids)}
    pages = list(
        db.scalars(
            select(Page).options(joinedload(Page.book)).where(Page.id.in_(page_ids))
        )
    )
    pages.sort(key=lambda p: order_map.get(p.id, 999))

    results: list[dict[str, Any]] = []
    for page in pages:
        book = page.book
        sid = book.source_book_id
        manifest_meta = _manifest_for_book(book)
        attr = _attribution_metadata(sid, manifest_meta)
        raw = page.text_raw or ""
        excerpt = _extract_verbatim_window(raw, [q], radius=window_radius)
        results.append(
            {
                "eshia_id": sid,
                "book_id": book.id,
                "tier": manifest_meta.get("tier"),
                "sprint": manifest_meta.get("sprint"),
                "title_ar": manifest_meta.get("title_ar") or book.title_original,
                "title_en": manifest_meta.get("title_en"),
                "author_ah": manifest_meta.get("author_ah"),
                "edition_note": manifest_meta.get("edition_note"),
                "graph_partition": manifest_meta.get("graph_partition"),
                **attr,
                "volume_number": page.volume_number,
                "page_number": page.page_number,
                "source_url": page.source_url,
                "page_char_count": len(raw),
                "verbatim_excerpt": excerpt,
                "distinct_signals": _extract_distinct_rijal_signals(excerpt),
            }
        )

    return {
        "status": "ok",
        "query": q,
        "query_normalised": normalise_arabic_persian(q),
        "source_book_ids": target_sids,
        "filters": {
            "tiers": sorted(tier_set) if tier_set else [],
            "sprints": sorted(sprint_set) if sprint_set else [],
            "actions": sorted(action_set) if action_set else [],
        },
        "retrieval_mode": retrieval_mode,
        "count": len(results),
        "results": results,
    }


def _cluster_root(person_id: int | None, clusters: dict[int, set[int]]) -> int | None:
    if person_id is None:
        return None
    members = clusters.get(person_id)
    return min(members) if members else person_id


def _generation_dict(gen: PersonGeneration | None) -> dict[str, Any] | None:
    if gen is None:
        return None
    return {
        "gen_lo": gen.gen_lo,
        "gen_hi": gen.gen_hi,
        "gen_point": gen.gen_point,
        "method": gen.method,
        "anchor_derived": gen.method in _ANCHOR_GEN_METHODS,
        "evidence_summary": gen.evidence_summary,
        "evidence_json": gen.evidence_json,
        "resolver_version": gen.resolver_version,
    }


def _make_snippet(text: str | None, query: str | None = None, radius: int = 120) -> str:
    if not text:
        return ""
    compact = " ".join(text.split())
    if not query:
        return compact[: radius * 2]
    idx = compact.casefold().find(query.casefold())
    if idx == -1:
        norm_text = normalise_arabic_persian(compact)
        norm_q = normalise_arabic_persian(query)
        if norm_q and norm_q in norm_text:
            return compact[: radius * 2]
        return compact[: radius * 2]
    start = max(0, idx - radius)
    end = min(len(compact), idx + len(query) + radius)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(compact) else ""
    return f"{prefix}{compact[start:end].strip()}{suffix}"


def _person_summary(
    person: Person | None,
    *,
    gen: PersonGeneration | None = None,
    cluster_root_id: int | None = None,
) -> dict[str, Any] | None:
    if person is None:
        return None
    return {
        "person_id": person.id,
        "cluster_root_person_id": cluster_root_id if cluster_root_id is not None else person.id,
        "canonical_name_ar": person.canonical_name_ar,
        "kind": person.kind,
        "origin": person.origin,
        "kunya": person.kunya,
        "laqab": person.laqab,
        "nisba": person.nisba,
        "death_year_note": person.death_year_note,
        "primary_entry_id": person.primary_entry_id,
        "generation": _generation_dict(gen),
    }


_CLUSTER_CACHE_LOCK = threading.Lock()
_CLUSTER_CACHE_KEY: tuple[str, int, int] | None = None
_CLUSTER_CACHE_MAP: dict[int, set[int]] | None = None


def _sqlite_db_cache_key(db: Session) -> tuple[str, int, int] | None:
    """Return (path, mtime_ns, size) for a file-backed SQLite DB, or None for :memory:."""
    try:
        bind = db.get_bind()
        if bind is None or bind.dialect.name != "sqlite":
            return None
        from sqlalchemy import text as _sql_text

        row = db.execute(_sql_text("PRAGMA database_list")).first()
        if not row or not row[2]:
            return None
        db_file = str(row[2])
        st = os.stat(db_file)
        return (db_file, st.st_mtime_ns, st.st_size)
    except Exception:
        return None


def _cached_same_person_clusters(
    db: Session, person_ids: set[int]
) -> dict[int, set[int]]:
    """Return same_person_as clusters, caching the static union-find for file DBs."""
    global _CLUSTER_CACHE_KEY, _CLUSTER_CACHE_MAP
    if not person_ids:
        return {}
    cache_key = _sqlite_db_cache_key(db)
    if cache_key is None:
        return same_person_clusters(db, person_ids)

    with _CLUSTER_CACHE_LOCK:
        if _CLUSTER_CACHE_KEY != cache_key or _CLUSTER_CACHE_MAP is None:
            _CLUSTER_CACHE_MAP = same_person_clusters(db, None)
            _CLUSTER_CACHE_KEY = cache_key
        full_map = _CLUSTER_CACHE_MAP

    return {pid: full_map.get(pid, {pid}) for pid in person_ids}


def _load_person_metadata(
    db: Session, person_ids: set[int]
) -> tuple[dict[int, Person], dict[int, PersonGeneration], dict[int, set[int]]]:
    if not person_ids:
        return {}, {}, {}
    clusters = _cached_same_person_clusters(db, person_ids)
    expanded_ids = set(person_ids)
    for members in clusters.values():
        expanded_ids.update(members)

    persons = {
        p.id: p
        for p in db.scalars(select(Person).where(Person.id.in_(expanded_ids)))
    }
    generations = {
        g.person_id: g
        for g in db.scalars(
            select(PersonGeneration).where(PersonGeneration.person_id.in_(expanded_ids))
        )
    }
    return persons, generations, clusters


_ASHAB_AL_IJMA_MURSIL_NORMS = frozenset(
    normalise_arabic_persian(s)
    for s in (
        "ابن أبي عمير",
        "محمد بن أبي عمير",
        "صفوان",
        "صفوان بن يحيى",
        "أحمد بن محمد بن أبي نصر",
        "أحمد بن محمد بن أبي نصر البزنطي",
        "البزنطي",
    )
)
_ANON_DOSSIER_NODE_RE = re.compile(
    normalise_arabic_persian(
        r"^(?:رجل|امراة|بعض\s+اصحابنا|بعض\s+اصحابه|بعضهم|شيخ\s+من\s+اصحابنا|"
        r"من\s+اخبره|من\s+حدثه|من\s+ذكره|عمن\s+اخبره|عمن\s+حدثه|عمن\s+ذكره|"
        r"رفعه|مرسلا|مقطوعا|خاله|عمه|بعض\s+من)$"
    )
)
_RAF_OR_IRSAL_PHRASE_RE = re.compile(
    normalise_arabic_persian(
        r"\b(?:رفعه|يرفعه|مرفوع|مرفوعا|مرسل|مرسلا|مقطوع|مقطوعا|بلغه)\b"
    )
)
_EMBEDDED_ANON_IN_TOKEN_RE = re.compile(
    normalise_arabic_persian(
        r"(?:^|\s)(?:رفعه|يرفعه|مرفوعا|مرسلا|مقطوعا|عمن\s+ذكره|عمن\s+حدثه|عمن\s+اخبره|"
        r"عمن$|بعض\s+اصحابنا|بعض\s+اصحابه|بعض\s+من|رجل\s+من\s+اصحابنا|شيخ\s+من\s+اصحابنا|"
        r"عن\s+رجل|عن\s+بعض|عن\s+غير\s+واحد)(?:\s|$)"
    )
)
_FIXED_MASUM_TABAQA_PATTERNS: tuple[tuple[re.Pattern[str], int | None, str, int], ...] = (
    (
        re.compile(normalise_arabic_persian(r"\b(?:رسول\s+الله|النبي|نبي\s+الله)\b")),
        None,
        "رسول الله صلى الله عليه وآله",
        0,
    ),
    (
        re.compile(normalise_arabic_persian(r"\b(?:امير\s+المؤمنين|امير\s+المومنين|علي\s+بن\s+ابي\s+طالب)\b")),
        15596,
        "علي بن أبي طالب أمير المؤمنين عليه السلام",
        1,
    ),
    (
        re.compile(normalise_arabic_persian(r"\b(?:علي\s+بن\s+الحسين|زين\s+العابدين|السجاد)\b")),
        15599,
        "علي بن الحسين السجاد عليه السلام",
        3,
    ),
    (
        re.compile(normalise_arabic_persian(r"\b(?:ابي\s+جعفر\s+الثاني|ابو\s+جعفر\s+الثاني|الجواد)\b")),
        None,
        "محمد بن علي الجواد عليه السلام",
        8,
    ),
    (
        re.compile(normalise_arabic_persian(r"\b(?:ابي\s+الحسن\s+الثالث|ابو\s+الحسن\s+الثالث|الهادي)\b")),
        None,
        "علي بن محمد الهادي عليه السلام",
        9,
    ),
    (
        re.compile(normalise_arabic_persian(r"\b(?:ابي\s+محمد\s+العسكري|ابو\s+محمد\s+العسكري|الحسن\s+العسكري)\b")),
        None,
        "الحسن بن علي العسكري عليه السلام",
        10,
    ),
    (
        re.compile(normalise_arabic_persian(r"\b(?:ابي\s+الحسن\s+الرضا|ابو\s+الحسن\s+الرضا|الرضا|علي\s+بن\s+موسي)\b")),
        None,
        "علي بن موسى الرضا عليه السلام",
        7,
    ),
    (
        re.compile(normalise_arabic_persian(r"\b(?:موسي\s+بن\s+جعفر|الكاظم|ابي\s+ابراهيم|ابو\s+ابراهيم|ابي\s+الحسن\s+الاول)\b")),
        None,
        "موسى بن جعفر الكاظم عليه السلام",
        6,
    ),
    (
        re.compile(normalise_arabic_persian(r"\b(?:ابي\s+عبد\s+الله|ابو\s+عبد\s+الله|ابا\s+عبد\s+الله|جعفر\s+بن\s+محمد\s+الصادق|الصادق)\b")),
        15601,
        "جعفر بن محمد الصادق عليه السلام",
        5,
    ),
    (
        re.compile(normalise_arabic_persian(r"\b(?:ابي\s+جعفر|ابو\s+جعفر|ابا\s+جعفر|محمد\s+بن\s+علي\s+الباقر|الباقر)\b")),
        15600,
        "محمد بن علي الباقر عليه السلام",
        4,
    ),
)


def infer_fixed_masum_tabaqa(surface_raw_or_norm: str | None) -> tuple[int | None, str, int] | None:
    """Return `(person_id, canonical_name_ar, tabaqa)` if surface names a known Ma'sum."""
    sn = " ".join(normalise_arabic_persian(surface_raw_or_norm or "").split())
    if not sn:
        return None
    # Guard against `أبي عبد الله رجل من أصحابنا`
    if _EMBEDDED_ANON_IN_TOKEN_RE.search(sn):
        return None
    for rx, pid, cname, tab in _FIXED_MASUM_TABAQA_PATTERNS:
        if rx.search(sn):
            return (pid, cname, tab)
    return None


_COMP_LAYERS_SUMMARY_RE = re.compile(r"Companion of Imam layer\(s\) \{([0-9,\s]+)\}")
_EARLY_DEATH_SUMMARY_RE = re.compile(r"Early death year ([0-9]{1,3}) AH")


def pure_biographical_anchor_bounds(
    gen_lo: int, gen_hi: int, method: str | None, evidence_summary: str | None
) -> tuple[int, int]:
    """Return unpadded, edge-undistorted biographical tabaqat bounds for anchor-backed persons."""
    if (method or "") == "imam_fixed":
        return int(gen_lo), int(gen_hi)
    ev_sum = str(evidence_summary or "")
    m_layers = _COMP_LAYERS_SUMMARY_RE.search(ev_sum)
    if m_layers:
        parsed_layers = [
            int(tok.strip())
            for tok in m_layers.group(1).split(",")
            if tok.strip().isdigit()
        ]
        if parsed_layers:
            return min(parsed_layers) + 1, max(parsed_layers) + 1
    m_yr = _EARLY_DEATH_SUMMARY_RE.search(ev_sum)
    if m_yr:
        yr = int(m_yr.group(1))
        return (1, 1) if yr <= 65 else (2, 3)
    return int(gen_lo), int(gen_hi)


def detect_chain_chronological_anomalies(
    chain_payloads: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Detect Boroujerdi tabaqat chasms (>=3 generations) and inversions (>=2 generations) across adjacent anchor-backed chain links."""
    from eshia_research.isnad.tokenizer import split_gap_marker

    anomalies: list[dict[str, Any]] = []
    for ch in chain_payloads:
        nodes = ch.get("nodes") or []
        cnum = ch.get("chain_number", 1)

        def _node_is_gap_or_marker(nd: dict[str, Any]) -> bool:
            ntype = nd.get("node_type")
            if ntype == "unknown_person":
                return True
            tnorm = " ".join(normalise_arabic_persian(nd.get("raw_token") or "").split())
            if not tnorm:
                return False
            _, marker = split_gap_marker(tnorm)
            if marker is not None or _ANON_DOSSIER_NODE_RE.match(tnorm) or _EMBEDDED_ANON_IN_TOKEN_RE.search(tnorm):
                return True
            return False

        def _extract_gen_info(
            nd: dict[str, Any], is_terminal: bool
        ) -> tuple[int | None, int | None, str | None, int, int, str] | None:
            if _node_is_gap_or_marker(nd):
                return None
            eff_p = (nd.get("effective_resolution") or {}).get("person") or {}
            gen = eff_p.get("generation") or {}
            if gen.get("gen_lo") is not None and gen.get("gen_hi") is not None:
                a_lo, a_hi = pure_biographical_anchor_bounds(
                    int(gen["gen_lo"]),
                    int(gen["gen_hi"]),
                    str(gen.get("method") or ""),
                    str(gen.get("evidence_summary") or ""),
                )
                return (
                    eff_p.get("person_id"),
                    eff_p.get("cluster_root_person_id") or eff_p.get("person_id"),
                    eff_p.get("canonical_name_ar") or nd.get("raw_token"),
                    a_lo,
                    a_hi,
                    str(gen.get("method") or ""),
                )
            # Check rank-1 Ma'sum resolution or terminal Ma'sum surface (e.g. `رأيت أمير المؤمنين ع`)
            for r in nd.get("ranked_resolutions") or []:
                rp = r.get("person") or {}
                rgen = rp.get("generation") or {}
                if rp.get("kind") == "masum" and rgen.get("gen_lo") is not None and rgen.get("gen_hi") is not None:
                    return (
                        rp.get("person_id"),
                        rp.get("cluster_root_person_id") or rp.get("person_id"),
                        rp.get("canonical_name_ar") or nd.get("raw_token"),
                        int(rgen["gen_lo"]),
                        int(rgen["gen_hi"]),
                        str(rgen.get("method") or "imam_fixed"),
                    )
            if is_terminal or nd.get("node_type") == "imam":
                m_inf = infer_fixed_masum_tabaqa(nd.get("raw_token"))
                if m_inf is not None:
                    mpid, mcname, mtab = m_inf
                    return (mpid, mpid, mcname, mtab, mtab, "imam_fixed")
            return None

        extracted = [
            _extract_gen_info(nd, idx == len(nodes) - 1)
            for idx, nd in enumerate(nodes)
        ]
        for idx in range(len(nodes) - 1):
            s_info = extracted[idx]
            t_info = extracted[idx + 1]
            if s_info is None or t_info is None:
                continue
            s_pid, s_root, s_name, s_lo, s_hi, s_method = s_info
            t_pid, t_root, t_name, t_lo, t_hi, t_method = t_info
            # Require anchor-derived tabaqat evidence on both sides so circular
            # unanchored propagation noise never emits a hard chronological chasm.
            if s_method not in _ANCHOR_GEN_METHODS or t_method not in _ANCHOR_GEN_METHODS:
                continue
            if s_method == "imam_fixed" and t_method == "imam_fixed":
                continue
            tp_norm = normalise_arabic_persian(nodes[idx + 1].get("transmission_phrase") or "")
            if _RAF_OR_IRSAL_PHRASE_RE.search(tp_norm):
                continue
            if s_lo - t_hi >= 3:
                anomalies.append(
                    {
                        "chain_number": cnum,
                        "anomaly_type": "generational_chasm_inqaṭa",
                        "student_position": nodes[idx].get("position", idx),
                        "student_surface": nodes[idx].get("raw_token"),
                        "student_person_id": s_pid,
                        "student_cluster_root_person_id": s_root,
                        "student_name_ar": s_name,
                        "student_tabaqa_interval": [s_lo, s_hi],
                        "student_tabaqa_method": s_method,
                        "teacher_position": nodes[idx + 1].get("position", idx + 1),
                        "teacher_surface": nodes[idx + 1].get("raw_token"),
                        "teacher_person_id": t_pid,
                        "teacher_cluster_root_person_id": t_root,
                        "teacher_name_ar": t_name,
                        "teacher_tabaqa_interval": [t_lo, t_hi],
                        "teacher_tabaqa_method": t_method,
                        "generation_gap": s_lo - t_hi,
                    }
                )
            elif t_lo - s_hi >= 2:
                anomalies.append(
                    {
                        "chain_number": cnum,
                        "anomaly_type": "chronological_inversion",
                        "student_position": nodes[idx].get("position", idx),
                        "student_surface": nodes[idx].get("raw_token"),
                        "student_person_id": s_pid,
                        "student_cluster_root_person_id": s_root,
                        "student_name_ar": s_name,
                        "student_tabaqa_interval": [s_lo, s_hi],
                        "student_tabaqa_method": s_method,
                        "teacher_position": nodes[idx + 1].get("position", idx + 1),
                        "teacher_surface": nodes[idx + 1].get("raw_token"),
                        "teacher_person_id": t_pid,
                        "teacher_cluster_root_person_id": t_root,
                        "teacher_name_ar": t_name,
                        "teacher_tabaqa_interval": [t_lo, t_hi],
                        "teacher_tabaqa_method": t_method,
                        "inversion_generations": t_lo - s_hi,
                    }
                )
    return anomalies


def _canonical_commentary_url(c: HadithCommentary) -> str | None:
    """Ensure commentary eShia URLs always carry the 5-digit source_book_id."""
    sbid = None
    if c.source_key in COMMENTARY_SOURCES:
        sbid = COMMENTARY_SOURCES[c.source_key].source_book_id
    elif c.commentary_book is not None:
        sbid = c.commentary_book.source_book_id
    if sbid and c.volume_start is not None and c.page_start is not None:
        return f"https://lib.eshia.ir/{sbid}/{c.volume_start}/{c.page_start}"
    return c.source_url


def _reconcile_grading_locator(
    g: HadithGrading,
    matched_mirat: HadithCommentary | None,
) -> dict[str, Any]:
    """Cross-check imported Thaqalayn Mir'at al-'Uqul reference strings against aligned Mir'at volume/page."""
    extra: dict[str, Any] = {}
    if (
        matched_mirat is not None
        and matched_mirat.volume_start is not None
        and matched_mirat.page_start is not None
        and (g.grader_key == "majlisi" or "mir" in (g.reference_en or "").lower())
    ):
        v_ver = int(matched_mirat.volume_start)
        p_ver = int(matched_mirat.page_start)
        extra["verified_edition_locator"] = f"Mir'at al-'Uqul {v_ver}:{p_ver}"
        extra["verified_source_url"] = _canonical_commentary_url(matched_mirat)
        m_ref = re.search(r"\((\d+)\s*[/,:]\s*(\d+)\)|\b(\d+)\s*[/,:]\s*(\d+)\b", g.reference_en or "")
        if m_ref:
            rv = int(m_ref.group(1) or m_ref.group(3))
            rp = int(m_ref.group(2) or m_ref.group(4))
            if (rv, rp) != (v_ver, p_ver):
                extra["locator_discrepancy_note"] = (
                    f"Imported grading string cites {rv}/{rp}, whereas the aligned Mir'at al-'Uqul "
                    f"commentary passage in this corpus stands at vol. {v_ver}, p. {p_ver}."
                )
    return extra


def _build_hadith_methodology_comparison(
    chain_payloads: list[dict[str, Any]],
    gradings: list[HadithGrading],
    *,
    is_retired_fragment: bool = False,
    matched_mirat: HadithCommentary | None = None,
) -> dict[str, Any]:
    """Contrast structural chain connectivity (via shared `assess_chain_topology`), classical grades, and general rijal premises."""
    from eshia_research.isnad.topology import assess_chain_topology

    topology = assess_chain_topology(
        chain_payloads, is_retired_fragment=is_retired_fragment
    )
    anon_links: list[dict[str, Any]] = []
    mursil_ashab_ijma: str | None = None
    has_ungoverned_gap = False
    ambiguous_nodes: list[str] = []

    for br in topology.branch_assessments:
        for gap in br.gaps:
            anon_links.append(
                {
                    "branch_index": br.branch_index,
                    "position": gap.position,
                    "surface_form": gap.surface_form,
                    "reason": gap.reason,
                    "preceding_transmitter": gap.preceding_transmitter,
                    "mursal_exception_narrator": gap.mursal_exception_narrator,
                }
            )
            if gap.mursal_exception_narrator is not None:
                mursil_ashab_ijma = gap.mursal_exception_narrator
            else:
                has_ungoverned_gap = True

    for ch in chain_payloads:
        nodes = ch.get("nodes") or []
        for idx, nd in enumerate(nodes):
            if nd.get("node_type") == "imam":
                continue
            tnorm = " ".join(normalise_arabic_persian(nd.get("raw_token") or "").split())
            if (
                idx <= 1
                and tnorm == normalise_arabic_persian("عدة من أصحابنا")
                and any(
                    isinstance(r, dict) and r.get("status") == "via_collective"
                    for r in (nd.get("ranked_resolutions") or [])
                )
            ):
                continue
            eff_status = (nd.get("effective_resolution") or {}).get("status")
            if eff_status in ("ambiguous", "kept_ambiguous", "unresolved", "missing_rank1"):
                ambiguous_nodes.append(nd.get("raw_token") or "")

    recorded_judgments = [
        {
            "scholar": g.author_name_en,
            "grader_key": g.grader_key,
            "recorded_grade_ar": g.grade_ar,
            "recorded_grade_en": g.grade_en,
            "reference": g.reference_en,
            **_reconcile_grading_locator(g, matched_mirat),
            "reasoning_disclosure": (
                "Recorded per-report grading; the short grading notice does not "
                "state verbatim which auxiliary premise (e.g. marāsīl exception or "
                "contextual qarīna) the scholar relied upon."
            ),
        }
        for g in gradings
    ]

    if is_retired_fragment:
        strict_result = "not_applicable_retired_fragment"
    elif not chain_payloads or topology.is_formally_connected is None:
        strict_result = "no_parsed_chain_to_evaluate"
    elif topology.is_formally_connected is False:
        strict_result = "unresolved_anonymous_intermediary"
    elif ambiguous_nodes:
        strict_result = "ambiguous_or_unidentified_link"
    else:
        strict_result = "formally_connected_named_links"

    frameworks: list[dict[str, Any]] = [
        {
            "framework": "strict_named_ittisal",
            "description": "Requires every link to be an identified, individually accredited transmitter.",
            "result": strict_result,
            "blocking_links": [a["surface_form"] for a in anon_links] or ambiguous_nodes[:5],
        }
    ]
    if mursil_ashab_ijma is not None:
        frameworks.append(
            {
                "framework": "classical_marasil_ibn_abi_umayr_premise",
                "description": (
                    f"Accepts disconnected reports immediately below {mursil_ashab_ijma} under the "
                    "auxiliary premise that he transmitted only from trustworthy narrators "
                    "(cf. al-Tusi, al-'Udda; note al-Tusi himself rejects such a mursal in "
                    "Tahdhib 8:257 / Istibsar 4:27 when opposing musnad reports)."
                ),
                "result": (
                    "insufficient_other_ungoverned_gap_present"
                    if has_ungoverned_gap
                    else "potentially_accepted_if_auxiliary_premise_adopted"
                ),
                "required_premise": f"{mursil_ashab_ijma} لا يروي ولا يرسل إلا عن ثقة",
            }
        )
        frameworks.append(
            {
                "framework": "khui_general_rijali_rule",
                "scope": "general_methodological_rule_not_individual_report_grade",
                "description": (
                    "Al-Khu'i (Mu'jam Rijal al-Hadith 1:61-64, 15:297) rejects the general "
                    "authentication of marāsīl Ibn Abī 'Umayr and his peers, citing empirical "
                    "transmissions from weakened narrators (e.g. al-Husayn b. Ahmad al-Minqari)."
                ),
                "result": "no_automatic_mursal_exception",
                "primary_references": [
                    "https://lib.eshia.ir/14036/1/61",
                    "https://lib.eshia.ir/14036/1/64",
                    "https://lib.eshia.ir/14036/15/297",
                ],
            }
        )

    return {
        "overall_state": topology.overall_state,
        "is_formally_connected": topology.is_formally_connected,
        "any_branch_connected": topology.any_connected,
        "all_branches_connected": topology.all_connected,
        "branch_state_counts": topology.state_counts,
        "branch_endpoints": topology.branch_endpoints,
        "anonymous_intermediaries": anon_links,
        "recorded_classical_judgments": recorded_judgments,
        "methodological_frameworks": frameworks,
    }


def get_hadith_dossier(
    db: Session,
    public_id: str,
    *,
    include_unmatched_commentaries: bool = False,
    resolver_version: str = PERSON_RESOLVER_VERSION,
) -> dict[str, Any] | None:
    """Return the complete source-verifiable dossier for one hadith.

    Includes raw/effective isnad & matn, split review state, parsed chain nodes,
    all ranked Person resolutions with dalil and admin overlay, all source-linked
    Mashyakha proposals (proposed + needs_review), gradings, topics, translations,
    and aligned commentaries (Mir'at al-'Uqul, Sharh al-Mazandarani, etc.).
    """
    public_id_clean = public_id.strip()
    hadith = db.scalar(
        select(Hadith)
        .options(
            joinedload(Hadith.book)
            .selectinload(Book.author_links)
            .joinedload(BookAuthor.author)
        )
        .where(Hadith.public_id == public_id_clean)
    )
    if hadith is None:
        return None

    split_review = db.scalar(
        select(HadithSplitReview).where(HadithSplitReview.hadith_id == hadith.id)
    )
    from eshia_research.effective_reports import (
        get_effective_hadith_text,
        is_retired_hadith,
        resolve_retired_uid_redirect,
    )

    retired = is_retired_hadith(hadith, split_review)
    tombstone = (
        resolve_retired_uid_redirect(db, hadith, split_review)
        if retired
        else None
    )
    effective_isnad, raw_effective_matn, _ = get_effective_hadith_text(
        hadith, split_review
    )
    sbid_h = hadith.book.source_book_id if hadith.book else ""
    disc_seg = segment_hadith_discourse(sbid_h, raw_effective_matn)
    effective_matn = "" if retired else disc_seg["transmitted_matn_raw"]

    # Check adjacent page paragraphs for following compiler discussion (e.g. al-Saduq after faqih-1031)
    adjacent_compiler_notes: list[dict[str, Any]] = []
    if sbid_h in ("11021", "10083", "11002", "11005") and not disc_seg["compiler_commentary"]:
        adj_pages = list(
            db.scalars(
                select(Page)
                .where(
                    Page.book_id == hadith.book_id,
                    Page.volume_number == hadith.volume_start,
                    Page.page_number.between(hadith.page_start, (hadith.page_end or hadith.page_start) + 1),
                )
                .order_by(Page.page_number)
            )
        )
        # Strip page-bottom footnote blocks (`\n\n[1]. ...`) per page so cross-page compiler prose stays contiguous
        cleaned_pg_chunks = [
            re.split(r"\r?\n\s*\r?\n\s*\[[0-9٠-٩]+\]\.", pg.text_raw or "", maxsplit=1)[0]
            for pg in adj_pages
        ]
        joined_pg = "\n".join(cleaned_pg_chunks)
        pg_norm, pg_map = _norm_with_offsets(joined_pg)
        matn_norm_clean = re.sub(
            normalise_arabic_persian(
                r"[\s.،:؛«»\"']*(?:صلي\s+الله\s+عليه\s+و\s*اله(?:\s+و\s*سلم)?|عليه\s+السلام|عليهما\s+السلام|عليهم\s+السلام|ص|ع)[\s.،:؛«»\"']*$"
            ),
            "",
            normalise_arabic_persian(effective_matn or ""),
        ).strip()
        matn_words = matn_norm_clean.split()
        tail_anchor_norm = " ".join(matn_words[-min(len(matn_words), 6) :])
        anc_pos = pg_norm.find(tail_anchor_norm) if len(tail_anchor_norm) >= 10 else -1
        if anc_pos >= 0:
            after_norm = pg_norm[anc_pos + len(tail_anchor_norm) : anc_pos + len(tail_anchor_norm) + 2500]
            m_comp_norm = re.search(
                normalise_arabic_persian(
                    r"قال\s+(?:مصنف\s+هذا\s+الكتاب|مصنف|محمد\s+بن\s+الحسن|الشيخ|الكليني|محمد\s+بن\s+يعقوب|ابو\s+جعفر\s+بن\s+بابويه)\b"
                ),
                after_norm,
            )
            if m_comp_norm and m_comp_norm.start() <= 160:
                comp_norm_idx = anc_pos + len(tail_anchor_norm) + m_comp_norm.start()
                raw_start_idx = pg_map[min(comp_norm_idx, len(pg_map) - 1)]
                block = joined_pg[raw_start_idx : raw_start_idx + 2800]
                # Stop before next numbered hadith line
                m_next_h = re.search(r"\n\s*[0-9٠-٩]+\s*[-ـ–—]", block)
                if m_next_h:
                    block = block[: m_next_h.start()]
                adjacent_compiler_notes.append(
                    {
                        "layer_type": "adjacent_page_kalam_al_musannif",
                        "speaker_ar": COMPILER_SPEAKER_BY_BOOK.get(sbid_h, "مصنف الكتاب"),
                        "volume": hadith.volume_start,
                        "page_range": [hadith.page_start, (hadith.page_end or hadith.page_start) + 1],
                        "text_raw": " ".join(block.split())[:1800],
                    }
                )

    # Chains & nodes (retired non-hadith fragments carry zero chains / zero witness credit)
    chains = (
        []
        if retired
        else list(
            db.scalars(
                select(Chain)
                .options(selectinload(Chain.nodes))
                .where(Chain.hadith_id == hadith.id)
                .order_by(Chain.chain_number)
            )
        )
    )
    chain_ids = [c.id for c in chains]
    node_ids = [n.id for c in chains for n in c.nodes]

    # Ranked person resolutions + authoritative admin overlay
    resolutions_by_node: dict[int, list[MentionResolution]] = defaultdict(list)
    if node_ids:
        res_rows = list(
            db.scalars(
                select(MentionResolution)
                .where(
                    MentionResolution.chain_node_id.in_(node_ids),
                    MentionResolution.resolver_version == resolver_version,
                )
                .order_by(MentionResolution.chain_node_id, MentionResolution.rank)
            )
        )
        for row in res_rows:
            resolutions_by_node[row.chain_node_id].append(row)

    admin_decisions = (
        load_admin_decisions(
            db,
            resolver_version=resolver_version,
            chain_node_ids=node_ids,
            reviewer=ADMIN_REVIEWER,
        )
        if node_ids
        else {}
    )

    person_ids: set[int] = set()
    for node_rows in resolutions_by_node.values():
        for r in node_rows:
            if r.person_id is not None:
                person_ids.add(r.person_id)
    for dec in admin_decisions.values():
        if dec.selected_person_id is not None:
            person_ids.add(dec.selected_person_id)

    persons, generations, clusters = _load_person_metadata(db, person_ids)

    # Mashyakha proposals per chain (surfacing the 33,529 source-linked proposals)
    mashyakha_by_chain: dict[int, list[MashyakhaExpansion]] = defaultdict(list)
    if chain_ids:
        expansions = list(
            db.scalars(
                select(MashyakhaExpansion)
                .options(joinedload(MashyakhaExpansion.mashyakha_path))
                .where(MashyakhaExpansion.chain_id.in_(chain_ids))
            )
        )
        for exp in expansions:
            mashyakha_by_chain[exp.chain_id].append(exp)
        for exps in mashyakha_by_chain.values():
            exps.sort(
                key=lambda e: (
                    _MASHYAKHA_STATUS_ORDER.get(e.review_status, 9),
                    e.match_method,
                    e.id,
                )
            )

    from sqlalchemy import inspect as sa_inspect
    from eshia_research.models import ReportContextAssertion

    inherited_ctx_chain_numbers: set[int | None] = set()
    if sa_inspect(db.connection()).has_table("report_context_assertions"):
        for cnum_ctx in db.scalars(
            select(ReportContextAssertion.chain_number).where(
                ReportContextAssertion.report_uid == hadith.public_id,
                ReportContextAssertion.assertion_kind.in_(("inherited_prefix", "inherited_chain")),
            )
        ):
            inherited_ctx_chain_numbers.add(int(cnum_ctx) if cnum_ctx is not None else None)

    chain_payloads: list[dict[str, Any]] = []
    for chain in chains:
        chain_has_ctx_backref = (
            None in inherited_ctx_chain_numbers or chain.chain_number in inherited_ctx_chain_numbers
        )
        nodes_payload: list[dict[str, Any]] = []
        for node in sorted(chain.nodes, key=lambda n: n.position):
            ranked = resolutions_by_node.get(node.id, [])
            top = ranked[0] if ranked else None
            dec = admin_decisions.get(node.id)
            eff = apply_admin_decision(
                top.status if top else None,
                top.person_id if top else None,
                dec,
            )
            eff_person = persons.get(eff.person_id) if eff.person_id is not None else None
            eff_root = _cluster_root(eff.person_id, clusters)

            ranked_payload = []
            for r in ranked:
                p = persons.get(r.person_id) if r.person_id is not None else None
                ranked_payload.append(
                    {
                        "rank": r.rank,
                        "status": r.status,
                        "method": r.method,
                        "person": _person_summary(
                            p,
                            gen=generations.get(r.person_id) if r.person_id else None,
                            cluster_root_id=_cluster_root(r.person_id, clusters),
                        ),
                        "dalil": r.evidence_summary,
                        "evidence_json": r.evidence_json,
                    }
                )

            nodes_payload.append(
                {
                    "chain_node_id": node.id,
                    "position": node.position,
                    "raw_token": node.raw_token,
                    "token_normalised": node.token_normalised,
                    "transmission_phrase": node.transmission_phrase,
                    "node_type": node.node_type,
                    "relation_kind": node.relation_kind,
                    "has_context_antecedent": bool(node.position == 0 and chain_has_ctx_backref),
                    "legacy_canonical_narrator_id": node.canonical_narrator_id,
                    "legacy_resolution_method": node.resolution_method,
                    "effective_resolution": {
                        "status": eff.status,
                        "source": eff.source,
                        "confident": eff.confident,
                        "person": _person_summary(
                            eff_person,
                            gen=generations.get(eff.person_id) if eff.person_id else None,
                            cluster_root_id=eff_root,
                        ),
                        "admin_decision": (
                            {
                                "decision_type": dec.decision_type,
                                "confidence_tier": dec.confidence_tier,
                                "reviewer": dec.reviewer,
                                "summary": dec.decision_summary,
                                "evidence_json": dec.evidence_json,
                            }
                            if dec is not None
                            else None
                        ),
                    },
                    "ranked_resolutions": ranked_payload,
                }
            )

        proposals_payload = []
        for exp in mashyakha_by_chain.get(chain.id, []):
            mp: MashyakhaPath = exp.mashyakha_path
            proposals_payload.append(
                {
                    "expansion_id": exp.id,
                    "review_status": exp.review_status,
                    "match_method": exp.match_method,
                    "match_evidence_json": exp.match_evidence_json,
                    "path": {
                        "mashyakha_path_id": mp.id,
                        "source_book_id": mp.source_book_id,
                        "source_key": mp.source_key,
                        "source_chapter": mp.source_chapter,
                        "source_hadith_number": mp.source_hadith_number,
                        "source_url": mp.source_url,
                        "target_raw": mp.target_raw,
                        "target_forms_json": mp.target_forms_json,
                        "source_text_ar": mp.source_text_ar,
                        "source_text_en": mp.source_text_en,
                        "parsed_path_json": mp.parsed_path_json,
                        "parser_version": mp.parser_version,
                        "review_status": mp.review_status,
                        "notes": mp.notes,
                    },
                }
            )

        chain_payloads.append(
            {
                "chain_id": chain.id,
                "chain_number": chain.chain_number,
                "raw_isnad": chain.raw_isnad,
                "parser_version": chain.parser_version,
                "node_count": chain.node_count,
                "flags": [f for f in (chain.flags or "").split(",") if f],
                "review_status": chain.review_status,
                "nodes": nodes_payload,
                "mashyakha_proposals": proposals_payload,
                "mashyakha_summary": {
                    "total": len(proposals_payload),
                    "proposed_or_approved": sum(
                        1
                        for p in proposals_payload
                        if p["review_status"] in ("proposed", "approved")
                    ),
                    "needs_review": sum(
                        1 for p in proposals_payload if p["review_status"] == "needs_review"
                    ),
                },
            }
        )

    # Gradings
    gradings = list(
        db.scalars(
            select(HadithGrading)
            .where(HadithGrading.hadith_id == hadith.id)
            .order_by(HadithGrading.display_order, HadithGrading.id)
        )
    )

    # Commentaries (Mir'at al-'Uqul, Sharh al-Mazandarani, etc.)
    comm_stmt = (
        select(HadithCommentary)
        .options(joinedload(HadithCommentary.commentary_book))
        .where(HadithCommentary.hadith_id == hadith.id)
        .order_by(HadithCommentary.source_key, HadithCommentary.source_sequence)
    )
    if not include_unmatched_commentaries:
        comm_stmt = comm_stmt.where(HadithCommentary.match_status == "matched")
    commentaries = list(db.scalars(comm_stmt))

    # Translations
    translations = list(
        db.scalars(
            select(HadithTranslation)
            .where(HadithTranslation.hadith_id == hadith.id)
            .order_by(HadithTranslation.language, HadithTranslation.id)
        )
    )

    # Topics
    topic_rows = list(
        db.execute(
            select(HadithTopicAssignment, Topic)
            .join(Topic, Topic.id == HadithTopicAssignment.topic_id)
            .where(HadithTopicAssignment.hadith_id == hadith.id)
            .order_by(HadithTopicAssignment.relevance.desc(), Topic.id)
        ).all()
    )

    matched_mirat = next(
        (
            c
            for c in commentaries
            if c.source_key == "mirat-al-uqul" and c.match_status == "matched"
        ),
        None,
    )

    return {
        "status": "ok",
        "is_retired_fragment": retired,
        "redirect_uid": tombstone["redirect_uid"] if tombstone else None,
        "tombstone": tombstone,
        "hadith": {
            "id": hadith.id,
            "public_id": hadith.public_id,
            "book_id": hadith.book_id,
            "source_book_id": hadith.book.source_book_id,
            "book_title_ar": hadith.book.title_original,
            "authors": [a.name_original for a in hadith.book.authors],
            "sequence_in_book": hadith.sequence_in_book,
            "printed_number": hadith.printed_number,
            "volume_start": hadith.volume_start,
            "volume_end": hadith.volume_end,
            "page_start": hadith.page_start,
            "page_end": hadith.page_end,
            "section_title": hadith.section_title,
            "source_url": hadith.source_url,
            "extraction_method": hadith.extraction_method,
            "extraction_confidence": hadith.extraction_confidence,
            "review_status": hadith.review_status,
            "footnotes": hadith.footnotes_json or [],
        },
        "text": {
            "full_text_raw": hadith.full_text_raw,
            "isnad_raw": None if retired else hadith.isnad_raw,
            "matn_raw": effective_matn,
            "printed_matn_with_compiler_raw": (
                raw_effective_matn if (not retired and disc_seg["has_inline_compiler_commentary"]) else None
            ),
            "effective_isnad_raw": None if retired else effective_isnad,
            "effective_matn_raw": effective_matn,
            "compiler_commentary": [] if retired else disc_seg["compiler_commentary"],
            "discourse_leaf_spans": [] if retired else disc_seg.get("leaf_spans", []),
            "adjacent_page_compiler_commentary": [] if retired else adjacent_compiler_notes,
            "split_review": (
                {
                    "review_status": split_review.review_status,
                    "approved_isnad_raw": split_review.approved_isnad_raw,
                    "approved_matn_raw": split_review.approved_matn_raw,
                    "reviewer": split_review.reviewer,
                    "notes": split_review.notes,
                    "split_version": split_review.split_version,
                }
                if split_review is not None
                else None
            ),
        },
        "chains": chain_payloads,
        "chronological_anomalies": [] if retired else detect_chain_chronological_anomalies(chain_payloads),
        "methodology_comparison": _build_hadith_methodology_comparison(
            chain_payloads,
            [] if retired else gradings,
            is_retired_fragment=retired,
            matched_mirat=matched_mirat,
        ),
        "gradings": [] if retired else [
            {
                "grader_key": g.grader_key,
                "author_name_en": g.author_name_en,
                "grade_ar": g.grade_ar,
                "grade_en": g.grade_en,
                "reference_en": g.reference_en,
                "source": g.source,
                **_reconcile_grading_locator(g, matched_mirat),
            }
            for g in gradings
        ],
        "commentaries": [
            {
                "id": c.id,
                "source_key": c.source_key,
                "source_label_ar": (
                    COMMENTARY_SOURCES[c.source_key].disclosure_label_ar
                    if c.source_key in COMMENTARY_SOURCES
                    else (c.commentary_book.title_original if c.commentary_book else c.source_key)
                ),
                "book_title_ar": c.commentary_book.title_original if c.commentary_book else None,
                "printed_label": c.source_label,
                "section_title": c.section_title,
                "volume_start": c.volume_start,
                "page_start": c.page_start,
                "volume_end": c.volume_end,
                "page_end": c.page_end,
                "source_url": _canonical_commentary_url(c),
                "match_status": c.match_status,
                "match_method": c.match_method,
                "evidence_basis": (
                    "position" if c.match_method == "chapter_sequence_aligned" else "text"
                ),
                "match_score": c.match_score,
                "report_raw": c.report_raw,
                "commentary_raw": c.commentary_raw,
                "match_evidence_json": c.match_evidence_json,
            }
            for c in commentaries
        ],
        "translations": [
            {
                "language": t.language,
                "translation_version": t.translation_version,
                "status": t.status,
                "public_eligible": is_public_english_translation(t, hadith),
                "provider": t.provider,
                "model": t.model,
                "risk_level": t.risk_level,
                "risk_flags": t.risk_flags or [],
                "rendered_isnad_en": t.rendered_isnad_en,
                "matn_translation": t.matn_translation,
                "provenance_json": t.provenance_json,
            }
            for t in translations
        ],
        "topics": [
            {
                "slug": topic.slug,
                "hashtag": topic.hashtag,
                "name_en": topic.name_en,
                "name_ar": topic.name_ar,
                "kind": topic.kind,
                "assignment_method": assignment.assignment_method,
                "confidence": assignment.confidence,
                "relevance": assignment.relevance,
            }
            for assignment, topic in topic_rows
        ],
    }


def _find_candidate_persons_by_name(
    db: Session, name: str, *, max_matches: int = 10
) -> list[dict[str, Any]]:
    norm = normalise_arabic_persian(name.strip())
    if not norm:
        return []

    scored: dict[int, tuple[int, str]] = {}

    def record(pid: int, score: int, reason: str) -> None:
        prev = scored.get(pid)
        if prev is None or score > prev[0]:
            scored[pid] = (score, reason)

    # 1. Exact canonical person name match
    for pid, kind in db.execute(
        select(Person.id, Person.kind).where(Person.canonical_name_norm == norm)
    ):
        bonus = 100 if kind != "bare_form_proxy" else 70
        record(pid, bonus, "exact_canonical_name")

    # 2. Exact surface-form match
    for pid, deriv, shared in db.execute(
        select(
            PersonSurfaceForm.person_id,
            PersonSurfaceForm.derivation,
            PersonSurfaceForm.shared_count,
        ).where(PersonSurfaceForm.form_norm == norm)
    ):
        score = 92 if shared == 1 else max(60, 86 - min(shared, 20))
        record(pid, score, f"exact_surface_form:{deriv}(shared={shared})")

    # 3. Exact NarratorAlias -> RijalEntry -> PersonEntryLink
    alias_entry_ids = [
        eid
        for (eid,) in db.execute(
            select(NarratorAlias.source_entry_id).where(
                NarratorAlias.alias_normalised == norm,
                NarratorAlias.source_entry_id.isnot(None),
            )
        )
    ]
    if alias_entry_ids:
        for pid, ltype in db.execute(
            select(PersonEntryLink.person_id, PersonEntryLink.link_type).where(
                PersonEntryLink.entry_id.in_(alias_entry_ids)
            )
        ):
            record(pid, 80, f"narrator_alias:{ltype}")

    # 4. Substring fallback on Person.canonical_name_norm when exact hits are sparse
    if len(scored) < max_matches:
        like = f"%{norm}%"
        for pid, kind in db.execute(
            select(Person.id, Person.kind)
            .where(Person.canonical_name_norm.ilike(like))
            .limit(max_matches * 4)
        ):
            score = 50 if kind != "bare_form_proxy" else 30
            record(pid, score, "canonical_substring")

    if not scored:
        return []

    persons, generations, clusters = _load_person_metadata(db, set(scored))
    # Deduplicate by same_person_as cluster root, keeping highest score
    by_root: dict[int, tuple[int, int, str]] = {}
    for pid, (score, reason) in scored.items():
        root = _cluster_root(pid, clusters)
        if root is None:
            continue
        prev = by_root.get(root)
        if prev is None or score > prev[0] or (score == prev[0] and pid < prev[1]):
            by_root[root] = (score, pid, reason)

    ranked = sorted(by_root.values(), key=lambda item: (-item[0], item[1]))[:max_matches]
    out: list[dict[str, Any]] = []
    for score, pid, reason in ranked:
        p = persons.get(pid)
        if p is None:
            continue
        root = _cluster_root(pid, clusters)
        out.append(
            {
                "match_score": score,
                "match_reason": reason,
                "person": _person_summary(
                    p, gen=generations.get(pid), cluster_root_id=root
                ),
            }
        )
    return out


def get_narrator_dossier(
    db: Session,
    *,
    person_id: int | None = None,
    name: str | None = None,
    max_matches: int = 10,
    include_occurrences_limit: int = 15,
    statement_offset: int = 0,
    statement_limit: int = 60,
    max_entry_text_chars: int = 1500,
    max_primary_per_book: int = 2,
    verbose: bool = False,
    resolver_version: str = PERSON_RESOLVER_VERSION,
) -> dict[str, Any]:
    """Return a canonical Person dossier with tabaqat and side-by-side rijal evidence.

    Accepts either `person_id` or `name`. If `name` matches multiple distinct
    individuals without a single unambiguous canonical non-proxy hit, returns
    ranked disambiguation candidates instead of silently conflating homonyms.

    By default returns compact, high-signal verbatim excerpts (~15–30 KB) so
    parallel MCP batches do not flood client buffers; set `verbose=True` for
    longer Mu'jam text, extra occurrences, and full external witness lists.
    """
    if verbose:
        max_entry_text_chars = max(max_entry_text_chars, 4000)
        max_primary_per_book = max(max_primary_per_book, 3)
        include_occurrences_limit = max(include_occurrences_limit, 40)
    include_occurrences_limit = max(0, min(include_occurrences_limit, 100))
    max_matches = max(1, min(max_matches, 25))

    if person_id is None and (not name or not name.strip()):
        return {"status": "error", "error": "Provide either person_id or name."}

    homonym_candidates: list[dict[str, Any]] = []
    if person_id is None:
        assert name is not None
        candidates = _find_candidate_persons_by_name(db, name, max_matches=max_matches)
        if not candidates:
            return {
                "status": "not_found",
                "query_name": name,
                "query_normalised": normalise_arabic_persian(name.strip()),
                "matches": [],
            }
        exact_individuals = [
            c
            for c in candidates
            if c["match_reason"] == "exact_canonical_name"
            and c["person"]["kind"] != "bare_form_proxy"
        ]
        if len(exact_individuals) == 1:
            person_id = exact_individuals[0]["person"]["person_id"]
            homonym_candidates = [
                c for c in candidates if c["person"]["person_id"] != person_id
            ]
        elif len(candidates) == 1:
            person_id = candidates[0]["person"]["person_id"]
        else:
            return {
                "status": "ambiguous_name",
                "query_name": name,
                "query_normalised": normalise_arabic_persian(name.strip()),
                "note": (
                    "Multiple distinct Person clusters match this name. "
                    "Call get_narrator_dossier(person_id=...) with the chosen person_id "
                    "so homonyms are never silently conflated."
                ),
                "matches": candidates,
            }

    target = db.get(Person, person_id)
    if target is None:
        return {"status": "not_found", "person_id": person_id}

    clusters = _cached_same_person_clusters(db, {target.id})
    cluster_ids = sorted(clusters.get(target.id, {target.id}))
    cluster_root = min(cluster_ids)

    cluster_persons = {
        p.id: p for p in db.scalars(select(Person).where(Person.id.in_(cluster_ids)))
    }
    cluster_generations = {
        g.person_id: g
        for g in db.scalars(
            select(PersonGeneration).where(PersonGeneration.person_id.in_(cluster_ids))
        )
    }

    # Relations (same_person_as + kinship)
    rel_rows = list(
        db.scalars(
            select(PersonRelation).where(
                or_(
                    PersonRelation.person_id.in_(cluster_ids),
                    PersonRelation.related_person_id.in_(cluster_ids),
                )
            )
        )
    )
    rel_other_ids = {
        pid
        for r in rel_rows
        for pid in (r.person_id, r.related_person_id)
        if pid is not None and pid not in cluster_persons
    }
    rel_other_persons = (
        {p.id: p for p in db.scalars(select(Person).where(Person.id.in_(rel_other_ids)))}
        if rel_other_ids
        else {}
    )

    same_person_edges = []
    tentative_same_person_edges = []
    kinship_relations = []
    seen_same_pairs: set[tuple[int, int]] = set()
    seen_tent_pairs: set[tuple[int, int]] = set()
    for r in rel_rows:
        if r.relation_kind == "same_person_as":
            if r.related_person_id is None:
                continue
            pair = (min(r.person_id, r.related_person_id), max(r.person_id, r.related_person_id))
            if pair in seen_same_pairs:
                continue
            seen_same_pairs.add(pair)
            same_person_edges.append(
                {
                    "person_id": r.person_id,
                    "related_person_id": r.related_person_id,
                    "source_note": r.source_note,
                    "confidence": r.confidence,
                }
            )
        elif r.relation_kind == "tentative_same_person_as":
            if r.related_person_id is None:
                continue
            pair = (min(r.person_id, r.related_person_id), max(r.person_id, r.related_person_id))
            if pair in seen_tent_pairs:
                continue
            seen_tent_pairs.add(pair)
            other = (
                cluster_persons.get(r.related_person_id)
                or rel_other_persons.get(r.related_person_id)
            )
            tentative_same_person_edges.append(
                {
                    "person_id": r.person_id,
                    "related_person_id": r.related_person_id,
                    "related_person_name_ar": other.canonical_name_ar if other else None,
                    "certainty": "tentative_not_merged",
                    "source_note": r.source_note,
                    "confidence": r.confidence,
                }
            )
        elif r.person_id in cluster_persons:
            other = (
                cluster_persons.get(r.related_person_id)
                or rel_other_persons.get(r.related_person_id)
                if r.related_person_id is not None
                else None
            )
            kinship_relations.append(
                {
                    "person_id": r.person_id,
                    "relation_kind": r.relation_kind,
                    "related_person_id": r.related_person_id,
                    "related_person_name_ar": other.canonical_name_ar if other else None,
                    "related_name_norm": r.related_name_norm,
                    "source_note": r.source_note,
                    "confidence": r.confidence,
                }
            )

    # Surface forms
    surface_forms = list(
        db.scalars(
            select(PersonSurfaceForm)
            .where(PersonSurfaceForm.person_id.in_(cluster_ids))
            .order_by(PersonSurfaceForm.shared_count, PersonSurfaceForm.id)
        )
    )

    # Linked RijalEntry records (Mu'jam + external rijal witnesses)
    entry_links = list(
        db.scalars(
            select(PersonEntryLink)
            .options(
                joinedload(PersonEntryLink.entry).joinedload(RijalEntry.book),
                joinedload(PersonEntryLink.entry).selectinload(RijalEntry.statements),
            )
            .where(PersonEntryLink.person_id.in_(cluster_ids))
            .order_by(PersonEntryLink.confidence.desc(), PersonEntryLink.id)
        )
    )
    linked_entry_ids = {link.entry_id for link in entry_links}
    # Ensure primary_entry_id is included even if no explicit PersonEntryLink row exists
    missing_primary_ids = {
        p.primary_entry_id
        for p in cluster_persons.values()
        if p.primary_entry_id is not None and p.primary_entry_id not in linked_entry_ids
    }
    extra_primary_entries = (
        list(
            db.scalars(
                select(RijalEntry)
                .options(
                    joinedload(RijalEntry.book),
                    selectinload(RijalEntry.statements),
                )
                .where(RijalEntry.id.in_(missing_primary_ids))
            )
        )
        if missing_primary_ids
        else []
    )

    mujam_entries: list[dict[str, Any]] = []
    external_witnesses_resolved: list[dict[str, Any]] = []
    external_witnesses_candidate: list[dict[str, Any]] = []
    statements_side_by_side: list[dict[str, Any]] = []
    mujam_entry_ids: list[int] = []

    def _entry_citation(entry: RijalEntry) -> str:
        book_title = entry.book.title_original if entry.book else f"book:{entry.book_id}"
        parts = [book_title]
        if entry.entry_number is not None:
            parts.append(f"#{entry.entry_number}")
        if entry.volume_start is not None and entry.page_start is not None:
            parts.append(f"vol.{entry.volume_start} p.{entry.page_start}")
        return " · ".join(parts)

    def _process_entry(entry: RijalEntry, link_type: str, link_conf: int, evidence_quote: str | None) -> None:
        citation = _entry_citation(entry)
        entry_statements = [
            {
                "statement_id": s.id,
                "source_name": s.source_name,
                "statement_type": s.statement_type,
                "quote_raw": s.quote_raw,
                "evidence_text_raw": s.evidence_text_raw,
                "confidence": s.confidence,
                "metadata_json": s.metadata_json,
            }
            for s in sorted(entry.statements, key=lambda st: (st.source_name, st.id))
        ]

        text_raw = entry.text_raw or ""
        truncated = len(text_raw) > max_entry_text_chars
        entry_obj = {
            "entry_id": entry.id,
            "entry_kind": entry.entry_kind,
            "link_type": link_type,
            "link_confidence": link_conf,
            "evidence_quote": evidence_quote,
            "book_source_id": entry.book.source_book_id if entry.book else None,
            "book_title_ar": entry.book.title_original if entry.book else None,
            "entry_number": entry.entry_number,
            "title_raw": entry.title_raw,
            "canonical_name_raw": entry.canonical_name_raw,
            "volume_start": entry.volume_start,
            "page_start": entry.page_start,
            "volume_end": entry.volume_end,
            "page_end": entry.page_end,
            "source_url": entry.source_url,
            "flags": [f for f in (entry.flags or "").split(",") if f],
            "citation": citation,
            "text_char_count": len(text_raw),
            "text_truncated": truncated,
            "text_raw": text_raw[:max_entry_text_chars] if truncated else text_raw,
            "statements": entry_statements,
        }

        if entry.entry_kind == "mujam_numbered_entry":
            mujam_entries.append(entry_obj)
            if link_type in ("is_subject", "primary_entry"):
                mujam_entry_ids.append(entry.id)
            for st in entry_statements:
                st_meta = st["metadata_json"] if isinstance(st.get("metadata_json"), dict) else {}
                st_vol = st_meta.get("statement_volume") or entry.volume_start
                st_pg = st_meta.get("statement_page") or entry.page_start
                st_book_title = entry.book.title_original if entry.book else "معجم رجال الحديث"
                st_cit_parts = [st_book_title]
                if entry.entry_number is not None:
                    st_cit_parts.append(f"#{entry.entry_number}")
                if st_vol is not None and st_pg is not None:
                    st_cit_parts.append(f"vol.{st_vol} p.{st_pg}")
                statements_side_by_side.append(
                    {
                        "source_name": st["source_name"],
                        "witness_layer": "mujam_quoted_or_comment",
                        "link_type": link_type,
                        "statement_type": st["statement_type"],
                        "quote_raw": st["quote_raw"],
                        "citation": " · ".join(st_cit_parts),
                        "entry_start_citation": citation,
                        "statement_volume": st_vol,
                        "statement_page": st_pg,
                        "statement_source_url": st_meta.get("statement_source_url")
                        or (
                            f"https://lib.eshia.ir/14036/{st_vol}/{st_pg}"
                            if st_vol is not None and st_pg is not None
                            else entry.source_url
                        ),
                        "nested_attribution_chain": st_meta.get("nested_attribution_chain", []),
                        "evaluation_dimensions": st_meta.get("evaluation_dimensions", []),
                        "confidence": st["confidence"],
                    }
                )
        else:
            if link_type == "external_subject_candidate":
                external_witnesses_candidate.append(entry_obj)
            else:
                external_witnesses_resolved.append(entry_obj)
                if entry_statements:
                    for st in entry_statements:
                        statements_side_by_side.append(
                            {
                                "source_name": st["source_name"],
                                "witness_layer": "external_rijal_statement",
                                "link_type": link_type,
                                "statement_type": st["statement_type"],
                                "quote_raw": st["quote_raw"],
                                "citation": citation,
                                "confidence": st["confidence"],
                            }
                        )
                else:
                    statements_side_by_side.append(
                        {
                            "source_name": entry.book.source_book_id if entry.book else "external_rijal",
                            "witness_layer": "external_rijal_metadata_witness",
                            "link_type": link_type,
                            "statement_type": "index_witness",
                            "quote_raw": entry.title_raw,
                            "citation": citation,
                            "confidence": link_conf,
                        }
                    )

    seen_entry_ids: set[int] = set()
    for link in entry_links:
        if link.entry is None or link.entry_id in seen_entry_ids:
            continue
        seen_entry_ids.add(link.entry_id)
        _process_entry(link.entry, link.link_type, link.confidence, link.evidence_quote)
    for entry in extra_primary_entries:
        if entry.id in seen_entry_ids:
            continue
        seen_entry_ids.add(entry.id)
        _process_entry(entry, "primary_entry", 100, None)

    # Mu'jam occurrences (repaired ledger)
    occurrences_total = 0
    occurrences_payload: list[dict[str, Any]] = []
    if mujam_entry_ids:
        occurrences_total = (
            db.scalar(
                select(func.count(RijalOccurrence.id)).where(
                    RijalOccurrence.entry_id.in_(mujam_entry_ids)
                )
            )
            or 0
        )
        if include_occurrences_limit > 0:
            occ_rows = list(
                db.scalars(
                    select(RijalOccurrence)
                    .where(RijalOccurrence.entry_id.in_(mujam_entry_ids))
                    .order_by(RijalOccurrence.direction, RijalOccurrence.id)
                    .limit(include_occurrences_limit)
                )
            )
            occurrences_payload = [
                {
                    "entry_id": o.entry_id,
                    "direction": o.direction,
                    "related_name_raw": o.related_name_raw,
                    "source_ref_raw": o.source_ref_raw,
                    "evidence_text_raw": o.evidence_text_raw,
                    "confidence": o.confidence,
                }
                for o in occ_rows
            ]

    # Corpus appearance counts across collections (fast indexed join on MentionResolution.person_id)
    mention_rows = list(
        db.execute(
            select(
                Book.source_book_id,
                Book.title_original,
                MentionResolution.status,
                func.count(func.distinct(Hadith.id)),
            )
            .select_from(MentionResolution)
            .join(ChainNode, ChainNode.id == MentionResolution.chain_node_id)
            .join(Chain, Chain.id == ChainNode.chain_id)
            .join(Hadith, Hadith.id == Chain.hadith_id)
            .join(Book, Book.id == Hadith.book_id)
            .where(
                MentionResolution.person_id.in_(cluster_ids),
                MentionResolution.resolver_version == resolver_version,
                MentionResolution.rank == 1,
                Hadith.review_status != _REJECTED_HADITH_STATUS,
            )
            .group_by(Book.source_book_id, Book.title_original, MentionResolution.status)
        ).all()
    )
    appearances_by_book: dict[str, dict[str, Any]] = {}
    for source_book_id, book_title, status, distinct_hadiths in mention_rows:
        bucket = appearances_by_book.setdefault(
            source_book_id,
            {
                "source_book_id": source_book_id,
                "book_title_ar": book_title,
                "primary_witness_eligible": is_primary_witness_eligible(source_book_id=source_book_id, store="hadith"),
                "confident_hadiths": 0,
                "ambiguous_rank1_hadiths": 0,
                "status_breakdown": {},
            },
        )
        bucket["status_breakdown"][status] = distinct_hadiths
        if status in ("resolved", "via_collective"):
            bucket["confident_hadiths"] += distinct_hadiths
        elif status == "ambiguous":
            bucket["ambiguous_rank1_hadiths"] += distinct_hadiths

    statements_side_by_side.sort(
        key=lambda row: (row["source_name"], row["witness_layer"], row["statement_type"])
    )

    extra_names = [
        p.canonical_name_ar
        for p in cluster_persons.values()
        if p.id != target.id and p.canonical_name_ar
    ]
    if name and name.strip() and name.strip() != target.canonical_name_ar:
        extra_names.insert(0, name.strip())
    primary_rijal_witnesses = _query_primary_rijal_witnesses(
        db,
        target.canonical_name_ar,
        extra_query_names=extra_names,
        max_per_book=max_primary_per_book,
        window_radius=750 if verbose else 450,
    )

    # Compact external witness & Mu'jam representations by default so a single
    # prolific narrator (e.g. Zurara with 62 Kashshi index rows) does not dump
    # 200 KB of repetitive metadata over stdio.
    ext_book_counts = Counter(
        (w.get("book_source_id") or "external", w.get("link_type") or "unknown")
        for w in external_witnesses_resolved
    )
    if not verbose:
        compact_mujam = [
            {k: v for k, v in entry.items() if k != "statements"}
            | {"statement_count": len(entry.get("statements", []))}
            for entry in mujam_entries
        ]
        # Keep up to 3 external witnesses per source book (all counts still reported)
        per_ext_book: Counter[str] = Counter()
        compact_ext_resolved = []
        for w in external_witnesses_resolved:
            bk = w.get("book_source_id") or "external"
            if per_ext_book[bk] < 3:
                compact_ext_resolved.append(
                    {
                        "entry_id": w["entry_id"],
                        "book_source_id": w["book_source_id"],
                        "book_title_ar": w["book_title_ar"],
                        "link_type": w["link_type"],
                        "entry_number": w["entry_number"],
                        "title_raw": w["title_raw"],
                        "citation": w["citation"],
                    }
                )
            per_ext_book[bk] += 1
        compact_ext_candidates = [
            {
                "entry_id": w["entry_id"],
                "book_source_id": w["book_source_id"],
                "title_raw": w["title_raw"],
                "citation": w["citation"],
            }
            for w in external_witnesses_candidate[:5]
        ]
        # Deduplicate repetitive metadata-only rows in statements_side_by_side
        meta_per_source: Counter[str] = Counter()
        compact_side_by_side = []
        for row in statements_side_by_side:
            if row["witness_layer"] == "external_rijal_metadata_witness":
                src = row["source_name"]
                if meta_per_source[src] >= 3:
                    continue
                meta_per_source[src] += 1
            compact_side_by_side.append(row)
    else:
        compact_mujam = mujam_entries
        compact_ext_resolved = external_witnesses_resolved
        compact_ext_candidates = external_witnesses_candidate
        compact_side_by_side = statements_side_by_side

    st_off = max(0, int(statement_offset))
    st_lim = max(1, min(int(statement_limit), 200))
    total_side_by_side = len(compact_side_by_side)
    paged_side_by_side = compact_side_by_side[st_off : st_off + st_lim]
    next_st_off = (
        st_off + len(paged_side_by_side)
        if (st_off + len(paged_side_by_side)) < total_side_by_side
        else None
    )

    return {
        "status": "ok",
        "person": _person_summary(
            target,
            gen=cluster_generations.get(target.id),
            cluster_root_id=cluster_root,
        ),
        "same_person_cluster": {
            "cluster_root_person_id": cluster_root,
            "members": [
                _person_summary(
                    cluster_persons[pid],
                    gen=cluster_generations.get(pid),
                    cluster_root_id=cluster_root,
                )
                for pid in cluster_ids
                if pid in cluster_persons
            ],
            "same_person_relations": same_person_edges,
            "tentative_identity_links": tentative_same_person_edges,
        },
        "evidence_by_dimension": {
            dim: [
                {
                    "source_name": row["source_name"],
                    "citation": row["citation"],
                    "quote_raw": row["quote_raw"][:280],
                }
                for row in statements_side_by_side
                if dim in (row.get("evaluation_dimensions") or [])
            ]
            for dim in (
                "transmission_reliability",
                "memory_or_confusion",
                "fabrication_accusation",
                "doctrinal_affiliation",
                "moral_or_loyalty_praise",
                "book_or_route_specific",
                "retraction_or_period_note",
                "tabaqah_companionship",
            )
            if any(dim in (row.get("evaluation_dimensions") or []) for row in statements_side_by_side)
        },
        "tabaqat": [
            {
                "person_id": pid,
                "canonical_name_ar": cluster_persons[pid].canonical_name_ar,
                **_generation_dict(cluster_generations[pid]),
            }
            for pid in cluster_ids
            if pid in cluster_generations and pid in cluster_persons
        ],
        "kinship_relations": kinship_relations,
        "surface_forms": [
            {
                "person_id": sf.person_id,
                "form_raw": sf.form_raw,
                "derivation": sf.derivation,
                "shared_count": sf.shared_count,
                "ambiguous_by_construction": sf.shared_count > 1,
            }
            for sf in surface_forms[: (len(surface_forms) if verbose else 15)]
        ],
        "primary_rijal_witnesses": primary_rijal_witnesses,
        "statements_pagination": {
            "total_statements": total_side_by_side,
            "statement_offset": st_off,
            "statement_limit": st_lim,
            "returned_statements": len(paged_side_by_side),
            "next_statement_offset": next_st_off,
        },
        "statements_side_by_side": paged_side_by_side,
        "mujam_entries": compact_mujam,
        "external_rijal_witnesses": {
            "resolved_total": len(external_witnesses_resolved),
            "resolved_by_book": {
                f"{bk}:{lt}": cnt for (bk, lt), cnt in sorted(ext_book_counts.items())
            },
            "resolved_or_typed": compact_ext_resolved,
            "ambiguous_candidates_total": len(external_witnesses_candidate),
            "ambiguous_candidates": compact_ext_candidates,
        },
        "mujam_occurrences": {
            "total": occurrences_total,
            "returned": len(occurrences_payload),
            "items": occurrences_payload,
        },
        "corpus_appearances": sorted(
            appearances_by_book.values(),
            key=lambda b: (-b["confident_hadiths"], b["source_book_id"]),
        ),
        "homonym_candidates": homonym_candidates,
    }


def quarantined_source_book_ids() -> set[str]:
    """Return all quarantined source_book_ids (Biḥār 71860 + manifest action=QUARANTINE)."""
    out = set(QUARANTINED_SOURCE_BOOK_IDS)
    for eid, rec in _get_manifest_index().items():
        if rec.get("action") == "QUARANTINE":
            out.add(str(eid))
    return out


def _find_hadiths_for_cluster(
    db: Session,
    *,
    query: str | None = None,
    public_ids: list[str] | None = None,
    source_book_ids: list[str] | None = None,
    limit: int = 25,
    include_quarantined: bool = False,
) -> tuple[list[Hadith], str, int]:
    """Locate hadiths by explicit public_ids and/or Arabic/English text query."""
    from eshia_research.effective_reports import is_retired_hadith

    # Exclude review-only retirements before applying retrieval limits.
    active_review = ~select(HadithSplitReview.id).where(
        HadithSplitReview.hadith_id == Hadith.id,
        HadithSplitReview.review_status == "rejected",
    ).exists()
    found: list[Hadith] = []
    seen_ids: set[int] = set()
    mode_parts: list[str] = []
    excluded_quarantine = set() if include_quarantined else quarantined_source_book_ids()
    # If caller explicitly named a quarantined source_book_id in source_book_ids, still require include_quarantined=True
    effective_source_ids = (
        [sid for sid in source_book_ids if sid not in excluded_quarantine]
        if source_book_ids
        else None
    )
    quarantined_excluded_count = 0

    base_opts = (
        joinedload(Hadith.book)
        .selectinload(Book.author_links)
        .joinedload(BookAuthor.author)
    )

    if public_ids:
        cleaned = [pid.strip() for pid in public_ids if pid and pid.strip()]
        if cleaned:
            mode_parts.append("public_ids")
            rows = list(
                db.scalars(
                    select(Hadith)
                    .options(base_opts)
                    .where(
                        Hadith.public_id.in_(cleaned),
                        Hadith.review_status != _REJECTED_HADITH_STATUS,
                        active_review,
                    )
                )
            )
            by_pid = {h.public_id: h for h in rows}
            for pid in cleaned:
                h = by_pid.get(pid)
                if h is None:
                    continue
                if h.book.source_book_id in excluded_quarantine:
                    quarantined_excluded_count += 1
                    continue
                if h.id not in seen_ids and not is_retired_hadith(h):
                    seen_ids.add(h.id)
                    found.append(h)

    if query and query.strip() and len(found) < limit and (source_book_ids is None or effective_source_ids):
        q = query.strip()
        remaining = limit - len(found)
        has_arabic = bool(_ARABIC_RE.search(q))
        if has_arabic:
            norm_q = normalise_arabic_persian(q)
            if norm_q:
                if fts_table_exists(db, FTS_HADITHS_TABLE):
                    mode_parts.append("arabic_hadith_fts5")
                    fts_ids = search_hadiths_fts(
                        db,
                        q,
                        source_book_ids=effective_source_ids,
                        exclude_source_book_ids=sorted(excluded_quarantine) if excluded_quarantine else None,
                        limit=remaining + len(seen_ids),
                    )
                    if fts_ids:
                        order_map = {hid: idx for idx, hid in enumerate(fts_ids)}
                        rows = list(
                            db.scalars(
                                select(Hadith)
                                .options(base_opts)
                                .where(
                                    Hadith.id.in_(fts_ids),
                                    Hadith.review_status != _REJECTED_HADITH_STATUS,
                                    active_review,
                                )
                            )
                        )
                        rows.sort(key=lambda h: order_map.get(h.id, 999))
                        for h in rows:
                            if h.book.source_book_id in excluded_quarantine:
                                quarantined_excluded_count += 1
                                continue
                            if h.id not in seen_ids and not is_retired_hadith(h):
                                seen_ids.add(h.id)
                                found.append(h)
                            if len(found) >= limit:
                                break
                else:
                    mode_parts.append("arabic_hadith_match")
                    q_variants = expand_conjunction_variants(norm_q)
                    like_clauses = [
                        clause
                        for qv in q_variants
                        for clause in (
                            Hadith.matn_normalised.ilike(f"%{qv}%"),
                            Hadith.full_text_normalised.ilike(f"%{qv}%"),
                        )
                    ]
                    stmt = (
                        select(Hadith)
                        .join(Book, Book.id == Hadith.book_id)
                        .options(base_opts)
                        .where(
                            Hadith.review_status != _REJECTED_HADITH_STATUS,
                            active_review,
                            or_(*like_clauses),
                        )
                    )
                    if effective_source_ids:
                        stmt = stmt.where(Book.source_book_id.in_(effective_source_ids))
                    if excluded_quarantine:
                        stmt = stmt.where(~Book.source_book_id.in_(excluded_quarantine))
                    if seen_ids:
                        stmt = stmt.where(~Hadith.id.in_(seen_ids))
                    stmt = stmt.order_by(Hadith.book_id, Hadith.sequence_in_book).limit(remaining)
                    for h in db.scalars(stmt):
                        if h.id not in seen_ids and not is_retired_hadith(h):
                            seen_ids.add(h.id)
                            found.append(h)
        else:
            mode_parts.append("english_translation_match")
            stmt = (
                select(HadithTranslation, Hadith)
                .join(Hadith, Hadith.id == HadithTranslation.hadith_id)
                .join(Book, Book.id == Hadith.book_id)
                .options(joinedload(HadithTranslation.hadith).options(base_opts))
                .where(
                    *public_english_translation_candidate_filters(),
                    HadithTranslation.matn_translation.ilike(f"%{q}%"),
                    Hadith.review_status != _REJECTED_HADITH_STATUS,
                    active_review,
                )
            )
            if effective_source_ids:
                stmt = stmt.where(Book.source_book_id.in_(effective_source_ids))
            if excluded_quarantine:
                stmt = stmt.where(~Book.source_book_id.in_(excluded_quarantine))
            if seen_ids:
                stmt = stmt.where(~Hadith.id.in_(seen_ids))
            stmt = stmt.order_by(
                Hadith.book_id,
                Hadith.sequence_in_book,
                case(
                    {v: idx for idx, v in enumerate(PUBLIC_TRANSLATION_VERSIONS)},
                    value=HadithTranslation.translation_version,
                    else_=len(PUBLIC_TRANSLATION_VERSIONS),
                ),
            ).limit(remaining * 3)
            for tr, h in db.execute(stmt):
                if not is_public_english_translation(tr, h):
                    continue
                if h.id not in seen_ids and not is_retired_hadith(h):
                    seen_ids.add(h.id)
                    found.append(h)
                if len(found) >= limit:
                    break

    return found[:limit], "+".join(mode_parts) if mode_parts else "none", quarantined_excluded_count


def audit_claim_cluster(
    db: Session,
    *,
    query: str | None = None,
    public_ids: list[str] | None = None,
    source_book_ids: list[str] | None = None,
    limit: int = 25,
    include_uncertain: bool = False,
    include_quarantined: bool = False,
    resolver_version: str = PERSON_RESOLVER_VERSION,
) -> dict[str, Any]:
    """Retrieve a cluster of reports and deduplicate shared madar / common links.

    Collapses resolved narrators through the `same_person_as` Person graph
    (applying authoritative admin overrides) so duplicate entries of one
    historical narrator never masquerade as independent transmission routes.
    Excludes quarantined works (71860 Bihar and manifest action=QUARANTINE)
    by default unless `include_quarantined=True` is explicitly set.
    """
    limit = max(1, min(limit, 100))
    if (not query or not query.strip()) and not public_ids:
        return {
            "status": "error",
            "error": "Provide `query`, `public_ids`, or both.",
        }

    from eshia_research.isnad.topology import assess_chain_topology

    hadiths, retrieval_mode, quarantined_excluded_count = _find_hadiths_for_cluster(
        db,
        query=query,
        public_ids=public_ids,
        source_book_ids=source_book_ids,
        limit=limit,
        include_quarantined=include_quarantined,
    )
    if not hadiths:
        return {
            "status": "empty",
            "query": query,
            "public_ids": public_ids or [],
            "include_quarantined": include_quarantined,
            "quarantined_excluded_count": quarantined_excluded_count,
            "retrieval_mode": retrieval_mode,
            "report_count": 0,
            "reports": [],
            "common_links": [],
        }

    quarantine = quarantined_source_book_ids()
    primary = [
        h for h in hadiths if is_primary_witness_eligible(
            source_book_id=h.book.source_book_id, store="hadith",
            is_quarantined=h.book.source_book_id in quarantine,
        )
    ]
    primary_ids = {h.id for h in primary}
    hadith_ids = [h.id for h in hadiths]

    chains = list(
        db.scalars(
            select(Chain)
            .options(selectinload(Chain.nodes))
            .where(Chain.hadith_id.in_(hadith_ids))
            .order_by(Chain.hadith_id, Chain.chain_number)
        )
    )
    chains_by_hadith: dict[int, list[Chain]] = defaultdict(list)
    for c in chains:
        chains_by_hadith[c.hadith_id].append(c)

    chain_ids = [c.id for c in chains]
    node_ids = [n.id for c in chains for n in c.nodes]

    # Rank-1 MentionResolutions + admin decisions
    rank1_by_node: dict[int, MentionResolution] = {}
    if node_ids:
        for row in db.scalars(
            select(MentionResolution).where(
                MentionResolution.chain_node_id.in_(node_ids),
                MentionResolution.resolver_version == resolver_version,
                MentionResolution.rank == 1,
            )
        ):
            rank1_by_node[row.chain_node_id] = row

    admin_decisions = (
        load_admin_decisions(
            db,
            resolver_version=resolver_version,
            chain_node_ids=node_ids,
            reviewer=ADMIN_REVIEWER,
        )
        if node_ids
        else {}
    )

    # Effective person resolution per node
    eff_by_node: dict[int, tuple[int | None, str, bool]] = {}
    referenced_person_ids: set[int] = set()
    for node_id in node_ids:
        top = rank1_by_node.get(node_id)
        dec = admin_decisions.get(node_id)
        eff = apply_admin_decision(
            top.status if top else None,
            top.person_id if top else None,
            dec,
        )
        if eff.person_id is not None and (eff.confident or include_uncertain):
            eff_by_node[node_id] = (eff.person_id, eff.status, eff.confident)
            referenced_person_ids.add(eff.person_id)
        else:
            eff_by_node[node_id] = (None, eff.status, False)

    persons, generations, clusters = _load_person_metadata(db, referenced_person_ids)

    # Mashyakha counts per chain
    mashyakha_counts: dict[int, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "proposed_or_approved": 0}
    )
    if chain_ids:
        for cid, rstatus, cnt in db.execute(
            select(
                MashyakhaExpansion.chain_id,
                MashyakhaExpansion.review_status,
                func.count(MashyakhaExpansion.id),
            )
            .where(MashyakhaExpansion.chain_id.in_(chain_ids))
            .group_by(MashyakhaExpansion.chain_id, MashyakhaExpansion.review_status)
        ):
            mashyakha_counts[cid]["total"] += cnt
            if rstatus in ("proposed", "approved"):
                mashyakha_counts[cid]["proposed_or_approved"] += cnt

    # Gradings per hadith
    gradings_by_hadith: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for g in db.scalars(
        select(HadithGrading)
        .where(HadithGrading.hadith_id.in_(hadith_ids))
        .order_by(HadithGrading.hadith_id, HadithGrading.display_order)
    ):
        gradings_by_hadith[g.hadith_id].append(
            {
                "grader_key": g.grader_key,
                "grade_ar": g.grade_ar,
                "grade_en": g.grade_en,
            }
        )

    def _cluster_is_masum(root_pid: int) -> bool:
        for member_id in clusters.get(root_pid, {root_pid}):
            p = persons.get(member_id)
            if p is not None and p.kind == "masum":
                return True
        return False

    def _cluster_label(root_pid: int) -> str:
        p = persons.get(root_pid)
        return p.canonical_name_ar if p is not None else f"person:{root_pid}"

    def _cluster_gen(root_pid: int) -> dict[str, Any] | None:
        if root_pid in generations:
            return _generation_dict(generations[root_pid])
        for mid in sorted(clusters.get(root_pid, {root_pid})):
            if mid in generations:
                return _generation_dict(generations[mid])
        return None

    # Track madar / common-link statistics across non-masum clusters
    narrator_hadiths: dict[int, set[str]] = defaultdict(set)
    narrator_books: dict[int, set[str]] = defaultdict(set)
    narrator_chains: dict[int, set[int]] = defaultdict(set)
    narrator_students: dict[int, set[int]] = defaultdict(set)
    narrator_teachers: dict[int, set[int]] = defaultdict(set)
    masum_hadiths: dict[int, set[str]] = defaultdict(set)

    # Track exact chain signature deduplication (sequence of resolved non-masum roots)
    signature_to_reports: dict[tuple[int, ...], list[str]] = defaultdict(list)
    # Track report -> non-masum resolved narrator roots for connected components
    report_narrator_roots: dict[str, set[int]] = defaultdict(set)

    reports_payload: list[dict[str, Any]] = []
    hadiths_with_chains = 0
    chains_with_unresolved_gaps = 0
    chains_with_mashyakha = 0
    total_chains = 0
    total_nodes = 0
    resolved_nodes = 0

    for h in hadiths:
        h_chains = chains_by_hadith.get(h.id, [])
        eligible = h.id in primary_ids
        if eligible and h_chains:
            hadiths_with_chains += 1

        chain_summaries: list[dict[str, Any]] = []
        for chain in h_chains:
            total_chains += int(eligible)
            ordered_nodes = sorted(chain.nodes, key=lambda n: n.position)
            total_nodes += len(ordered_nodes) if eligible else 0

            resolved_seq: list[tuple[int, int, bool]] = []  # (position, root_pid, is_masum)
            chain_has_gap = not assess_chain_topology([chain]).is_formally_connected
            nodes_brief: list[dict[str, Any]] = []

            for node in ordered_nodes:
                pid, status, confident = eff_by_node.get(node.id, (None, "missing_rank1", False))
                root_pid = _cluster_root(pid, clusters)
                if root_pid is not None:
                    resolved_nodes += int(eligible)
                    is_masum = _cluster_is_masum(root_pid)
                    if eligible:
                        resolved_seq.append((node.position, root_pid, is_masum))
                    if eligible and is_masum:
                        masum_hadiths[root_pid].add(h.public_id)
                    elif eligible:
                        narrator_hadiths[root_pid].add(h.public_id)
                        narrator_books[root_pid].add(h.book.source_book_id)
                        narrator_chains[root_pid].add(chain.id)
                        report_narrator_roots[h.public_id].add(root_pid)
                else:
                    chain_has_gap = True

                nodes_brief.append(
                    {
                        "position": node.position,
                        "raw_token": node.raw_token,
                        "node_type": node.node_type,
                        "status": status,
                        "confident": confident,
                        "cluster_root_person_id": root_pid,
                        "canonical_name_ar": _cluster_label(root_pid) if root_pid else None,
                    }
                )

            # Adjacent student -> teacher edges within this chain
            for idx in range(len(resolved_seq) - 1):
                pos_a, root_a, masum_a = resolved_seq[idx]
                pos_b, root_b, masum_b = resolved_seq[idx + 1]
                if pos_b == pos_a + 1 and root_a != root_b:
                    if not masum_a:
                        narrator_teachers[root_a].add(root_b)
                    if not masum_b:
                        narrator_students[root_b].add(root_a)

            non_masum_sig = tuple(root for _, root, is_m in resolved_seq if not is_m)
            if non_masum_sig:
                signature_to_reports[non_masum_sig].append(h.public_id)

            if eligible and chain_has_gap:
                chains_with_unresolved_gaps += 1
            m_info = mashyakha_counts.get(chain.id, {"total": 0, "proposed_or_approved": 0})
            if eligible and m_info["total"] > 0:
                chains_with_mashyakha += 1

            chain_summaries.append(
                {
                    "chain_id": chain.id,
                    "chain_number": chain.chain_number,
                    "raw_isnad": chain.raw_isnad,
                    "flags": [f for f in (chain.flags or "").split(",") if f],
                    "has_unresolved_gap": chain_has_gap,
                    "mashyakha_proposal_count": m_info["total"],
                    "mashyakha_proposed_or_approved": m_info["proposed_or_approved"],
                    "nodes": nodes_brief,
                }
            )

        reports_payload.append(
            {
                "primary_witness_eligible": eligible,
                "public_id": h.public_id,
                "source_book_id": h.book.source_book_id,
                "book_title_ar": h.book.title_original,
                "printed_number": h.printed_number,
                "volume_start": h.volume_start,
                "page_start": h.page_start,
                "source_url": h.source_url,
                "snippet": _make_snippet(h.matn_raw or h.full_text_raw, query),
                "gradings": gradings_by_hadith.get(h.id, []),
                "chains": chain_summaries,
            }
        )

    # Common links (madar candidates): non-masum clusters appearing in >= 2 reports
    denom = max(hadiths_with_chains, 1)
    common_links: list[dict[str, Any]] = []
    for root_pid, pids in narrator_hadiths.items():
        if len(pids) < 2:
            continue
        students = narrator_students.get(root_pid, set())
        teachers = narrator_teachers.get(root_pid, set())
        common_links.append(
            {
                "cluster_root_person_id": root_pid,
                "canonical_name_ar": _cluster_label(root_pid),
                "generation": _cluster_gen(root_pid),
                "distinct_hadith_count": len(pids),
                "distinct_chain_count": len(narrator_chains[root_pid]),
                "distinct_book_count": len(narrator_books[root_pid]),
                "source_book_ids": sorted(narrator_books[root_pid]),
                "fraction_of_chained_reports": round(len(pids) / denom, 3),
                "downstream_student_fanout": len(students),
                "downstream_students": [
                    {"cluster_root_person_id": s, "canonical_name_ar": _cluster_label(s)}
                    for s in sorted(students)
                ],
                "upstream_teacher_count": len(teachers),
                "upstream_teachers": [
                    {"cluster_root_person_id": t, "canonical_name_ar": _cluster_label(t)}
                    for t in sorted(teachers)
                ],
                "hadith_public_ids": sorted(pids),
            }
        )
    common_links.sort(
        key=lambda row: (
            -row["distinct_hadith_count"],
            -row["downstream_student_fanout"],
            row["cluster_root_person_id"],
        )
    )

    # Connected components of reports that share >=1 resolved non-masum narrator
    rep_parent: dict[str, str] = {h.public_id: h.public_id for h in primary}

    def rep_find(x: str) -> str:
        while rep_parent[x] != x:
            rep_parent[x] = rep_parent[rep_parent[x]]
            x = rep_parent[x]
        return x

    def rep_union(a: str, b: str) -> None:
        ra, rb = rep_find(a), rep_find(b)
        if ra != rb:
            rep_parent[max(ra, rb)] = min(ra, rb)

    for root_pid, pids in narrator_hadiths.items():
        pid_list = sorted(pids)
        for i in range(1, len(pid_list)):
            rep_union(pid_list[0], pid_list[i])

    comp_groups: dict[str, list[str]] = defaultdict(list)
    for h in primary:
        comp_groups[rep_find(h.public_id)].append(h.public_id)

    route_components: list[dict[str, Any]] = []
    for root_rep, members in sorted(comp_groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        shared_roots = Counter()
        for pub_id in members:
            for nr in report_narrator_roots.get(pub_id, set()):
                shared_roots[nr] += 1
        bottlenecks = [
            {
                "cluster_root_person_id": nr,
                "canonical_name_ar": _cluster_label(nr),
                "reports_in_component": cnt,
            }
            for nr, cnt in shared_roots.most_common(5)
            if cnt >= 2
        ]
        route_components.append(
            {
                "component_size": len(members),
                "hadith_public_ids": sorted(members),
                "has_resolved_non_masum_narrators": any(
                    bool(report_narrator_roots.get(m)) for m in members
                ),
                "shared_narrators": bottlenecks,
            }
        )

    # Deduplicated chain signatures (exact sequence of resolved non-masum narrators)
    shared_chain_signatures = [
        {
            "chain_count": len(pub_ids),
            "distinct_hadith_count": len(set(pub_ids)),
            "hadith_public_ids": sorted(set(pub_ids)),
            "narrator_sequence": [
                {"cluster_root_person_id": r, "canonical_name_ar": _cluster_label(r)}
                for r in sig
            ],
        }
        for sig, pub_ids in sorted(
            signature_to_reports.items(), key=lambda kv: (-len(kv[1]), kv[0])
        )
        if len(pub_ids) >= 2
    ]

    # Attributable Imams / Prophet endpoints observed
    masum_endpoints = [
        {
            "cluster_root_person_id": root_pid,
            "canonical_name_ar": _cluster_label(root_pid),
            "distinct_hadith_count": len(pids),
            "hadith_public_ids": sorted(pids),
        }
        for root_pid, pids in sorted(
            masum_hadiths.items(), key=lambda kv: (-len(kv[1]), kv[0])
        )
    ]

    caveats: list[str] = []
    if hadiths_with_chains < len(primary):
        caveats.append(
            f"{len(primary) - hadiths_with_chains} of {len(primary)} reports have no parsed chain rows."
        )
    if chains_with_unresolved_gaps > 0:
        caveats.append(
            f"{chains_with_unresolved_gaps} of {total_chains} chains contain unresolved links "
            "or lack established formal continuity."
        )
    if chains_with_mashyakha > 0:
        caveats.append(
            f"{chains_with_mashyakha} of {total_chains} chains have abbreviated openings with "
            "Mashyakha proposals; inspect get_hadith_dossier() for compiler-to-opening paths."
        )
    if common_links and common_links[0]["fraction_of_chained_reports"] >= 0.5:
        top_cl = common_links[0]
        caveats.append(
            f"Single-madar concentration: {top_cl['canonical_name_ar']} "
            f"(person:{top_cl['cluster_root_person_id']}) carries "
            f"{top_cl['distinct_hadith_count']}/{hadiths_with_chains} chained reports."
        )

    return {
        "status": "ok",
        "query": query,
        "public_ids_requested": public_ids or [],
        "source_book_ids_filter": source_book_ids or [],
        "include_uncertain": include_uncertain,
        "include_quarantined": include_quarantined,
        "quarantined_excluded_count": quarantined_excluded_count,
        "retrieval_mode": retrieval_mode,
        "summary": {
            "report_count": len(primary),
            "reports_with_chains": hadiths_with_chains,
            "total_chains": total_chains,
            "total_chain_nodes": total_nodes,
            "resolved_chain_nodes": resolved_nodes,
            "chains_with_unresolved_gaps": chains_with_unresolved_gaps,
            "chains_with_mashyakha_proposals": chains_with_mashyakha,
            "distinct_route_components": len(route_components),
            "distinct_common_links": len(common_links),
            "books_represented": dict(
                sorted(Counter(h.book.source_book_id for h in primary).items())
            ),
        },
        "caveats": caveats,
        "common_links": common_links,
        "route_components": route_components,
        "shared_chain_signatures": shared_chain_signatures,
        "masum_endpoints": masum_endpoints,
        "secondary_reports": [r for r in reports_payload if not r["primary_witness_eligible"]],
        "reports": reports_payload,
    }
