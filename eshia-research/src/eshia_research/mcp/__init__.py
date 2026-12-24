"""Read-only MCP scholarly audit engine for the eShia / Usul16 corpus.

Uses lazy attribute export so running ``python -m eshia_research.mcp.server``
does not eagerly pre-import ``eshia_research.mcp.server`` and emit a ``runpy``
RuntimeWarning on stderr.
"""

from __future__ import annotations

from typing import Any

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


def __getattr__(name: str) -> Any:
    if name in __all__:
        from eshia_research.mcp import server as _server

        return getattr(_server, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
