"use server";

import { apiFetch, fieldErrors, readProblem } from "@/lib/api";
import { getTokenForAction } from "@/lib/dal";
import type { ActionResult, Course, CourseTag, LessonAdmin } from "@/lib/types";

// Every admin action checks the session and the role itself (spec 5.4); the API checks again.

type FormResult<T> = ActionResult<T>;

async function adminToken(): Promise<string | FormResult<never>> {
  const session = await getTokenForAction();
  if (!session) return { ok: false, status: 401, message: "Sign in again" };
  if (session.user.role !== "admin") return { ok: false, status: 403, message: "Admin role required" };
  return session.token;
}

async function failure(res: Response): Promise<FormResult<never>> {
  const problem = await readProblem(res);
  return {
    ok: false,
    status: res.status,
    message: problem?.detail ?? problem?.title ?? "Request failed",
    fieldErrors: fieldErrors(problem),
  };
}

export type CourseForm = {
  id?: string;
  title: string;
  description: string;
  credits: number;
  isElective: boolean;
  level: string;
};

export async function saveCourse(form: CourseForm, existingId: string | null): Promise<FormResult<Course>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  const { id, ...rest } = form;
  const res = existingId
    ? await apiFetch(`/courses/${encodeURIComponent(existingId)}`, { method: "PUT", token, json: rest })
    : await apiFetch("/courses", { method: "POST", token, json: { id, ...rest } });
  if (!res.ok) return failure(res);
  return { ok: true, data: (await res.json()) as Course };
}

export async function deleteCourse(courseId: string): Promise<FormResult<null>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  const res = await apiFetch(`/courses/${encodeURIComponent(courseId)}`, { method: "DELETE", token });
  if (!res.ok) return failure(res);
  return { ok: true, data: null };
}

export type LessonForm = {
  title: string;
  description: string;
  durationSeconds?: number;
  position: number | null;
  isPreview: boolean;
};

export async function saveLesson(
  courseId: string,
  form: LessonForm,
  lessonId: number | null,
): Promise<FormResult<LessonAdmin>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  const res = lessonId
    ? await apiFetch(`/lessons/${lessonId}`, { method: "PUT", token, json: form })
    : await apiFetch(`/courses/${encodeURIComponent(courseId)}/lessons`, { method: "POST", token, json: form });
  if (!res.ok) return failure(res);
  return { ok: true, data: (await res.json()) as LessonAdmin };
}

export async function deleteLesson(lessonId: number): Promise<FormResult<null>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  if (!Number.isInteger(lessonId) || lessonId < 1) return { ok: false, status: 422, message: "Invalid lesson" };
  const res = await apiFetch(`/lessons/${lessonId}`, { method: "DELETE", token });
  if (!res.ok) return failure(res);
  return { ok: true, data: null };
}

export async function createTag(slug: string, name: string): Promise<FormResult<CourseTag>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  const res = await apiFetch("/tags", { method: "POST", token, json: { slug, name } });
  if (!res.ok) return failure(res);
  return { ok: true, data: (await res.json()) as CourseTag };
}

export async function deleteTag(slug: string): Promise<FormResult<null>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  const res = await apiFetch(`/tags/${encodeURIComponent(slug)}`, { method: "DELETE", token });
  if (!res.ok) return failure(res);
  return { ok: true, data: null };
}

export async function saveCourseTags(courseId: string, tags: string[]): Promise<FormResult<CourseTag[]>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  const res = await apiFetch(`/courses/${encodeURIComponent(courseId)}/tags`, { method: "PUT", token, json: { tags } });
  if (!res.ok) return failure(res);
  return { ok: true, data: (await res.json()) as CourseTag[] };
}

export async function setReviewVisibility(reviewId: number, isHidden: boolean): Promise<FormResult<null>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  if (!Number.isSafeInteger(reviewId) || reviewId < 1) return { ok: false, status: 422, message: "Invalid review" };
  const res = await apiFetch(`/reviews/${reviewId}`, { method: "PATCH", token, json: { isHidden } });
  if (!res.ok) return failure(res);
  return { ok: true, data: null };
}

export async function revokeCertificate(code: string): Promise<FormResult<null>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  const res = await apiFetch(`/admin/certificates/${encodeURIComponent(code)}/revoke`, { method: "POST", token });
  return res.ok ? { ok: true, data: null } : failure(res);
}

export async function loadTranscript(lessonId: number): Promise<FormResult<{ transcriptText: string | null }>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  const res = await apiFetch(`/lessons/${lessonId}/transcript`, { token });
  if (!res.ok) return failure(res);
  return { ok: true, data: (await res.json()) as { transcriptText: string | null } };
}

export async function writeTranscript(lessonId: number, text: string | null): Promise<FormResult<null>> {
  const token = await adminToken();
  if (typeof token !== "string") return token;
  const res = await apiFetch(`/lessons/${lessonId}/transcript`, text === null
    ? { method: "DELETE", token }
    : { method: "PUT", token, text, headers: { "Content-Type": text.trimStart().startsWith("WEBVTT") ? "text/vtt" : "text/plain" } });
  return res.ok ? { ok: true, data: null } : failure(res);
}
