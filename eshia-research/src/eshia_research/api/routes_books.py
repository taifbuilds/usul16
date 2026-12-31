from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
import dataclasses
import datetime as dt
import re
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from bs4 import BeautifulSoup, Tag
from sqlalchemy import Integer, and_, case, cast, exists, func, inspect, or_, select, union
from sqlalchemy.orm import Session, aliased, selectinload

from eshia_research.db import get_db
from eshia_research.api.security import require_admin_api_token
from eshia_research.commentary.sources import COMMENTARY_SOURCES
from eshia_research.corpus import (
    AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS,
    CANONICAL_FOUR_BOOK_SOURCE_IDS,
    CATALOG_EXCLUDED_SOURCE_BOOK_IDS,
    HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS,
    public_catalog_filters,
    POLISHED_TRANSMISSION_BOOK_IDS,
    SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS,
)
from eshia_research.hadith_split_audit import (
    active_split_texts,
    build_hadith_split_audit_report,
    review_status_key,
    split_suspicion_flags,
)
from eshia_research.models import (
    Author,
    Book,
    Chain,
    ChainNode,
    ChainNodeCandidate,
    Hadith,
    HadithCommentary,
    HadithGrading,
    HadithSplitReview,
    HadithTranslation,
    HadithTopicAssignment,
    MentionResolution,
    Narrator,
    NarratorAlias,
    Page,
    Person,
    PersonEntryLink,
    PersonGeneration,
    PersonResolutionDecision,
    PersonSurfaceForm,
    ReportContextAssertion,
    ReportLineageLink,
    ReportRegistry,
    RijalEntry,
    RijalOccurrence,
    RijalStatement,
    StagedChain,
    StagedChainNode,
    StagedChainProvenance,
    StagedReport,
    ThaqalaynStructureMap,
    Topic,
)
from eshia_research.isnad.tokenizer import pronoun_relation_kind
from eshia_research.mcp.audit import _cached_same_person_clusters, _sqlite_db_cache_key
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.report_groups import extract_cited_sources
from eshia_research.report_identity import (
    format_person_profile_id,
    format_staged_uid,
    parse_narrator_or_person_route,
    parse_report_uid,
)
from eshia_research.rijal.effective_resolution import apply_admin_decision
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.schemas import (
    BookHadithStatsRead,
    BookLineagePeerBookCountRead,
    BookRead,
    BookSummary,
    ChapterSummary,
    ContextAssertionRead,
    HadithCommentaryRead,
    HadithCommentarySummaryRead,
    HadithGradingRead,
    HadithLineageRead,
    HadithLineageSummaryRead,
    HadithStructureRead,
    HadithTopicRead,
    KitabSummary,
    ThaqalaynChapterSummary,
    CorpusBookStatus,
    CorpusStatusResponse,
    HadithSplitAudit,
    HadithSplitFlagCount,
    HadithSplitReviewItem,
    HadithSplitReviewSave,
    HadithSplitReviewStats,
    HadithChainsRead,
    HadithRead,
    LibraryStats,
    LineagePeerSummaryRead,
    NarratorDetailRead,
    NarratorDirectoryEntry,
    NarratorDirectoryPage,
    NarratorHadithAppearancePage,
    NarratorSummaryRead,
    NarratorTransmissionEdgesRead,
    PageIndexEntry,
    PageRead,
    PersonResolutionAuditCandidate,
    PersonResolutionAdminDecisionRead,
    PersonResolutionEffectiveRead,
    PersonResolutionAuditItem,
    PersonResolutionAuditPage,
    PersonResolutionAuditSummary,
    PersonResolutionDecisionCount,
    PersonResolutionDecisionSummary,
    PersonResolutionMethodCount,
    PersonResolutionNodeTypeCount,
    PersonResolutionStatusCount,
    TransmissionEdgeEvidenceItem,
    TransmissionEdgeEvidenceRead,
    TransmissionGraphEdge,
    TransmissionGraphNode,
    TransmissionGraphRead,
    TransmissionPath,
    TransmissionPathHop,
    TransmissionPathNode,
    TransmissionPathsRead,
)
from eshia_research.translation.publication import (
    PUBLIC_TRANSLATION_VERSIONS,
    has_blocking_risk_flag,
    has_public_human_source_metadata,
    is_public_english_translation,
    public_english_translation_candidate_filters,
    source_scope_from_values,
)
from eshia_research.witness_eligibility import (
    is_derivative_compendium_book,
    is_primary_witness_eligible,
)

router = APIRouter(tags=["books"])

# Book.language is never populated by the crawler (see models.py), so the
# public catalog has to keep Persian-only works out heuristically. Persian
_SPLIT_REVIEW_STATUSES = {"approved", "needs_review", "rejected"}
_REJECTED_HADITH_STATUS = "rejected_non_hadith_fragment"
_NARRATOR_APPEARANCE_BOOK_PRIORITY = {
    "11005": 0,  # al-Kafi
    "10083": 1,  # Tahdhib al-Ahkam
    "11002": 2,  # al-Istibsar
    "11021": 3,  # Man La Yahduruhu al-Faqih
    "71860": 4,  # Bihar al-Anwar
}


def _readable_content_exists():
    """A book is readable only once more than first-page scan stubs exist.

    The crawler's full-library phase first scans page 1 of every volume to
    learn volume lengths. Interrupted runs therefore leave many books with
    exactly one stored page per volume. Those are useful crawl state, but
    they should not be advertised as "Full text available" in the UI.
    """
    return exists().where(
        Page.book_id == Book.id,
        Page.page_number > 1,
        Page.text_raw.isnot(None),
    )


def _readable_page_count():
    return (
        select(func.count(Page.id))
        .where(
            Page.book_id == Book.id,
            Page.page_number > 1,
            Page.text_raw.isnot(None),
        )
        .correlate(Book)
        .scalar_subquery()
    )


def _apply_arabic_catalog_filters(query):
    return query.filter(*public_catalog_filters())


def _active_split(hadith: Hadith, review: HadithSplitReview | None) -> tuple[str | None, str]:
    split = active_split_texts(hadith, review)
    return split.isnad_raw, split.matn_raw


def _split_suspicion_flags(hadith: Hadith, review: HadithSplitReview | None = None) -> list[str]:
    return split_suspicion_flags(hadith, review)


def _review_item(hadith: Hadith, review: HadithSplitReview | None) -> HadithSplitReviewItem:
    active_isnad, active_matn = _active_split(hadith, review)
    return HadithSplitReviewItem(
        hadith=hadith,
        review=review,
        active_isnad_raw=active_isnad,
        active_matn_raw=active_matn,
        suspicion_flags=_split_suspicion_flags(hadith, review),
    )


def _apply_approved_split(hadith: Hadith, review: HadithSplitReview | None) -> Hadith:
    if review and review.review_status == "approved" and review.approved_matn_raw is not None:
        hadith.isnad_raw = review.approved_isnad_raw
        hadith.matn_raw = review.approved_matn_raw
    return hadith


def _apply_approved_splits(db: Session, hadiths: list[Hadith]) -> list[Hadith]:
    hadith_ids = [hadith.id for hadith in hadiths]
    if not hadith_ids:
        return hadiths
    reviews = (
        db.query(HadithSplitReview)
        .filter(
            HadithSplitReview.hadith_id.in_(hadith_ids),
            HadithSplitReview.review_status == "approved",
            HadithSplitReview.approved_matn_raw.isnot(None),
        )
        .all()
    )
    reviews_by_hadith_id = {review.hadith_id: review for review in reviews}
    for hadith in hadiths:
        _apply_approved_split(hadith, reviews_by_hadith_id.get(hadith.id))
    return hadiths


def _attach_public_translations(db: Session, hadiths: list[Hadith]) -> list[Hadith]:
    """Attach only complete, green translations that still match the Arabic.

    Planned, partial, risky, and source-stale rows never cross the public API
    boundary. The attribute is response-only and is not persisted on Hadith.
    """
    hadith_ids = [hadith.id for hadith in hadiths]
    if not hadith_ids:
        return hadiths
    rows = (
        db.query(HadithTranslation)
        .filter(
            HadithTranslation.hadith_id.in_(hadith_ids),
            *public_english_translation_candidate_filters(),
        )
        .all()
    )
    # A hadith may now have more than one candidate version; prefer the earliest
    # entry in PUBLIC_TRANSLATION_VERSIONS, and only attach it if it still passes
    # the full fail-closed check (which includes the source-hash currency test).
    version_rank = {v: i for i, v in enumerate(PUBLIC_TRANSLATION_VERSIONS)}
    by_hadith_id: dict[int, list[HadithTranslation]] = {}
    for row in rows:
        by_hadith_id.setdefault(row.hadith_id, []).append(row)
    for hadith in hadiths:
        candidates = sorted(
            by_hadith_id.get(hadith.id, []),
            key=lambda r: version_rank.get(r.translation_version, len(version_rank)),
        )
        chosen = next(
            (c for c in candidates if is_public_english_translation(c, hadith)), None
        )
        hadith.translation = chosen
    return hadiths


def _attach_structure_and_gradings(db: Session, hadiths: list[Hadith]) -> list[Hadith]:
    """Attach Thaqalayn kitab/chapter placement and gradings (response-only)."""
    hadith_ids = [h.id for h in hadiths]
    if not hadith_ids:
        return hadiths
    structure_by_id = {
        s.hadith_id: s
        for s in db.query(ThaqalaynStructureMap)
        .filter(
            ThaqalaynStructureMap.hadith_id.in_(hadith_ids),
            ThaqalaynStructureMap.source.in_(("thaqalayn-website", "thaqalayn-api")),
        )
        .all()
    }
    gradings_by_id: dict[int, list[HadithGrading]] = {}
    for g in (
        db.query(HadithGrading)
        .filter(
            HadithGrading.hadith_id.in_(hadith_ids),
            HadithGrading.source == "thaqalayn-api",
        )
        .order_by(HadithGrading.display_order)
        .all()
    ):
        gradings_by_id.setdefault(g.hadith_id, []).append(g)
    for hadith in hadiths:
        smap = structure_by_id.get(hadith.id)
        hadith.structure = (
            HadithStructureRead.model_validate(smap) if smap is not None else None
        )
        rows = gradings_by_id.get(hadith.id)
        hadith.gradings = (
            [HadithGradingRead.model_validate(g) for g in rows] if rows else None
        )
    return hadiths


def _attach_topics(db: Session, hadiths: list[Hadith]) -> list[Hadith]:
    """Attach ordered public topic metadata to hadith responses."""
    hadith_ids = [hadith.id for hadith in hadiths]
    if not hadith_ids:
        return hadiths
    by_hadith_id: dict[int, list[HadithTopicRead]] = {}
    rows = (
        db.query(HadithTopicAssignment, Topic)
        .join(Topic, Topic.id == HadithTopicAssignment.topic_id)
        .filter(HadithTopicAssignment.hadith_id.in_(hadith_ids))
        .order_by(
            HadithTopicAssignment.hadith_id,
            HadithTopicAssignment.relevance.desc(),
            Topic.name_en,
        )
        .all()
    )
    for assignment, topic in rows:
        by_hadith_id.setdefault(assignment.hadith_id, []).append(
            HadithTopicRead(
                slug=topic.slug,
                hashtag=topic.hashtag,
                name_en=topic.name_en,
                name_ar=topic.name_ar,
                kind=topic.kind,
                relevance=assignment.relevance,
                confidence=assignment.confidence,
                assignment_method=assignment.assignment_method,
            )
        )
    for hadith in hadiths:
        hadith.topics = by_hadith_id.get(hadith.id, [])
    return hadiths


def _commentary_summary(row: HadithCommentary) -> HadithCommentarySummaryRead:
    # Labels come from the source registry, so adding a commentary is a
    # descriptor entry rather than another branch here.
    source = COMMENTARY_SOURCES.get(row.source_key)
    return HadithCommentarySummaryRead(
        source_key=row.source_key,
        title_ar=source.title_ar if source else row.source_key,
        author_ar=source.author_ar if source else "",
        title_en=source.title_en if source else row.source_key,
        author_en=source.author_en if source else "",
        label_ar=source.disclosure_label_ar if source else row.source_key,
        evidence="position" if row.match_method == "chapter_sequence_aligned" else "text",
        volume_start=row.volume_start,
        volume_end=row.volume_end,
        page_start=row.page_start,
        page_end=row.page_end,
        source_url=row.source_url,
    )


def _attach_public_commentaries(db: Session, hadiths: list[Hadith]) -> list[Hadith]:
    """Attach only source passages whose hadith alignment passed both checks."""
    hadith_ids = [hadith.id for hadith in hadiths]
    if not hadith_ids:
        return hadiths
    rows = (
        db.query(HadithCommentary)
        .filter(
            HadithCommentary.hadith_id.in_(hadith_ids),
            HadithCommentary.match_status == "matched",
        )
        .order_by(HadithCommentary.source_key, HadithCommentary.source_sequence)
        .all()
    )
    by_hadith_id: dict[int, list[HadithCommentarySummaryRead]] = defaultdict(list)
    for row in rows:
        if row.hadith_id is not None:
            by_hadith_id[row.hadith_id].append(_commentary_summary(row))
    for hadith in hadiths:
        hadith.commentaries = by_hadith_id.get(hadith.id, [])
    return hadiths


def _attach_reader_extras(db: Session, hadiths: list[Hadith]) -> list[Hadith]:
    # Every reader route must expose the same contextual evidence. In
    # particular, the printed-page endpoint needs the verified Thaqalayn map:
    # a page may straddle two chapters, so the UI cannot infer its chapter from
    # a printed page number alone.
    return _attach_lineage(
        db,
        _attach_public_commentaries(
            db, _attach_topics(db, _attach_structure_and_gradings(db, hadiths))
        ),
    )


def _person_resolution_map(db: Session, node_ids: list[int]) -> dict[int, dict]:
    """node_id -> person-level resolution dict (Tamyiz Engine mention_resolutions).

    Returns the resolved person or ranked candidates with generation and dalil,
    reusing the underlying Mu'jam narrator page link when the person came from
    an entry. Empty for nodes with no person resolution yet.
    """
    from eshia_research.rijal.effective_resolution import load_admin_decisions

    if not node_ids:
        return {}
    rows = (
        db.query(MentionResolution)
        .filter(
            MentionResolution.chain_node_id.in_(node_ids),
            MentionResolution.resolver_version == PERSON_RESOLVER_VERSION,
        )
        .order_by(MentionResolution.chain_node_id, MentionResolution.rank)
        .all()
    )
    if not rows:
        return {}

    # Admin review corrections overlaid below, so the popover agrees with the graph.
    admin_decisions = load_admin_decisions(
        db, resolver_version=PERSON_RESOLVER_VERSION, chain_node_ids=node_ids
    )

    person_ids = {row.person_id for row in rows if row.person_id is not None}
    # Override targets may name a person not among the raw candidates.
    person_ids.update(
        d.selected_person_id for d in admin_decisions.values() if d.selected_person_id is not None
    )
    # Override targets are included via the widened person_ids above.
    persons_by_id_ref = _person_refs(db, person_ids)
    person_ref = persons_by_id_ref.get

    by_node: dict[int, list[MentionResolution]] = {}
    for row in rows:
        by_node.setdefault(row.chain_node_id, []).append(row)

    result: dict[int, dict] = {}
    for node_id, node_rows in by_node.items():
        node_rows.sort(key=lambda r: r.rank)
        top = node_rows[0]
        candidates = [
            {
                "rank": r.rank,
                "status": r.status,
                "method": r.method,
                "person": person_ref(r.person_id),
                "evidence_summary": r.evidence_summary,
            }
            for r in node_rows
        ]
        status = "via_collective" if any(r.status == "via_collective" for r in node_rows) else top.status
        resolved_person = (
            person_ref(top.person_id)
            if top.status in ("resolved", "latent", "via_collective")
            else None
        )
        effective = _effective_resolution_read(
            top_row=top,
            resolved_person=resolved_person,
            admin_decision=admin_decisions.get(node_id),
            person_refs=persons_by_id_ref,
        )
        # An admin decision is authoritative: surface it as the headline status
        # and person so the existing popover UI shows the correction unchanged.
        if effective.source == "admin":
            status = effective.status
            resolved_person = effective.person.model_dump() if effective.person else None
        result[node_id] = {
            "status": status,
            "resolved_person": resolved_person,
            "primary_dalil": top.evidence_summary,
            "candidates": candidates,
            "effective": effective,
        }
    return result


_OPEN_PERSON_RESOLUTION_STATUSES = {"ambiguous", "unresolved", "latent"}
_PERSON_AUDIT_STATUSES = {
    "all",
    "open",
    "resolved",
    "ambiguous",
    "unresolved",
    "latent",
    "via_collective",
    "missing_rank1",
}
_PERSON_AUDIT_RISKS = {
    "any",
    "phase_d_context",
    "weak_surface",
    "shared_surface",
    "low_margin",
    "many_candidates",
}
from eshia_research.rijal.effective_resolution import ADMIN_REVIEWER as _ADMIN_PERSON_REVIEWER
from eshia_research.rijal.machine_review import REVIEWER as _MACHINE_PERSON_REVIEWER

_PERSON_AUDIT_MACHINE_DECISIONS = {
    "approve_current",
    "needs_external_review",
    "flag_contradiction",
}


def _admin_decision_read(
    decision: PersonResolutionDecision | None,
    person_refs: dict[int, dict],
) -> PersonResolutionAdminDecisionRead | None:
    if decision is None:
        return None
    evidence = decision.evidence_json if isinstance(decision.evidence_json, dict) else {}
    return PersonResolutionAdminDecisionRead(
        decision_type=decision.decision_type,
        confidence_tier=decision.confidence_tier,
        reviewer=decision.reviewer,
        selected_person=person_refs.get(decision.selected_person_id),
        summary=decision.decision_summary,
        external_verdict=evidence.get("external_verdict"),
        external_case_id=evidence.get("case_id"),
        source_reference=evidence.get("source_reference"),
    )


# Human-readable labels for each effective status (kept identical to the
# pre-refactor strings so the audit UI is unchanged).
_EFFECTIVE_STATUS_LABELS = {
    "approved_current": "admin approved current",
    "approved_override": "admin override",
    "kept_ambiguous": "admin kept ambiguous",
    "text_or_chain_issue": "admin flagged text/chain",
    "missing_rank1": "machine missing rank 1",
}


def _effective_resolution_read(
    *,
    top_row: MentionResolution | None,
    resolved_person: dict | None,
    admin_decision: PersonResolutionDecision | None,
    person_refs: dict[int, dict],
) -> PersonResolutionEffectiveRead:
    """Schema view of the shared `apply_admin_decision` overlay.

    The identity logic lives in `rijal.effective_resolution`; this only maps the
    result onto person refs + display labels so the graph, chain popovers, and
    audit queue can never disagree.
    """
    raw_status = top_row.status if top_row is not None else None
    raw_person_id = top_row.person_id if top_row is not None else None
    eff = apply_admin_decision(raw_status, raw_person_id, admin_decision)

    if eff.source == "admin":
        # approve_current keeps the machine person when no explicit target.
        person = person_refs.get(eff.person_id) if eff.person_id is not None else None
        if person is None and eff.status == "approved_current":
            person = resolved_person
        reason = admin_decision.decision_summary if admin_decision is not None else None
    else:
        person = resolved_person
        reason = top_row.evidence_summary if top_row is not None else None

    label = _EFFECTIVE_STATUS_LABELS.get(eff.status, f"machine {eff.status}")
    return PersonResolutionEffectiveRead(
        source=eff.source,
        status=eff.status,
        label=label,
        person=person,
        reason=reason,
    )


def _person_refs(db: Session, person_ids: set[int]) -> dict[int, dict]:
    if not person_ids:
        return {}
    persons = {
        p.id: p
        for p in db.query(
            Person.id, Person.canonical_name_ar, Person.kind, Person.primary_entry_id
        ).filter(Person.id.in_(person_ids)).all()
    }
    entry_ids = {p.primary_entry_id for p in persons.values() if p.primary_entry_id}
    narrator_by_entry = {
        e.id: e.narrator_id
        for e in db.query(RijalEntry.id, RijalEntry.narrator_id)
        .filter(RijalEntry.id.in_(entry_ids)).all()
    } if entry_ids else {}
    generations = {
        g.person_id: (g.gen_point, g.method)
        for g in db.query(
            PersonGeneration.person_id, PersonGeneration.gen_point, PersonGeneration.method
        ).filter(PersonGeneration.person_id.in_(person_ids)).all()
    }

    refs: dict[int, dict] = {}
    for pid, person in persons.items():
        gen, gen_method = generations.get(pid, (None, None))
        refs[pid] = {
            "id": person.id,
            "profile_id": format_person_profile_id(person.id),
            "canonical_name_ar": person.canonical_name_ar,
            "kind": person.kind,
            "narrator_id": narrator_by_entry.get(person.primary_entry_id),
            "generation": gen,
            "generation_method": gen_method,
        }
    return refs


def _score_from_evidence(evidence_json: dict | None) -> int | None:
    if not evidence_json:
        return None
    score = evidence_json.get("score")
    return score if isinstance(score, int) else None


def _margin_from_evidence(evidence_json: dict | None) -> int | None:
    if not evidence_json:
        return None
    margin = evidence_json.get("margin")
    return margin if isinstance(margin, int) else None


def _audit_risk_flags(
    *,
    status: str,
    node_type: str,
    method: str | None,
    candidate_count: int,
    evidence_json: dict | None,
    has_rank1: bool,
) -> list[str]:
    flags: list[str] = []
    if not has_rank1:
        flags.append("missing_rank1")
    if status == "ambiguous":
        flags.append("ambiguous")
    elif status == "unresolved":
        flags.append("unresolved")
    elif status == "latent":
        flags.append("latent")
    if node_type == "collective_phrase" and status == "unresolved":
        flags.append("unexpanded_collective")
    if method in {"collective_context", "compiler_prior_kulayni", "collective_roster_after_context"}:
        flags.append("phase_d_context")
    if candidate_count >= 6:
        flags.append("many_candidates")
    if evidence_json:
        surface = evidence_json.get("surface") or {}
        derivation = surface.get("derivation")
        shared_count = surface.get("shared_count")
        if derivation in {"first_name", "kunya"}:
            flags.append("weak_surface")
        if isinstance(shared_count, int) and shared_count >= 40:
            flags.append("shared_surface")
        margin = _margin_from_evidence(evidence_json)
        if margin is not None and margin < 25:
            flags.append("low_margin")
    return flags


def _narrator_summary(narrator: Narrator | None) -> NarratorSummaryRead | None:
    if narrator is None:
        return None
    return _profile_summary(_Profile(narrator=narrator, person=None))


def _profile_summary(profile: "_Profile") -> NarratorSummaryRead:
    """The identity card of a profile: the Mu'jam narrator's where there is one, else the person's.

    `id` then holds whichever id names him, so links must prefer `profile_id`.
    """
    narrator, person = profile.narrator, profile.person
    source = narrator or person
    return NarratorSummaryRead(
        id=source.id,
        profile_id=format_person_profile_id(person.id) if person is not None else None,
        canonical_name_ar=source.canonical_name_ar,
        canonical_name_en=narrator.canonical_name_en if narrator else None,
        kunya=source.kunya,
        laqab=source.laqab,
        nisba=source.nisba,
        father_name=narrator.father_name if narrator else person.father_name_norm,
        death_year_note=source.death_year_note,
        generation_layer=source.generation_layer,
        school_or_sect=narrator.school_or_sect if narrator else None,
        summary_status=narrator.summary_status if narrator else None,
    )


# ---- The two report stores --------------------------------------------------------
#
# Five books live in `hadiths`; the other 102 segmented collections live in
# `staged_reports`. Everything below answers for a report whichever store holds it.

# Apparatus an editor or commentator wrote around a book, not reports in it.
_EDITORIAL_ONLY_LAYERS = ("editorial_supplement", "author_commentary")
_STAGED_READING_ORDER = (StagedReport.volume, StagedReport.start_page, StagedReport.id)
_STAGED_BOOK_IDS = frozenset(SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS)
_SEGMENTED_BOOK_IDS = frozenset(ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS)
_CHAPTER_PART_SIZE = 100
_LINEAGE_TOP = 3
_BOOK_PEER_LIMIT = 15

_CORPUS_CACHE: dict[str, tuple[tuple, Any]] = {}


def _cached(db: Session, name: str, build: Callable[[], Any]) -> Any:
    """Corpus-wide aggregates, kept until the database file changes."""
    key = _sqlite_db_cache_key(db)
    if key is None:
        return build()
    held = _CORPUS_CACHE.get(name)
    if held is None or held[0] != key:
        held = _CORPUS_CACHE[name] = (key, build())
    return held[1]


def _has_table(db: Session, model) -> bool:
    """The v6 registry, assertion and lineage tables are built after the reports are."""
    if "table_names" not in db.info:
        db.info["table_names"] = frozenset(inspect(db.connection()).get_table_names())
    return model.__tablename__ in db.info["table_names"]


def _chunks(values: Iterable, size: int = 900) -> Iterable[list]:
    items = list(values)
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _retired_filters(db: Session, store: str, id_column) -> list:
    if not _has_table(db, ReportRegistry):
        return []
    return [
        id_column.notin_(
            select(ReportRegistry.record_id).where(
                ReportRegistry.store == store, ReportRegistry.is_retired.is_(True)
            )
        )
    ]


def _visible_hadith_filters(db: Session) -> list:
    return [
        Hadith.review_status != _REJECTED_HADITH_STATUS,
        *_retired_filters(db, "hadith", Hadith.id),
    ]


def _visible_staged_filters(db: Session) -> list:
    return [
        StagedReport.layer.notin_(_EDITORIAL_ONLY_LAYERS),
        *_retired_filters(db, "staged", StagedReport.id),
    ]


def _report_or_404(db: Session, public_id: str) -> Hadith | StagedReport:
    try:
        parsed = parse_report_uid(public_id)
    except ValueError:  # ids minted before the canonical slugs
        parsed = None
    if parsed is not None and parsed.store == "staged":
        report = (
            db.query(StagedReport)
            .filter(StagedReport.id == parsed.record_id, *_visible_staged_filters(db))
            .one_or_none()
        )
        hint = parsed.source_book_hint
        if report and hint and not f"{hint}:".startswith(f"{report.source_book_id}:"):
            report = None
    else:
        report = (
            db.query(Hadith)
            .filter(
                Hadith.public_id == (parsed.canonical_uid if parsed else public_id),
                *_visible_hadith_filters(db),
            )
            .one_or_none()
        )
    if report is None:
        raise HTTPException(status_code=404, detail="Hadith not found")
    return report


def _staged_heading(report: StagedReport) -> str | None:
    return _heading_text(report.metadata_json)


def _heading_text(metadata: dict | None) -> str | None:
    for key in ("chapter", "majlis", "sub_book_title"):
        if title := " ".join(str((metadata or {}).get(key) or "").split()):
            return title
    return None


def _staged_positions(db: Session, source_book_id: str) -> dict[int, tuple[int, int]]:
    """Report id -> its running number in the book and on its page, both from 1."""

    def build() -> dict[int, tuple[int, int]]:
        positions: dict[int, tuple[int, int]] = {}
        page, on_page = None, 0
        for sequence, (report_id, volume, start_page) in enumerate(
            db.query(StagedReport.id, StagedReport.volume, StagedReport.start_page)
            .filter(StagedReport.source_book_id == source_book_id, *_visible_staged_filters(db))
            .order_by(*_STAGED_READING_ORDER),
            start=1,
        ):
            on_page = on_page + 1 if page == (volume, start_page) else 1
            page = (volume, start_page)
            positions[report_id] = (sequence, on_page)
        return positions

    return _cached(db, f"positions:{source_book_id}", build)


def _staged_reads(db: Session, book: Book, reports: Sequence[StagedReport]) -> list[HadithRead]:
    if not reports:
        return []
    positions = _staged_positions(db, book.source_book_id)
    reads = [
        HadithRead(
            id=report.id,
            public_id=format_staged_uid(report.id),
            book_id=book.id,
            page_start_id=None,
            page_end_id=None,
            sequence_in_book=positions[report.id][0],
            sequence_in_page=positions[report.id][1],
            printed_number=report.report_number,
            volume_start=report.volume,
            volume_end=report.volume,
            page_start=report.start_page,
            page_end=report.end_page,
            section_title=_staged_heading(report),
            full_text_raw=f"{report.isnad_raw or ''}\n{report.matn_raw}".strip(),
            isnad_raw=report.isnad_raw,
            matn_raw=report.matn_raw,
            source_url=report.source_url,
            extraction_method=f"stage2_{report.tier}",
            extraction_confidence=round((report.parser_confidence or 0.85) * 100),
            review_status=report.layer,
        )
        for report in reports
    ]
    return _attach_lineage(db, reads)


def _hadith_reads(db: Session, hadiths: list[Hadith]) -> list[Hadith]:
    return _attach_reader_extras(
        db, _attach_public_translations(db, _apply_approved_splits(db, hadiths))
    )


def _reports_in_run(db: Session, book: Book, run: ChapterSummary) -> list[Hadith] | list[HadithRead]:
    if book.source_book_id in _STAGED_BOOK_IDS:
        ids = [
            report_id
            for report_id, (sequence, _) in _staged_positions(db, book.source_book_id).items()
            if run.start_sequence <= sequence <= run.end_sequence
        ]
        reports = [
            report
            for chunk in _chunks(ids)
            for report in db.query(StagedReport)
            .filter(StagedReport.id.in_(chunk))
            .order_by(*_STAGED_READING_ORDER)
        ]
        return _staged_reads(db, book, reports)
    return _hadith_reads(
        db,
        _visible_hadith_query(db, book.id)
        .filter(Hadith.sequence_in_book.between(run.start_sequence, run.end_sequence))
        .order_by(Hadith.sequence_in_book)
        .all(),
    )


# A bracketed number is the printed edition's footnote mark; bracketed words are the
# editor's own restorations to the text and stay.
_FOOTNOTE_MARKS = re.compile(r"\s*(?:\[\s*[0-9٠-٩۰-۹]+\s*\]\s*)+")


def _clean_matn(text: str) -> str:
    def closed_up(mark: re.Match) -> str:
        following = text[mark.end() : mark.end() + 1]
        if mark.start() == 0 or not following or following in "،؛:.,!؟?)]»":
            return ""
        return "\n" if "\n" in mark[0] else " "

    return _FOOTNOTE_MARKS.sub(closed_up, text)


# ---- Quotation lineage ------------------------------------------------------------


def _lineage_peer_places(db: Session, uids: set[str]) -> dict[str, dict]:
    """Uid -> the citation of a peer report a reader may open; anything else is left out."""
    staged_ids: list[int] = []
    hadith_uids: list[str] = []
    for uid in uids:
        store = uid.rpartition("-")
        if store[0] == "staged" and store[2].isdigit():
            staged_ids.append(int(store[2]))
        else:
            hadith_uids.append(uid)
    places: dict[str, dict] = {}
    for chunk in _chunks(hadith_uids):
        for uid, volume, start, end, number, matn, book_id, sbid, title in (
            db.query(
                Hadith.public_id, Hadith.volume_start, Hadith.page_start, Hadith.page_end,
                Hadith.printed_number, func.substr(Hadith.matn_raw, 1, 400),
                Book.id, Book.source_book_id, Book.title_original,
            )
            .join(Book, Book.id == Hadith.book_id)
            .filter(Hadith.public_id.in_(chunk), *_visible_hadith_filters(db))
        ):
            places[uid] = _peer_place(uid, volume, start, end, number, matn, book_id, sbid, title)
    for chunk in _chunks(staged_ids):
        for report_id, volume, start, end, number, matn, book_id, sbid, title in (
            db.query(
                StagedReport.id, StagedReport.volume, StagedReport.start_page, StagedReport.end_page,
                StagedReport.report_number, func.substr(StagedReport.matn_raw, 1, 400),
                Book.id, Book.source_book_id, Book.title_original,
            )
            .join(Book, Book.source_book_id == StagedReport.source_book_id)
            .filter(StagedReport.id.in_(chunk), *_visible_staged_filters(db))
        ):
            uid = format_staged_uid(report_id)
            places[uid] = _peer_place(uid, volume, start, end, number, matn, book_id, sbid, title)
    return {
        uid: place
        for uid, place in places.items()
        if place["source_book_id"] not in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS
    }


def _peer_place(uid, volume, start, end, number, matn, book_id, source_book_id, title) -> dict:
    return {
        "public_id": uid,
        "book_id": book_id,
        "source_book_id": source_book_id,
        "book_title_ar": title,
        "volume_start": volume,
        "page_start": start,
        "page_end": end,
        "printed_number": number,
        "matn_excerpt_ar": _excerpt(_clean_matn(matn), 160),
    }


def _lineage_peers(
    db: Session, uids: Iterable[str]
) -> dict[str, dict[str, list[LineagePeerSummaryRead]]]:
    """Uid -> its linked reports by relation, closest match first.

    A quotation reads one way from the later book (`quotes_source`) and the other way
    from the quoted one (`quoted_by`); parallels and repeats read the same from both ends.
    """
    if not _has_table(db, ReportLineageLink):
        return {}
    link = ReportLineageLink
    found: list[tuple[str, str, str, ReportLineageLink]] = []
    for chunk in _chunks(set(uids)):
        wanted = set(chunk)
        for row in db.query(link).filter(or_(link.src_uid.in_(chunk), link.dst_uid.in_(chunk))):
            if row.src_uid in wanted:
                found.append((row.src_uid, row.kind, row.dst_uid, row))
            if row.dst_uid in wanted:
                kind = "quoted_by" if row.kind == "quotes_source" else row.kind
                found.append((row.dst_uid, kind, row.src_uid, row))
    places = _lineage_peer_places(db, {peer for _, _, peer, _ in found})
    peers: dict[str, dict[str, list[LineagePeerSummaryRead]]] = defaultdict(lambda: defaultdict(list))
    for uid, kind, peer, row in found:
        if peer in places:
            peers[uid][kind].append(
                LineagePeerSummaryRead(
                    **places[peer],
                    kind=kind,
                    score=row.score,
                    containment=row.containment,
                    match_method=row.match_method,
                    cited_siglum=(row.evidence_json or {}).get("cited_siglum"),
                )
            )
    for kinds in peers.values():
        for items in kinds.values():
            items.sort(key=lambda peer: (-peer.score, -peer.containment, peer.public_id))
    return peers


def _lineage_summary(
    peers: dict[str, list[LineagePeerSummaryRead]], declared_sources: list[str]
) -> HadithLineageSummaryRead | None:
    quoted_from = peers.get("quotes_source", [])
    traced = {peer.source_book_id for peer in quoted_from} | {peer.cited_siglum for peer in quoted_from}
    unresolved = [source for source in declared_sources if source not in traced]
    if not peers and not unresolved:
        return None
    quoted_in, parallels = peers.get("quoted_by", []), peers.get("parallel_primary", [])
    return HadithLineageSummaryRead(
        quoted_from_count=len(quoted_from),
        quoted_in_count=len(quoted_in),
        parallel_primary_count=len(parallels),
        internal_repeat_count=len(peers.get("internal_repeat", [])),
        quoted_from_top=quoted_from[:_LINEAGE_TOP],
        quoted_in_top=quoted_in[:_LINEAGE_TOP],
        parallels_top=parallels[:_LINEAGE_TOP],
        unresolved_cited_sources=unresolved,
    )


def _attach_lineage(db: Session, reports: list) -> list:
    """Attach the reading text, the sources each report names, and its traced links."""
    source_ids = dict(
        db.query(Book.id, Book.source_book_id).filter(Book.id.in_({r.book_id for r in reports}))
    )
    peers = _lineage_peers(db, [report.public_id for report in reports])
    for report in reports:
        source_book_id = source_ids[report.book_id]
        report.matn_clean = _clean_matn(report.matn_raw)
        report.declared_sources = extract_cited_sources(
            report.isnad_raw, report.matn_raw, source_book_id
        )
        report.is_derivative_compendium = is_derivative_compendium_book(source_book_id)
        report.lineage_summary = _lineage_summary(
            peers.get(report.public_id, {}), report.declared_sources
        )
    return reports


def _report_read(db: Session, public_id: str) -> Hadith | HadithRead:
    report = _report_or_404(db, public_id)
    if isinstance(report, StagedReport):
        return _staged_reads(db, _book_by_source_id(db, report.source_book_id), [report])[0]
    return _hadith_reads(db, [report])[0]


# ---- Collection counts ------------------------------------------------------------


@dataclasses.dataclass
class _BookTotals:
    segmented: int = 0
    chained: int = 0
    tier: str | None = None


def _corpus_totals(db: Session) -> dict[str, _BookTotals]:
    """Source book id -> how many of its reports are segmented and carry a printed chain."""

    def build() -> dict[str, _BookTotals]:
        totals: dict[str, _BookTotals] = defaultdict(_BookTotals)
        if _has_table(db, ReportRegistry) and db.query(ReportRegistry.public_id).limit(1).first() is not None:
            for source_book_id, tier, disp, count in (
                db.query(
                    ReportRegistry.source_book_id,
                    func.min(ReportRegistry.tier),
                    ReportRegistry.chain_disposition,
                    func.count(ReportRegistry.public_id),
                )
                .filter(
                    ReportRegistry.is_retired.is_(False),
                    ReportRegistry.layer.notin_(_EDITORIAL_ONLY_LAYERS),
                )
                .group_by(ReportRegistry.source_book_id, ReportRegistry.chain_disposition)
            ):
                row = totals[source_book_id]
                row.segmented += count
                if disp == "chained":
                    row.chained += count
                row.tier = (
                    "four_books"
                    if source_book_id in CANONICAL_FOUR_BOOK_SOURCE_IDS
                    else ("collection" if tier == "compendium" else tier)
                )
            return {sbid: row for sbid, row in totals.items() if sbid in _SEGMENTED_BOOK_IDS}

        hadiths = db.query(Book.source_book_id, func.count(Hadith.id.distinct())).join(
            Hadith, Hadith.book_id == Book.id
        ).filter(*_visible_hadith_filters(db)).group_by(Book.source_book_id)
        for source_book_id, count in hadiths:
            totals[source_book_id].segmented = count
            totals[source_book_id].tier = (
                "four_books" if source_book_id in CANONICAL_FOUR_BOOK_SOURCE_IDS else "collection"
            )
        for source_book_id, count in hadiths.join(Chain, Chain.hadith_id == Hadith.id):
            totals[source_book_id].chained = count
        staged = db.query(
            StagedReport.source_book_id, func.min(StagedReport.tier), func.count(StagedReport.id.distinct())
        ).filter(*_visible_staged_filters(db)).group_by(StagedReport.source_book_id)
        for source_book_id, tier, count in staged:
            totals[source_book_id].segmented = count
            totals[source_book_id].tier = tier
        for source_book_id, _, count in staged.join(
            StagedChain, StagedChain.staged_report_id == StagedReport.id
        ):
            totals[source_book_id].chained = count
        return {sbid: row for sbid, row in totals.items() if sbid in _SEGMENTED_BOOK_IDS}

    return _cached(db, "corpus_totals", build)


def _lineage_book_pairs(db: Session) -> list[tuple[int, int, str, int]]:
    """(quoting or first book, quoted or second book, relation, links)."""
    if not _has_table(db, ReportLineageLink):
        return []
    link = ReportLineageLink
    return _cached(
        db,
        "lineage_book_pairs",
        lambda: [
            tuple(row)
            for row in db.query(link.src_book_id, link.dst_book_id, link.kind, func.count()).group_by(
                link.src_book_id, link.dst_book_id, link.kind
            )
        ],
    )


def _attach_collection_counts(db: Session, books: Iterable[Book]) -> None:
    totals = _corpus_totals(db)
    outgoing: dict[int, int] = defaultdict(int)
    incoming: dict[int, int] = defaultdict(int)
    for src, dst, kind, count in _lineage_book_pairs(db):
        if kind == "quotes_source":
            outgoing[src] += count
            incoming[dst] += count
    for book in books:
        row = totals.get(book.source_book_id, _BookTotals())
        book.segmented_hadith_count = row.segmented
        book.chained_hadith_count = row.chained
        book.corpus_tier = row.tier
        book.outgoing_quote_count = outgoing[book.id]
        book.incoming_quote_count = incoming[book.id]


def _staged_node_status():
    """A kunya two Imams share is stored as resolved to a Ma'sum without saying which."""
    return case(
        (
            and_(
                StagedChainNode.resolution_status == "resolved",
                StagedChainNode.resolved_person_id.is_(None),
            ),
            "ambiguous",
        ),
        else_=StagedChainNode.resolution_status,
    )


def _human_node_counts(db: Session, book: Book) -> dict[str, int]:
    """How many named links of the book's chains are identified, contested, or unknown.

    Stage-1 nodes are judged as the reader sees them: the reviewed person-level
    identity first, the entry-level citation only where there is no such ruling.
    """
    counts = {"resolved": 0, "ambiguous": 0, "unresolved": 0}
    if book.source_book_id in _STAGED_BOOK_IDS:
        for status, count in (
            db.query(_staged_node_status(), func.count())
            .join(StagedChain, StagedChain.id == StagedChainNode.staged_chain_id)
            .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
            .filter(
                StagedReport.source_book_id == book.source_book_id,
                StagedChainNode.is_gap.is_(False),
                *_visible_staged_filters(db),
            )
            .group_by(_staged_node_status())
        ):
            counts[status if status in counts else "unresolved"] += count
        return counts

    decision = PersonResolutionDecision
    ruled, chosen = decision.decision_type, decision.selected_person_id.isnot(None)
    named, cited = MentionResolution.person_id.isnot(None), ChainNode.canonical_narrator_id.isnot(None)
    contested = exists().where(ChainNodeCandidate.chain_node_id == ChainNode.id)
    for status, has_person, ruling, has_choice, has_entry, has_candidates, count in (
        db.query(MentionResolution.status, named, ruled, chosen, cited, contested, func.count())
        .select_from(ChainNode)
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .outerjoin(
            MentionResolution,
            and_(MentionResolution.chain_node_id == ChainNode.id, *_rank_one(MentionResolution)),
        )
        .outerjoin(
            decision, and_(decision.chain_node_id == ChainNode.id, *_admin_decision(decision))
        )
        .filter(
            Hadith.book_id == book.id,
            *_visible_hadith_filters(db),
            ChainNode.node_type.in_(("named_narrator", "imam", "pronoun_relation")),
            func.coalesce(ChainNode.relation_kind, "") != "same_isnad",
        )
        .group_by(MentionResolution.status, named, ruled, chosen, cited, contested)
    ):
        if status is None and ruling is None:
            shown = "resolved" if has_entry else "ambiguous" if has_candidates else "unresolved"
        else:
            ruled_on = decision(decision_type=ruling, selected_person_id=1 if has_choice else None)
            effective = apply_admin_decision(status, 1 if has_person else None, ruled_on if ruling else None)
            if effective.confident or effective.status in _PERSON_SHOWN_STATUSES:
                shown = "resolved"
            else:
                shown = "ambiguous" if "ambiguous" in effective.status else "unresolved"
        counts[shown] += count
    return counts


def _book_stats(db: Session, book: Book) -> BookHadithStatsRead:
    return _cached(db, f"stats:{book.id}", lambda: _build_book_stats(db, book))


def _build_book_stats(db: Session, book: Book) -> BookHadithStatsRead:
    totals = _corpus_totals(db).get(book.source_book_id)
    head = {
        "book_id": book.id,
        "source_book_id": book.source_book_id,
        "title_original": book.title_original,
        "is_derivative_compendium": is_derivative_compendium_book(book.source_book_id),
    }
    if totals is None:
        return BookHadithStatsRead(**head, corpus_tier="reference")

    chains = (
        db.query(func.count(StagedChain.id))
        .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
        .filter(StagedReport.source_book_id == book.source_book_id, *_visible_staged_filters(db))
        if book.source_book_id in _STAGED_BOOK_IDS
        else db.query(func.count(Chain.id))
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .filter(Hadith.book_id == book.id, *_visible_hadith_filters(db))
    ).scalar()
    from_context = (
        db.query(func.count(ReportRegistry.public_id))
        .filter(
            ReportRegistry.source_book_id == book.source_book_id,
            ReportRegistry.chain_disposition == "context_attributed",
            ReportRegistry.is_retired.is_(False),
            ReportRegistry.layer.notin_(_EDITORIAL_ONLY_LAYERS),
        )
        .scalar()
        if _has_table(db, ReportRegistry)
        else 0
    )
    nodes = _human_node_counts(db, book)

    linked: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for src, dst, kind, count in _lineage_book_pairs(db):
        if src == book.id:
            linked[kind][dst] += count
        if dst == book.id and kind == "quotes_source":
            linked["quoted_by"][src] += count
        elif dst == book.id and src != dst:
            linked[kind][src] += count
    peers = {
        peer.id: peer
        for peer in db.query(Book).filter(Book.id.in_({b for row in linked.values() for b in row}))
        if peer.source_book_id not in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS
    }

    def top(kind: str) -> list[BookLineagePeerBookCountRead]:
        ranked = sorted(linked[kind].items(), key=lambda item: (-item[1], item[0]))
        return [
            BookLineagePeerBookCountRead(
                book_id=book_id,
                source_book_id=peers[book_id].source_book_id,
                title_original=peers[book_id].title_original,
                link_count=count,
            )
            for book_id, count in ranked
            if book_id in peers
        ][:_BOOK_PEER_LIMIT]

    return BookHadithStatsRead(
        **head,
        corpus_tier=totals.tier,
        segmented_hadith_count=totals.segmented,
        chained_hadith_count=totals.chained,
        context_attributed_count=from_context,
        no_printed_chain_count=max(0, totals.segmented - totals.chained - from_context),
        total_chains_count=chains,
        total_human_nodes=sum(nodes.values()),
        resolved_human_nodes=nodes["resolved"],
        ambiguous_human_nodes=nodes["ambiguous"],
        unresolved_human_nodes=nodes["unresolved"],
        quoted_from_total=sum(linked["quotes_source"].values()),
        quoted_in_total=sum(linked["quoted_by"].values()),
        parallel_primary_total=sum(linked["parallel_primary"].values()),
        internal_repeat_total=sum(linked["internal_repeat"].values()),
        top_quoted_sources=top("quotes_source"),
        top_quoting_collections=top("quoted_by"),
        top_parallel_collections=top("parallel_primary"),
    )


# ---- Chains -----------------------------------------------------------------------


def _hadith_chain_items(db: Session, hadith: Hadith) -> list[dict]:
    chains = (
        db.query(Chain)
        .options(
            selectinload(Chain.nodes).selectinload(ChainNode.narrator),
            selectinload(Chain.nodes)
            .selectinload(ChainNode.candidates)
            .selectinload(ChainNodeCandidate.narrator),
        )
        .filter(Chain.hadith_id == hadith.id)
        .order_by(Chain.chain_number)
        .all()
    )
    all_node_ids = [node.id for chain in chains for node in chain.nodes]
    person_resolutions = _person_resolution_map(db, all_node_ids)

    chain_items = []
    for chain in chains:
        nodes = []
        for node in sorted(chain.nodes, key=lambda item: item.position):
            candidates = [
                {
                    "rank": candidate.rank,
                    "score": candidate.score,
                    "match_type": candidate.match_type,
                    "evidence_summary": candidate.evidence_summary,
                    "narrator": _narrator_summary(candidate.narrator),
                }
                for candidate in sorted(node.candidates, key=lambda item: item.rank)[:5]
                if candidate.narrator is not None
            ]
            nodes.append(
                {
                    "id": node.id,
                    "position": node.position,
                    "raw_token": node.raw_token,
                    "token_normalised": node.token_normalised,
                    "transmission_phrase": node.transmission_phrase,
                    "node_type": node.node_type,
                    "relation_kind": node.relation_kind,
                    "narrator": _narrator_summary(node.narrator),
                    "confidence": node.confidence,
                    "resolution_method": node.resolution_method,
                    "resolution_reason": node.resolution_reason,
                    "review_status": node.review_status,
                    "candidates": candidates,
                    "person_resolution": person_resolutions.get(node.id),
                }
            )
        chain_items.append(
            {
                "id": chain.id,
                "chain_number": chain.chain_number,
                "raw_isnad": chain.raw_isnad,
                "parser_version": chain.parser_version,
                "node_count": chain.node_count,
                "flags": chain.flags,
                "review_status": chain.review_status,
                "nodes": nodes,
            }
        )
    return chain_items


_MASUM_RULES = ("explicit_masum", "masum_kunya_endpoint")
_STAGED_GAP_NODES = {
    "collective_iddah": ("collective_phrase", None),
    "compressed_muanan": ("pronoun_relation", "same_isnad"),
    "pronoun_unresolved": ("pronoun_relation", None),
}
_STAGED_RULE_REASONS = {
    "ambiguous_homonym": "More than one man is known by this name, and the chain does not settle which.",
    "no_surface_match": "No man in the rijal books or the narrator register matches this name.",
    "unique_cluster_match": "Only one man in the narrator register is known by this name.",
    "decisive_tier_match": "This is one man's own full name; any others share it only in a shortened form.",
    "unanimous_pillar": "A name so well known that it is read as one man throughout.",
    "masum_kunya_endpoint": "An Imam's kunya, marked with his honorific in the chain.",
    "explicit_masum": "The chain names him outright.",
    "compiler_father_scope": "The father this narrator is known to transmit from.",
    "cited_compiler_father_scope": "The father of the compiler of the cited source work.",
    "father_relation": "The recorded father of the man before him.",
    "father_nasab": "The father named in the lineage of the man before him.",
    "father_nasab_ambiguous": "More than one narrator matches the father named in the preceding lineage.",
    "post_329_kulayni_compiler": "Read as al-Kulayni, because the compiler wrote after al-Kafi and opens with this name.",
    "compiler_qummi_pillar": "Read as Muhammad b. Yahya al-Attar, whom the Qummi compilers open with.",
    "kin_apposition": "Identified through the kinship phrase connecting him to the preceding narrator.",
    "trailing_nisba_nasab": "Matched to the unique narrator bearing this given-and-father name after stripping a trailing nisba.",
}


def _staged_node_type(node: StagedChainNode, person: dict | None) -> tuple[str, str | None]:
    relation = pronoun_relation_kind(node.surface_norm)
    if node.is_gap:
        node_type, kind = _STAGED_GAP_NODES.get(node.gap_kind, ("unknown_person", None))
        return node_type, kind or relation
    if node.resolution_rule in _MASUM_RULES or (person is not None and person["kind"] == "masum"):
        return "imam", relation
    return ("pronoun_relation", relation) if relation else ("named_narrator", None)


def _staged_chain_items(db: Session, report: StagedReport) -> list[dict]:
    chains = (
        db.query(StagedChain)
        .options(selectinload(StagedChain.nodes))
        .filter(StagedChain.staged_report_id == report.id)
        .order_by(StagedChain.chain_index)
        .all()
    )
    provenance = (
        {
            row.staged_chain_id: row
            for row in db.query(StagedChainProvenance).filter(
                StagedChainProvenance.staged_chain_id.in_([chain.id for chain in chains])
            )
        }
        if _has_table(db, StagedChainProvenance)
        else {}
    )
    nodes = [node for chain in chains for node in chain.nodes]
    refs = _person_refs(
        db,
        {node.resolved_person_id for node in nodes if node.resolved_person_id}
        | {pid for node in nodes for pid in node.candidate_person_ids_json or []},
    )
    items = []
    for chain in chains:
        source = provenance.get(chain.id)
        flags = source.flags if source else ",".join(
            [chain.opening_type] * (chain.opening_type != "full") + list(chain.gap_markers_json or [])
        )
        node_items = []
        for node in sorted(chain.nodes, key=lambda item: item.position):
            person = refs.get(node.resolved_person_id) if node.resolution_status == "resolved" else None
            status = node.resolution_status
            if status == "resolved" and person is None:
                status = "ambiguous"
            node_type, relation_kind = _staged_node_type(node, person)
            reason = _STAGED_RULE_REASONS.get(node.resolution_rule, node.resolution_rule)
            candidates = [refs[pid] for pid in node.candidate_person_ids_json or [] if pid in refs]
            node_items.append(
                {
                    "id": node.id,
                    "position": node.position,
                    "raw_token": node.surface_form,
                    "token_normalised": node.surface_norm,
                    "transmission_phrase": node.transmission_mode,
                    "node_type": node_type,
                    "relation_kind": relation_kind,
                    "narrator": None,
                    "confidence": None,
                    "resolution_method": node.resolution_rule,
                    "resolution_reason": reason,
                    "review_status": status,
                    "candidates": [],
                    "person_resolution": None
                    if node.is_gap
                    else {
                        "status": status,
                        "resolved_person": person,
                        "primary_dalil": reason,
                        "candidates": [
                            {
                                "rank": rank,
                                "status": status,
                                "method": node.resolution_rule,
                                "person": candidate,
                                "evidence_summary": None,
                            }
                            for rank, candidate in enumerate(candidates, start=1)
                        ],
                    },
                }
            )
        items.append(
            {
                "id": chain.id,
                "chain_number": _chain_number(chain),
                "raw_isnad": chain.isnad_raw,
                "parser_version": source.parser_version if source else "stage2",
                "node_count": len(node_items),
                "flags": flags or None,
                "review_status": "machine_parsed",
                "nodes": node_items,
            }
        )
    return items


def _context_assertions(db: Session, uid: str) -> list[tuple[int | None, ContextAssertionRead]]:
    """What the surrounding text establishes beyond the printed links, by chain number.

    These are readings of the page, never links the chain prints, so they travel
    beside the chain and not inside it.
    """
    if not _has_table(db, ReportContextAssertion):
        return []
    rows = (
        db.query(ReportContextAssertion)
        .filter(ReportContextAssertion.report_uid == uid)
        .order_by(ReportContextAssertion.node_position, ReportContextAssertion.id)
        .all()
    )
    refs = _person_refs(
        db,
        {
            pid
            for row in rows
            for pid in (row.person_id, *(row.candidate_ids_json or []), *(row.inherited_person_ids_json or []))
            if pid is not None
        },
    )
    return [
        (
            row.chain_number,
            ContextAssertionRead(
                assertion_kind=row.assertion_kind,
                evidence_field=row.evidence_field,
                evidence_raw=row.evidence_raw,
                node_position=row.node_position,
                antecedent_uid=row.antecedent_uid,
                antecedent_chain_number=row.antecedent_chain_number,
                person=refs.get(row.person_id),
                candidates=[refs[pid] for pid in row.candidate_ids_json or [] if pid in refs],
                inherited_persons=[refs[pid] for pid in row.inherited_person_ids_json or [] if pid in refs],
                resolved_source_book_ids=[str(sbid) for sbid in row.resolved_source_book_ids_json or []],
                rule_id=row.rule_id,
                confidence=row.confidence,
                status=row.status,
            ),
        )
        for row in rows
    ]


# ---- Narrator and person profiles -------------------------------------------------
#
# A profile address names a Mu'jam narrator, a person, or both. Its mentions are the
# chain nodes a reader sees linked to it: the reviewed person-level identity where a
# node has one, and the older entry-level citation only where it has none.

_PERSON_SHOWN_STATUSES = ("resolved", "latent", "via_collective")


@dataclasses.dataclass(frozen=True)
class _Profile:
    """`person_ids` and `narrator_ids` hold every row confirmed to be this same man."""

    narrator: Narrator | None
    person: Person | None
    person_ids: tuple[int, ...] = ()
    narrator_ids: tuple[int, ...] = ()

    @property
    def id(self) -> int:
        return self.narrator.id if self.narrator is not None else self.person.id


@dataclasses.dataclass(frozen=True)
class _AppearanceBook:
    book: Book
    staged: bool
    total: int
    primary_total: int


def _person_ids_by_narrator(db: Session, narrator_ids: set[int]) -> dict[int, int]:
    """Narrator id -> the person its Mu'jam entry describes, a named man before a bare form."""
    found: dict[int, int] = {}
    for chunk in _chunks(narrator_ids):
        for narrator_id, person_id in (
            db.query(RijalEntry.narrator_id, Person.id)
            .join(Person, Person.primary_entry_id == RijalEntry.id)
            .filter(RijalEntry.narrator_id.in_(chunk))
            .order_by(Person.kind == "bare_form_proxy", Person.id)
        ):
            found.setdefault(narrator_id, person_id)
    return found


def _profile_or_404(db: Session, raw_id: str) -> _Profile:
    try:
        kind, number = parse_narrator_or_person_route(raw_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Narrator not found") from None
    if kind == "person":
        person = db.get(Person, number)
        entry = db.get(RijalEntry, person.primary_entry_id) if person and person.primary_entry_id else None
        narrator = db.get(Narrator, entry.narrator_id) if entry and entry.narrator_id else None
    else:
        narrator = db.get(Narrator, number)
        person_id = _person_ids_by_narrator(db, {number}).get(number) if narrator else None
        person = db.get(Person, person_id) if person_id else None
    if narrator is None and person is None:
        raise HTTPException(status_code=404, detail="Narrator not found")
    person_ids = _same_person_ids(db, {person.id})[person.id] if person is not None else ()
    narrator_ids = {
        narrator_id
        for (narrator_id,) in db.query(RijalEntry.narrator_id)
        .join(Person, Person.primary_entry_id == RijalEntry.id)
        .filter(Person.id.in_(person_ids), RijalEntry.narrator_id.isnot(None))
    } | ({narrator.id} if narrator is not None else set())
    return _Profile(narrator, person, person_ids, tuple(sorted(narrator_ids)))


def _same_person_ids(db: Session, person_ids: set[int]) -> dict[int, tuple[int, ...]]:
    """Person id -> all rows confirmed to be him, the row that stands for him first."""
    return {
        person_id: tuple(sorted(members))
        for person_id, members in _cached_same_person_clusters(db, person_ids).items()
    }


def _rank_one(mention) -> tuple:
    return (mention.rank == 1, mention.resolver_version == PERSON_RESOLVER_VERSION)


def _admin_decision(decision) -> tuple:
    return (
        decision.reviewer == _ADMIN_PERSON_REVIEWER,
        decision.resolver_version == PERSON_RESOLVER_VERSION,
    )


def _profile_mentions(profile: _Profile):
    """Ids of the Stage-1 chain nodes that name this profile, admin review applied."""
    decision = PersonResolutionDecision
    parts = []
    if profile.person_ids:
        person_ids = profile.person_ids
        overruled = select(decision.chain_node_id).where(
            *_admin_decision(decision),
            or_(
                decision.decision_type.in_(
                    ("approve_external_override", "keep_ambiguous", "flag_text_or_chain_issue")
                ),
                and_(
                    decision.decision_type == "approve_current",
                    decision.selected_person_id.notin_(person_ids),
                ),
            ),
        )
        parts.append(
            select(MentionResolution.chain_node_id).where(
                *_rank_one(MentionResolution),
                MentionResolution.person_id.in_(person_ids),
                MentionResolution.status.in_(_PERSON_SHOWN_STATUSES),
                MentionResolution.chain_node_id.notin_(overruled),
            )
        )
        parts.append(
            select(decision.chain_node_id).where(
                *_admin_decision(decision),
                decision.decision_type.in_(("approve_current", "approve_external_override")),
                decision.selected_person_id.in_(person_ids),
            )
        )
    if profile.narrator_ids:
        parts.append(
            select(ChainNode.id).where(
                ChainNode.canonical_narrator_id.in_(profile.narrator_ids),
                ~exists().where(
                    MentionResolution.chain_node_id == ChainNode.id, *_rank_one(MentionResolution)
                ),
            )
        )
    return union(*parts).subquery()


def _staged_mention_filters(db: Session, node, profile: _Profile) -> list:
    return [
        node.resolved_person_id.in_(profile.person_ids),
        node.resolution_status == "resolved",
        *_visible_staged_filters(db),
    ]


def _appearance_book_rank(source_book_id: str, is_primary: bool) -> tuple[int, int]:
    return (0 if is_primary else 1, _NARRATOR_APPEARANCE_BOOK_PRIORITY.get(source_book_id, 99))


def _appearance_books(db: Session, profile: _Profile) -> list[_AppearanceBook]:
    """Distinct reports per book, witnesses first and later compendia after them."""
    mentions = _profile_mentions(profile)
    rows = [
        _AppearanceBook(
            book=book,
            staged=False,
            total=total,
            primary_total=(
                total
                if is_primary_witness_eligible(source_book_id=book.source_book_id, store="hadith")
                else 0
            ),
        )
        for book, total in (
            db.query(Book, func.count(func.distinct(Hadith.id)))
            .select_from(mentions)
            .join(ChainNode, ChainNode.id == mentions.c[0])
            .join(Chain, Chain.id == ChainNode.chain_id)
            .join(Hadith, Hadith.id == Chain.hadith_id)
            .join(Book, Book.id == Hadith.book_id)
            .filter(Hadith.review_status != _REJECTED_HADITH_STATUS)
            .group_by(Book.id)
        )
    ]
    if profile.person_ids:
        totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for source_book_id, tier, layer, count in (
            db.query(
                StagedReport.source_book_id,
                StagedReport.tier,
                StagedReport.layer,
                func.count(func.distinct(StagedReport.id)),
            )
            .select_from(StagedChainNode)
            .join(StagedChain, StagedChain.id == StagedChainNode.staged_chain_id)
            .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
            .filter(*_staged_mention_filters(db, StagedChainNode, profile))
            .group_by(StagedReport.source_book_id, StagedReport.tier, StagedReport.layer)
        ):
            totals[source_book_id][0] += count
            if is_primary_witness_eligible(
                source_book_id=source_book_id, store="staged", tier=tier, layer=layer
            ):
                totals[source_book_id][1] += count
        rows += [
            _AppearanceBook(book, True, *totals[book.source_book_id])
            for book in db.query(Book).filter(Book.source_book_id.in_(list(totals)))
        ]
    return sorted(
        rows,
        key=lambda row: (
            *_appearance_book_rank(row.book.source_book_id, row.primary_total > 0),
            row.book.title_original,
        ),
    )


def _report_place(report: Hadith | StagedReport, book: Book, position: tuple[int, int]) -> dict:
    """Where a report of either store stands in print, under the names the readers use."""
    staged = isinstance(report, StagedReport)
    return {
        "hadith_id": report.id,
        "public_id": format_staged_uid(report.id) if staged else report.public_id,
        "book_id": book.id,
        "source_book_id": book.source_book_id,
        "book_title": book.title_original,
        "section_title": _staged_heading(report) if staged else report.section_title,
        "sequence_in_book": position[0] if staged else report.sequence_in_book,
        "printed_number": report.report_number if staged else report.printed_number,
        "volume_start": report.volume if staged else report.volume_start,
        "page_start": report.start_page if staged else report.page_start,
        "page_end": report.end_page if staged else report.page_end,
    }


def _node_columns(node: ChainNode | StagedChainNode) -> dict:
    if isinstance(node, StagedChainNode):
        return {"raw_token": node.surface_form, "confidence": None, "method": node.resolution_rule}
    return {
        "raw_token": node.raw_token,
        "confidence": node.confidence,
        "method": node.resolution_method,
    }


def _chain_number(chain: Chain | StagedChain) -> int:
    """Chains are numbered from 1 in public; staged rows count from 0."""
    return chain.chain_index + 1 if isinstance(chain, StagedChain) else chain.chain_number


def _excerpt(text: str | None, length: int) -> str:
    return " ".join((text or "").split())[:length]


def _narrator_hadith_appearances(
    db: Session,
    profile: _Profile,
    books: list[_AppearanceBook],
    *,
    skip: int = 0,
    limit: int = 120,
) -> list[dict]:
    """One representative chain node per report, walking the books in their listed order.

    A narrator can appear through more than one expanded route in the same
    hadith. The UI wants "hadiths where this narrator appears", so we group
    by hadith and keep the earliest resolved node as the representative.
    """
    appearances: list[dict] = []
    for entry in books:
        wanted = limit - len(appearances)
        if wanted <= 0:
            break
        if skip >= entry.total:
            skip -= entry.total
            continue
        if entry.staged:
            representatives = (
                select(func.min(StagedChainNode.id))
                .join(StagedChain, StagedChain.id == StagedChainNode.staged_chain_id)
                .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
                .where(
                    StagedReport.source_book_id == entry.book.source_book_id,
                    *_staged_mention_filters(db, StagedChainNode, profile),
                )
                .group_by(StagedReport.id)
            )
            query = (
                db.query(StagedChainNode, StagedChain, StagedReport)
                .join(StagedChain, StagedChain.id == StagedChainNode.staged_chain_id)
                .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
                .filter(StagedChainNode.id.in_(representatives))
                .order_by(*_STAGED_READING_ORDER)
            )
            positions = _staged_positions(db, entry.book.source_book_id)
        else:
            mentions = _profile_mentions(profile)
            representatives = (
                select(func.min(ChainNode.id))
                .join(mentions, mentions.c[0] == ChainNode.id)
                .join(Chain, Chain.id == ChainNode.chain_id)
                .join(Hadith, Hadith.id == Chain.hadith_id)
                .where(
                    Hadith.book_id == entry.book.id,
                    Hadith.review_status != _REJECTED_HADITH_STATUS,
                )
                .group_by(Hadith.id)
            )
            query = (
                db.query(ChainNode, Chain, Hadith)
                .join(Chain, Chain.id == ChainNode.chain_id)
                .join(Hadith, Hadith.id == Chain.hadith_id)
                .filter(ChainNode.id.in_(representatives))
                .order_by(Hadith.sequence_in_book)
            )
            positions = {}
        for node, chain, report in query.offset(skip).limit(wanted):
            columns = _node_columns(node)
            appearances.append(
                {
                    **_report_place(report, entry.book, positions.get(report.id, (0, 0))),
                    "chain_id": chain.id,
                    "chain_number": _chain_number(chain),
                    "node_id": node.id,
                    "node_position": node.position,
                    "raw_token": columns["raw_token"],
                    "confidence": columns["confidence"],
                    "resolution_method": columns["method"],
                    "matn_excerpt": _excerpt(report.matn_raw, 240),
                }
            )
        skip = 0
    return appearances


@dataclasses.dataclass(frozen=True)
class _TransmissionStep:
    """This profile standing next to another identified man in one chain."""

    direction: str  # teachers | students
    related: tuple[str, int]  # ("person" | "narrator", id)
    staged: bool
    report_id: int
    source_book_id: str
    node_id: int
    related_node_id: int


def _stage1_transmission_steps(
    db: Session, profile: _Profile, source_book_id: str | None
) -> list[_TransmissionStep]:
    mentions = _profile_mentions(profile)
    target, related = aliased(ChainNode), aliased(ChainNode)
    decision = PersonResolutionDecision
    query = (
        db.query(
            related.position > target.position,
            Hadith.id,
            Book.source_book_id,
            target.id,
            related.id,
            related.canonical_narrator_id,
            MentionResolution.status,
            MentionResolution.person_id,
            decision,
        )
        .select_from(mentions)
        .join(target, target.id == mentions.c[0])
        .join(
            related,
            and_(
                related.chain_id == target.chain_id,
                related.position.in_((target.position - 1, target.position + 1)),
            ),
        )
        .join(Chain, Chain.id == target.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .join(Book, Book.id == Hadith.book_id)
        .outerjoin(
            MentionResolution,
            and_(MentionResolution.chain_node_id == related.id, *_rank_one(MentionResolution)),
        )
        .outerjoin(
            decision, and_(decision.chain_node_id == related.id, *_admin_decision(decision))
        )
        .filter(Hadith.review_status != _REJECTED_HADITH_STATUS)
        .order_by(Hadith.sequence_in_book, Chain.chain_number)
    )
    if source_book_id is not None:
        query = query.filter(Book.source_book_id == source_book_id)
    steps = []
    for is_teacher, report_id, sbid, node_id, related_id, narrator_id, status, person_id, ruling in query:
        if status is None and ruling is None:
            key = ("narrator", narrator_id)
        else:
            effective = apply_admin_decision(status, person_id, ruling)
            shown = effective.confident or effective.status in _PERSON_SHOWN_STATUSES
            key = ("person", effective.person_id if shown else None)
        if key[1] is not None:
            steps.append(
                _TransmissionStep(
                    "teachers" if is_teacher else "students",
                    key, False, report_id, sbid, node_id, related_id,
                )
            )
    return steps


def _staged_transmission_steps(
    db: Session, profile: _Profile, source_book_id: str | None
) -> list[_TransmissionStep]:
    if not profile.person_ids:
        return []
    target, related = aliased(StagedChainNode), aliased(StagedChainNode)
    query = (
        db.query(
            related.position > target.position,
            StagedReport.id,
            StagedReport.source_book_id,
            target.id,
            related.id,
            related.resolved_person_id,
        )
        .select_from(target)
        .join(
            related,
            and_(
                related.staged_chain_id == target.staged_chain_id,
                related.position.in_((target.position - 1, target.position + 1)),
                related.resolution_status == "resolved",
                related.resolved_person_id.isnot(None),
            ),
        )
        .join(StagedChain, StagedChain.id == target.staged_chain_id)
        .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
        .filter(*_staged_mention_filters(db, target, profile))
        .order_by(*_STAGED_READING_ORDER, StagedChain.chain_index)
    )
    if source_book_id is not None:
        query = query.filter(StagedReport.source_book_id == source_book_id)
    return [
        _TransmissionStep(
            "teachers" if is_teacher else "students",
            ("person", person_id), True, report_id, sbid, node_id, related_id,
        )
        for is_teacher, report_id, sbid, node_id, related_id, person_id in query
    ]


def _profile_summaries(
    db: Session, keys: Iterable[tuple[str, int]]
) -> dict[tuple[str, int], NarratorSummaryRead]:
    """Cards for the men on the other end of a transmission step, whichever id names them."""
    keys = set(keys)
    persons = {
        person.id: (person, narrator)
        for person, narrator in (
            db.query(Person, Narrator)
            .outerjoin(RijalEntry, RijalEntry.id == Person.primary_entry_id)
            .outerjoin(Narrator, Narrator.id == RijalEntry.narrator_id)
            .filter(Person.id.in_([number for kind, number in keys if kind == "person"]))
        )
    }
    narrators = db.query(Narrator).filter(
        Narrator.id.in_([number for kind, number in keys if kind == "narrator"])
    )
    return {
        **{
            ("person", person_id): _profile_summary(_Profile(narrator=narrator, person=person))
            for person_id, (person, narrator) in persons.items()
        },
        **{
            ("narrator", narrator.id): _profile_summary(_Profile(narrator=narrator, person=None))
            for narrator in narrators
        },
    }


def _transmission_samples(db: Session, steps: list[_TransmissionStep]) -> dict[_TransmissionStep, dict]:
    """The printed evidence for each step, both stores read in one query apiece."""
    samples: dict[_TransmissionStep, dict] = {}
    for staged in (False, True):
        wanted = [step for step in steps if step.staged is staged]
        if not wanted:
            continue
        node_model = StagedChainNode if staged else ChainNode
        nodes = {
            node.id: node
            for node in db.query(node_model).filter(
                node_model.id.in_({i for s in wanted for i in (s.node_id, s.related_node_id)})
            )
        }
        chain_key = "staged_chain_id" if staged else "chain_id"
        chain_model, report_model = (StagedChain, StagedReport) if staged else (Chain, Hadith)
        chains = {
            chain.id: chain
            for chain in db.query(chain_model).filter(
                chain_model.id.in_({getattr(nodes[s.node_id], chain_key) for s in wanted})
            )
        }
        reports = {
            report.id: report
            for report in db.query(report_model).filter(
                report_model.id.in_({s.report_id for s in wanted})
            )
        }
        books = {
            book.source_book_id: book
            for book in db.query(Book).filter(
                Book.source_book_id.in_({s.source_book_id for s in wanted})
            )
        }
        positions = {sbid: _staged_positions(db, sbid) for sbid in books} if staged else {}
        for step in wanted:
            node, related = nodes[step.node_id], nodes[step.related_node_id]
            chain, report = chains[getattr(node, chain_key)], reports[step.report_id]
            columns, related_columns = _node_columns(node), _node_columns(related)
            samples[step] = {
                **_report_place(
                    report,
                    books[step.source_book_id],
                    positions.get(step.source_book_id, {}).get(report.id, (0, 0)),
                ),
                "chain_id": chain.id,
                "chain_number": _chain_number(chain),
                "node_id": node.id,
                "node_position": node.position,
                "related_node_id": related.id,
                "related_node_position": related.position,
                "raw_token": columns["raw_token"],
                "related_raw_token": related_columns["raw_token"],
                "confidence": columns["confidence"],
                "related_confidence": related_columns["confidence"],
                "matn_excerpt": _excerpt(report.matn_raw, 220),
            }
    return samples


def _one_key_per_man(
    db: Session, steps: list[_TransmissionStep]
) -> list[_TransmissionStep]:
    """A man cited by his entry in one book and as a person in another is still one man."""
    people = _person_ids_by_narrator(db, {s.related[1] for s in steps if s.related[0] == "narrator"})
    keys = {
        related: people.get(related[1]) if related[0] == "narrator" else related[1]
        for related in {step.related for step in steps}
    }
    same = _same_person_ids(db, {person_id for person_id in keys.values() if person_id})
    return [
        dataclasses.replace(step, related=("person", same[keys[step.related]][0]))
        if keys[step.related]
        else step
        for step in steps
    ]


def _narrator_transmission_edges(
    db: Session,
    profile: _Profile,
    *,
    source_book_id: str | None = None,
    limit: int = 50,
    sample_limit: int = 5,
) -> dict[str, list[dict]]:
    """Whom the profile narrates from and to, counted in distinct reports."""
    itself = ("person", min(profile.person_ids)) if profile.person_ids else ("narrator", profile.id)
    steps = _one_key_per_man(
        db,
        [
            *_stage1_transmission_steps(db, profile, source_book_id),
            *_staged_transmission_steps(db, profile, source_book_id),
        ],
    )
    steps = [step for step in steps if step.related != itself]
    books = {
        book.source_book_id: book
        for book in db.query(Book).filter(Book.source_book_id.in_({s.source_book_id for s in steps}))
    }
    # A primary book here is one whose tier can testify; the reports keep their reading order.
    steps.sort(
        key=lambda step: (
            *_appearance_book_rank(
                step.source_book_id, not is_derivative_compendium_book(step.source_book_id)
            ),
            books[step.source_book_id].title_original,
        )
    )
    grouped: dict[tuple[str, tuple[str, int]], dict[tuple[bool, int], _TransmissionStep]] = defaultdict(dict)
    for step in steps:
        grouped[(step.direction, step.related)].setdefault((step.staged, step.report_id), step)
    ranked = sorted(grouped.items(), key=lambda item: -len(item[1]))
    kept = [
        item
        for direction in ("teachers", "students")
        for item in [entry for entry in ranked if entry[0][0] == direction][:limit]
    ]
    people = _profile_summaries(db, {related for (_, related), _ in kept})
    samples = _transmission_samples(
        db, [step for _, reports in kept for step in list(reports.values())[:sample_limit]]
    )
    edges: dict[str, list[dict]] = {"teachers": [], "students": []}
    for (direction, related), reports in kept:
        if related not in people:
            continue
        per_book: dict[str, int] = defaultdict(int)
        for step in reports.values():
            per_book[step.source_book_id] += 1
        edges[direction].append(
            {
                "related_narrator": people[related],
                "total": len(reports),
                "book_counts": [_book_count(books[sbid], total) for sbid, total in per_book.items()],
                "samples": [samples[step] for step in list(reports.values())[:sample_limit]],
            }
        )
    return edges


def _book_count(book: Book, total: int) -> dict:
    return {
        "book_id": book.id,
        "source_book_id": book.source_book_id,
        "title_original": book.title_original,
        "total": total,
    }


def _book_by_source_id(db: Session, source_book_id: str) -> Book:
    book = db.query(Book).filter(Book.source_book_id == source_book_id).one_or_none()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


def _reviewed_status(review: HadithSplitReview | None) -> str:
    return review_status_key(review)


def _split_review_rows(
    db: Session,
    source_book_id: str,
    status: str,
) -> list[tuple[Hadith, HadithSplitReview | None]]:
    book = _book_by_source_id(db, source_book_id)
    query = db.query(Hadith, HadithSplitReview).outerjoin(
        HadithSplitReview,
        HadithSplitReview.hadith_id == Hadith.id,
    )
    query = query.filter(Hadith.book_id == book.id)
    if status == "unreviewed":
        query = query.filter(
            (HadithSplitReview.id.is_(None))
            | (HadithSplitReview.review_status == "unreviewed")
        )
    elif status != "all":
        if status not in _SPLIT_REVIEW_STATUSES:
            raise HTTPException(status_code=400, detail="Unsupported review status")
        query = query.filter(HadithSplitReview.review_status == status)
    return query.order_by(Hadith.sequence_in_book).all()


def _visible_hadith_query(db: Session, book_id: int):
    return db.query(Hadith).filter(Hadith.book_id == book_id, *_visible_hadith_filters(db))


def _page_text_blocks_from_html(html: str | None) -> list[dict[str, str | None]] | None:
    if not html:
        return None

    soup = BeautifulSoup(html, "lxml")
    content_cell = soup.find("td", class_="book-page-show")
    if content_cell is None:
        return None

    blocks: list[dict[str, str | None]] = []
    for menu in content_cell.find_all("div", class_="sticky-menue"):
        menu.extract()

    candidates = [
        child
        for child in content_cell.children
        if isinstance(child, Tag) and child.name in {"p", "hr", "span"}
    ]
    if not candidates:
        candidates = content_cell.find_all(["p", "hr", "span"], recursive=True)

    for child in candidates:
        if child.name == "hr":
            blocks.append({"kind": "divider", "text": None})
            continue

        classes = set(child.get("class") or [])
        if child.name == "span" and "FootNote" not in classes:
            continue

        separator = "\n" if "FootNote" in classes else " "
        text = child.get_text(separator, strip=True)
        if not text:
            continue

        if "FootNote" in classes:
            blocks.append({"kind": "footnote", "text": text})
        elif any(class_name.startswith("Titr") for class_name in classes):
            blocks.append({"kind": "heading", "text": text})
        else:
            blocks.append({"kind": "paragraph", "text": text})

    return blocks or None


def _attach_text_blocks(page: Page) -> Page:
    page.text_blocks = _page_text_blocks_from_html(page.html_raw)
    return page


def _public_book_or_404(db: Session, book_id: int) -> Book:
    """Fetch a book that readers are allowed to see.

    Hiding a book from the catalogue listing is not enough: its id is a small
    integer, so the book page, its page index and its hadiths stay reachable
    by guessing. Unpublished books answer 404 like any other unknown id —
    the reader is told nothing about what the crawler happens to hold.
    """
    book = db.get(Book, book_id)
    if book is None or book.source_book_id in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


@router.get("/books", response_model=list[BookSummary])
def list_books(
    skip: int = 0,
    limit: int = 50,
    has_content: bool | None = None,
    db: Session = Depends(get_db),
) -> list[Book]:
    content_exists = _readable_content_exists()
    page_count = _readable_page_count()
    query = db.query(Book, content_exists.label("has_content"))
    if has_content is not None:
        query = query.filter(content_exists if has_content else ~content_exists)
    query = _apply_arabic_catalog_filters(query)
    rows = query.order_by(page_count.desc(), Book.id).offset(skip).limit(limit).all()

    books = []
    for book, has_content_value in rows:
        book.has_content = has_content_value
        books.append(book)
    _attach_collection_counts(db, books)
    return books


@router.get("/books/{book_id}", response_model=BookRead)
def get_book(book_id: int, db: Session = Depends(get_db)) -> Book:
    book = _public_book_or_404(db, book_id)
    book.has_content = (
        db.query(Page.id)
        .filter(Page.book_id == book.id, Page.page_number > 1, Page.text_raw.isnot(None))
        .first()
        is not None
    )
    _attach_collection_counts(db, [book])
    stats = _book_stats(db, book)
    book.resolved_node_count = stats.resolved_human_nodes
    book.total_human_node_count = stats.total_human_nodes
    return book


@router.get("/books/{book_id}/hadith-stats", response_model=BookHadithStatsRead)
def get_book_hadith_stats(book_id: int, db: Session = Depends(get_db)) -> BookHadithStatsRead:
    """What is segmented, chained and identified in one collection, and whom it quotes."""
    return _book_stats(db, _public_book_or_404(db, book_id))


@router.get("/books/{book_id}/page-index", response_model=list[PageIndexEntry])
def list_book_page_index(
    book_id: int,
    volume: int | None = None,
    db: Session = Depends(get_db),
) -> list[Page]:
    _public_book_or_404(db, book_id)

    query = db.query(Page).filter(Page.book_id == book_id)
    if volume is not None:
        query = query.filter(Page.volume_number == volume)
    return query.order_by(Page.volume_number, Page.page_number).all()


@router.get("/books/{book_id}/pages", response_model=list[PageRead])
def list_book_pages(
    book_id: int,
    volume: int | None = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> list[Page]:
    _public_book_or_404(db, book_id)

    query = db.query(Page).filter(Page.book_id == book_id)
    if volume is not None:
        query = query.filter(Page.volume_number == volume)
    return query.order_by(Page.volume_number, Page.page_number).offset(skip).limit(limit).all()


@router.get("/books/{book_id}/hadiths", response_model=list[HadithRead])
def list_book_hadiths(
    book_id: int,
    volume: int | None = None,
    page: int | None = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> list[Hadith] | list[HadithRead]:
    book = _public_book_or_404(db, book_id)
    staged = book.source_book_id in _STAGED_BOOK_IDS
    if staged:
        query = (
            db.query(StagedReport)
            .filter(StagedReport.source_book_id == book.source_book_id, *_visible_staged_filters(db))
            .order_by(*_STAGED_READING_ORDER)
        )
        in_volume, first, last = StagedReport.volume, StagedReport.start_page, StagedReport.end_page
    else:
        query = _visible_hadith_query(db, book_id).order_by(Hadith.sequence_in_book)
        in_volume, first, last = Hadith.volume_start, Hadith.page_start, Hadith.page_end
    if volume is not None:
        query = query.filter(in_volume == volume)
        if page is not None:
            query = query.filter(first <= page, last >= page)
    elif page is not None:
        query = query.filter(first == page)
    reports = query.offset(skip).limit(limit).all()
    return _staged_reads(db, book, reports) if staged else _hadith_reads(db, reports)


@router.get("/person-resolution-audit/summary", response_model=PersonResolutionAuditSummary)
def get_person_resolution_audit_summary(
    source_book_id: str = AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    db: Session = Depends(get_db),
) -> PersonResolutionAuditSummary:
    from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION

    book = db.query(Book).filter(Book.source_book_id == source_book_id).one_or_none()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    top_resolution = aliased(MentionResolution)
    status_expr = case(
        (top_resolution.id.is_(None), "missing_rank1"),
        else_=top_resolution.status,
    )
    base_filters = (Hadith.book_id == book.id, Hadith.review_status != _REJECTED_HADITH_STATUS)
    total_nodes = (
        db.query(func.count(ChainNode.id))
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .filter(*base_filters)
        .scalar()
        or 0
    )

    status_rows = (
        db.query(status_expr.label("status"), func.count(ChainNode.id))
        .select_from(ChainNode)
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .outerjoin(
            top_resolution,
            and_(
                top_resolution.chain_node_id == ChainNode.id,
                top_resolution.resolver_version == PERSON_RESOLVER_VERSION,
                top_resolution.rank == 1,
            ),
        )
        .filter(*base_filters)
        .group_by(status_expr)
        .order_by(status_expr)
        .all()
    )
    status_counts = [
        PersonResolutionStatusCount(status=status, total=count)
        for status, count in status_rows
    ]
    status_total_by_name = {row.status: row.total for row in status_counts}
    without_rank1 = status_total_by_name.get("missing_rank1", 0)
    with_rank1 = total_nodes - without_rank1
    open_nodes = without_rank1 + sum(
        status_total_by_name.get(status, 0) for status in _OPEN_PERSON_RESOLUTION_STATUSES
    )

    node_type_rows = (
        db.query(ChainNode.node_type, status_expr.label("status"), func.count(ChainNode.id))
        .select_from(ChainNode)
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .outerjoin(
            top_resolution,
            and_(
                top_resolution.chain_node_id == ChainNode.id,
                top_resolution.resolver_version == PERSON_RESOLVER_VERSION,
                top_resolution.rank == 1,
            ),
        )
        .filter(*base_filters)
        .group_by(ChainNode.node_type, status_expr)
        .order_by(ChainNode.node_type, status_expr)
        .all()
    )
    method_rows = (
        db.query(top_resolution.method, top_resolution.status, func.count(ChainNode.id))
        .select_from(ChainNode)
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .join(
            top_resolution,
            and_(
                top_resolution.chain_node_id == ChainNode.id,
                top_resolution.resolver_version == PERSON_RESOLVER_VERSION,
                top_resolution.rank == 1,
            ),
        )
        .filter(*base_filters)
        .group_by(top_resolution.method, top_resolution.status)
        .order_by(func.count(ChainNode.id).desc())
        .limit(40)
        .all()
    )

    return PersonResolutionAuditSummary(
        source_book_id=source_book_id,
        total_nodes=total_nodes,
        with_rank1_resolution=with_rank1,
        without_rank1_resolution=without_rank1,
        open_nodes=open_nodes,
        status_counts=status_counts,
        node_type_counts=[
            PersonResolutionNodeTypeCount(node_type=node_type, status=status, total=count)
            for node_type, status, count in node_type_rows
        ],
        method_counts=[
            PersonResolutionMethodCount(method=method, status=status, total=count)
            for method, status, count in method_rows
        ],
    )


@router.get("/person-resolution-audit/queue", response_model=PersonResolutionAuditPage)
def list_person_resolution_audit_queue(
    source_book_id: str = AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    status: str = "open",
    node_type: str | None = None,
    risk: str | None = None,
    machine_decision: str | None = None,
    q: str | None = None,
    admin_reviewed: bool = False,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> PersonResolutionAuditPage:
    from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION

    status = status.strip() if status else "open"
    if status not in _PERSON_AUDIT_STATUSES:
        raise HTTPException(status_code=400, detail="Unsupported person resolution status")
    risk = risk.strip() if risk else None
    if risk and risk not in _PERSON_AUDIT_RISKS:
        raise HTTPException(status_code=400, detail="Unsupported person resolution risk")
    machine_decision = machine_decision.strip() if machine_decision else None
    if machine_decision and machine_decision not in _PERSON_AUDIT_MACHINE_DECISIONS:
        raise HTTPException(status_code=400, detail="Unsupported machine decision filter")
    limit = max(1, min(limit, 200))
    skip = max(skip, 0)

    book = db.query(Book).filter(Book.source_book_id == source_book_id).one_or_none()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    top_resolution = aliased(MentionResolution)
    candidate_counts = None
    if risk in {"any", "many_candidates"}:
        candidate_counts = (
            db.query(
                MentionResolution.chain_node_id.label("node_id"),
                func.count(MentionResolution.id).label("candidate_count"),
            )
            .filter(MentionResolution.resolver_version == PERSON_RESOLVER_VERSION)
            .group_by(MentionResolution.chain_node_id)
            .subquery()
        )

    query = (
        db.query(ChainNode, Chain, Hadith, top_resolution)
        .select_from(ChainNode)
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .outerjoin(
            top_resolution,
            and_(
                top_resolution.chain_node_id == ChainNode.id,
                top_resolution.resolver_version == PERSON_RESOLVER_VERSION,
                top_resolution.rank == 1,
            ),
        )
        .filter(Hadith.book_id == book.id, Hadith.review_status != _REJECTED_HADITH_STATUS)
    )
    if candidate_counts is not None:
        query = query.outerjoin(candidate_counts, candidate_counts.c.node_id == ChainNode.id)

    if status == "open":
        query = query.filter(
            or_(
                top_resolution.id.is_(None),
                top_resolution.status.in_(tuple(_OPEN_PERSON_RESOLUTION_STATUSES)),
            )
        )
    elif status == "missing_rank1":
        query = query.filter(top_resolution.id.is_(None))
    elif status != "all":
        query = query.filter(top_resolution.status == status)
    if node_type:
        query = query.filter(ChainNode.node_type == node_type)
    if q:
        token_query = normalise_arabic_persian(q)
        query = query.filter(
            or_(ChainNode.raw_token.contains(q), ChainNode.token_normalised.contains(token_query))
        )
    if admin_reviewed:
        query = query.filter(
            exists().where(
                and_(
                    PersonResolutionDecision.chain_node_id == ChainNode.id,
                    PersonResolutionDecision.reviewer == _ADMIN_PERSON_REVIEWER,
                    PersonResolutionDecision.resolver_version == PERSON_RESOLVER_VERSION,
                )
            )
        )
    if machine_decision:
        query = query.filter(
            exists().where(
                and_(
                    PersonResolutionDecision.chain_node_id == ChainNode.id,
                    PersonResolutionDecision.reviewer == _MACHINE_PERSON_REVIEWER,
                    PersonResolutionDecision.resolver_version == PERSON_RESOLVER_VERSION,
                    PersonResolutionDecision.decision_type == machine_decision,
                )
            )
        )
    if risk:
        surface_derivation = func.json_extract(top_resolution.evidence_json, "$.surface.derivation")
        shared_count = cast(
            func.coalesce(func.json_extract(top_resolution.evidence_json, "$.surface.shared_count"), 0),
            Integer,
        )
        margin = cast(
            func.coalesce(func.json_extract(top_resolution.evidence_json, "$.margin"), 999999),
            Integer,
        )
        weak_surface = surface_derivation.in_(("first_name", "kunya"))
        shared_surface = shared_count >= 40
        low_margin = margin < 25
        phase_d_context = top_resolution.method.in_(
            (
                "collective_context",
                "compiler_prior_kulayni",
                "collective_roster_after_context",
            )
        )
        many_candidates = (
            func.coalesce(candidate_counts.c.candidate_count, 0) >= 6
            if candidate_counts is not None
            else False
        )
        if risk == "phase_d_context":
            query = query.filter(phase_d_context)
        elif risk == "weak_surface":
            query = query.filter(weak_surface)
        elif risk == "shared_surface":
            query = query.filter(shared_surface)
        elif risk == "low_margin":
            query = query.filter(low_margin)
        elif risk == "many_candidates":
            query = query.filter(many_candidates)
        elif risk == "any":
            query = query.filter(
                or_(
                    phase_d_context,
                    weak_surface,
                    shared_surface,
                    low_margin,
                    many_candidates,
                )
            )

    total = query.with_entities(func.count(ChainNode.id)).scalar() or 0
    rows = (
        query.order_by(Hadith.sequence_in_book, Chain.chain_number, ChainNode.position)
        .offset(skip)
        .limit(limit)
        .all()
    )
    node_ids = [node.id for node, _chain, _hadith, _top in rows]
    resolution_rows: dict[int, list[MentionResolution]] = {}
    if node_ids:
        for resolution in (
            db.query(MentionResolution)
            .filter(
                MentionResolution.chain_node_id.in_(node_ids),
                MentionResolution.resolver_version == PERSON_RESOLVER_VERSION,
            )
            .order_by(MentionResolution.chain_node_id, MentionResolution.rank)
            .all()
        ):
            resolution_rows.setdefault(resolution.chain_node_id, []).append(resolution)

    person_ids = {
        resolution.person_id
        for node_rows in resolution_rows.values()
        for resolution in node_rows
        if resolution.person_id is not None
    }
    admin_decisions_by_node: dict[int, PersonResolutionDecision] = {}
    if node_ids:
        for decision in (
            db.query(PersonResolutionDecision)
            .filter(
                PersonResolutionDecision.chain_node_id.in_(node_ids),
                PersonResolutionDecision.reviewer == _ADMIN_PERSON_REVIEWER,
                PersonResolutionDecision.resolver_version == PERSON_RESOLVER_VERSION,
            )
            .all()
        ):
            admin_decisions_by_node[decision.chain_node_id] = decision
            if decision.selected_person_id is not None:
                person_ids.add(decision.selected_person_id)
    person_refs = _person_refs(db, person_ids)
    items: list[PersonResolutionAuditItem] = []
    for node, chain, hadith, top in rows:
        node_resolution_rows = resolution_rows.get(node.id, [])
        node_resolution_rows.sort(key=lambda row: row.rank)
        top_row = top or (node_resolution_rows[0] if node_resolution_rows else None)
        effective_status = top_row.status if top_row else "missing_rank1"
        evidence_json = top_row.evidence_json if top_row else None
        candidates = [
            PersonResolutionAuditCandidate(
                rank=resolution.rank,
                status=resolution.status,
                method=resolution.method,
                person=person_refs.get(resolution.person_id),
                evidence_summary=resolution.evidence_summary,
                score=_score_from_evidence(resolution.evidence_json),
                winner_score=(
                    resolution.evidence_json.get("winner_score")
                    if isinstance(resolution.evidence_json, dict)
                    and isinstance(resolution.evidence_json.get("winner_score"), int)
                    else None
                ),
                margin_to_winner=(
                    resolution.evidence_json.get("margin_to_winner")
                    if isinstance(resolution.evidence_json, dict)
                    and isinstance(resolution.evidence_json.get("margin_to_winner"), int)
                    else None
                ),
            )
            for resolution in node_resolution_rows
        ]
        resolved_person = (
            person_refs.get(top_row.person_id)
            if top_row is not None and top_row.status in {"resolved", "latent", "via_collective"}
            else None
        )
        admin_decision = admin_decisions_by_node.get(node.id)
        items.append(
            PersonResolutionAuditItem(
                hadith_id=hadith.id,
                public_id=hadith.public_id,
                sequence_in_book=hadith.sequence_in_book,
                section_title=hadith.section_title,
                volume_start=hadith.volume_start,
                page_start=hadith.page_start,
                page_end=hadith.page_end,
                chain_id=chain.id,
                chain_number=chain.chain_number,
                node_id=node.id,
                position=node.position,
                raw_token=node.raw_token,
                token_normalised=node.token_normalised,
                node_type=node.node_type,
                relation_kind=node.relation_kind,
                status=effective_status,
                method=top_row.method if top_row else None,
                resolved_person=resolved_person,
                admin_decision=_admin_decision_read(admin_decision, person_refs),
                effective_resolution=_effective_resolution_read(
                    top_row=top_row,
                    resolved_person=resolved_person,
                    admin_decision=admin_decision,
                    person_refs=person_refs,
                ),
                primary_dalil=top_row.evidence_summary if top_row else None,
                candidates=candidates,
                candidate_count=len(candidates),
                top_score=_score_from_evidence(evidence_json),
                top_margin=_margin_from_evidence(evidence_json),
                risk_flags=_audit_risk_flags(
                    status=effective_status,
                    node_type=node.node_type,
                    method=top_row.method if top_row else None,
                    candidate_count=len(candidates),
                    evidence_json=evidence_json,
                    has_rank1=top_row is not None,
                ),
                isnad_excerpt=" ".join((hadith.isnad_raw or "").split())[:260] or None,
                matn_excerpt=" ".join((hadith.matn_raw or "").split())[:260],
            )
        )

    return PersonResolutionAuditPage(
        source_book_id=source_book_id,
        status=status,
        node_type=node_type,
        risk=risk,
        q=q,
        total=total,
        skip=skip,
        limit=limit,
        items=items,
    )


@router.get("/person-resolution-decisions/summary", response_model=PersonResolutionDecisionSummary)
def get_person_resolution_decision_summary(
    source_book_id: str = AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    reviewer: str = "codex-machine-v1",
    db: Session = Depends(get_db),
) -> PersonResolutionDecisionSummary:
    from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION

    book = db.query(Book).filter(Book.source_book_id == source_book_id).one_or_none()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    base = (
        db.query(PersonResolutionDecision)
        .join(ChainNode, ChainNode.id == PersonResolutionDecision.chain_node_id)
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .filter(
            Hadith.book_id == book.id,
            Hadith.review_status != _REJECTED_HADITH_STATUS,
            PersonResolutionDecision.reviewer == reviewer,
            PersonResolutionDecision.resolver_version == PERSON_RESOLVER_VERSION,
        )
    )
    total = base.with_entities(func.count(PersonResolutionDecision.id)).scalar() or 0
    decision_rows = (
        base.with_entities(PersonResolutionDecision.decision_type, func.count(PersonResolutionDecision.id))
        .group_by(PersonResolutionDecision.decision_type)
        .order_by(func.count(PersonResolutionDecision.id).desc())
        .all()
    )
    confidence_rows = (
        base.with_entities(PersonResolutionDecision.confidence_tier, func.count(PersonResolutionDecision.id))
        .group_by(PersonResolutionDecision.confidence_tier)
        .order_by(func.count(PersonResolutionDecision.id).desc())
        .all()
    )
    return PersonResolutionDecisionSummary(
        source_book_id=source_book_id,
        reviewer=reviewer,
        total_decisions=total,
        decision_counts=[
            PersonResolutionDecisionCount(key=decision_type, total=count)
            for decision_type, count in decision_rows
        ],
        confidence_counts=[
            PersonResolutionDecisionCount(key=confidence_tier, total=count)
            for confidence_tier, count in confidence_rows
        ],
    )


@router.get("/hadith-split-reviews/stats", response_model=HadithSplitReviewStats)
def get_hadith_split_review_stats(
    source_book_id: str = AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    db: Session = Depends(get_db),
) -> HadithSplitReviewStats:
    report = build_hadith_split_audit_report(
        db,
        source_book_id=source_book_id,
        include_chain_index=False,
    )
    return HadithSplitReviewStats(
        source_book_id=source_book_id,
        total_hadiths=report.total_hadiths,
        reviewed=report.reviewed,
        approved=report.approved,
        needs_review=report.needs_review,
        rejected=report.rejected,
        unreviewed=report.unreviewed,
        suspicious_unreviewed=report.suspicious_unreviewed,
    )


@router.get("/hadith-split-reviews/queue", response_model=list[HadithSplitReviewItem])
def list_hadith_split_review_queue(
    source_book_id: str = AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    status: str = "unreviewed",
    flag: str | None = None,
    suspicious_only: bool = True,
    skip: int = 0,
    limit: int = 25,
    db: Session = Depends(get_db),
) -> list[HadithSplitReviewItem]:
    limit = max(1, min(limit, 100))
    skip = max(skip, 0)

    items: list[HadithSplitReviewItem] = []
    matched = 0
    for hadith, review in _split_review_rows(db, source_book_id, status):
        flags = _split_suspicion_flags(hadith, review)
        if suspicious_only and not flags:
            continue
        if flag and flag not in flags:
            continue
        if matched < skip:
            matched += 1
            continue
        active_isnad, active_matn = _active_split(hadith, review)
        items.append(
            HadithSplitReviewItem(
                hadith=hadith,
                review=review,
                active_isnad_raw=active_isnad,
                active_matn_raw=active_matn,
                suspicion_flags=flags,
            )
        )
        if len(items) >= limit:
            break
    return items


@router.get("/hadith-split-reviews/audit", response_model=HadithSplitAudit)
def get_hadith_split_audit(
    source_book_id: str = AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    db: Session = Depends(get_db),
) -> HadithSplitAudit:
    report = build_hadith_split_audit_report(
        db,
        source_book_id=source_book_id,
        include_chain_index=False,
    )
    flags = [
        HadithSplitFlagCount(
            flag=bucket.flag,
            total=bucket.total,
            unreviewed=bucket.unreviewed,
            approved=bucket.approved,
            needs_review=bucket.needs_review,
            rejected=bucket.rejected,
            examples=bucket.examples[:5],
        )
        for bucket in report.flags
    ]
    return HadithSplitAudit(
        source_book_id=source_book_id,
        total_hadiths=report.total_hadiths,
        flagged_hadiths=report.flagged_hadiths,
        flags=flags,
    )


@router.get("/hadith-split-reviews/{public_id}", response_model=HadithSplitReviewItem)
def get_hadith_split_review(public_id: str, db: Session = Depends(get_db)) -> HadithSplitReviewItem:
    hadith = db.query(Hadith).filter(Hadith.public_id == public_id).one_or_none()
    if hadith is None:
        raise HTTPException(status_code=404, detail="Hadith not found")
    review = (
        db.query(HadithSplitReview)
        .filter(HadithSplitReview.hadith_id == hadith.id)
        .one_or_none()
    )
    return _review_item(hadith, review)


@router.put("/hadith-split-reviews/{public_id}", response_model=HadithSplitReviewItem)
def save_hadith_split_review(
    public_id: str,
    payload: HadithSplitReviewSave,
    _: None = Depends(require_admin_api_token),
    db: Session = Depends(get_db),
) -> HadithSplitReviewItem:
    if payload.review_status not in _SPLIT_REVIEW_STATUSES:
        raise HTTPException(status_code=400, detail="Unsupported review status")

    hadith = db.query(Hadith).filter(Hadith.public_id == public_id).one_or_none()
    if hadith is None:
        raise HTTPException(status_code=404, detail="Hadith not found")

    review = (
        db.query(HadithSplitReview)
        .filter(HadithSplitReview.hadith_id == hadith.id)
        .one_or_none()
    )
    if review is None:
        review = HadithSplitReview(hadith_id=hadith.id)
        db.add(review)

    review.approved_isnad_raw = payload.approved_isnad_raw
    review.approved_matn_raw = payload.approved_matn_raw
    review.review_status = payload.review_status
    review.reviewer = payload.reviewer
    review.notes = payload.notes
    if payload.review_status == "approved":
        hadith.isnad_raw = payload.approved_isnad_raw
        hadith.isnad_normalised = (
            normalise_arabic_persian(payload.approved_isnad_raw)
            if payload.approved_isnad_raw
            else None
        )
        hadith.matn_raw = payload.approved_matn_raw
        hadith.matn_normalised = normalise_arabic_persian(payload.approved_matn_raw)
    db.commit()
    db.refresh(review)
    return _review_item(hadith, review)


def _chapter_runs(db: Session, book: Book) -> list[ChapterSummary]:
    """Group the book's hadiths into contiguous section-title runs.

    A hadith with section_title=None continues the current chapter (section
    titles are only recorded on the page where the heading appears).
    """
    if book.source_book_id in _STAGED_BOOK_IDS:
        return _cached(db, f"chapters:{book.id}", lambda: _staged_chapter_runs(db, book))
    rows = (
        db.query(
            Hadith.sequence_in_book,
            Hadith.section_title,
            Hadith.volume_start,
            Hadith.page_start,
        )
        .filter(Hadith.book_id == book.id, *_visible_hadith_filters(db))
        .order_by(Hadith.sequence_in_book)
        .all()
    )
    runs: list[ChapterSummary] = []
    for sequence, title, volume, page_start in rows:
        if not runs or (title is not None and title != runs[-1].title):
            runs.append(_new_run(len(runs) + 1, title, volume, page_start, sequence))
        else:
            runs[-1].end_sequence = sequence
            runs[-1].hadith_count += 1
    return runs


def _new_run(
    index: int, title: str | None, volume: int | None, page_start: int, sequence: int
) -> ChapterSummary:
    return ChapterSummary(
        index=index,
        title=title,
        volume=volume,
        page_start=page_start,
        hadith_count=1,
        start_sequence=sequence,
        end_sequence=sequence,
    )


def _staged_chapter_runs(db: Session, book: Book) -> list[ChapterSummary]:
    """Runs under one printed heading and volume, cut into parts a page can hold.

    A run without a heading of its own, or cut into parts, is named by its volume and
    pages: those are printed facts, where a made-up title would not be.
    """
    positions = _staged_positions(db, book.source_book_id)
    runs: list[ChapterSummary] = []
    headings: list[str | None] = []
    last_pages: list[int] = []
    for report_id, volume, page_start, page_end, metadata in (
        db.query(
            StagedReport.id, StagedReport.volume, StagedReport.start_page,
            StagedReport.end_page, StagedReport.metadata_json,
        )
        .filter(
            StagedReport.source_book_id == book.source_book_id, *_visible_staged_filters(db)
        )
        .order_by(*_STAGED_READING_ORDER)
    ):
        heading, sequence = _heading_text(metadata), positions[report_id][0]
        same_volume = bool(runs) and runs[-1].volume == volume
        if same_volume and heading is None:
            heading = headings[-1]
        if (
            same_volume
            and heading == headings[-1]
            and runs[-1].hadith_count < _CHAPTER_PART_SIZE
        ):
            runs[-1].end_sequence = sequence
            runs[-1].hadith_count += 1
            last_pages[-1] = max(last_pages[-1], page_end)
        else:
            runs.append(_new_run(len(runs) + 1, None, volume, page_start, sequence))
            headings.append(heading)
            last_pages.append(page_end)
    many_volumes = len({run.volume for run in runs}) > 1
    for at, (run, heading) in enumerate(zip(runs, headings, strict=True)):
        neighbours = [
            headings[other]
            for other in (at - 1, at + 1)
            if 0 <= other < len(runs) and runs[other].volume == run.volume
        ]
        label = [heading] if heading else [f"المجلد {run.volume}"] if many_volumes else []
        if heading is None or heading in neighbours:
            first, last = run.page_start, last_pages[at]
            label.append(f"ص {first}" if first == last else f"ص {first}–{last}")
        run.title = " · ".join(label)
    return runs


def _run_or_404(runs: list[ChapterSummary], number: int) -> ChapterSummary:
    if not 1 <= number <= len(runs):
        raise HTTPException(status_code=404, detail="Chapter not found")
    return runs[number - 1]


@router.get("/books/{book_id}/chapters", response_model=list[ChapterSummary])
def list_book_chapters(book_id: int, db: Session = Depends(get_db)) -> list[ChapterSummary]:
    return _chapter_runs(db, _public_book_or_404(db, book_id))


@router.get("/books/{book_id}/chapters/{chapter_index}/hadiths", response_model=list[HadithRead])
def list_chapter_hadiths(
    book_id: int,
    chapter_index: int,
    db: Session = Depends(get_db),
) -> list[Hadith] | list[HadithRead]:
    book = _public_book_or_404(db, book_id)
    return _reports_in_run(db, book, _run_or_404(_chapter_runs(db, book), chapter_index))


def _kitab_order_key(volume: int, kitab_id: str) -> tuple[int, int, str]:
    """Sort kitabs by volume, then numerically by their Thaqalayn category id."""
    try:
        return (volume, int(kitab_id), kitab_id)
    except (TypeError, ValueError):
        return (volume, 1 << 30, kitab_id)


def _volume_chapter_runs(db: Session, book: Book) -> dict[int, list[ChapterSummary]]:
    """Chapter runs grouped by volume, for books without Thaqalayn maps."""
    by_vol: dict[int, list[ChapterSummary]] = {}
    for run in _chapter_runs(db, book):
        by_vol.setdefault(run.volume or 1, []).append(run)
    return by_vol


@router.get("/books/{book_id}/kitabs", response_model=list[KitabSummary])
def list_book_kitabs(book_id: int, db: Session = Depends(get_db)) -> list[KitabSummary]:
    """Kitab (book-section) index — Thaqalayn structure when available,
    otherwise volumes with their chapter titles."""
    book = _public_book_or_404(db, book_id)
    rows = (
        db.query(
            ThaqalaynStructureMap.volume,
            ThaqalaynStructureMap.kitab_id,
            ThaqalaynStructureMap.kitab_name_en,
            ThaqalaynStructureMap.chapter_id,
        )
        .join(Hadith, Hadith.id == ThaqalaynStructureMap.hadith_id)
        .filter(
            Hadith.book_id == book_id,
            ThaqalaynStructureMap.source.in_(("thaqalayn-website", "thaqalayn-api")),
        )
        .all()
    )
    if rows:
        agg: dict[tuple[int, str], dict] = {}
        for volume, kitab_id, kitab_name_en, chapter_id in rows:
            key = (volume, kitab_id)
            entry = agg.setdefault(
                key,
                {
                    "volume": volume,
                    "kitab_id": kitab_id,
                    "name_en": kitab_name_en,
                    "chapters": set(),
                    "hadith_count": 0,
                },
            )
            entry["chapters"].add(chapter_id)
            entry["hadith_count"] += 1
        result = [
            KitabSummary(
                kitab_id=e["kitab_id"],
                name_en=e["name_en"],
                volume=e["volume"],
                chapter_count=len(e["chapters"]),
                hadith_count=e["hadith_count"],
                first_chapter_id=min(e["chapters"]),
            )
            for e in agg.values()
        ]
        result.sort(key=lambda k: _kitab_order_key(k.volume, k.kitab_id))
        return result

    by_vol = _volume_chapter_runs(db, book)
    return [
        KitabSummary(
            kitab_id=str(vol),
            name_en=f"Volume {vol}",
            volume=vol,
            chapter_count=len(chapters),
            hadith_count=sum(c.hadith_count for c in chapters),
            first_chapter_id=1,
        )
        for vol, chapters in sorted(by_vol.items())
    ]


@router.get(
    "/books/{book_id}/kitabs/{kitab_id}/chapters",
    response_model=list[ThaqalaynChapterSummary],
)
def list_kitab_chapters(
    book_id: int,
    kitab_id: str,
    volume: int | None = None,
    db: Session = Depends(get_db),
) -> list[ThaqalaynChapterSummary]:
    """Chapters of one kitab.

    `volume` is required to be unambiguous: kitab ids restart every printed
    volume (vol 3 kitab "1" is Taharat, vol 4 kitab "1" is Zakat). Without it,
    every volume's kitab "1" is merged into one bogus chapter list whose names
    come from whichever volume happened to be aggregated first. Kept optional so
    older links and genuinely book-unique kitab ids (e.g. "v1-k1") still work.
    """
    book = _public_book_or_404(db, book_id)
    query = (
        db.query(
            ThaqalaynStructureMap.chapter_id,
            ThaqalaynStructureMap.chapter_name_en,
            ThaqalaynStructureMap.number_in_chapter,
        )
        .join(Hadith, Hadith.id == ThaqalaynStructureMap.hadith_id)
        .filter(
            Hadith.book_id == book_id,
            ThaqalaynStructureMap.source.in_(("thaqalayn-website", "thaqalayn-api")),
            ThaqalaynStructureMap.kitab_id == kitab_id,
        )
    )
    if volume is not None:
        query = query.filter(ThaqalaynStructureMap.volume == volume)
    rows = query.all()
    if rows:
        agg: dict[int, dict] = {}
        for chapter_id, chapter_name_en, number_in_chapter in rows:
            entry = agg.setdefault(
                chapter_id,
                {"chapter_id": chapter_id, "name_en": chapter_name_en, "count": 0, "nums": []},
            )
            entry["count"] += 1
            if number_in_chapter is not None:
                entry["nums"].append(number_in_chapter)
        result = [
            ThaqalaynChapterSummary(
                chapter_id=e["chapter_id"],
                name_en=e["name_en"],
                hadith_count=e["count"],
                number_min=min(e["nums"]) if e["nums"] else None,
                number_max=max(e["nums"]) if e["nums"] else None,
            )
            for e in agg.values()
        ]
        result.sort(key=lambda c: c.chapter_id)
        return result

    vol = volume or int(kitab_id)
    vol_chapters = _volume_chapter_runs(db, book).get(vol, [])
    if not vol_chapters:
        raise HTTPException(status_code=404, detail="Kitab not found")
    return [
        ThaqalaynChapterSummary(
            chapter_id=i + 1,
            name_en=run.title or f"Chapter {i + 1}",
            hadith_count=run.hadith_count,
        )
        for i, run in enumerate(vol_chapters)
    ]


@router.get(
    "/books/{book_id}/kitabs/{kitab_id}/chapters/{chapter_id}/hadiths",
    response_model=list[HadithRead],
)
def list_kitab_chapter_hadiths(
    book_id: int,
    kitab_id: str,
    chapter_id: int,
    volume: int | None = None,
    db: Session = Depends(get_db),
) -> list[Hadith] | list[HadithRead]:
    """Hadiths of one chapter. See `list_kitab_chapters` for why `volume`
    matters — without it this returns hadiths from several unrelated kitabs
    that merely share a kitab number across printed volumes."""
    book = _public_book_or_404(db, book_id)
    maps_query = (
        db.query(ThaqalaynStructureMap.hadith_id, ThaqalaynStructureMap.number_in_chapter)
        .join(Hadith, Hadith.id == ThaqalaynStructureMap.hadith_id)
        .filter(
            Hadith.book_id == book_id,
            ThaqalaynStructureMap.source.in_(("thaqalayn-website", "thaqalayn-api")),
            ThaqalaynStructureMap.kitab_id == kitab_id,
            ThaqalaynStructureMap.chapter_id == chapter_id,
        )
    )
    if volume is not None:
        maps_query = maps_query.filter(ThaqalaynStructureMap.volume == volume)
    maps = maps_query.all()
    if maps:
        order = {
            hid: (num if num is not None else 1 << 30, i)
            for i, (hid, num) in enumerate(maps)
        }
        hadiths = (
            _visible_hadith_query(db, book_id)
            .filter(Hadith.id.in_(list(order)))
            .all()
        )
        hadiths.sort(key=lambda h: order.get(h.id, (1 << 30, 0)))
        return _hadith_reads(db, hadiths)

    vol = volume or int(kitab_id)
    vol_chapters = _volume_chapter_runs(db, book).get(vol, [])
    return _reports_in_run(db, book, _run_or_404(vol_chapters, chapter_id))


@router.get("/hadiths/{public_id}", response_model=HadithRead)
def get_hadith(public_id: str, db: Session = Depends(get_db)) -> Hadith | HadithRead:
    return _report_read(db, public_id)


@router.get("/hadiths/{public_id}/lineage", response_model=HadithLineageRead)
def get_hadith_lineage(public_id: str, db: Session = Depends(get_db)) -> HadithLineageRead:
    """Every report this one quotes, is quoted by, or runs parallel to."""
    report = _report_read(db, public_id)
    peers = _lineage_peers(db, [report.public_id]).get(report.public_id, {})
    quoted_from, quoted_in = peers.get("quotes_source", []), peers.get("quoted_by", [])
    parallels, repeats = peers.get("parallel_primary", []), peers.get("internal_repeat", [])
    return HadithLineageRead(
        public_id=report.public_id,
        is_derivative_compendium=report.is_derivative_compendium,
        declared_sources=report.declared_sources,
        quoted_from=quoted_from,
        quoted_in=quoted_in,
        parallel_primary=parallels,
        internal_repeats=repeats,
        quoted_from_total=len(quoted_from),
        quoted_in_total=len(quoted_in),
        parallel_primary_total=len(parallels),
        internal_repeats_total=len(repeats),
    )


@router.get("/hadiths/{public_id}/commentaries", response_model=list[HadithCommentaryRead])
def get_hadith_commentaries(
    public_id: str, db: Session = Depends(get_db)
) -> list[HadithCommentaryRead]:
    """Full source text for reader disclosures, loaded only when opened."""
    hadith = _report_or_404(db, public_id)
    if isinstance(hadith, StagedReport):  # commentaries are aligned to the five core books
        return []
    rows = (
        db.query(HadithCommentary)
        .filter(
            HadithCommentary.hadith_id == hadith.id,
            HadithCommentary.match_status == "matched",
        )
        .order_by(HadithCommentary.source_key, HadithCommentary.source_sequence)
        .all()
    )
    result: list[HadithCommentaryRead] = []
    for row in rows:
        result.append(
            HadithCommentaryRead(
                **_commentary_summary(row).model_dump(),
                source_label=row.source_label,
                commentary_raw=row.commentary_raw,
            )
        )
    return result


@router.get("/hadiths/{public_id}/chains", response_model=HadithChainsRead)
def get_hadith_chains(public_id: str, db: Session = Depends(get_db)) -> HadithChainsRead:
    report = _report_or_404(db, public_id)
    if isinstance(report, StagedReport):
        uid, source_book_id = format_staged_uid(report.id), report.source_book_id
        chains = _staged_chain_items(db, report)
    else:
        uid, source_book_id = report.public_id, db.get(Book, report.book_id).source_book_id
        chains = _hadith_chain_items(db, report)
    by_number = {chain["chain_number"]: chain for chain in chains}
    about_report: list[ContextAssertionRead] = []
    for chain_number, assertion in _context_assertions(db, uid):
        if chain_number in by_number:
            by_number[chain_number].setdefault("context_assertions", []).append(assertion)
        else:
            about_report.append(assertion)
    return HadithChainsRead(
        hadith_id=report.id,
        public_id=uid,
        chains=chains,
        report_context_assertions=about_report,
        declared_sources=extract_cited_sources(report.isnad_raw, report.matn_raw, source_book_id),
        is_derivative_compendium=is_derivative_compendium_book(source_book_id),
    )


@router.get("/narrators", response_model=NarratorDirectoryPage)
def list_narrators(
    query: str | None = None,
    limit: int = 40,
    offset: int = 0,
    sort: str = "charted",
    db: Session = Depends(get_db),
) -> NarratorDirectoryPage:
    """The searchable directory of every Mu'jam narrator — the "everyone exists"
    index. Findability does not depend on edges: a narrator with no charted
    transmissions still returns (charted_hadith_count=0) and opens a real bio.

    `query` matches the canonical name OR any alias (Arabic-normalised).
    `sort=charted` surfaces the most-charted narrators first; `sort=name` is
    alphabetical.
    """
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    columns = (
        Narrator.id,
        Narrator.canonical_name_ar,
        Narrator.kunya,
        Narrator.laqab,
        Narrator.nisba,
        Narrator.generation_layer,
    )
    stmt = select(*columns)
    q_norm = normalise_arabic_persian(query).strip() if query else ""
    if q_norm:
        like = f"%{q_norm}%"
        alias_ids = select(NarratorAlias.narrator_id).where(
            NarratorAlias.alias_normalised.like(like)
        )
        stmt = stmt.where(
            or_(Narrator.canonical_name_norm.like(like), Narrator.id.in_(alias_ids))
        )
    rows = db.execute(stmt).all()

    charted = _narrator_charted_counts(db, list(POLISHED_TRANSMISSION_BOOK_IDS))
    if sort == "name":
        rows.sort(key=lambda r: r.canonical_name_ar or "")
    else:
        rows.sort(key=lambda r: (-charted.get(r.id, 0), r.canonical_name_ar or ""))

    total = len(rows)
    page = rows[offset : offset + limit]
    entries = [
        NarratorDirectoryEntry(
            narrator_id=r.id,
            canonical_name_ar=r.canonical_name_ar,
            kunya=r.kunya,
            laqab=r.laqab,
            nisba=r.nisba,
            generation=r.generation_layer,
            reliability=None,  # filled by the Phase 2 reliability layer
            charted_hadith_count=charted.get(r.id, 0),
        )
        for r in page
    ]
    return NarratorDirectoryPage(
        query=query, total=total, limit=limit, offset=offset, entries=entries
    )


def _profile_aliases(db: Session, profile: _Profile) -> list[dict]:
    """The recorded names of a Mu'jam narrator, or the forms a person's own name can take."""
    if profile.narrator is not None:
        return [
            {
                "id": alias.id,
                "alias_raw": alias.alias_raw,
                "alias_type": alias.alias_type,
                "source_note": alias.source_note,
                "confidence": alias.confidence,
            }
            for alias in db.query(NarratorAlias)
            .filter(NarratorAlias.narrator_id == profile.narrator.id)
            .order_by(NarratorAlias.alias_type, NarratorAlias.alias_raw)
        ]
    return [
        {
            "id": form.id,
            "alias_raw": form.form_raw,
            "alias_type": form.derivation,
            "source_note": (
                f"Shared by {form.shared_count} people" if form.shared_count > 1 else None
            ),
            "confidence": 100 if form.shared_count <= 1 else 50,
        }
        for form in db.query(PersonSurfaceForm)
        .filter(PersonSurfaceForm.person_id == profile.person.id)
        .order_by(PersonSurfaceForm.shared_count, PersonSurfaceForm.id)
    ]


@router.get("/narrators/{raw_id}", response_model=NarratorDetailRead)
def get_narrator(raw_id: str, db: Session = Depends(get_db)) -> NarratorDetailRead:
    """One man's profile, by Mu'jam narrator id (`1234`) or person id (`p-11938`)."""
    profile = _profile_or_404(db, raw_id)
    narrator, person = profile.narrator, profile.person
    about_him = [
        RijalEntry.id.in_(
            select(PersonEntryLink.entry_id).where(
                PersonEntryLink.person_id == person.id,
                PersonEntryLink.link_type.endswith("_subject"),
            )
        ),
        RijalEntry.id == person.primary_entry_id,
    ] if person is not None else []
    if narrator is not None:
        about_him.append(RijalEntry.narrator_id == narrator.id)
    entries = (
        db.query(RijalEntry)
        .options(selectinload(RijalEntry.book))
        .filter(or_(*about_him))
        .join(Book, Book.id == RijalEntry.book_id)
        .order_by(Book.title_original, RijalEntry.entry_number)
        .all()
    )
    entry_ids = [entry.id for entry in entries]

    def evidence(model):
        """Notes filed under the narrator, or under an entry about him that names no narrator."""
        return or_(
            and_(model.narrator_id.isnot(None), model.narrator_id == (narrator.id if narrator else None)),
            and_(model.narrator_id.is_(None), model.entry_id.in_(entry_ids)),
        )

    statements = (
        db.query(RijalStatement)
        .filter(evidence(RijalStatement))
        .order_by(RijalStatement.source_name, RijalStatement.id)
        .limit(100)
        .all()
    )
    occurrences_total = (
        db.query(func.count(RijalOccurrence.id)).filter(evidence(RijalOccurrence)).scalar() or 0
    )
    occurrences = (
        db.query(RijalOccurrence)
        .filter(evidence(RijalOccurrence))
        .order_by(RijalOccurrence.direction, RijalOccurrence.related_name_raw)
        .limit(40)
        .all()
    )
    books = _appearance_books(db, profile)
    appearances_total = sum(entry.total for entry in books)
    primary_total = sum(entry.primary_total for entry in books)
    summary = _profile_summary(profile)
    if narrator is None and summary.generation_layer is None:
        generation = db.query(PersonGeneration).filter_by(person_id=person.id).one_or_none()
        if generation is not None and generation.method in _ANCHORED_GEN_METHODS:
            summary.generation_layer = generation.gen_point

    return NarratorDetailRead(
        **summary.model_dump(),
        person_id=person.id if person is not None else None,
        person_kind=person.kind if person is not None else None,
        person_origin=person.origin if person is not None else None,
        primary_appearances_total=primary_total,
        secondary_appearances_total=appearances_total - primary_total,
        aliases=_profile_aliases(db, profile),
        rijal_entries=[
            {
                "id": entry.id,
                "source_title": entry.book.title_original,
                "content_status": (
                    "metadata_only"
                    if "metadata_only" in set((entry.flags or "").split(","))
                    else "full_text"
                ),
                "entry_kind": entry.entry_kind,
                "entry_number": entry.entry_number,
                "title_raw": entry.title_raw,
                "volume_start": entry.volume_start,
                "page_start": entry.page_start,
                "volume_end": entry.volume_end,
                "page_end": entry.page_end,
                "text_raw": (
                    entry.text_raw
                    if len(entry.text_raw) <= 6000
                    else entry.text_raw[:6000]
                    + "\n\n[Entry preview truncated in the API response. Open the source link for the complete text.]"
                ),
                "source_url": entry.source_url,
                "review_status": entry.review_status,
            }
            for entry in entries
        ],
        statements=[
            {
                "id": statement.id,
                "source_name": statement.source_name,
                "statement_type": statement.statement_type,
                "quote_raw": statement.quote_raw,
                "evidence_text_raw": statement.evidence_text_raw,
                "confidence": statement.confidence,
            }
            for statement in statements
        ],
        occurrences=[
            {
                "id": occurrence.id,
                "direction": occurrence.direction,
                "related_name_raw": occurrence.related_name_raw,
                "source_ref_raw": occurrence.source_ref_raw,
                "evidence_text_raw": occurrence.evidence_text_raw,
                "confidence": occurrence.confidence,
            }
            for occurrence in occurrences
        ],
        occurrences_total=occurrences_total,
        appearance_counts=[_book_count(entry.book, entry.total) for entry in books],
        appearances=_narrator_hadith_appearances(db, profile, books, limit=15),
        appearances_total=appearances_total,
    )


@router.get("/narrators/{raw_id}/transmission-edges", response_model=NarratorTransmissionEdgesRead)
def list_narrator_transmission_edges(
    raw_id: str,
    source_book_id: str | None = None,
    limit: int = 50,
    sample_limit: int = 5,
    db: Session = Depends(get_db),
) -> NarratorTransmissionEdgesRead:
    profile = _profile_or_404(db, raw_id)
    return NarratorTransmissionEdgesRead(
        narrator_id=profile.id,
        source_book_id=source_book_id,
        **_narrator_transmission_edges(
            db,
            profile,
            source_book_id=source_book_id,
            limit=max(1, min(limit, 100)),
            sample_limit=max(1, min(sample_limit, 10)),
        ),
    )


@router.get("/narrators/{raw_id}/hadith-appearances", response_model=NarratorHadithAppearancePage)
def list_narrator_hadith_appearances(
    raw_id: str,
    source_book_id: str | None = None,
    skip: int = 0,
    limit: int = 120,
    db: Session = Depends(get_db),
) -> NarratorHadithAppearancePage:
    profile = _profile_or_404(db, raw_id)
    skip = max(skip, 0)
    limit = max(1, min(limit, 500))
    books = [
        entry
        for entry in _appearance_books(db, profile)
        if source_book_id is None or entry.book.source_book_id == source_book_id
    ]
    return NarratorHadithAppearancePage(
        narrator_id=profile.id,
        total=sum(entry.total for entry in books),
        skip=skip,
        limit=limit,
        source_book_id=source_book_id,
        appearances=_narrator_hadith_appearances(db, profile, books, skip=skip, limit=limit),
    )


# ---- Transmission-graph pair aggregation: shared, decision-aware, TTL-cached ----

_TRANSMISSION_GRAPH_TTL_SECONDS = 3600.0

# Generation methods backed by a real anchor (a fixed Imam layer or a documented
# companionship statement). Everything else — notably plain "propagated" — is an
# inference from neighbouring edges, and on unanchored narrators it is often
# badly wrong. Mirrors rijal.eval_resolution.RELIABLE_GEN_METHODS.
_ANCHORED_GEN_METHODS = frozenset({"imam_fixed", "ashab_anchor", "anchor_and_propagated"})


@dataclasses.dataclass
class _TransmissionPairs:
    """Cluster-rooted edge/node aggregation for one book, pre-pruning.

    Reused by the graph endpoint (all min_count/max_nodes/quality combos apply
    on top of this cached stage) and the edge-evidence endpoint (which needs the
    identical rooting to match a requested edge back to its hadiths).
    """

    edge_hadiths: dict[tuple[int, int], set[int]]
    node_hadiths: dict[int, set[int]]
    clusters: dict[int, set[int]]
    root_of: dict[int, int]
    decisions_applied: int
    computed_at: "dt.datetime"
    # Confidence tags (populated when include_uncertain surfaces best-guesses):
    # a cluster root is confident if any of its mentions is confident; an edge is
    # confident if it has at least one both-confident instance. Empty == all
    # confident (the default confident-only aggregation).
    edge_confident: set[tuple[int, int]] = dataclasses.field(default_factory=set)
    node_confident: dict[int, bool] = dataclasses.field(default_factory=dict)


# key: (source_book_id, resolver_version, include_uncertain, decisions_fingerprint)
_transmission_pairs_cache: dict[
    tuple[str, str, bool, tuple[int, str]], tuple[float, _TransmissionPairs]
] = {}


def clear_transmission_graph_cache() -> None:
    """Drop the cached pair aggregations (tests + after data mutations)."""
    _transmission_pairs_cache.clear()
    _narrator_charted_cache.clear()


def _admin_decisions_fingerprint(db: Session, resolver_version: str) -> tuple[int, str]:
    """(count, max updated_at) of admin decisions — folded into the cache key so
    a review promotion invalidates the graph immediately, not after the TTL."""
    row = db.execute(
        select(
            func.count(PersonResolutionDecision.id),
            func.max(PersonResolutionDecision.updated_at),
        ).where(
            PersonResolutionDecision.reviewer == _ADMIN_PERSON_REVIEWER,
            PersonResolutionDecision.resolver_version == resolver_version,
        )
    ).one()
    return int(row[0] or 0), str(row[1] or "")


def _compute_transmission_pairs(
    db: Session,
    source_book_id: str,
    resolver_version: str,
    include_uncertain: bool = False,
) -> _TransmissionPairs:
    from eshia_research.rijal.effective_resolution import (
        adjacent_pairs,
        load_graph_nodes,
    )
    from eshia_research.rijal.identity_links import same_person_clusters

    nodes = load_graph_nodes(
        db, source_book_id, resolver_version, include_uncertain=include_uncertain
    )
    decisions_applied = sum(1 for n in nodes if n.source == "admin")

    person_ids = {n.person_id for n in nodes}
    clusters = same_person_clusters(db, person_ids)
    root_of = {pid: min(members) for pid, members in clusters.items()}

    # A cluster root counts as confident if ANY of its mentions is confident.
    node_confident: dict[int, bool] = {}
    for n in nodes:
        root = root_of.get(n.person_id, n.person_id)
        if n.confident:
            node_confident[root] = True
        else:
            node_confident.setdefault(root, False)

    edge_hadiths: dict[tuple[int, int], set[int]] = {}
    node_hadiths: dict[int, set[int]] = {}
    edge_confident: set[tuple[int, int]] = set()
    for student, teacher in adjacent_pairs(nodes):
        s_root = root_of.get(student.person_id, student.person_id)
        t_root = root_of.get(teacher.person_id, teacher.person_id)
        if s_root == t_root:
            # An override can collapse a real edge into a self-loop — drop it.
            continue
        edge_hadiths.setdefault((s_root, t_root), set()).add(student.hadith_id)
        node_hadiths.setdefault(s_root, set()).add(student.hadith_id)
        node_hadiths.setdefault(t_root, set()).add(student.hadith_id)
        if student.confident and teacher.confident:
            edge_confident.add((s_root, t_root))

    return _TransmissionPairs(
        edge_hadiths=edge_hadiths,
        node_hadiths=node_hadiths,
        clusters=clusters,
        root_of=root_of,
        decisions_applied=decisions_applied,
        computed_at=dt.datetime.now(dt.timezone.utc),
        edge_confident=edge_confident,
        node_confident=node_confident,
    )


def _get_transmission_pairs(
    db: Session, source_book_id: str, include_uncertain: bool = False
) -> _TransmissionPairs:
    from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION

    fingerprint = _admin_decisions_fingerprint(db, PERSON_RESOLVER_VERSION)
    key = (source_book_id, PERSON_RESOLVER_VERSION, include_uncertain, fingerprint)
    now = time.monotonic()
    hit = _transmission_pairs_cache.get(key)
    if hit is not None and hit[0] > now:
        return hit[1]
    pairs = _compute_transmission_pairs(
        db, source_book_id, PERSON_RESOLVER_VERSION, include_uncertain=include_uncertain
    )
    _transmission_pairs_cache[key] = (now + _TRANSMISSION_GRAPH_TTL_SECONDS, pairs)
    return pairs


def _resolve_book_set(source_book_id: str, books: str | None) -> list[str]:
    """Requested books -> only the polished (charted) ones, deduped in order.

    This is the book-set seam: adding a book to POLISHED_TRANSMISSION_BOOK_IDS is
    the only change needed to let it be charted. A request for an unpolished book
    is silently dropped (never half-drawn); an empty result falls back to Al-Kafi.
    """
    requested = (
        [b.strip() for b in books.split(",") if b.strip()]
        if books
        else [source_book_id]
    )
    polished = [b for b in dict.fromkeys(requested) if b in POLISHED_TRANSMISSION_BOOK_IDS]
    return polished or [AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID]


def _merged_transmission_pairs(
    db: Session, book_ids: list[str], include_uncertain: bool = False
) -> tuple[_TransmissionPairs, dict[int, dict[str, int]]]:
    """Union the per-book cached aggregations into one graph + a per-node
    {book: distinct-hadith count} footprint. Cluster roots are globally
    consistent (`same_person_clusters` is a global union-find), so a plain union
    is correct across books — a narrator in two books collapses to one node.
    """
    per_book = [(b, _get_transmission_pairs(db, b, include_uncertain)) for b in book_ids]
    if len(per_book) == 1:
        book_id, pairs = per_book[0]
        node_books = {root: {book_id: len(h)} for root, h in pairs.node_hadiths.items()}
        return pairs, node_books

    edge_hadiths: dict[tuple[int, int], set[int]] = {}
    node_hadiths: dict[int, set[int]] = {}
    node_books: dict[int, dict[str, int]] = {}
    clusters: dict[int, set[int]] = {}
    root_of: dict[int, int] = {}
    edge_confident: set[tuple[int, int]] = set()
    node_confident: dict[int, bool] = {}
    decisions_applied = 0
    computed_ats: list[dt.datetime] = []
    for book_id, pairs in per_book:
        for pair, h in pairs.edge_hadiths.items():
            edge_hadiths.setdefault(pair, set()).update(h)
        for root, h in pairs.node_hadiths.items():
            node_hadiths.setdefault(root, set()).update(h)
            node_books.setdefault(root, {})[book_id] = len(h)
        edge_confident |= pairs.edge_confident
        for root, conf in pairs.node_confident.items():
            node_confident[root] = node_confident.get(root, False) or conf
        clusters.update(pairs.clusters)
        root_of.update(pairs.root_of)
        decisions_applied += pairs.decisions_applied
        computed_ats.append(pairs.computed_at)
    merged = _TransmissionPairs(
        edge_hadiths=edge_hadiths,
        node_hadiths=node_hadiths,
        clusters=clusters,
        root_of=root_of,
        decisions_applied=decisions_applied,
        computed_at=min(computed_ats) if computed_ats else dt.datetime.now(dt.timezone.utc),
        edge_confident=edge_confident,
        node_confident=node_confident,
    )
    return merged, node_books


# narrator_id -> distinct charted hadiths, keyed by book set. Cheap map over the
# already-cached pairs; TTL-cached so the directory endpoint stays fast.
_narrator_charted_cache: dict[tuple[str, ...], tuple[float, dict[int, int]]] = {}


def _narrator_charted_counts(db: Session, book_ids: list[str]) -> dict[int, int]:
    """narrator_id -> distinct charted hadiths across `book_ids` (person-level,
    matching the graph). A narrator absent from this map is findable but not yet
    charted (count 0)."""
    key = tuple(book_ids)
    now = time.monotonic()
    hit = _narrator_charted_cache.get(key)
    if hit is not None and hit[0] > now:
        return hit[1]

    pairs, _ = _merged_transmission_pairs(db, book_ids)
    node_hadiths = pairs.node_hadiths
    clusters = pairs.clusters
    member_to_root: dict[int, int] = {}
    for root in node_hadiths:
        for member in clusters.get(root, {root}):
            member_to_root.setdefault(member, root)

    counts: dict[int, int] = {}
    if member_to_root:
        # The Mu'jam person/entry tables are ~15.6k rows — load them whole rather
        # than an IN() over thousands of ids (SQLite variable-limit safe).
        entry_to_narr = {
            entry_id: narr
            for entry_id, narr in db.execute(
                select(RijalEntry.id, RijalEntry.narrator_id).where(
                    RijalEntry.narrator_id.isnot(None)
                )
            )
        }
        for pid, entry_id in db.execute(select(Person.id, Person.primary_entry_id)):
            root = member_to_root.get(pid)
            if root is None:
                continue
            narr = entry_to_narr.get(entry_id)
            if narr is None:
                continue
            counts[narr] = max(counts.get(narr, 0), len(node_hadiths[root]))

    _narrator_charted_cache[key] = (now + _TRANSMISSION_GRAPH_TTL_SECONDS, counts)
    return counts


@router.get("/transmission-graph", response_model=TransmissionGraphRead)
def get_transmission_graph(
    source_book_id: str = AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID,
    books: str | None = None,
    min_count: int = 3,
    max_nodes: int = 400,
    quality: bool = False,
    include_uncertain: bool = False,
    db: Session = Depends(get_db),
) -> TransmissionGraphRead:
    """The corpus-wide narrator network: confident person-level student->teacher
    edges aggregated across every chain in one book.

    "Confident" is the *effective* resolution — the resolver's rank-1 pick with
    any admin review decision applied (overrides can promote an otherwise
    ambiguous node; keep-ambiguous/flag demote one), so review corrections flow
    into the graph. Person identities are collapsed through same_person_as
    clusters so a split identity renders as one node. Weights are distinct-hadith
    counts. `min_count` prunes incidental edges; `max_nodes` keeps the strongest
    nodes so the client never receives an unrenderable hairball. `quality=1`
    annotates each surviving edge with the Mu'jam-corroboration verdict.
    """
    min_count = max(1, min_count)
    # Cap headroom for the whole confident al-Kāfī network (~2,000 nodes); the
    # client renders it with a Barnes–Hut layout so the full graph stays smooth.
    max_nodes = max(10, min(max_nodes, 3000))

    book_ids = _resolve_book_set(source_book_id, books)
    pairs, node_books = _merged_transmission_pairs(db, book_ids, include_uncertain)
    edge_hadiths = pairs.edge_hadiths
    node_hadiths = pairs.node_hadiths
    clusters = pairs.clusters

    total_nodes_unfiltered = len(node_hadiths)
    total_edges_unfiltered = len(edge_hadiths)

    kept_edges = {pair: h for pair, h in edge_hadiths.items() if len(h) >= min_count}
    touched = {pid for pair in kept_edges for pid in pair}
    top_nodes = sorted(touched, key=lambda pid: -len(node_hadiths[pid]))[:max_nodes]
    kept_node_set = set(top_nodes)
    kept_edges = {
        (s, t): h for (s, t), h in kept_edges.items()
        if s in kept_node_set and t in kept_node_set
    }
    # Dropping capped nodes can orphan the rest of a weak component.
    kept_node_set = {pid for pair in kept_edges for pid in pair}

    # Node metadata: label/kind from the cluster root, imam-ness and the
    # narrator link from ANY member (the root of a masum cluster may be a
    # plain entry-person).
    member_ids = {m for pid in kept_node_set for m in clusters.get(pid, {pid})}
    person_rows = {
        p.id: p
        for p in db.execute(select(Person).where(Person.id.in_(member_ids))).scalars()
    }
    narrator_by_entry = dict(
        db.execute(
            select(RijalEntry.id, RijalEntry.narrator_id).where(
                RijalEntry.id.in_(
                    {
                        p.primary_entry_id
                        for p in person_rows.values()
                        if p.primary_entry_id is not None
                    }
                )
            )
        ).all()
    )
    generation_rows = db.execute(
        select(
            PersonGeneration.person_id,
            func.coalesce(PersonGeneration.gen_point, PersonGeneration.gen_lo),
            PersonGeneration.method,
        ).where(
            PersonGeneration.person_id.in_(member_ids),
            # Exclude conflict-method rows: a person whose generation evidence
            # is self-contradictory should render as undated in the ṭabaqāt
            # layout rather than be confidently banded at a bogus layer. This
            # matches the quality overlay, which also excludes conflict rows.
            PersonGeneration.method != "conflict",
        )
    ).all()
    generations = {pid: gen for pid, gen, _ in generation_rows}
    anchored_generations = {
        pid for pid, _, method in generation_rows if method in _ANCHORED_GEN_METHODS
    }

    # Persons a compiler-convention prior resolves a chain opening to — the
    # book's author (al-Kulayni). They narrate, but calling them "narrator" hides
    # who they are; the graph labels them as compilers.
    compiler_person_ids = {
        pid
        for (pid,) in db.execute(
            select(MentionResolution.person_id)
            .where(
                MentionResolution.method.like("compiler_prior%"),
                MentionResolution.person_id.isnot(None),
            )
            .distinct()
        )
    }

    def _role(members: list[int], member_persons: list[Person], generation: int | None) -> str:
        if any(p.kind == "masum" for p in member_persons):
            return "prophet" if generation == 0 else "imam"
        if any(m in compiler_person_ids for m in members):
            return "compiler"
        return "narrator"

    nodes: list[TransmissionGraphNode] = []
    for pid in sorted(kept_node_set, key=lambda p: -len(node_hadiths[p])):
        members = sorted(clusters.get(pid, {pid}))
        member_persons = [person_rows[m] for m in members if m in person_rows]
        root = person_rows.get(pid)
        label = root.canonical_name_ar if root else str(pid)
        kind = "imam" if any(p.kind == "masum" for p in member_persons) else "narrator"
        narrator_id = next(
            (
                narrator_by_entry.get(p.primary_entry_id)
                for p in member_persons
                if p.primary_entry_id is not None
                and narrator_by_entry.get(p.primary_entry_id) is not None
            ),
            None,
        )
        generation = next((generations[m] for m in members if m in generations), None)
        nodes.append(
            TransmissionGraphNode(
                id=pid,
                label=label,
                kind=kind,
                role=_role(members, member_persons, generation),
                generation=generation,
                generation_anchored=any(m in anchored_generations for m in members),
                narrator_id=narrator_id,
                hadith_count=len(node_hadiths[pid]),
                merged_person_ids=members,
                merged_labels=[p.canonical_name_ar for p in member_persons],
                books=node_books.get(pid, {}),
                uncertain=not pairs.node_confident.get(pid, True),
            )
        )

    # Optional Mu'jam-corroboration verdict per surviving edge (small set, so
    # the eval scorer's occurrence/surface-form loads stay cheap).
    edge_quality: dict[tuple[int, int], object] = {}
    if quality and kept_edges:
        from eshia_research.rijal.eval_resolution import score_person_edges

        edge_quality = score_person_edges(db, set(kept_edges.keys()), clusters=clusters)

    edges = []
    for (s, t), h in sorted(kept_edges.items(), key=lambda kv: -len(kv[1])):
        q = edge_quality.get((s, t))
        edges.append(
            TransmissionGraphEdge(
                source=s,
                target=t,
                count=len(h),
                quality=q.corroboration if q is not None else None,
                gen_violation=q.gen_violation if q is not None else None,
                uncertain=(s, t) not in pairs.edge_confident,
            )
        )

    return TransmissionGraphRead(
        source_book_id=",".join(book_ids),
        book_ids=book_ids,
        min_count=min_count,
        max_nodes=max_nodes,
        total_nodes_unfiltered=total_nodes_unfiltered,
        total_edges_unfiltered=total_edges_unfiltered,
        decisions_applied=pairs.decisions_applied,
        computed_at=pairs.computed_at,
        quality=quality,
        include_uncertain=include_uncertain,
        nodes=nodes,
        edges=edges,
    )


@router.get("/transmission-graph/edge-evidence", response_model=TransmissionEdgeEvidenceRead)
def get_transmission_edge_evidence(
    source_person_id: int,
    target_person_id: int,
    source_book_id: str = "11005",
    books: str | None = None,
    limit: int = 25,
    db: Session = Depends(get_db),
) -> TransmissionEdgeEvidenceRead:
    """The actual hadiths that jointly attest one student->teacher graph edge.

    `source_person_id`/`target_person_id` are cluster-root person ids exactly as
    the graph reports them (a node id). The edge's distinct-hadith set comes from
    the same cached, decision-aware pair aggregation the graph uses, so the
    evidence always matches the drawn edge. Passing a merged (non-root) member id
    returns nothing — the graph never exposes those as node ids.
    """
    limit = max(1, min(limit, 100))
    book_ids = _resolve_book_set(source_book_id, books)
    pairs, _ = _merged_transmission_pairs(db, book_ids)
    hadith_ids = pairs.edge_hadiths.get((source_person_id, target_person_id), set())

    items: list[TransmissionEdgeEvidenceItem] = []
    if hadith_ids:
        rows = (
            db.query(
                Hadith.public_id,
                Hadith.sequence_in_book,
                Hadith.volume_start,
                Hadith.page_start,
                Hadith.isnad_raw,
            )
            .filter(Hadith.id.in_(hadith_ids))
            .order_by(Hadith.sequence_in_book)
            .limit(limit)
            .all()
        )
        for public_id, seq, vol, page, isnad_raw in rows:
            excerpt = " ".join((isnad_raw or "").split())[:260] or None
            items.append(
                TransmissionEdgeEvidenceItem(
                    public_id=public_id,
                    sequence_in_book=seq,
                    volume_start=vol,
                    page_start=page,
                    isnad_excerpt=excerpt,
                )
            )

    return TransmissionEdgeEvidenceRead(
        source_person_id=source_person_id,
        target_person_id=target_person_id,
        source_book_id=",".join(book_ids),
        total=len(hadith_ids),
        items=items,
    )


def _enumerate_simple_paths(
    adj: dict[int, list[tuple[int, int]]],
    start: int,
    goal: int,
    max_len: int,
    budget: int = 40000,
) -> list[tuple[list[int], list[int]]]:
    """All simple directed paths start->goal up to `max_len` hops, each as
    (node_ids, hop_counts). Bounded by `budget` node expansions so a dense hub
    can't blow up. Isnads are short, so this terminates fast in practice.
    """
    if start == goal:
        return []
    results: list[tuple[list[int], list[int]]] = []
    visited = {start}
    path = [start]
    hops: list[int] = []
    counter = [budget]

    def dfs(node: int) -> None:
        if counter[0] <= 0 or len(hops) >= max_len:
            return
        for nxt, cnt in adj.get(node, ()):
            if counter[0] <= 0:
                return
            if nxt in visited:
                continue
            counter[0] -= 1
            visited.add(nxt)
            path.append(nxt)
            hops.append(cnt)
            if nxt == goal:
                results.append((list(path), list(hops)))
            else:
                dfs(nxt)
            visited.discard(nxt)
            path.pop()
            hops.pop()

    dfs(start)
    return results


@router.get("/transmission-graph/paths", response_model=TransmissionPathsRead)
def get_transmission_paths(
    from_person: int,
    to_person: int,
    books: str | None = None,
    max_len: int = 8,
    k: int = 5,
    db: Session = Depends(get_db),
) -> TransmissionPathsRead:
    """Up to `k` shortest confident isnad paths between two narrators.

    Edges are directed student->teacher, so a path from a narrator to an Imam
    walks in the transmission direction. If nothing chains `from`->`to` but a
    path exists the other way, it is returned oriented correctly with
    `reversed=True`. Only confident (attested) edges are used — paths are honest.
    """
    max_len = max(2, min(max_len, 12))
    k = max(1, min(k, 10))
    book_ids = _resolve_book_set(AL_KAFI_ISLAMIYYA_SOURCE_BOOK_ID, books)
    pairs, _ = _merged_transmission_pairs(db, book_ids)

    adj: dict[int, list[tuple[int, int]]] = {}
    for (s, t), h in pairs.edge_hadiths.items():
        adj.setdefault(s, []).append((t, len(h)))

    fr = pairs.root_of.get(from_person, from_person)
    to = pairs.root_of.get(to_person, to_person)

    reversed_ = False
    raw = _enumerate_simple_paths(adj, fr, to, max_len)
    if not raw:
        rev = _enumerate_simple_paths(adj, to, fr, max_len)
        if rev:
            raw, reversed_ = rev, True

    # Rank: fewest hops, then strongest bottleneck, then strongest total.
    raw.sort(key=lambda p: (len(p[0]), -(min(p[1]) if p[1] else 0), -sum(p[1])))
    raw = raw[:k]

    # Node metadata for every person on a surviving path.
    root_pids = {pid for nodes, _ in raw for pid in nodes}
    member_ids = {m for pid in root_pids for m in pairs.clusters.get(pid, {pid})}
    person_rows = {
        p.id: p
        for p in db.execute(select(Person).where(Person.id.in_(member_ids))).scalars()
    }
    narrator_by_entry = dict(
        db.execute(
            select(RijalEntry.id, RijalEntry.narrator_id).where(
                RijalEntry.id.in_(
                    {p.primary_entry_id for p in person_rows.values() if p.primary_entry_id}
                )
            )
        ).all()
    )
    generations = dict(
        db.execute(
            select(
                PersonGeneration.person_id,
                func.coalesce(PersonGeneration.gen_point, PersonGeneration.gen_lo),
            ).where(
                PersonGeneration.person_id.in_(member_ids),
                PersonGeneration.method != "conflict",
            )
        ).all()
    )

    def node_meta(pid: int) -> TransmissionPathNode:
        members = sorted(pairs.clusters.get(pid, {pid}))
        member_persons = [person_rows[m] for m in members if m in person_rows]
        root = person_rows.get(pid)
        kind = "imam" if any(p.kind == "masum" for p in member_persons) else "narrator"
        narrator_id = next(
            (
                narrator_by_entry.get(p.primary_entry_id)
                for p in member_persons
                if p.primary_entry_id is not None
                and narrator_by_entry.get(p.primary_entry_id) is not None
            ),
            None,
        )
        generation = next((generations[m] for m in members if m in generations), None)
        return TransmissionPathNode(
            id=pid,
            label=root.canonical_name_ar if root else str(pid),
            kind=kind,
            generation=generation,
            narrator_id=narrator_id,
        )

    meta = {pid: node_meta(pid) for pid in root_pids}
    paths: list[TransmissionPath] = []
    for nodes, hopcounts in raw:
        paths.append(
            TransmissionPath(
                nodes=[meta[pid] for pid in nodes],
                hops=[
                    TransmissionPathHop(
                        source=nodes[i], target=nodes[i + 1], count=hopcounts[i]
                    )
                    for i in range(len(hopcounts))
                ],
                length=len(hopcounts),
                min_count=min(hopcounts) if hopcounts else 0,
            )
        )

    return TransmissionPathsRead(
        from_person_id=fr,
        to_person_id=to,
        book_ids=book_ids,
        found=bool(paths),
        reversed=reversed_,
        paths=paths,
    )


@router.get("/pages/{page_id}", response_model=PageRead)
def get_page(page_id: int, db: Session = Depends(get_db)) -> Page:
    page = db.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    return _attach_text_blocks(page)


@router.get("/stats", response_model=LibraryStats)
def get_stats(db: Session = Depends(get_db)) -> LibraryStats:
    """Real, cheap-to-compute counts for the homepage/about stat tiles.

    Deliberately page/book-level (not hadith- or narrator-level) — the
    schema has no per-tradition or isnad entities yet, so those numbers
    would have to be invented rather than counted.
    """
    catalog_query = _apply_arabic_catalog_filters(db.query(Book))
    books_catalogued = catalog_query.count()
    books_readable = catalog_query.filter(_readable_content_exists()).count()
    pages_digitized = (
        db.query(func.count(Page.id))
        .filter(Page.page_number > 1, Page.text_raw.isnot(None))
        .scalar()
    )
    authors = db.query(func.count(Author.id)).scalar()

    return LibraryStats(
        books_readable=books_readable,
        books_catalogued=books_catalogued,
        pages_digitized=pages_digitized or 0,
        authors=authors or 0,
    )


@router.get("/corpus-status", response_model=CorpusStatusResponse)
def get_corpus_status(db: Session = Depends(get_db)) -> CorpusStatusResponse:
    """Transparent maturity counts for the project's principal collections."""

    source_ids = ("11005", "11021", "10083", "11002", "71860", "11025", "14036")
    books = db.query(Book).filter(Book.source_book_id.in_(source_ids)).all()
    by_source_id = {book.source_book_id: book for book in books}
    book_ids = [book.id for book in books]
    page_counts = dict(
        db.query(Page.book_id, func.count(Page.id))
        .filter(Page.book_id.in_(book_ids))
        .group_by(Page.book_id)
        .all()
    )
    hadith_counts = dict(
        db.query(Hadith.book_id, func.count(Hadith.id))
        .filter(
            Hadith.book_id.in_(book_ids),
            Hadith.review_status != _REJECTED_HADITH_STATUS,
        )
        .group_by(Hadith.book_id)
        .all()
    )
    chain_counts = {
        book_id: (total, flagged or 0)
        for book_id, total, flagged in (
            db.query(
                Hadith.book_id,
                func.count(Chain.id),
                func.sum(case((Chain.review_status == "needs_review", 1), else_=0)),
            )
            .join(Hadith, Hadith.id == Chain.hadith_id)
            .filter(
                Hadith.book_id.in_(book_ids),
                Hadith.review_status != _REJECTED_HADITH_STATUS,
            )
            .group_by(Hadith.book_id)
            .all()
        )
    }
    translation_counts: dict[int, int] = {}
    # A hadith can now carry more than one publishable version; count each
    # translated hadith once, not once per row.
    counted_hadith_ids: set[int] = set()
    translation_rows = (
        db.query(
            Hadith.book_id,
            HadithTranslation.hadith_id,
            HadithTranslation.source_full_sha256,
            HadithTranslation.source_isnad_sha256,
            HadithTranslation.source_matn_sha256,
            HadithTranslation.provenance_json,
            HadithTranslation.risk_flags,
            Hadith.full_text_raw,
            Hadith.isnad_raw,
            Hadith.matn_raw,
        )
        .join(Hadith, Hadith.id == HadithTranslation.hadith_id)
        .filter(
            Hadith.book_id.in_(book_ids),
            Hadith.review_status != _REJECTED_HADITH_STATUS,
            *public_english_translation_candidate_filters(),
        )
        .yield_per(500)
    )
    for row in translation_rows:
        if row.hadith_id in counted_hadith_ids:
            continue
        if (
            has_public_human_source_metadata(row.provenance_json)
            and not has_blocking_risk_flag(row.risk_flags)
            and source_scope_from_values(
                source_full_sha256=row.source_full_sha256,
                source_isnad_sha256=row.source_isnad_sha256,
                source_matn_sha256=row.source_matn_sha256,
                full_text_raw=row.full_text_raw,
                isnad_raw=row.isnad_raw,
                matn_raw=row.matn_raw,
            )
            is not None
        ):
            counted_hadith_ids.add(row.hadith_id)
            translation_counts[row.book_id] = translation_counts.get(row.book_id, 0) + 1
    approved_split_counts = dict(
        db.query(Hadith.book_id, func.count(HadithSplitReview.id))
        .join(Hadith, Hadith.id == HadithSplitReview.hadith_id)
        .filter(
            Hadith.book_id.in_(book_ids),
            HadithSplitReview.review_status == "approved",
        )
        .group_by(Hadith.book_id)
        .all()
    )
    rows: list[CorpusBookStatus] = []
    for source_id in source_ids:
        book = by_source_id.get(source_id)
        if book is None:
            continue
        parsed_chains, flagged_chains = chain_counts.get(book.id, (0, 0))
        rows.append(
            CorpusBookStatus(
                book_id=book.id,
                source_book_id=source_id,
                title_original=book.title_original,
                pages_digitized=page_counts.get(book.id, 0),
                visible_hadiths=hadith_counts.get(book.id, 0),
                parsed_chains=parsed_chains,
                chains_needing_review=flagged_chains,
                public_english_translations=translation_counts.get(book.id, 0),
                approved_split_reviews=approved_split_counts.get(book.id, 0),
            )
        )
    return CorpusStatusResponse(books=rows)
