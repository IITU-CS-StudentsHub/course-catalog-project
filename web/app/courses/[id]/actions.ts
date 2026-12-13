"use server";

import { apiFetch, readProblem } from "@/lib/api";
import { getTokenForAction } from "@/lib/dal";
import type { ActionResult, Course } from "@/lib/types";

// Every Server Action checks the session itself (proxy.ts is not protection).
// Next.js compares the Origin of a Server Action request with the Host before running it (SEC-07).

async function failure(res: Response): Promise<ActionResult<never>> {
  const problem = await readProblem(res);
  return { ok: false, status: res.status, message: problem?.detail ?? problem?.title ?? "Request failed" };
}

const SIGN_IN_REQUIRED: ActionResult<never> = { ok: false, status: 401, message: "Sign in required" };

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
