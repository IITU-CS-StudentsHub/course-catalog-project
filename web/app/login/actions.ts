"use server";

import { redirect } from "next/navigation";
import { apiFetch, readProblem } from "@/lib/api";
import { safeNext } from "@/lib/safe-next";
import { saveSession } from "@/lib/session";
import type { SessionToken } from "@/lib/auth-tokens";

export type LoginState = { error?: string; email?: string } | undefined;

export async function login(_prev: LoginState, formData: FormData): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const next = safeNext(formData.get("next"));

  if (!email || !password) {
    return { error: "Enter your e-mail and password", email };
  }

  const res = await apiFetch("/auth/login", {
    method: "POST",
    form: new URLSearchParams({ username: email, password }),
  });
  if (res.status === 429) {
    const seconds = Number(res.headers.get("Retry-After") ?? "900");
    const minutes = Math.max(1, Math.ceil(seconds / 60));
    return { error: `Too many failed attempts. Try again in ${minutes} min.`, email };
  }
  if (res.status === 401 || res.status === 422) {
    return { error: "Incorrect e-mail or password", email };
  }
  if (!res.ok) {
    const problem = await readProblem(res);
    return { error: problem?.detail ?? "Sign-in is unavailable right now. Try again later.", email };
  }
  await saveSession((await res.json()) as SessionToken);
  redirect(next);
}
