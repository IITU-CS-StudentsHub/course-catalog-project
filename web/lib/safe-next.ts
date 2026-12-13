/**
 * SEC-07: `next` may only be a path inside this site.
 * Rejects absolute URLs (https://…), protocol-relative (//host), backslashes and control characters.
 */
export function safeNext(value: unknown, fallback = "/my-courses"): string {
  if (typeof value !== "string" || value.length === 0 || value.length > 512) return fallback;
  if (!value.startsWith("/") || value.startsWith("//")) return fallback;
  if (/[\\\u0000-\u001f\u007f]/.test(value)) return fallback;
  try {
    const url = new URL(value, "http://internal.invalid");
    if (url.origin !== "http://internal.invalid") return fallback;
    return url.pathname + url.search + url.hash;
  } catch {
    return fallback;
  }
}

export function loginUrl(next: string, reason?: "expired" | "signin"): string {
  const params = new URLSearchParams({ next: safeNext(next, "/") });
  if (reason) params.set("reason", reason);
  return `/login?${params.toString()}`;
}
