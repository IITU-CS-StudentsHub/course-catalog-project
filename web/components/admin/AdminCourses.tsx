"use client";

import { useState, useTransition } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Pencil, Plus, Trash2, Video } from "lucide-react";
import { deleteCourse, saveCourse, type CourseForm } from "@/app/admin/actions";
import { Field } from "@/components/form";
import Modal from "@/components/admin/Modal";
import { humanDuration } from "@/lib/format";
import { loginUrl } from "@/lib/safe-next";
import type { Course } from "@/lib/types";

const EMPTY: CourseForm = { id: "", title: "", description: "", credits: 3, isElective: false, level: "beginner" };
const SLUG = /^[a-z0-9]+(-[a-z0-9]+)*$/;

function validate(form: CourseForm, creating: boolean): Record<string, string> {
  const errors: Record<string, string> = {};
  if (creating && (!form.id || !SLUG.test(form.id) || form.id.length > 64)) {
    errors.id = "Use lowercase letters, digits and single hyphens (up to 64 characters)";
  }
  if (form.title.trim().length < 3 || form.title.trim().length > 120) errors.title = "Title must have 3 to 120 characters";
  if (form.description.length > 2000) errors.description = "At most 2000 characters";
  if (!Number.isInteger(form.credits) || form.credits < 1 || form.credits > 60) errors.credits = "Credits must be 1 to 60";
  return errors;
}

function CourseEditor({
  course,
  onDone,
}: {
  course: Course | null;
  onDone: (saved: Course) => void;
}) {
  const router = useRouter();
  const creating = course === null;
  const [form, setForm] = useState<CourseForm>(
    course
      ? { title: course.title, description: course.description, credits: course.credits, isElective: course.isElective, level: course.level }
      : EMPTY,
  );
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function set<K extends keyof CourseForm>(key: K, value: CourseForm[K]) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const local = validate(form, creating);
    setErrors(local);
    setMessage(null);
    if (Object.keys(local).length) return;
    startTransition(async () => {
      const result = await saveCourse({ ...form, title: form.title.trim() }, course?.id ?? null);
      if (result.ok) return onDone(result.data);
      if (result.status === 401) return router.push(loginUrl("/admin/courses", "expired"));
      if (result.status === 409) setErrors({ id: "A course with this id already exists" });
      else if (result.fieldErrors && Object.keys(result.fieldErrors).length) setErrors(result.fieldErrors);
      else setMessage(result.message);
    });
  }

  const err = (name: string) => (errors[name] ? { "aria-invalid": true, "aria-describedby": `${name}-error` } : {});

  return (
    <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
      {creating && (
        <Field id="id" label="Course id (URL slug)" error={errors.id} hint="For example: intro-to-databases. It cannot be changed later.">
          <input id="id" className="input" value={form.id} onChange={(e) => set("id", e.target.value.toLowerCase())} maxLength={64} required {...err("id")} />
        </Field>
      )}
      <Field id="title" label="Title" error={errors.title}>
        <input id="title" className="input" value={form.title} onChange={(e) => set("title", e.target.value)} maxLength={120} required {...err("title")} />
      </Field>
      <Field id="description" label="Description" error={errors.description} hint={`${form.description.length} / 2000`}>
        <textarea
          id="description"
          className="input min-h-28"
          value={form.description}
          onChange={(e) => set("description", e.target.value)}
          maxLength={2000}
          {...err("description")}
        />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="credits" label="Credits" error={errors.credits}>
          <input
            id="credits"
            type="number"
            min={1}
            max={60}
            className="input"
            value={Number.isNaN(form.credits) ? "" : form.credits}
            onChange={(e) => set("credits", e.target.valueAsNumber)}
            {...err("credits")}
          />
        </Field>
        <Field id="level" label="Level" error={errors.level}>
          <select id="level" className="input" value={form.level} onChange={(e) => set("level", e.target.value)}>
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
          </select>
        </Field>
      </div>
      <label className="flex items-center gap-3 text-[15px]">
        <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={form.isElective} onChange={(e) => set("isElective", e.target.checked)} />
        Elective course
      </label>
      {message && (
        <p role="alert" className="text-sm font-semibold text-red-700">
          {message}
        </p>
      )}
      <div className="flex justify-end gap-3 border-t border-line pt-4">
        <button type="submit" disabled={pending} className="btn-primary">
          {pending ? "Saving…" : creating ? "Create course" : "Save changes"}
        </button>
      </div>
    </form>
  );
}

export default function AdminCourses({ courses }: { courses: Course[] }) {
  const router = useRouter();
  const [editing, setEditing] = useState<Course | "new" | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function onDelete(course: Course) {
    if (!window.confirm(`Delete “${course.title}” with all its lessons and videos? This cannot be undone.`)) return;
    setError(null);
    startTransition(async () => {
      const result = await deleteCourse(course.id);
      if (result.ok) {
        setNotice(`“${course.title}” was deleted.`);
        router.refresh();
      } else if (result.status === 409) setError(`“${course.title}” has enrollments and cannot be deleted.`);
      else setError(result.message);
    });
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-ink-soft">{courses.length} courses</p>
        <button type="button" className="btn-primary" onClick={() => setEditing("new")}>
          <Plus className="h-4 w-4" aria-hidden /> New course
        </button>
      </div>
      <div aria-live="polite">
        {notice && <p className="rounded-md bg-emerald-50 p-3 text-sm font-semibold text-emerald-800">{notice}</p>}
      </div>
      {error && (
        <p role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-sm font-semibold text-red-800">
          {error}
        </p>
      )}

      {courses.length === 0 ? (
        <div className="rounded-lg border border-dashed border-line p-10 text-center">
          <p className="font-bold">No courses yet</p>
          <p className="text-ink-soft">Create the first course to fill the catalog.</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-line">
          <table className="w-full min-w-[760px] text-left text-[15px]">
            <thead className="bg-surface text-sm text-ink-soft">
              <tr>
                <th scope="col" className="px-4 py-3 font-semibold">Course</th>
                <th scope="col" className="px-4 py-3 font-semibold">Level</th>
                <th scope="col" className="px-4 py-3 font-semibold">Credits</th>
                <th scope="col" className="px-4 py-3 font-semibold">Lessons</th>
                <th scope="col" className="px-4 py-3 font-semibold">Enrolled</th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {courses.map((course) => (
                <tr key={course.id} className="align-top">
                  <td className="px-4 py-3">
                    <Link href={`/courses/${course.id}`} className="font-semibold hover:underline">
                      {course.title}
                    </Link>
                    <p className="text-sm text-muted">
                      {course.id} · {course.isElective ? "Elective" : "Required"}
                    </p>
                  </td>
                  <td className="px-4 py-3 capitalize">{course.level}</td>
                  <td className="px-4 py-3">{course.credits}</td>
                  <td className="px-4 py-3">
                    {course.lessonsCount}
                    {course.lessonsCount > 0 && <span className="text-sm text-muted"> · {humanDuration(course.durationSeconds)}</span>}
                  </td>
                  <td className="px-4 py-3">{course.enrolledCount}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1">
                      <Link href={`/admin/courses/${course.id}/lessons`} className="btn-ghost !px-2.5 !py-1.5 text-sm">
                        <Video className="h-4 w-4" aria-hidden /> Lessons
                      </Link>
                      <button type="button" onClick={() => setEditing(course)} className="btn-ghost !px-2.5 !py-1.5 text-sm" aria-label={`Edit ${course.title}`}>
                        <Pencil className="h-4 w-4" aria-hidden /> Edit
                      </button>
                      <button
                        type="button"
                        disabled={pending}
                        onClick={() => onDelete(course)}
                        className="btn-ghost !px-2.5 !py-1.5 text-sm !text-red-700 hover:!bg-red-50"
                        aria-label={`Delete ${course.title}`}
                      >
                        <Trash2 className="h-4 w-4" aria-hidden /> Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal
        open={editing !== null}
        title={editing === "new" ? "New course" : "Edit course"}
        onClose={() => setEditing(null)}
      >
        {editing !== null && (
          <CourseEditor
            key={editing === "new" ? "new" : editing.id}
            course={editing === "new" ? null : editing}
            onDone={(saved) => {
              setEditing(null);
              setNotice(`“${saved.title}” was saved.`);
              router.refresh();
            }}
          />
        )}
      </Modal>
    </div>
  );
}
