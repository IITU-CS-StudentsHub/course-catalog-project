import { apiFetch } from "@/lib/api";
import { routeProblem } from "@/lib/route-guard";

export async function GET(_: Request, context: RouteContext<"/api/lessons/[id]/poster">) {
  const { id } = await context.params;
  if (!/^[1-9]\d{0,18}$/.test(id)) return routeProblem(404, "lesson-not-found", "Lesson not found");
  return apiFetch(`/lessons/${id}/poster`);
}
