import type { NextRequest } from "next/server";
import { apiFetch } from "@/lib/api";
import { checkOrigin, requireToken } from "@/lib/route-guard";

export async function POST(request: NextRequest) {
  const token = requireToken(request);
  if (token instanceof Response) return token;
  const refused = checkOrigin(request);
  if (refused) return refused;

  const upstream = await apiFetch("/ws/ticket", { method: "POST", token });
  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "Content-Type": upstream.headers.get("content-type") ?? "application/json",
      "Cache-Control": "no-store",
    },
  });
}
