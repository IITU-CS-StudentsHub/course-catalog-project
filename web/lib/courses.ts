import "server-only";
import { ApiError, apiFetch, apiJson, readProblem } from "@/lib/api";
import { apiQueryString } from "@/lib/catalog";
import type { CatalogQuery, Course, FavoriteCourse } from "@/lib/types";

export function lessonPath(courseId: string, lessonId: number | string, seconds?: number): string {
  const path = `/courses/${encodeURIComponent(courseId)}/lessons/${encodeURIComponent(lessonId)}`;
  return seconds && seconds > 0 ? `${path}?t=${seconds}` : path;
}

export function getFavorites(token: string): Promise<FavoriteCourse[]> {
  return apiJson<FavoriteCourse[]>("/favorites", { token });
}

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
