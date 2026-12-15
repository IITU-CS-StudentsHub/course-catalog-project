import "server-only";
import type { NextRequest } from "next/server";
import { needsRefresh, REFRESH_COOKIE, renewAccess, SESSION_COOKIE } from "@/lib/auth-tokens";
import { saveAccessToken } from "@/lib/session";

/** The application's own origin (SEC-07). */
export const FRONTEND_ORIGIN = (process.env.FRONTEND_ORIGIN ?? "http://localhost:3000").replace(/\/$/, "");

export function routeProblem(status: number, slug: string, detail: string): Response {
  return Response.json(
    { type: `https://example.com/problems/${slug}`, title: slug, status, detail },
    { status, headers: { "Content-Type": "application/problem+json", "Cache-Control": "no-store" } },
  );
}

/** Route Handlers answer 401 instead of redirecting (VID-04): the caller is the player or an upload. */
export async function requireToken(request: NextRequest): Promise<string | Response> {
  const token = request.cookies.get(SESSION_COOKIE)?.value;
  const refresh = request.cookies.get(REFRESH_COOKIE)?.value;
  if (!token && !refresh) return routeProblem(401, "unauthorized", "Sign in required");
  if (request.method !== "GET" && request.method !== "HEAD") {
    const refused = checkOrigin(request);
    if (refused) return refused;
  }
  if (!refresh || !needsRefresh(token)) return token!;
  const renewed = await renewAccess(refresh);
  if (renewed.status === "invalid") return routeProblem(401, "unauthorized", "Session expired");
  if (renewed.status === "unavailable") return routeProblem(503, "service-unavailable", "The session service is unavailable");
  await saveAccessToken(renewed.token);
  return renewed.token.access_token;
}

/** CSRF protection for cookie-authenticated mutations: a missing or foreign Origin is refused. */
export function checkOrigin(request: NextRequest): Response | null {
  const origin = request.headers.get("origin");
  if (!origin || origin.replace(/\/$/, "") !== FRONTEND_ORIGIN) {
    return routeProblem(403, "forbidden", "Cross-site request refused");
  }
  return null;
}
