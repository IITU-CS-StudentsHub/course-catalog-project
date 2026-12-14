import { apiFetch } from "@/lib/api";
import { routeProblem } from "@/lib/route-guard";

export async function GET(_: Request, context: RouteContext<"/api/certificates/[code]/pdf">) {
  const { code } = await context.params;
  if (!/^[A-Za-z0-9_-]{22}$/.test(code)) return routeProblem(404, "certificate-not-found", "Certificate not found");
  return apiFetch(`/certificates/${code}/pdf`);
}
