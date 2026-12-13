import "server-only";
import { ApiError, apiFetch, readProblem } from "@/lib/api";
import { apiQueryString } from "@/lib/catalog";
import type { CatalogQuery, Course } from "@/lib/types";

export async function getCoursePage(q: CatalogQuery): Promise<{ courses: Course[]; total: number }> {
  const res = await apiFetch(`/courses?${apiQueryString(q)}`);
  if (!res.ok) throw new ApiError(res.status, await readProblem(res));
  const total = Number(res.headers.get("X-Total-Count") ?? "0");
  return { courses: (await res.json()) as Course[], total };
}

export async function getCourse(id: string): Promise<Course | undefined> {
  const res = await apiFetch(`/courses/${encodeURIComponent(id)}`);
  if (res.status === 404) return undefined;
  if (!res.ok) throw new ApiError(res.status, await readProblem(res));
  return (await res.json()) as Course;
}
