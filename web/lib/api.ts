import "server-only";
import type { Problem } from "@/lib/types";

/** API address for the Next.js server (in Compose: http://api:8000). Never sent to the browser. */
export const API_URL = process.env.API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  problem: Problem | null;

  constructor(status: number, problem: Problem | null) {
    super(problem?.detail ?? problem?.title ?? `API error: ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.problem = problem;
  }
}

type ApiOptions = {
  method?: string;
  token?: string;
  json?: unknown;
  text?: string;
  form?: URLSearchParams;
  headers?: Record<string, string>;
  signal?: AbortSignal;
};

/** Low-level call: returns the Response, never throws on HTTP errors. */
export async function apiFetch(path: string, options: ApiOptions = {}): Promise<Response> {
  const headers: Record<string, string> = { ...options.headers };
  let body: BodyInit | undefined;
  if (options.token) headers.Authorization = `Bearer ${options.token}`;
  if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  } else if (options.text !== undefined) {
    body = options.text;
  } else if (options.form) {
    body = options.form;
  }
  try {
    return await fetch(`${API_URL}${path}`, {
      method: options.method ?? "GET",
      headers,
      body,
      cache: "no-store",
      signal: options.signal,
    });
  } catch {
    // The API is unreachable: answer like the API would, so callers show a message (UI-01).
    const problem: Problem = {
      type: "https://example.com/problems/service-unavailable",
      title: "Service Unavailable",
      status: 503,
      detail: "The service is temporarily unavailable. Try again in a moment.",
    };
    return new Response(JSON.stringify(problem), {
      status: 503,
      headers: { "Content-Type": "application/problem+json" },
    });
  }
}

export async function readProblem(res: Response): Promise<Problem | null> {
  try {
    const data = (await res.json()) as Problem;
    return typeof data?.status === "number" ? data : null;
  } catch {
    return null;
  }
}

/** JSON call that throws ApiError on any non-2xx status. */
export async function apiJson<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const res = await apiFetch(path, options);
  if (!res.ok) throw new ApiError(res.status, await readProblem(res));
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** Field errors of a 422 Problem as { field: message }. */
export function fieldErrors(problem: Problem | null): Record<string, string> {
  const result: Record<string, string> = {};
  for (const err of problem?.errors ?? []) {
    if (!(err.field in result)) result[err.field] = err.message;
  }
  return result;
}
