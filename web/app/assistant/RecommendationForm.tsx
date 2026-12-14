"use client";

import Link from "next/link";
import { useActionState } from "react";
import { LoaderCircle } from "lucide-react";
import { Field, inputClass } from "@/components/form";
import { recommend } from "./actions";

export default function RecommendationForm() {
  const [state, action, pending] = useActionState(recommend, undefined);

  return (
    <div className="grid gap-8 lg:grid-cols-2">
      <form action={action} className="card flex flex-col gap-4 p-5 sm:p-6">
        <Field id="interests" label="What would you like to learn?" error={state?.fieldError}>
          <textarea
            id="interests"
            name="interests"
            rows={5}
            required
            minLength={3}
            maxLength={500}
            defaultValue={state?.interests}
            autoComplete="off"
            aria-invalid={Boolean(state?.fieldError)}
            aria-describedby={state?.fieldError ? "interests-error" : undefined}
            className={inputClass}
          />
        </Field>
        <button type="submit" disabled={pending} className="btn-primary w-fit">
          {pending && <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden />}
          {pending ? "Finding courses…" : "Get recommendations"}
        </button>
        {state?.error && <p role="alert" className="text-sm font-semibold text-red-700">{state.error}</p>}
      </form>
      {state?.result && (
        <section aria-labelledby="recommendations" aria-live="polite">
          <h2 id="recommendations" className="text-xl font-bold">Recommended courses</h2>
          {state.result.mode === "mock" && <p className="mt-1 text-sm text-muted">Demo recommendations</p>}
          {state.result.recommendations.length ? (
            <ul className="mt-4 grid gap-3">
              {state.result.recommendations.map((item) => (
                <li key={item.courseId} className="card p-4">
                  <Link className="link font-semibold" href={`/courses/${encodeURIComponent(item.courseId)}`}>{item.title}</Link>
                  <p className="mt-1 text-sm text-ink-soft">{item.reason}</p>
                </li>
              ))}
            </ul>
          ) : <p className="mt-3 text-ink-soft">There are no available courses to recommend right now.</p>}
        </section>
      )}
    </div>
  );
}
