import { NextResponse, type NextRequest } from "next/server";
import { authCookie, needsRefresh, REFRESH_COOKIE, renewAccess, SESSION_COOKIE } from "@/lib/auth-tokens";

/**
 * SEC-06: a fresh CSP nonce and security headers on every HTML response.
 * Early redirect for protected pages when there is no session cookie at all.
 * This is only a hint: the real check is verifySession() in the page and every Server Action.
 * Route Handlers under /api (video upload/stream, ticket) are excluded from the matcher, so large
 * request bodies are never buffered or truncated here (VID-06).
 */

const PROTECTED_PREFIXES = ["/account", "/my-courses", "/favorites", "/assistant", "/admin"];

function originOf(url: string | undefined): string {
  if (!url) return "";
  try {
    return new URL(url).origin;
  } catch {
    return "";
  }
}

function wsOriginOf(url: string | undefined): string {
  if (!url) return "";
  try {
    const u = new URL(url);
    return `${u.protocol}//${u.host}`;
  } catch {
    return "";
  }
}

function buildCsp(nonce: string): string {
  const isDev = process.env.NODE_ENV === "development";
  const connect = ["'self'", originOf(process.env.NEXT_PUBLIC_API_URL), wsOriginOf(process.env.NEXT_PUBLIC_WS_URL)]
    .filter(Boolean)
    .join(" ");
  return [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' blob: data:",
    "font-src 'self' data:",
    "media-src 'self'",
    `connect-src ${connect}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

export async function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const access = request.cookies.get(SESSION_COOKIE)?.value;
  const refresh = request.cookies.get(REFRESH_COOKIE)?.value;

  if (
    (PROTECTED_PREFIXES.some((p) => pathname === p || pathname.startsWith(`${p}/`)) ||
      /^\/courses\/[^/]+\/lessons\/[^/]+$/.test(pathname)) &&
    !access && !refresh
  ) {
    const login = new URL("/login", request.url);
    login.searchParams.set("next", pathname + search);
    login.searchParams.set("reason", "signin");
    return NextResponse.redirect(login);
  }

  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const csp = buildCsp(nonce);

  // Renew before rendering the page so the Server Component and the browser get the same cookie.
  const renewal = request.method === "GET" && refresh && needsRefresh(access) ? await renewAccess(refresh) : null;
  if (renewal?.status === "ok") request.cookies.set(SESSION_COOKIE, renewal.token.access_token);

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);

  const response = NextResponse.next({ request: { headers: requestHeaders } });
  if (renewal?.status === "ok") {
    response.cookies.set(SESSION_COOKIE, renewal.token.access_token, authCookie(renewal.token.expires_in));
  }
  response.headers.set("Content-Security-Policy", csp);
  response.headers.set("X-Content-Type-Options", "nosniff");
  response.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  if (process.env.ENV === "production") {
    response.headers.set("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
  }
  return response;
}

export const config = {
  matcher: [
    {
      source: "/((?!api/|_next/static|_next/image|favicon.ico).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
