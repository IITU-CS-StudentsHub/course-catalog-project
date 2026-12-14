import type { NextRequest } from "next/server";
import { apiFetch } from "@/lib/api";
import { checkOrigin, requireToken, routeProblem } from "@/lib/route-guard";

export async function PUT(request: NextRequest, context: RouteContext<"/api/lessons/[id]/position">) {
  const token = requireToken(request);
  if (token instanceof Response) return token;
  const refused = checkOrigin(request);
  if (refused) return refused;

  const { id } = await context.params;
  if (!/^[1-9]\d{0,15}$/.test(id) || !Number.isSafeInteger(Number(id))) {
    return routeProblem(404, "lesson-not-found", "Lesson not found");
  }
  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return routeProblem(422, "validation-error", "Expected a JSON playback position");
  }
  return apiFetch(`/lessons/${id}/position`, { method: "PUT", token, json: payload });
}
