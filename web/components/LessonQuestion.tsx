"use client";

import { useActionState } from "react";
import { askLesson } from "@/app/courses/[id]/actions";
import { clock } from "@/lib/format";
import { Field, inputClass } from "@/components/form";

export default function LessonQuestion({ lessonId, seek }: { lessonId: number; seek: (seconds: number) => void }) {
  const [state, action, pending] = useActionState(askLesson.bind(null, lessonId), undefined);
  return (
    <form action={action} className="card flex flex-col gap-3 p-4">
      <Field id="lesson-question" label="Ask about this lesson" error={state?.error}>
        <input id="lesson-question" name="question" required minLength={3} maxLength={500} autoComplete="off"
          defaultValue={state?.question} className={inputClass} aria-invalid={Boolean(state?.error)}
          aria-describedby={state?.error ? "lesson-question-error" : undefined} />
      </Field>
      <button type="submit" className="btn-outline w-fit" disabled={pending}>{pending ? "Looking up…" : "Ask lesson"}</button>
      <div aria-live="polite">
        {state?.answer && <p className="whitespace-pre-line text-ink-soft">{state.answer}</p>}
        {state?.citations && state.citations.length > 0 && (
          <ul className="mt-3 flex flex-wrap gap-2">
            {state.citations.map(({ startSeconds, endSeconds }, index) => (
              <li key={`${startSeconds}-${endSeconds}-${index}`}>
                <button type="button" className="btn-outline" onClick={() => seek(startSeconds)}>
                  Jump to {clock(startSeconds)}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </form>
  );
}
