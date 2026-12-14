"use client";

import Link from "next/link";
import { useActionState } from "react";
import { Field, inputClass } from "@/components/form";
import { retrieve } from "./actions";

export default function RetrievalForm({ kind }: { kind: "search" | "ask" }) {
  const [state, action, pending] = useActionState(retrieve.bind(null, kind), undefined);
  const search = kind === "search";
  return (
    <section className="card flex min-w-0 flex-col gap-4 p-5" aria-labelledby={`${kind}-title`}>
      <h2 id={`${kind}-title`} className="text-xl font-bold">{search ? "Semantic search" : "Ask about the catalog"}</h2>
      <form action={action} className="flex flex-col gap-3">
        <Field id={`${kind}-query`} label={search ? "What do you want to find?" : "Your question"} error={state?.error}>
          <input id={`${kind}-query`} name="query" type={search ? "search" : "text"} className={inputClass}
            required minLength={search ? 2 : 3} maxLength={search ? 200 : 500} autoComplete="off"
            defaultValue={state?.value} aria-invalid={Boolean(state?.error)}
            aria-describedby={state?.error ? `${kind}-query-error` : undefined} />
        </Field>
        <button type="submit" disabled={pending} className="btn-primary w-fit">
          {pending ? "Working…" : search ? "Search" : "Ask"}
        </button>
      </form>
      <div aria-live="polite">
        {state?.answer && <p className="whitespace-pre-line text-ink-soft">{state.answer}</p>}
        {state?.matches && (
          state.matches.length ? <ul className="mt-3 grid gap-2">
            {state.matches.map((item) => (
              <li key={item.courseId} className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2">
                <Link href={`/courses/${encodeURIComponent(item.courseId)}`} className="link font-semibold">{item.title}</Link>
                {search && <span className="text-sm text-muted">{Math.round(item.score * 100)}% similarity</span>}
              </li>
            ))}
          </ul> : search && <p className="text-ink-soft">No courses match this search.</p>
        )}
      </div>
    </section>
  );
}
