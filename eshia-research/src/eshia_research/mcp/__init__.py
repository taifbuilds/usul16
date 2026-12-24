"""Read-only MCP scholarly audit engine for the eShia / Usul16 research corpus."""

from eshia_research.mcp.server import (
    audit_claim_cluster,
    build_mcp_server,
    get_book_metadata,
    get_hadith_dossier,
    get_narrator_dossier,
    get_page,
    search_exact_phrase,
    search_library,
    search_reference_texts,
)

__all__ = [
    "audit_claim_cluster",
    "build_mcp_server",
    "get_book_metadata",
    "get_hadith_dossier",
    "get_narrator_dossier",
    "get_page",
    "search_exact_phrase",
    "search_library",
    "search_reference_texts",
]
