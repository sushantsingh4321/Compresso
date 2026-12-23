import { NextResponse, type NextRequest } from "next/server";

/**
 * Optimistic routing only: checks whether a session cookie is present.
 * It is NOT an authorization check — the API validates the session on every request.
 */
const SESSION_COOKIE = process.env.COMPRESSO_SESSION_COOKIE ?? "compresso_session";

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);

  if (pathname.startsWith("/workspace") && !hasSession) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = `?next=${encodeURIComponent(pathname + search)}`;
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/workspace/:path*"],
};
