import "server-only";
import { cookies } from "next/headers";
import { ApiError, apiFetch, readProblem } from "@/lib/api";
import { authCookie, REFRESH_COOKIE, SESSION_COOKIE } from "@/lib/auth-tokens";
import type { AccessToken, SessionToken } from "@/lib/auth-tokens";

export async function saveAccessToken(token: AccessToken) {
  (await cookies()).set(SESSION_COOKIE, token.access_token, authCookie(token.expires_in));
}

export async function saveSession(tokens: SessionToken) {
  const store = await cookies();
  store.set(SESSION_COOKIE, tokens.access_token, authCookie(tokens.expires_in));
  store.set(REFRESH_COOKIE, tokens.refresh_token, authCookie(tokens.refresh_expires_in));
}

export async function readSessionCookies() {
  const store = await cookies();
  return { access: store.get(SESSION_COOKIE)?.value, refresh: store.get(REFRESH_COOKIE)?.value };
}

export async function deleteSession() {
  const store = await cookies();
  const refresh = store.get(REFRESH_COOKIE)?.value;
  if (refresh) {
    const response = await apiFetch("/auth/logout", {
      method: "POST", token: refresh, signal: AbortSignal.timeout(5000),
    });
    if (!response.ok && response.status !== 401) throw new ApiError(response.status, await readProblem(response));
  }
  store.delete(SESSION_COOKIE);
  store.delete(REFRESH_COOKIE);
}
