"use server";

import { redirect } from "next/navigation";
import { apiFetch, fieldErrors, readProblem } from "@/lib/api";
import { safeNext } from "@/lib/safe-next";
import { saveSession } from "@/lib/session";
import type { SessionToken } from "@/lib/auth-tokens";
import { MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH } from "./password-policy";

export type RegisterState =
  | {
      values?: { email: string; name: string };
      fieldErrors?: Record<string, string>;
      error?: string;
    }
  | undefined;

function validate(email: string, name: string, password: string): Record<string, string> {
  const errors: Record<string, string> = {};
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) errors.email = "Enter a valid e-mail address";
  if (name.trim().length < 2) errors.name = "Name must have at least 2 characters";
  const passwordLength = [...password].length;
  if (passwordLength < MIN_PASSWORD_LENGTH) errors.password = `Password must be at least ${MIN_PASSWORD_LENGTH} characters`;
  if (passwordLength > MAX_PASSWORD_LENGTH) errors.password = `Password must be at most ${MAX_PASSWORD_LENGTH} characters`;
  return errors;
}

export async function register(_prev: RegisterState, formData: FormData): Promise<RegisterState> {
  const email = String(formData.get("email") ?? "").trim();
  const name = String(formData.get("name") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const next = safeNext(formData.get("next"));
  const values = { email, name };

  // Same rules as the API: the server answer is still the authority (UI-02).
  const local = validate(email, name, password);
  if (Object.keys(local).length) return { values, fieldErrors: local };

  const res = await apiFetch("/auth/register", { method: "POST", json: { email, name, password } });
  if (res.status === 409) {
    return { values, fieldErrors: { email: "This e-mail is already registered" } };
  }
  if (res.status === 422) {
    return { values, fieldErrors: fieldErrors(await readProblem(res)) };
  }
  if (!res.ok) {
    return { values, error: "Registration is unavailable right now. Try again later." };
  }
  await saveSession((await res.json()) as SessionToken);
  redirect(next);
}
