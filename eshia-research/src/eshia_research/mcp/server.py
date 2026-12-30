"""Read-only MCP research & audit server for the eShia / Usul16 corpus.

Exposes deterministic, source-verifiable scholarly audit tools over the local
SQLite research database (`eshia_research.db`) using strictly read-only SQLite
connections (`mode=ro` + `PRAGMA query_only = ON`) so AI audit sessions can
never mutate corpus data or spawn stray empty database files.

Run over stdio (the default) or a local HTTP port:
    python -m eshia_research.mcp.server
    python -m eshia_research.mcp.server --transport streamable-http --port 8765

The public deployment is mounted on the FastAPI app instead: see `http_mount`.
"""

from __future__ import annotations

import argparse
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

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations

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
from eshia_research.mcp.corpus_tools import (
    get_report_detail as _get_report_detail,
    list_corpus_books as _list_corpus_books,
    lookup_chain_name as _lookup_chain_name,
)
from eshia_research.models import Book, BookAuthor, Page
from eshia_research.search import search_pages

PUBLIC_SITE_URL = "https://usul16.com"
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
    statement_offset: int = 0,
    statement_limit: int = 60,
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
            statement_offset=statement_offset,
            statement_limit=statement_limit,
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
    proposition_queries: list[str] | None = None,
    db: Session | None = None,
) -> dict[str, Any]:
    """Deterministically compute witness counts, source/compiler dependencies, distinct endpoints, shared lower links, and proposition sub-span verification."""
    with readonly_session(db) as session:
        return _compute_witness_ledger(
            session,
            witness_ids=witness_ids,
            mode=mode,
            proposition_queries=proposition_queries,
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
    """Search all 107 split Shia hadith books (351,596 reports) for a belief or fiqh topic, group cross-compendium repeats under their earliest primary witness, surface late-only orphan reports with their cited sources, identify attributed Imams, score primary chains, and report full corpus coverage."""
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


def list_corpus_books(
    tier: str | None = None,
    query: str | None = None,
    split_only: bool = False,
    include_quarantined: bool = True,
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Corpus totals and a directory of the split hadith books and the reference shelf."""
    with readonly_session(db) as session:
        return _list_corpus_books(
            session, tier=tier, query=query, split_only=split_only, include_quarantined=include_quarantined
        )


def get_report_detail(
    uid: str,
    find_parallels: bool = True,
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Inspect any one report by public id, staged/collection uid, or short form."""
    with readonly_session(db) as session:
        return _get_report_detail(session, uid, find_parallel_reports=find_parallels)


def lookup_chain_name(
    name: str,
    limit: int = 15,
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Look a printed name up in the register of every name that stands in a chain."""
    with readonly_session(db) as session:
        return _lookup_chain_name(session, name, limit=limit)


def reconstruct_isnad_variants(
    witness_ids: list[str] | None = None,
    seed_uid: str | None = None,
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Align parallel chains of a report across compilations, detect omitted/pronominal links, and retrieve Mu'jam ikhtilaf notes."""
    from eshia_research.scholarly_reasoning import (
        reconstruct_isnad_variants as _reconstruct_isnad_variants,
    )

    with readonly_session(db) as session:
        return _reconstruct_isnad_variants(
            session, witness_ids=witness_ids, seed_uid=seed_uid
        )


def test_rijal_principle(
    subject: str,
    proposition: str = "لا يروي ولا يرسل إلا عن ثقة",
    max_examples_per_category: int = 12,
    *,
    db: Session | None = None,
) -> dict[str, Any]:
    """Empirically test a general rijal proposition about a narrator against all parsed chains and compiler commentaries."""
    from eshia_research.scholarly_reasoning import (
        test_rijal_principle as _test_rijal_principle,
    )

    with readonly_session(db) as session:
        return _test_rijal_principle(
            session,
            subject=subject,
            proposition=proposition,
            max_examples_per_category=max_examples_per_category,
        )


test_rijal_principle.__test__ = False  # type: ignore[attr-defined]


def build_mcp_server(*, wait_seconds: float | None = None, max_chars: int | None = None) -> MCPServer:
    """The MCP server with every read-only tool, prompt and resource.

    `wait_seconds` and `max_chars` bound one tool answer for remote clients
    (see `tools.call_tool`); a local stdio session has neither limit.
    """
    from eshia_research.mcp.guides import INSTRUCTIONS, register_guides
    from eshia_research.mcp.tools import TOOLS, as_mcp_handler

    server = MCPServer(
        "usul16-audit-engine",
        title="Usul16",
        website_url=PUBLIC_SITE_URL,
        instructions=INSTRUCTIONS,
        log_level=None,  # otherwise the SDK replaces the host application's logging
    )
    for tool in TOOLS:
        server.tool(
            name=tool.name,
            title=tool.title,
            description=tool.description,
            annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False),
            # One JSON text block: structured output would send every answer twice.
            structured_output=False,
        )(as_mcp_handler(tool, wait_seconds=wait_seconds, max_chars=max_chars))
    register_guides(server)
    return server


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m eshia_research.mcp.server", description=__doc__)
    parser.add_argument("--transport", choices=("stdio", "streamable-http", "sse"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.transport == "stdio":
        build_mcp_server().run(transport="stdio")
        return
    from eshia_research.mcp.tools import REMOTE_LIMITS

    options = {"stateless_http": True} if args.transport == "streamable-http" else {}
    build_mcp_server(**REMOTE_LIMITS).run(transport=args.transport, host=args.host, port=args.port, **options)


if __name__ == "__main__":  # pragma: no cover
    main()
