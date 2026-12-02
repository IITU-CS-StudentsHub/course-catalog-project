import type { ReactNode } from "react";
import Link from "next/link";
import { LogoMark } from "@/components/Logo";

export const inputClass = "input";

/** A labelled field with an optional error message tied to the input via aria-describedby. */
export function Field({
  id,
  label,
  error,
  hint,
  children,
}: {
  id: string;
  label: string;
  error?: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[15px] font-semibold text-ink">
        {label}
      </label>
      {children}
      {hint && !error && (
        <p id={`${id}-hint`} className="text-sm text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} role="alert" className="text-sm font-semibold text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}

export function SubmitButton({ pending, children }: { pending: boolean; children: ReactNode }) {
  return (
    <button type="submit" disabled={pending} aria-busy={pending} className="btn-primary btn-lg w-full">
      {pending && <span aria-hidden className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />}
      {children}
    </button>
  );
}

/** The centred card used by the sign-in and registration pages. */
export function AuthCard({ title, subtitle, children, footer }: { title: string; subtitle?: ReactNode; children: ReactNode; footer: ReactNode }) {
  return (
    <div className="-mb-16 min-h-[calc(100vh-68px)] bg-surface px-4 py-10 sm:py-16">
      <div className="mx-auto w-full max-w-md">
        <div className="card p-6 shadow-[var(--shadow-card)] sm:p-8">
          <Link href="/" className="mb-6 flex justify-center" aria-label="Home">
            <LogoMark className="h-10 w-10" />
          </Link>
          <h1 className="text-center text-2xl font-bold tracking-tight">{title}</h1>
          {subtitle && <div className="mt-2 text-center text-ink-soft">{subtitle}</div>}
          <div className="mt-6">{children}</div>
        </div>
        <div className="mt-6 text-center text-ink-soft">{footer}</div>
      </div>
    </div>
  );
}
