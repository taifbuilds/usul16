"""Read-only MCP research & audit server for the eShia / Usul16 corpus.

Exposes deterministic, source-verifiable scholarly audit tools over the local
SQLite research database (`eshia_research.db`) using strictly read-only SQLite
connections (`mode=ro` + `PRAGMA query_only = ON`) so AI audit sessions can
never mutate corpus data or spawn stray empty database files.

Run over stdio MCP transport:
    python -m eshia_research.mcp.server
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import sqlite3
import threading
from typing import Any

from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, joinedload, sessionmaker
from sqlalchemy.pool import NullPool

import anyio

from eshia_research.config import get_settings
from eshia_research.forensic_sweep import (
    run_forensic_sweep as _run_forensic_sweep,
)
from eshia_research.witness_ledger import (
    compute_witness_ledger as _compute_witness_ledger,
)
from eshia_research.topic_census import (
    measure_blind_chapter_recall as _measure_blind_chapter_recall,
    query_topic_hadiths as _query_topic_hadiths,
)
from eshia_research.mcp.audit import (
    _attribution_metadata,
    _manifest_for_book,
    audit_claim_cluster as _audit_claim_cluster,
    get_hadith_dossier as _get_hadith_dossier,
    get_narrator_dossier as _get_narrator_dossier,
    quarantined_source_book_ids as _quarantined_source_book_ids,
    search_reference_texts as _search_reference_texts,
)
from eshia_research.models import Book, BookAuthor, Page
from eshia_research.search import search_pages

try:
    from mcp.server.mcpserver import MCPServer as _MCPServerClass
except ImportError:  # pragma: no cover - fallback for mcp 1.x or missing extra
    try:
        from mcp.server.fastmcp import FastMCP as _MCPServerClass  # type: ignore[no-redef]
    except ImportError:
        _MCPServerClass = None  # type: ignore[assignment]

_PACKAGE_ROOT = Path(__file__).resolve().parents[3]  # .../eshia-research
_FACTORY_LOCK = threading.Lock()
_RO_ENGINE: Engine | None = None
_RO_SESSION_FACTORY: sessionmaker[Session] | None = None
_RO_ENGINE_KEY: str | None = None


def resolve_database_path(db_path: str | Path | None = None) -> Path | None:
    """Resolve an existing SQLite database file without creating a new one."""
    if db_path is not None:
        return Path(db_path).expanduser().resolve()

    env_path = os.environ.get("ESHIA_RESEARCH_DB_PATH", "").strip()
    if env_path:
        return Path(env_path).expanduser().resolve()

    url = get_settings().database_url
    if not url.startswith("sqlite:///"):
        return None
    raw = url[len("sqlite:///") :]
    if raw == ":memory:":
        return None
    candidate = Path(raw)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    pkg_candidate = (_PACKAGE_ROOT / candidate).resolve()
    if pkg_candidate.exists():
        return pkg_candidate
    return candidate.resolve()


def make_readonly_engine(db_path: str | Path | None = None) -> Engine:
    """Build a SQLAlchemy engine locked to read-only access for SQLite."""
    resolved = resolve_database_path(db_path)
    if resolved is not None:
        if not resolved.exists():
            raise FileNotFoundError(
                f"Read-only MCP database not found: {resolved} "
                "(set ESHIA_RESEARCH_DB_PATH or DATABASE_URL)."
            )
        uri = f"{resolved.as_uri()}?mode=ro"

        def _connect() -> sqlite3.Connection:
            conn = sqlite3.connect(uri, uri=True, check_same_thread=False, timeout=30)
            conn.execute("PRAGMA query_only = ON")
            return conn

        engine = create_engine("sqlite://", creator=_connect, poolclass=NullPool)
    else:
        url = get_settings().database_url
        engine = create_engine(url, poolclass=NullPool if url.startswith("sqlite") else None)
        if url.startswith("sqlite"):
            @event.listens_for(engine, "connect")
            def _set_query_only(dbapi_conn, _record) -> None:
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA query_only = ON")
                cursor.close()

    return engine


def _get_readonly_session_factory() -> sessionmaker[Session]:
    global _RO_ENGINE, _RO_SESSION_FACTORY, _RO_ENGINE_KEY
    resolved = resolve_database_path()
    key = str(resolved) if resolved is not None else get_settings().database_url
    with _FACTORY_LOCK:
        if _RO_SESSION_FACTORY is None or _RO_ENGINE_KEY != key:
            if _RO_ENGINE is not None:
                _RO_ENGINE.dispose()
            _RO_ENGINE = make_readonly_engine(resolved)
            _RO_SESSION_FACTORY = sessionmaker(
                bind=_RO_ENGINE, autoflush=False, autocommit=False
            )
            _RO_ENGINE_KEY = key
        return _RO_SESSION_FACTORY


@contextmanager
def readonly_session(db: Session | None = None) -> Iterator[Session]:
    """Yield an injected test session or a read-only session to `eshia_research.db`."""
    if db is not None:
        yield db
        return
    factory = _get_readonly_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()


@dataclass
class Citation:
    book_title: str
    authors: list[str]
    volume_number: int | None
    page_number: int
    source_url: str


def search_library(
    query: str,
    filters: dict[str, Any] | None = None,
    limit: int = 20,
    include_quarantined: bool = False,
    *,
    db: Session | None = None,
) -> list[dict[str, Any]]:
    """Search the mirrored library for `query`, returning citable snippets.

    Excludes quarantined works (71860 Bihar and manifest action=QUARANTINE)
    by default unless `include_quarantined=True` is passed.
    """
    _ = filters  # reserved for future structured filters
    excluded = None if include_quarantined else _quarantined_source_book_ids()
    with readonly_session(db) as session:
        hits = search_pages(
            session,
            query,
            limit=max(1, min(limit, 100)),
            exclude_source_book_ids=excluded,
        )
        return [
            {
                "match_type": hit.match_type,
                "hadith_public_id": hit.hadith_public_id,
                "hadith_printed_number": hit.hadith_printed_number,
                "snippet": hit.snippet,
                "citation": Citation(
                    book_title=hit.book.title_original,
                    authors=[a.name_original for a in hit.book.authors],
                    volume_number=hit.page.volume_number,
                    page_number=hit.page.page_number,
                    source_url=hit.page.source_url,
                ).__dict__,
            }
            for hit in hits
        ]


def _resolve_book(
    session: Session,
    *,
    book_id: int | None = None,
    source_book_id: str | None = None,
) -> Book | None:
    """Resolve a Book by explicit `source_book_id`, internal `Book.id`, or numeric `eshia_id`."""
    if source_book_id and str(source_book_id).strip():
        return session.scalar(
            select(Book)
            .options(joinedload(Book.category))
            .where(Book.source_book_id == str(source_book_id).strip())
        )
    if book_id is None:
        return None
    book = session.get(Book, book_id)
    if book is not None:
        return book
    # Convenience fallback: callers often pass the eShia ID (e.g. 86022 or 14028) as book_id
    return session.scalar(
        select(Book)
        .options(joinedload(Book.category))
        .where(Book.source_book_id == str(book_id))
    )


def get_page(
    book_id: int | None = None,
    volume: int = 1,
    page: int = 1,
    *,
    source_book_id: str | None = None,
    db: Session | None = None,
) -> dict[str, Any] | None:
    """Fetch the exact text of one book/volume/page, with citation and manifest caveats.

    Accepts either internal `book_id` (e.g. 1178) or eShia `source_book_id`
    (e.g. `"86022"` or `book_id=86022`).
    """
    with readonly_session(db) as session:
        book = _resolve_book(session, book_id=book_id, source_book_id=source_book_id)
        if book is None:
            return None
        row = (
            session.query(Page)
            .filter(
                Page.book_id == book.id,
                Page.volume_number == volume,
                Page.page_number == page,
            )
            .one_or_none()
        )
        if row is None:
            return None
        manifest_meta = _manifest_for_book(book)
        attr = _attribution_metadata(book.source_book_id, manifest_meta) if manifest_meta else {}
        return {
            "book_id": book.id,
            "eshia_id": book.source_book_id,
            "text": row.text_raw,
            "citation": Citation(
                book_title=manifest_meta.get("title_ar") or book.title_original,
                authors=(
                    [manifest_meta["author_ah"]]
                    if manifest_meta.get("author_ah")
                    else [a.name_original for a in book.authors]
                ),
                volume_number=row.volume_number,
                page_number=row.page_number,
                source_url=row.source_url,
            ).__dict__,
            "provenance": {
                "tier": manifest_meta.get("tier"),
                "sprint": manifest_meta.get("sprint"),
                "graph_partition": manifest_meta.get("graph_partition"),
                **attr,
            }
            if manifest_meta
            else None,
        }


def get_book_metadata(
    book_id: int | None = None,
    *,
    source_book_id: str | None = None,
    db: Session | None = None,
) -> dict[str, Any] | None:
    """Fetch a book's metadata by internal `book_id` or eShia `source_book_id`."""
    with readonly_session(db) as session:
        book = _resolve_book(session, book_id=book_id, source_book_id=source_book_id)
        if book is None:
            return None
        manifest_meta = _manifest_for_book(book)
        attr = _attribution_metadata(book.source_book_id, manifest_meta) if manifest_meta else {}
        return {
            "id": book.id,
            "source_book_id": book.source_book_id,
            "title": manifest_meta.get("title_ar") or book.title_original,
            "authors": (
                [manifest_meta["author_ah"]]
                if manifest_meta.get("author_ah")
                else [a.name_original for a in book.authors]
            ),
            "category": book.category.name_original if book.category else None,
            "volume_count": book.volume_count,
            "source_url": book.source_url,
            "manifest": {
                "tier": manifest_meta.get("tier"),
                "sprint": manifest_meta.get("sprint"),
                "edition_note": manifest_meta.get("edition_note"),
                "graph_partition": manifest_meta.get("graph_partition"),
                **attr,
            }
            if manifest_meta
            else None,
        }


def search_exact_phrase(
    phrase: str,
    limit: int = 20,
    *,
    db: Session | None = None,
) -> list[dict[str, Any]]:
    """Search for a phrase match (diacritic/orthography-normalised)."""
    return search_library(phrase, limit=limit, db=db)


def get_hadith_dossier(
    public_id: str,
    include_unmatched_commentaries: bool = False,
    *,
    db: Session | None = None,
) -> dict[str, Any] | None:
    """Fetch the complete audit dossier for one hadith by `public_id`.

    Returns raw/effective isnad and matn, parsed chain_nodes, all ranked Person
    resolutions with dalil and admin overlay, all source-linked Mashyakha
    proposals, gradings, topics, translations, and aligned commentaries
    (Mir'at al-'Uqul, Sharh al-Mazandarani).
    """
    with readonly_session(db) as session:
        return _get_hadith_dossier(
            session,
            public_id,
            include_unmatched_commentaries=include_unmatched_commentaries,
        )


def get_narrator_dossier(
    person_id: int | None = None,
    name: str | None = None,
    max_matches: int = 10,
    include_occurrences_limit: int = 15,
    verbose: bool = False,
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Fetch a canonical Person dossier, tabaqat, and Mu'jam + external rijal statements.

    Pass either `person_id` or `name`. Ambiguous names return ranked Person
    candidates instead of silently conflating distinct historical narrators.
    """
    with readonly_session(db) as session:
        return _get_narrator_dossier(
            session,
            person_id=person_id,
            name=name,
            max_matches=max_matches,
            include_occurrences_limit=include_occurrences_limit,
            verbose=verbose,
        )


def audit_claim_cluster(
    query: str | None = None,
    public_ids: list[str] | None = None,
    source_book_ids: list[str] | None = None,
    limit: int = 25,
    include_uncertain: bool = False,
    include_quarantined: bool = False,
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Audit a cluster of reports and deduplicate shared madar / common links.

    Matches reports by `query` and/or explicit `public_ids`, collapses resolved
    narrators across the `same_person_as` Person graph, and returns ranked
    common links (madar candidates with fan-out), route components, shared
    chain signatures, and explicit unresolved/Mashyakha caveats. Excludes
    quarantined works (71860 Bihar and action=QUARANTINE) by default unless
    `include_quarantined=True`.
    """
    with readonly_session(db) as session:
        return _audit_claim_cluster(
            session,
            query=query,
            public_ids=public_ids,
            source_book_ids=source_book_ids,
            limit=limit,
            include_uncertain=include_uncertain,
            include_quarantined=include_quarantined,
        )


def search_reference_texts(
    query: str,
    source_book_ids: list[str] | None = None,
    tiers: list[str] | None = None,
    sprints: list[int] | None = None,
    actions: list[str] | None = None,
    include_mujam: bool = False,
    phrase: bool = False,
    limit: int = 20,
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Search staged primary rijal, hadith/ghayba, tafsir/qira'at, and kalam/usul texts via FTS5.

    Supports filtering by `source_book_ids`, `tiers` (e.g. ["1A", "1C"]),
    `sprints` (e.g. [1, 2]), and `actions` (e.g. ["QUARANTINE", "STAGE_ONLY"]).
    Returns verbatim Arabic passages with full manifest provenance (`tier`,
    `sprint`, `action`, `graph_partition`, `digital_warning`, `trap`,
    `attribution_status`) and distinct non-collapsed signal markers.
    """
    with readonly_session(db) as session:
        return _search_reference_texts(
            session,
            query,
            source_book_ids=source_book_ids,
            tiers=tiers,
            sprints=sprints,
            actions=actions,
            include_mujam=include_mujam,
            phrase=phrase,
            limit=limit,
        )


def run_forensic_sweep(
    queries: list[str] | None = None,
    topic_preset: str | None = None,
    source_book_ids: list[str] | None = None,
    tiers: list[str] | None = None,
    include_quarantined: bool = False,
    include_supplemental_layers: bool = False,
    include_full_rijal_matrix: bool = False,
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Run a deterministic 100% full-corpus forensic sweep over Four Books + Stage 2.

    Excludes 71860 Bihar and QUARANTINE books by default unless
    `include_quarantined=True`. Returns full census totals, chronological strata,
    split gap taxonomy, 3 sensitivity modes with vertex-disjoint independent path
    counts, programmatic Rijal survival classification, and all
    `unbroken_individually_attested` chains.
    """
    with readonly_session(db) as session:
        result = _run_forensic_sweep(
            session,
            queries=queries,
            topic_preset=topic_preset,
            source_book_ids=source_book_ids,
            tiers=tiers,
            include_quarantined=include_quarantined,
            include_supplemental_layers=include_supplemental_layers,
        )
    if result.get("status") == "ok" and not include_full_rijal_matrix:
        full_m = result.get("rijal_matrix") or []
        result["rijal_matrix_total"] = len(full_m)
        result["rijal_matrix"] = full_m[:60]
    return result


def compute_witness_ledger(
    witness_ids: list[str],
    *,
    mode: str = "most_probable",
    db: Session | None = None,
) -> dict[str, Any]:
    """Deterministically compute witness counts, distinct endpoints, shared lower links, and snippet hashes."""
    with readonly_session(db) as session:
        return _compute_witness_ledger(
            session,
            witness_ids=witness_ids,
            mode=mode,
        )


def query_topic_hadiths(
    queries: list[str],
    *,
    chapter_cues: list[str] | None = None,
    source_book_ids: list[str] | None = None,
    include_collections: bool = True,
    include_supplemental_layers: bool = False,
    verify_orphans: bool = True,
    evaluate_primary_chains: bool = True,
    max_groups_returned: int = 120,
    db: Session | None = None,
) -> dict[str, Any]:
    """Search all 107 split Shia hadith books (351,903 reports) for a belief or fiqh topic, group cross-compendium repeats under their earliest primary witness, surface late-only orphan reports with their cited sources, identify attributed Imams, score primary chains, and report full corpus coverage."""
    with readonly_session(db) as session:
        return _query_topic_hadiths(
            session,
            queries=queries,
            chapter_cues=chapter_cues,
            source_book_ids=source_book_ids,
            include_collections=include_collections,
            include_supplemental_layers=include_supplemental_layers,
            verify_orphans=verify_orphans,
            evaluate_primary_chains=evaluate_primary_chains,
            max_groups_returned=max_groups_returned,
        )


def measure_topic_recall(
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Run the empirical blind chapter-recall benchmark across known belief and fiqh chapters (masking chapter headings to measure text + parallel-grouping recall vs hybrid recall)."""
    with readonly_session(db) as session:
        return _measure_blind_chapter_recall(session)


def build_mcp_server() -> Any:
    """Create and configure the stdio MCP server with all read-only audit tools."""
    if _MCPServerClass is None:  # pragma: no cover
        raise RuntimeError(
            "The `mcp` package is not installed. Run `pip install -e .[mcp]` in eshia-research."
        )

    mcp_app = _MCPServerClass(
        "usul16-audit-engine",
        instructions=(
            "Read-only scholarly audit engine over the local Usul16 / eShia corpus "
            "(eshia_research.db). Enforce docs/audits/AUDIT_PROTOCOL.md (v3.1 Judge Mode) "
            "on every session: "
            "(1) zero prior religious commitments & strict neutral judicial register "
            "(no prosecutorial framing like 'kalam override', 'rebranding', 'weaponised', "
            "or 'a priori axiom'); "
            "(2) deterministic counts only — copy every witness total, distinct endpoint "
            "count, and shared lower-link / dual-role transmitter claim verbatim from "
            "compute_witness_ledger / run_forensic_sweep JSON (never hand-count in prose); "
            "(3) strict witness & causal hygiene — never blend narrative details across "
            "witnesses and never infer causation from biographical co-occurrence or "
            "contested rijal text variants without independent proof; "
            "(4) mandatory 4-way conflict taxonomy: tanaqud (تناقض), taarud_zahiri "
            "(تعارض ظاهري), ikhtilaf (اختلاف), adam_mulazama (عدم الملازمة); "
            "(5) strict corpus-scoped negative statements citing exact source_book_id & "
            "digital_warning (never 'Scholar X overlooked Y'); "
            "(6) 4-level evidential separation (early circulation / attribution / "
            "intended meaning / historical reality); "
            "(7) mandatory Logical Reduction stage steelmanning competing schools, "
            "stress-testing premises, and isolating irreducible axioms; "
            "(8) symmetric cross-pillar comparisons only (raw vs raw, audited vs audited). "
            "Always cite hadith public_id, printed volume/page, source_url, digital_warning, "
            "action/QUARANTINE, attribution_status, and manifest trap notes."
        ),
    )

    # Bound concurrent worker threads so huge parallel tool bursts (e.g. 50+ calls
    # in one turn) queue smoothly without starving the stdio event loop or SQLite.
    db_semaphore = anyio.Semaphore(8)

    async def _run_safe(fn):
        async with db_semaphore:
            try:
                return await anyio.to_thread.run_sync(fn)
            except Exception as exc:
                return {
                    "status": "error",
                    "error": f"{type(exc).__name__}: {exc}",
                }

    @mcp_app.tool(name="get_hadith_dossier")
    async def mcp_get_hadith_dossier(
        public_id: str,
        include_unmatched_commentaries: bool = False,
    ) -> dict[str, Any]:
        """Retrieve a complete source-verifiable hadith dossier: raw/effective isnad & matn, parsed chain_nodes, ranked Person resolutions + dalil, Mashyakha proposals, gradings, and aligned Mir'at/Mazandarani sharh."""
        dossier = await _run_safe(
            lambda: get_hadith_dossier(
                public_id=public_id,
                include_unmatched_commentaries=include_unmatched_commentaries,
            )
        )
        if dossier is None:
            return {"status": "not_found", "public_id": public_id}
        return dossier

    @mcp_app.tool(name="get_narrator_dossier")
    async def mcp_get_narrator_dossier(
        person_id: int | None = None,
        name: str | None = None,
        max_matches: int = 10,
        include_occurrences_limit: int = 15,
        verbose: bool = False,
    ) -> dict[str, Any]:
        """Retrieve a canonical Person dossier by `person_id` or Arabic `name`: same_person cluster, tabaqat intervals, surface-form ambiguity, and Mu'jam + Sprint 1/2 primary rijal statements side by side (compact by default; set verbose=True for full raw dumps)."""
        return await _run_safe(
            lambda: get_narrator_dossier(
                person_id=person_id,
                name=name,
                max_matches=max_matches,
                include_occurrences_limit=include_occurrences_limit,
                verbose=verbose,
            )
        )

    @mcp_app.tool(name="audit_claim_cluster")
    async def mcp_audit_claim_cluster(
        query: str | None = None,
        public_ids: list[str] | None = None,
        source_book_ids: list[str] | None = None,
        limit: int = 25,
        include_uncertain: bool = False,
        include_quarantined: bool = False,
    ) -> dict[str, Any]:
        """Audit a cluster of reports (by query and/or public_ids) and deduplicate shared madar / common links across the Person graph, returning fan-out, route components, shared chain signatures, and unresolved/Mashyakha caveats. Excludes 71860 Bihar and QUARANTINE books by default unless include_quarantined=True."""
        return await _run_safe(
            lambda: audit_claim_cluster(
                query=query,
                public_ids=public_ids,
                source_book_ids=source_book_ids,
                limit=limit,
                include_uncertain=include_uncertain,
                include_quarantined=include_quarantined,
            )
        )

    @mcp_app.tool(name="search_reference_texts")
    async def mcp_search_reference_texts(
        query: str,
        source_book_ids: list[str] | None = None,
        tiers: list[str] | None = None,
        sprints: list[int] | None = None,
        actions: list[str] | None = None,
        include_mujam: bool = False,
        phrase: bool = False,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Search staged classical rijal, hadith/ghayba, tafsir/qira'at, and kalam/usul texts (Sprints 1-2; optionally 14036) via FTS5 with optional tiers/sprints/actions filters, returning verbatim passages with action, graph_partition, digital_warning, and trap metadata."""
        return await _run_safe(
            lambda: search_reference_texts(
                query=query,
                source_book_ids=source_book_ids,
                tiers=tiers,
                sprints=sprints,
                actions=actions,
                include_mujam=include_mujam,
                phrase=phrase,
                limit=limit,
            )
        )

    @mcp_app.tool(name="search_library")
    async def mcp_search_library(
        query: str,
        limit: int = 20,
        include_quarantined: bool = False,
    ) -> list[dict[str, Any]]:
        """Search the mirrored public library for Arabic or English text, returning citable snippets. Excludes 71860 Bihar and QUARANTINE works by default unless include_quarantined=True."""
        res = await _run_safe(
            lambda: search_library(
                query=query,
                limit=limit,
                include_quarantined=include_quarantined,
            )
        )
        if isinstance(res, dict) and res.get("status") == "error":
            return [res]
        return res

    @mcp_app.tool(name="get_page")
    async def mcp_get_page(
        volume: int,
        page: int,
        book_id: int | None = None,
        source_book_id: str | None = None,
    ) -> dict[str, Any]:
        """Fetch the verbatim printed text of one book/volume/page with citation and manifest caveats. Accepts internal `book_id` OR eShia `source_book_id` (e.g. '86022' or book_id=86022)."""
        result = await _run_safe(
            lambda: get_page(
                book_id=book_id,
                volume=volume,
                page=page,
                source_book_id=source_book_id,
            )
        )
        if result is None:
            return {
                "status": "not_found",
                "book_id": book_id,
                "source_book_id": source_book_id,
                "volume": volume,
                "page": page,
            }
        return result

    @mcp_app.tool(name="get_book_metadata")
    async def mcp_get_book_metadata(
        book_id: int | None = None,
        source_book_id: str | None = None,
    ) -> dict[str, Any]:
        """Fetch metadata (title, authors, category, volume count, source URL, manifest caveats) by internal `book_id` or eShia `source_book_id`."""
        result = await _run_safe(
            lambda: get_book_metadata(book_id=book_id, source_book_id=source_book_id)
        )
        if result is None:
            return {
                "status": "not_found",
                "book_id": book_id,
                "source_book_id": source_book_id,
            }
        return result

    @mcp_app.tool(name="run_forensic_sweep")
    async def mcp_run_forensic_sweep(
        queries: list[str] | None = None,
        topic_preset: str | None = None,
        source_book_ids: list[str] | None = None,
        tiers: list[str] | None = None,
        include_quarantined: bool = False,
        include_supplemental_layers: bool = False,
        include_full_rijal_matrix: bool = False,
    ) -> dict[str, Any]:
        """Run a 100% deterministic full-corpus forensic sweep across Four Books + all 41 Stage 2 chained books. Returns census totals, matn clustering & high_textual_coupling, split gap taxonomy, 3 sensitivity modes with vertex-disjoint independent paths, chronological strata, and programmatic Rijal chain survival buckets."""
        return await _run_safe(
            lambda: run_forensic_sweep(
                queries=queries,
                topic_preset=topic_preset,
                source_book_ids=source_book_ids,
                tiers=tiers,
                include_quarantined=include_quarantined,
                include_supplemental_layers=include_supplemental_layers,
                include_full_rijal_matrix=include_full_rijal_matrix,
            )
        )

    @mcp_app.tool(name="compute_witness_ledger")
    async def mcp_compute_witness_ledger(
        witness_ids: list[str],
        mode: str = "most_probable",
    ) -> dict[str, Any]:
        """Deterministically compute exact witness counts, per-book breakdown, deduplicated companion endpoints below the Imam, shared lower links across both endpoint & intermediary roles, narrator profiles, and per-witness verbatim snippet hashes for any list of verified witness UIDs (`alkafi-*`, `tahdhib-*`, `faqih-*`, `istibsar-*`, `staged:*`)."""
        return await _run_safe(
            lambda: compute_witness_ledger(
                witness_ids=witness_ids,
                mode=mode,
            )
        )

    @mcp_app.tool(name="query_topic_hadiths")
    async def mcp_query_topic_hadiths(
        queries: list[str],
        chapter_cues: list[str] | None = None,
        source_book_ids: list[str] | None = None,
        include_collections: bool = True,
        include_supplemental_layers: bool = False,
        verify_orphans: bool = True,
        evaluate_primary_chains: bool = True,
        max_groups_returned: int = 120,
    ) -> dict[str, Any]:
        """Search all 107 split Shia hadith books (351,903 reports: Four Books + 45 early Stage 2 books + Bihar + 57 fiqh/aqida/tafsir compendia like Wasa'il, Mustadrak, Jami' Ahadith al-Shi'a, al-Wafi, al-Burhan, Nur al-Thaqalayn) for any belief or fiqh topic. Collapses secondary re-quotes under their earliest primary witness without inflating chain counts, flags late-only orphan reports with their cited sources, identifies attributed Imams, scores primary chains, and includes a full coverage ledger."""
        return await _run_safe(
            lambda: query_topic_hadiths(
                queries=queries,
                chapter_cues=chapter_cues,
                source_book_ids=source_book_ids,
                include_collections=include_collections,
                include_supplemental_layers=include_supplemental_layers,
                verify_orphans=verify_orphans,
                evaluate_primary_chains=evaluate_primary_chains,
                max_groups_returned=max_groups_returned,
            )
        )

    @mcp_app.tool(name="measure_topic_recall")
    async def mcp_measure_topic_recall() -> dict[str, Any]:
        """Run the empirical blind chapter-recall benchmark (hiding target chapter headings to measure text-only + cross-compendium grouping recovery vs hybrid chapter+text recovery)."""
        return await _run_safe(lambda: measure_topic_recall())

    return mcp_app


def main() -> None:  # pragma: no cover
    server = build_mcp_server()
    server.run(transport="stdio")


if __name__ == "__main__":  # pragma: no cover
    main()
