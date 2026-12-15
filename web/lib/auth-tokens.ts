import "server-only";
import { apiFetch } from "@/lib/api";

export const SESSION_COOKIE = "session";
export const REFRESH_COOKIE = "session_refresh";

export type AccessToken = { access_token: string; expires_in: number };
export type SessionToken = AccessToken & { refresh_token: string; refresh_expires_in: number };

export function authCookie(maxAge: number) {
  return { httpOnly: true, secure: true, sameSite: "lax" as const, path: "/", maxAge };
}

/** This reads only a timing hint. The API still authenticates every access token. */
export function needsRefresh(token: string | undefined): boolean {
  if (!token) return true;
  const payload = token.split(".")[1];
  if (!payload) return true;
  try {
    const { exp } = JSON.parse(Buffer.from(payload, "base64url").toString()) as { exp?: number };
    return typeof exp !== "number" || exp * 1000 <= Date.now() + 10_000;
  } catch {
    return true;
  }
}

type RefreshResult = { status: "ok"; token: AccessToken } | { status: "invalid" } | { status: "unavailable" };

export async function renewAccess(refreshToken: string): Promise<RefreshResult> {
  const response = await apiFetch("/auth/refresh", {
    method: "POST", token: refreshToken, signal: AbortSignal.timeout(5000),
  });
  if (response.status === 401) return { status: "invalid" };
  if (!response.ok) return { status: "unavailable" };
  return { status: "ok", token: (await response.json()) as AccessToken };
}
