import "server-only";
import { cookies } from "next/headers";

export const SESSION_COOKIE = "session";
// The cookie outlives the 15-minute token on purpose: an expired token is then detected
// by the API (401) and the user sees "Session expired" (FR-04) instead of a silent sign-out.
const COOKIE_MAX_AGE = 12 * 60 * 60;

// The token is stored in an httpOnly cookie: the page's JavaScript can't read it (SEC-07).
export async function saveToken(token: string) {
  (await cookies()).set(SESSION_COOKIE, token, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: COOKIE_MAX_AGE,
  });
}

export async function readToken(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE)?.value;
}

export async function deleteSession() {
  (await cookies()).delete(SESSION_COOKIE);
}
