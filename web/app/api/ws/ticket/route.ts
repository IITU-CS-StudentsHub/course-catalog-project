import type { NextRequest } from "next/server";
import { apiFetch } from "@/lib/api";
import { requireToken } from "@/lib/route-guard";

export async function POST(request: NextRequest) {
  const token = await requireToken(request);
  if (token instanceof Response) return token;

  const upstream = await apiFetch("/ws/ticket", { method: "POST", token });
  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "Content-Type": upstream.headers.get("content-type") ?? "application/json",
      "Cache-Control": "no-store",
    },
  });
}
