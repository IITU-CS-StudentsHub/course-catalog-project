"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { createTag, deleteTag, saveCourseTags } from "@/app/admin/actions";
import { Field, inputClass } from "@/components/form";
import type { ActionResult, Course, PopularTag } from "@/lib/types";

export default function AdminTags({ courses, tags }: { courses: Course[]; tags: PopularTag[] }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [courseId, setCourseId] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [slug, setSlug] = useState("");
  const [name, setName] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);

  function submit<T>(action: () => Promise<ActionResult<T>>, success: string, after?: () => void) {
    setErrors({});
    setMessage(null);
    startTransition(async () => {
      const result = await action();
      if (result.ok) {
        after?.();
        setMessage({ text: success, ok: true });
        router.refresh();
      } else {
        setErrors(result.fieldErrors ?? {});
        if (!Object.keys(result.fieldErrors ?? {}).length) setMessage({ text: result.message, ok: false });
      }
    });
  }

  function pickCourse(id: string) {
    setCourseId(id);
    setSelected(courses.find((course) => course.id === id)?.tags.map((tag) => tag.slug) ?? []);
  }

  return (
    <section aria-labelledby="tags-heading" className="mt-10 flex flex-col gap-4">
      <h2 id="tags-heading" className="text-2xl font-bold">Course tags</h2>
      {message && <p role={message.ok ? "status" : "alert"} className={message.ok ? "text-emerald-800" : "text-red-700"}>{message.text}</p>}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card flex flex-col gap-4 p-5">
          <form onSubmit={(event) => {
            event.preventDefault();
            submit(() => createTag(slug.trim(), name.trim()), "Tag created.", () => { setSlug(""); setName(""); });
          }} className="flex flex-col gap-3">
            <Field id="tag-name" label="Tag name" error={errors.name}>
              <input id="tag-name" className={inputClass} value={name} onChange={(event) => setName(event.target.value)}
                required minLength={2} maxLength={40} autoComplete="off"
                aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "tag-name-error" : undefined} />
            </Field>
            <Field id="tag-slug" label="Tag slug" error={errors.slug}>
              <input id="tag-slug" className={inputClass} value={slug} onChange={(event) => setSlug(event.target.value)}
                required maxLength={40} autoComplete="off" pattern="[a-z0-9]+(?:-[a-z0-9]+)*"
                aria-invalid={Boolean(errors.slug)} aria-describedby={errors.slug ? "tag-slug-error" : undefined} />
            </Field>
            <button type="submit" disabled={pending} className="btn-primary w-fit">Create tag</button>
          </form>
          {tags.length ? (
            <ul className="divide-y divide-line">
              {tags.map((tag) => (
                <li key={tag.slug} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                  <span>{tag.name} ({tag.coursesCount})</span>
                  <button type="button" className="btn-ghost !text-red-700" disabled={pending}
                    aria-label={`Delete tag ${tag.name}`}
                    onClick={() => {
                      if (window.confirm(`Delete “${tag.name}” from the catalog and all courses?`)) {
                        submit(() => deleteTag(tag.slug), "Tag deleted.", () => setSelected((all) => all.filter((item) => item !== tag.slug)));
                      }
                    }}
                  >
                    Delete
                  </button>
                </li>
              ))}
            </ul>
          ) : <p className="text-sm text-muted">No tags have been created yet.</p>}
        </div>
        <form onSubmit={(event) => {
          event.preventDefault();
          submit(() => saveCourseTags(courseId, selected), "Course tags saved.");
        }} className="card flex flex-col gap-3 p-5">
          <Field id="tag-course" label="Assign tags to a course">
            <select id="tag-course" className={inputClass} value={courseId} onChange={(event) => pickCourse(event.target.value)} required>
              <option value="">Select a course</option>
              {courses.map((course) => <option key={course.id} value={course.id}>{course.title}</option>)}
            </select>
          </Field>
          {courseId && (
            <fieldset className="flex flex-col gap-2">
              <legend className="font-semibold">Tags</legend>
              {tags.map((tag) => (
                <label key={tag.slug} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={selected.includes(tag.slug)} onChange={(event) => {
                    setSelected(event.target.checked ? [...selected, tag.slug] : selected.filter((item) => item !== tag.slug));
                  }} />
                  {tag.name}
                </label>
              ))}
              {errors.tags && <p role="alert" className="text-sm text-red-700">{errors.tags}</p>}
            </fieldset>
          )}
          <button type="submit" disabled={!courseId || pending} className="btn-primary w-fit">Save course tags</button>
        </form>
      </div>
    </section>
  );
}
