import type { NextRequest } from "next/server";
import { API_URL } from "@/lib/api";
import { checkOrigin, requireToken } from "@/lib/route-guard";

// This route is excluded from proxy.ts (matcher skips /api/), so Next.js never buffers or truncates
// the body: the file goes to the API as a stream (VID-06). The JWT stays on the server.

const PASS_HEADERS = ["content-type", "content-length"];

function lessonId(raw: string): string | null {
  return /^\d{1,18}$/.test(raw) ? raw : null;
}

export async function PUT(request: NextRequest, ctx: RouteContext<"/api/lessons/[id]/video">) {
  const token = requireToken(request);
  if (token instanceof Response) return token;
  const refused = checkOrigin(request);
  if (refused) return refused;

  const id = lessonId((await ctx.params).id);
  if (!id || !request.body) {
    return Response.json({ status: 404, title: "Not Found" }, { status: 404 });
  }

  const headers = new Headers({ Authorization: `Bearer ${token}` });
  const length = request.headers.get("content-length");
  if (length) headers.set("Content-Length", length);

  let upstream: Response;
  try {
    upstream = await fetch(`${API_URL}/lessons/${id}/video`, {
      method: "PUT",
      headers,
      body: request.body,
      // Required by Node's fetch to send a streaming body.
      duplex: "half",
      cache: "no-store",
    } as RequestInit & { duplex: "half" });
  } catch {
    return Response.json(
      { status: 503, title: "Service Unavailable", detail: "The service is temporarily unavailable" },
      { status: 503, headers: { "Content-Type": "application/problem+json" } },
    );
  }

  const out = new Headers({ "Cache-Control": "no-store" });
  for (const name of PASS_HEADERS) {
    const value = upstream.headers.get(name);
    if (value && name !== "content-length") out.set(name, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers: out });
}
