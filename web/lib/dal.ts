import "server-only";
import { cache } from "react";
import { redirect } from "next/navigation";
import { apiFetch } from "@/lib/api";
import { needsRefresh, renewAccess } from "@/lib/auth-tokens";
import { loginUrl } from "@/lib/safe-next";
import { readSessionCookies, saveAccessToken } from "@/lib/session";
import type { CurrentUser } from "@/lib/types";

type SessionState =
  | { status: "guest" }
  | { status: "expired" }
  | { status: "ok"; user: CurrentUser; token: string };

async function readUser(res: Response, token: string): Promise<SessionState> {
  if (res.status === 401) return { status: "expired" };
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return { status: "ok", user: (await res.json()) as CurrentUser, token };
}

/** Next.js only permits cookie writes from a Server Action or Route Handler. */
export const getSession = cache(async (writeCookie = false): Promise<SessionState> => {
  const { access, refresh } = await readSessionCookies();
  if (access && (!refresh || !needsRefresh(access))) {
    const res = await apiFetch("/me", { token: access });
    if (res.status !== 401 || !refresh) return readUser(res, access);
  }
  if (!refresh) return { status: "guest" };

  const renewed = await renewAccess(refresh);
  if (renewed.status === "invalid") return { status: "expired" };
  if (renewed.status === "unavailable") throw new Error("The session service is temporarily unavailable");
  const token = renewed.token.access_token;
  const session = await readUser(await apiFetch("/me", { token }), token);
  if (writeCookie && session.status === "ok") await saveAccessToken(renewed.token);
  return session;
});

export async function getOptionalUser(): Promise<CurrentUser | null> {
  const session = await getSession();
  return session.status === "ok" ? session.user : null;
}

/** For pages and Server Actions that require sign-in; `next` is where to return afterwards. */
export async function verifySession(next: string): Promise<{ user: CurrentUser; token: string }> {
  const session = await getSession();
  if (session.status === "ok") return { user: session.user, token: session.token };
  redirect(loginUrl(next, session.status === "expired" ? "expired" : "signin"));
}

/** For Server Actions: no redirect, just the token or null. */
export async function getTokenForAction(): Promise<{ user: CurrentUser; token: string } | null> {
  const session = await getSession(true);
  return session.status === "ok" ? { user: session.user, token: session.token } : null;
}

/**
 * Admin pages: a guest goes to sign-in, a student gets `null` and the page shows
 * "Insufficient permissions" (spec 5.4). The role is checked here, not only in proxy.ts.
 */
export async function verifyAdmin(next: string): Promise<{ user: CurrentUser; token: string } | null> {
  const session = await verifySession(next);
  return session.user.role === "admin" ? session : null;
}
