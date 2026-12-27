"""The tools on the public API, open to every client without an account.

Caddy strips `/api`, so `https://usul16.com/api/mcp` arrives here as `/mcp`:

    /mcp                 Streamable HTTP MCP
    /mcp-sse/sse         MCP over SSE, for older clients
    /tools/<name>        the same tools as plain REST
    /tools/openapi.json  OpenAPI 3.1 for ChatGPT actions and similar

Everything served here is read-only, which is why any origin may call it.
"""

from __future__ import annotations

import inspect
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import APIRouter, FastAPI, Query, Response
from fastapi.openapi.utils import get_openapi
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, ConfigDict, Field, create_model
from pydantic.fields import FieldInfo
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse, RedirectResponse
from starlette.routing import Mount, Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from eshia_research.mcp.server import PUBLIC_SITE_URL, build_mcp_server
from eshia_research.mcp.tools import REMOTE_LIMITS, TOOLS, Tool, call_tool, cancel_waiting_jobs

MCP_PATH, SSE_PATH, TOOLS_PATH = "/mcp", "/mcp-sse", "/tools"
_JSON = "application/json; charset=utf-8"

# The rebinding check protects servers on a private machine. This one is public,
# stands behind a proxy and must answer to its public host name and any origin.
_PUBLIC = TransportSecuritySettings(enable_dns_rebinding_protection=False)


class OpenCORS:
    """Any origin may call the tool routes; every other route keeps the app's own policy."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        if scope["type"] != "http" or not any(
            path == root or path.startswith(f"{root}/") for root in (MCP_PATH, SSE_PATH, TOOLS_PATH)
        ):
            return await self.app(scope, receive, send)

        cors = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
            # `*` does not cover Authorization, so a preflight gets back what it asked for.
            "Access-Control-Allow-Headers": Headers(scope=scope).get("access-control-request-headers") or "*",
            "Access-Control-Expose-Headers": "Mcp-Session-Id",
            "Access-Control-Max-Age": "86400",
        }
        if scope["method"] == "OPTIONS":
            return await Response(status_code=204, headers=cors)(scope, receive, send)

        async def send_with_cors(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(cors)
            await send(message)

        await self.app(scope, receive, send_with_cors)


# --- MCP ------------------------------------------------------------------------------


@asynccontextmanager
async def mcp_lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Run the MCP server for as long as the app runs. A session manager runs only once, so each start builds one."""
    server = build_mcp_server(**REMOTE_LIMITS)
    server.streamable_http_app(stateless_http=True, transport_security=_PUBLIC)
    app.state.mcp_http = server.session_manager.handle_request
    app.state.mcp_sse = server.sse_app(message_path="/messages", transport_security=_PUBLIC)
    try:
        async with server.session_manager.run():
            yield
    finally:
        app.state.mcp_http = app.state.mcp_sse = None
        cancel_waiting_jobs()


async def _forward(name: str, scope: Scope, receive: Receive, send: Send) -> None:
    handler = getattr(scope["app"].state, name, None) or JSONResponse({"error": "MCP is not running."}, 503)
    await handler(scope, receive, send)


class _StreamableHTTP:
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Someone opening the endpoint in a browser wants the setup page, not a protocol error.
        if scope["method"] == "GET" and "text/html" in Headers(scope=scope).get("accept", ""):
            return await RedirectResponse(f"{PUBLIC_SITE_URL}/mcp", 302)(scope, receive, send)
        await _forward("mcp_http", scope, receive, send)


class _LegacySSE:
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # The SDK serves messages only under a trailing slash, which proxies like Next.js strip.
        if scope["path"] == f"{SSE_PATH}/messages":
            scope = {**scope, "path": f"{SSE_PATH}/messages/"}

        async def send_unbuffered(message: Message) -> None:
            if message["type"] == "http.response.start":
                # A proxy that compresses the stream holds its events back.
                MutableHeaders(scope=message)["Cache-Control"] = "no-store, no-transform"
            await send(message)

        await _forward("mcp_sse", scope, receive, send_unbuffered)


# --- REST -----------------------------------------------------------------------------


class ToolResponse(BaseModel):
    """What a tool found. The remaining fields depend on the tool."""

    model_config = ConfigDict(extra="allow")

    status: str | None = Field(
        None,
        description="`ok`, `not_found`, `error`, `busy`, or `running`: repeat the identical call to collect the result.",
    )
    error: str | None = Field(None, description="What went wrong, when status is `error`.")


async def _answer(tool: Tool, arguments: dict[str, Any]) -> Response:
    return Response(await call_tool(tool, arguments, **REMOTE_LIMITS), media_type=_JSON)


def _endpoint(tool: Tool):
    parameters = tool.signature.parameters.values()
    if tool.method == "POST":
        fields = {p.name: (p.annotation, ... if p.default is p.empty else p.default) for p in parameters}
        name = "".join(word.title() for word in tool.name.split("_"))
        body = create_model(f"{name}Request", __config__=ConfigDict(extra="forbid"), **fields)

        async def endpoint(request):
            return await _answer(tool, request.model_dump())

        signature = [inspect.Parameter("request", inspect.Parameter.KEYWORD_ONLY, annotation=body)]
    else:

        async def endpoint(**arguments: Any):
            return await _answer(tool, arguments)

        def as_query(p: inspect.Parameter) -> inspect.Parameter:
            described = [m.description for m in p.annotation.__metadata__ if isinstance(m, FieldInfo) and m.description]
            return p.replace(kind=p.KEYWORD_ONLY, annotation=Annotated[p.annotation, Query(description=described[-1])])

        signature = [as_query(p) for p in parameters]
    endpoint.__signature__ = inspect.Signature(signature)  # type: ignore[attr-defined]
    return endpoint


router = APIRouter(prefix=TOOLS_PATH, tags=["Usul16 Hadith & Rijal Tools"])
for _tool in TOOLS:
    router.add_api_route(
        f"/{_tool.name}",
        _endpoint(_tool),
        methods=[_tool.method],
        operation_id=_tool.name,
        summary=_tool.title,
        description=_tool.summary,
        response_model=None,
        responses={200: {"model": ToolResponse, "description": "The tool's answer as JSON."}},
    )


def _plain(schema: Any) -> Any:
    """Optional values as plain types: they may simply be left out, and some importers reject `null` unions."""
    if isinstance(schema, list):
        return [_plain(child) for child in schema]
    if not isinstance(schema, dict):
        return schema
    choices = [choice for choice in schema.get("anyOf", []) if choice != {"type": "null"}]
    if len(choices) == 1:
        schema = {**choices[0], **{key: value for key, value in schema.items() if key != "anyOf"}}
        if schema.get("default", ...) is None:
            del schema["default"]
    return {key: _plain(value) for key, value in schema.items()}


@router.get("/openapi.json", include_in_schema=False)
def tools_openapi() -> JSONResponse:
    schema = get_openapi(
        title="Usul16 Hadith & Rijal Tools",
        version="1.0.0",
        openapi_version="3.1.0",
        summary="Read-only research over 107 Shia hadith books, their chains and the rijal books.",
        description=(
            "No key, no account, read-only. Start with query_topic_hadiths. When an answer has status `running`, "
            f"repeat the identical call to collect it. Guide: {PUBLIC_SITE_URL}/mcp"
        ),
        routes=router.routes,
        tags=[{"name": router.tags[0], "description": "Search, read, count and cross-examine."}],
        servers=[{"url": f"{PUBLIC_SITE_URL}/api", "description": "Usul16 Production API"}],
    )
    for path in schema["paths"].values():
        for operation in path.values():
            operation["responses"].pop("422", None)
    for unused in ("HTTPValidationError", "ValidationError"):
        schema["components"]["schemas"].pop(unused, None)
    return JSONResponse(_plain(schema))


def mount_tools(app: FastAPI) -> None:
    """Serve all three protocols on `app`, which must have been given `mcp_lifespan`."""
    app.include_router(router)
    # Both spellings, since clients do not follow a redirect with a POST.
    app.router.routes += [
        Route(MCP_PATH, _StreamableHTTP(), include_in_schema=False),
        Route(f"{MCP_PATH}/", _StreamableHTTP(), include_in_schema=False),
        Mount(SSE_PATH, _LegacySSE()),
    ]
    app.add_middleware(OpenCORS)
