import "server-only";
import { cache } from "react";
import { redirect } from "next/navigation";
import { apiFetch } from "@/lib/api";
import { loginUrl } from "@/lib/safe-next";
import { readToken } from "@/lib/session";
import type { CurrentUser } from "@/lib/types";

type SessionState =
  | { status: "guest" }
  | { status: "expired" }
  | { status: "ok"; user: CurrentUser; token: string };

/** The real check: the API verifies the signature and looks the user up (proxy.ts is only a hint). */
export const getSession = cache(async (): Promise<SessionState> => {
  const token = await readToken();
  if (!token) return { status: "guest" };
  const res = await apiFetch("/me", { token });
  if (res.status === 401) return { status: "expired" };
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return { status: "ok", user: (await res.json()) as CurrentUser, token };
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
  const session = await getSession();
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
