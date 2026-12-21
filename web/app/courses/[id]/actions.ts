"use server";

import { apiFetch, fieldErrors, readProblem } from "@/lib/api";
import { getTokenForAction } from "@/lib/dal";
import type { ActionResult, CertificateRecord, Course, CourseProgress, OwnReview } from "@/lib/types";

// Every Server Action checks the session itself (proxy.ts is not protection).
// Next.js compares the Origin of a Server Action request with the Host before running it (SEC-07).

async function failure(res: Response): Promise<ActionResult<never>> {
  const problem = await readProblem(res);
  return {
    ok: false, status: res.status, message: problem?.detail ?? problem?.title ?? "Request failed",
    fieldErrors: fieldErrors(problem),
  };
}

const SIGN_IN_REQUIRED: ActionResult<never> = { ok: false, status: 401, message: "Sign in required" };

export async function claimCertificate(courseId: string): Promise<ActionResult<CertificateRecord>> {
  const session = await getTokenForAction();
  if (!session) return SIGN_IN_REQUIRED;
  const res = await apiFetch(`/courses/${encodeURIComponent(courseId)}/certificate`, { method: "POST", token: session.token });
  if (!res.ok) return failure(res);
  return { ok: true, data: (await res.json()) as CertificateRecord };
}

export type LessonAnswerState = {
  question: string;
  error?: string;
  answer?: string;
  citations?: { startSeconds: number; endSeconds: number }[];
} | undefined;

export async function askLesson(lessonId: number, _: LessonAnswerState, form: FormData): Promise<LessonAnswerState> {
  const session = await getTokenForAction();
  const question = String(form.get("question") ?? "").trim();
  if (!session) return { question, error: "Sign in again to ask about this lesson." };
  if (!Number.isSafeInteger(lessonId) || lessonId < 1) return { question, error: "Lesson not found." };
  const response = await apiFetch(`/lessons/${lessonId}/ask`, {
    method: "POST", token: session.token, json: { question },
  });
  if (!response.ok) {
    const problem = await readProblem(response);
    return { question, error: fieldErrors(problem).question ?? problem?.detail ?? "Try again in a moment." };
  }
  const answer = (await response.json()) as { answer: string; citations: { startSeconds: number; endSeconds: number }[] };
  return { question, ...answer };
}

export async function likeCourse(courseId: string): Promise<ActionResult<{ likes: number }>> {
  const session = await getTokenForAction();
  if (!session) return SIGN_IN_REQUIRED;
  const res = await apiFetch(`/courses/${encodeURIComponent(courseId)}/like`, {
    method: "POST",
    token: session.token,
  });
  if (!res.ok) return failure(res);
  const course = (await res.json()) as Course;
  return { ok: true, data: { likes: course.likes } };
}

export async function unlikeCourse(courseId: string): Promise<ActionResult<{ likes: number }>> {
  const session = await getTokenForAction();
  if (!session) return SIGN_IN_REQUIRED;
  const res = await apiFetch(`/courses/${encodeURIComponent(courseId)}/like`, {
    method: "DELETE",
    token: session.token,
  });
  if (!res.ok) return failure(res);
  const course = (await res.json()) as Course;
  return { ok: true, data: { likes: course.likes } };
}

export async function enrollInCourse(
  courseId: string,
): Promise<ActionResult<{ enrollmentId: number; enrolledCount: number }>> {
  const session = await getTokenForAction();
  if (!session) return SIGN_IN_REQUIRED;
  const res = await apiFetch("/enrollments", {
    method: "POST",
    token: session.token,
    json: { courseId },
  });
  if (!res.ok) return failure(res);
  const enrollment = (await res.json()) as { id: number };
  const course = await apiFetch(`/courses/${encodeURIComponent(courseId)}`);
  const enrolledCount = course.ok ? ((await course.json()) as Course).enrolledCount : 0;
  return { ok: true, data: { enrollmentId: enrollment.id, enrolledCount } };
}

export async function cancelEnrollment(
  enrollmentId: number,
  courseId: string,
): Promise<ActionResult<{ enrolledCount: number }>> {
  const session = await getTokenForAction();
  if (!session) return SIGN_IN_REQUIRED;
  if (!Number.isInteger(enrollmentId) || enrollmentId < 1) {
    return { ok: false, status: 422, message: "Invalid enrollment" };
  }
  const res = await apiFetch(`/enrollments/${enrollmentId}`, { method: "DELETE", token: session.token });
  if (!res.ok) return failure(res);
  const course = await apiFetch(`/courses/${encodeURIComponent(courseId)}`);
  const enrolledCount = course.ok ? ((await course.json()) as Course).enrolledCount : 0;
  return { ok: true, data: { enrolledCount } };
}

export async function setLessonCompleted(lessonId: number, completed: boolean): Promise<ActionResult<CourseProgress>> {
  const session = await getTokenForAction();
  if (!session) return SIGN_IN_REQUIRED;
  if (!Number.isSafeInteger(lessonId) || lessonId < 1 || typeof completed !== "boolean") {
    return { ok: false, status: 422, message: "Invalid lesson progress" };
  }
  const res = await apiFetch(`/lessons/${lessonId}/progress`, {
    method: "PUT",
    token: session.token,
    json: { completed },
  });
  if (!res.ok) return failure(res);
  return { ok: true, data: (await res.json()) as CourseProgress };
}

export async function changeFavorite(courseId: string, save: boolean): Promise<ActionResult<null>> {
  const session = await getTokenForAction();
  if (!session) return SIGN_IN_REQUIRED;
  const res = await apiFetch(`/favorites/${encodeURIComponent(courseId)}`, {
    method: save ? "POST" : "DELETE",
    token: session.token,
  });
  if (!res.ok && !(save && res.status === 409) && !(!save && res.status === 404)) return failure(res);
  return { ok: true, data: null };
}

export async function submitReview(
  courseId: string, rating: number, comment: string, edit: boolean,
): Promise<ActionResult<OwnReview>> {
  const session = await getTokenForAction();
  if (!session) return SIGN_IN_REQUIRED;
  const path = `/courses/${encodeURIComponent(courseId)}/reviews`;
  const res = await apiFetch(edit ? `${path}/me` : path, {
    method: edit ? "PUT" : "POST", token: session.token, json: { rating, comment },
  });
  if (!res.ok) return failure(res);
  return { ok: true, data: (await res.json()) as OwnReview };
}
