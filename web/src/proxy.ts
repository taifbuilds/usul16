import { NextResponse, type NextRequest } from "next/server";

// Read at request time, on the server only. NEXT_PUBLIC_API_BASE_URL is the
// address the browser uses and would send this traffic out and back in again.
const API_BASE = (process.env.INTERNAL_API_URL ?? process.env.API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

/** `/mcp` is both the guide and an MCP endpoint: only a client that speaks the protocol gets the endpoint. */
function wantsGuide(request: NextRequest): boolean {
  if (request.method !== "GET" && request.method !== "HEAD") return false;
  const accept = request.headers.get("accept") ?? "";
  // Link previews, crawlers and in-app navigation send no more than */*.
  return accept.includes("text/html") || !/text\/event-stream|application\/json/.test(accept);
}

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (pathname === "/mcp" && wantsGuide(request)) return NextResponse.next();
  return NextResponse.rewrite(`${API_BASE}${pathname}${search}`);
}

export const config = { matcher: ["/mcp", "/mcp-sse/:path*"] };
