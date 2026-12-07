"use server";

import { redirect } from "next/navigation";
import { apiFetch, fieldErrors, readProblem } from "@/lib/api";
import { getCourse } from "@/lib/courses";
import { getTokenForAction } from "@/lib/dal";
import { loginUrl } from "@/lib/safe-next";
import type { CourseMatch } from "@/lib/types";

type Recommendation = { courseId: string; reason: string };
type Result = { recommendations: Recommendation[]; mode: "mock" | "live"; model: string };

export type AssistantState = {
  interests: string;
  error?: string;
  fieldError?: string;
  result?: Omit<Result, "recommendations"> & { recommendations: (Recommendation & { title: string })[] };
} | undefined;

export async function recommend(_: AssistantState, form: FormData): Promise<AssistantState> {
  const session = await getTokenForAction();
  if (!session) redirect(loginUrl("/assistant", "expired"));
  const interests = String(form.get("interests") ?? "").trim();
  const response = await apiFetch("/ai/recommend", { method: "POST", token: session.token, json: { interests } });
  if (response.status === 401) redirect(loginUrl("/assistant", "expired"));
  if (!response.ok) {
    const problem = await readProblem(response);
    const error = fieldErrors(problem).interests;
    return error ? { interests, fieldError: error } : {
      interests,
      error: problem?.detail ?? "Recommendations are temporarily unavailable. Try again in a moment.",
    };
  }
  const result = (await response.json()) as Result;
  const recommendations = await Promise.all(result.recommendations.map(async (item) => {
    const course = await getCourse(item.courseId).catch(() => undefined);
    return { ...item, title: course?.title ?? item.courseId };
  }));
  return { interests, result: { ...result, recommendations } };
}

export type RetrievalState = { value: string; error?: string; matches?: CourseMatch[]; answer?: string } | undefined;

export async function retrieve(kind: "search" | "ask", _: RetrievalState, form: FormData): Promise<RetrievalState> {
  const session = await getTokenForAction();
  if (!session) redirect(loginUrl("/assistant", "expired"));
  const value = String(form.get("query") ?? "").trim();
  const response = kind === "search"
    ? await apiFetch(`/search?${new URLSearchParams({ q: value })}`, { token: session.token })
    : await apiFetch("/ai/ask", { method: "POST", token: session.token, json: { question: value } });
  if (response.status === 401) redirect(loginUrl("/assistant", "expired"));
  if (!response.ok) {
    const problem = await readProblem(response);
    const fields = fieldErrors(problem);
    return { value, error: fields.q ?? fields.question ?? problem?.detail ?? "Try again in a moment." };
  }
  if (kind === "search") return { value, matches: (await response.json()) as CourseMatch[] };
  const result = (await response.json()) as { answer: string; sources: CourseMatch[] };
  return { value, answer: result.answer, matches: result.sources };
}
