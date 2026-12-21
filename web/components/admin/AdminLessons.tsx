"use client";

import { useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Eye, Pencil, Plus, Trash2, Upload } from "lucide-react";
import { deleteLesson, saveLesson, type LessonForm } from "@/app/admin/actions";
import { Field } from "@/components/form";
import Modal from "@/components/admin/Modal";
import TranscriptEditor from "@/components/admin/TranscriptEditor";
import { clock, fileSize } from "@/lib/format";
import { loginUrl } from "@/lib/safe-next";
import type { LessonAdmin } from "@/lib/types";
import { precheckVideo, uploadVideo, VIDEO_ACCEPT } from "@/lib/upload";
import { useCourseEvents } from "@/lib/use-course-events";

type Props = { courseId: string; lessons: LessonAdmin[]; maxVideoMb: number };

function StatusBadge({ lesson }: { lesson: LessonAdmin }) {
  if (lesson.hasVideo) {
    return <span className="chip bg-emerald-50 text-emerald-800">Ready · {lesson.videoType?.toUpperCase()}</span>;
  }
  if (lesson.videoStatus === "processing") return <span className="chip bg-amber-50 text-amber-800">Processing…</span>;
  if (lesson.videoStatus === "failed") return <span className="chip bg-red-50 text-red-800">Failed</span>;
  return <span className="chip bg-surface text-ink-soft">No video · draft</span>;
}

function ProgressBar({ percent }: { percent: number }) {
  return (
    <div className="flex items-center gap-2" role="status" aria-live="polite">
      <div
        className="h-2 w-28 overflow-hidden rounded-full bg-line"
        role="progressbar"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Upload progress"
      >
        <div className="h-full bg-brand-600 transition-[width]" style={{ width: `${percent}%` }} />
      </div>
      <span className="text-sm text-ink-soft">{percent}%</span>
    </div>
  );
}

function LessonEditor({
  courseId,
  lesson,
  maxVideoMb,
  onSaved,
}: {
  courseId: string;
  lesson: LessonAdmin | null;
  maxVideoMb: number;
  onSaved: (message: string, close: boolean) => void;
}) {
  const router = useRouter();
  const [current, setCurrent] = useState<LessonAdmin | null>(lesson);
  const [form, setForm] = useState({
    title: lesson?.title ?? "",
    description: lesson?.description ?? "",
    minutes: lesson ? Math.floor(lesson.durationSeconds / 60) : 5,
    seconds: lesson ? lesson.durationSeconds % 60 : 0,
    position: lesson ? String(lesson.position) : "",
    isPreview: lesson?.isPreview ?? false,
  });
  const [file, setFile] = useState<File | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [pending, startTransition] = useTransition();
  const busy = pending || progress !== null;
  const ready = Boolean(lesson?.hasVideo || current?.hasVideo);

  function validate(): Record<string, string> {
    const e: Record<string, string> = {};
    const total = form.minutes * 60 + form.seconds;
    if (form.title.trim().length < 3 || form.title.trim().length > 120) e.title = "Title must have 3 to 120 characters";
    if (form.description.length > 2000) e.description = "At most 2000 characters";
    if (!ready && (!Number.isInteger(form.minutes) || !Number.isInteger(form.seconds) || form.minutes < 0 || form.seconds < 0 || form.seconds > 59 || total < 1 || total > 21600)) {
      e.durationSeconds = "Duration must be from 0:01 to 6:00:00";
    }
    if (form.position && !/^[1-9]\d{0,3}$/.test(form.position)) e.position = "Order must be a positive number";
    if (file) {
      const problem = precheckVideo(file, maxVideoMb);
      if (problem) e.video = problem;
    }
    return e;
  }

  function submit(ev: React.FormEvent) {
    ev.preventDefault();
    const local = validate();
    setErrors(local);
    setMessage(null);
    if (Object.keys(local).length) return;
    const payload: LessonForm = {
      title: form.title.trim(),
      description: form.description,
      durationSeconds: ready ? undefined : form.minutes * 60 + form.seconds,
      position: form.position ? Number(form.position) : null,
      isPreview: form.isPreview,
    };
    startTransition(async () => {
      const result = await saveLesson(courseId, payload, current?.id ?? null);
      if (!result.ok) {
        if (result.status === 401) return router.push(loginUrl(`/admin/courses/${courseId}/lessons`, "expired"));
        if (result.fieldErrors && Object.keys(result.fieldErrors).length) setErrors(result.fieldErrors);
        else setMessage(result.message);
        return;
      }
      setCurrent(result.data);
      if (!file) return onSaved(`“${result.data.title}” was saved.`, true);
      // VID-06: the video goes in a second request after the lesson exists.
      setProgress(0);
      const upload = await uploadVideo(result.data.id, file, setProgress);
      setProgress(null);
      if (upload.ok) return onSaved(`“${result.data.title}” was saved. The video is processing.`, true);
      if (upload.status === 401) return router.push(loginUrl(`/admin/courses/${courseId}/lessons`, "expired"));
      setErrors({ video: `${upload.message}. The lesson was saved as a draft — choose another file.` });
      onSaved(`“${result.data.title}” was saved as a draft.`, false);
    });
  }

  const invalid = (name: string) => (errors[name] ? { "aria-invalid": true, "aria-describedby": `${name}-error` } : {});

  return (
    <>
    <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
      <Field id="title" label="Title" error={errors.title}>
        <input id="title" className="input" value={form.title} maxLength={120} onChange={(e) => setForm({ ...form, title: e.target.value })} {...invalid("title")} />
      </Field>
      <Field id="description" label="Description" error={errors.description}>
        <textarea id="description" className="input min-h-24" value={form.description} maxLength={2000} onChange={(e) => setForm({ ...form, description: e.target.value })} {...invalid("description")} />
      </Field>
      {ready ? <p className="text-sm text-ink-soft">Video duration: {clock((lesson ?? current)!.durationSeconds)}</p> :
      <fieldset className="flex flex-col gap-1.5">
        <legend className="mb-1.5 text-[15px] font-semibold">Duration</legend>
        <div className="flex items-center gap-2">
          <label htmlFor="minutes" className="sr-only">Minutes</label>
          <input id="minutes" type="number" min={0} max={360} className="input !w-24" value={Number.isNaN(form.minutes) ? "" : form.minutes} onChange={(e) => setForm({ ...form, minutes: e.target.valueAsNumber })} {...invalid("durationSeconds")} />
          <span className="text-ink-soft">min</span>
          <label htmlFor="seconds" className="sr-only">Seconds</label>
          <input id="seconds" type="number" min={0} max={59} className="input !w-24" value={Number.isNaN(form.seconds) ? "" : form.seconds} onChange={(e) => setForm({ ...form, seconds: e.target.valueAsNumber })} {...invalid("durationSeconds")} />
          <span className="text-ink-soft">sec</span>
        </div>
        {errors.durationSeconds && (
          <p id="durationSeconds-error" role="alert" className="text-sm font-semibold text-red-700">
            {errors.durationSeconds}
          </p>
        )}
      </fieldset>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="position" label="Order (optional)" error={errors.position} hint="Empty: goes last. Occupied order shifts following lessons down.">
          <input id="position" inputMode="numeric" className="input" value={form.position} onChange={(e) => setForm({ ...form, position: e.target.value })} {...invalid("position")} />
        </Field>
        <label className="flex items-center gap-3 self-end pb-3 text-[15px]">
          <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={form.isPreview} onChange={(e) => setForm({ ...form, isPreview: e.target.checked })} />
          Free preview (any signed-in user)
        </label>
      </div>
      <Field
        id="video"
        label={current?.hasVideo ? "Replace video (optional)" : "Video file"}
        error={errors.video}
        hint={`MP4 or WebM, up to ${maxVideoMb} MB.`}
      >
        <input
          id="video"
          type="file"
          accept={VIDEO_ACCEPT}
          disabled={busy}
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="block w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:font-semibold file:text-brand-700 hover:file:bg-brand-100"
          {...invalid("video")}
        />
      </Field>
      {progress !== null && <ProgressBar percent={progress} />}
      {message && (
        <p role="alert" className="text-sm font-semibold text-red-700">
          {message}
        </p>
      )}
      <div className="flex justify-end gap-3 border-t border-line pt-4">
        <button type="submit" disabled={busy} aria-busy={busy} className="btn-primary">
          {progress !== null ? "Uploading…" : pending ? "Saving…" : current ? "Save lesson" : "Create lesson"}
        </button>
      </div>
    </form>
    {current && <TranscriptEditor lessonId={current.id} />}
    </>
  );
}

function RowUpload({ lesson, maxVideoMb, onDone }: { lesson: LessonAdmin; maxVideoMb: number; onDone: (message: string, ok: boolean) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [progress, setProgress] = useState<number | null>(null);

  async function onFile(file: File | undefined) {
    if (!file) return;
    const problem = precheckVideo(file, maxVideoMb);
    if (problem) return onDone(`${lesson.title}: ${problem}`, false);
    setProgress(0);
    const result = await uploadVideo(lesson.id, file, setProgress);
    setProgress(null);
    if (input.current) input.current.value = "";
    onDone(result.ok ? `Video of “${lesson.title}” was uploaded.` : `${lesson.title}: ${result.message}`, result.ok);
  }

  if (progress !== null) return <ProgressBar percent={progress} />;
  return (
    <>
      <input ref={input} type="file" accept={VIDEO_ACCEPT} className="sr-only" id={`file-${lesson.id}`} onChange={(e) => onFile(e.target.files?.[0])} tabIndex={-1} />
      <button type="button" onClick={() => input.current?.click()} className="btn-ghost !px-2.5 !py-1.5 text-sm">
        <Upload className="h-4 w-4" aria-hidden /> {lesson.hasVideo ? "Replace video" : "Upload video"}
      </button>
    </>
  );
}

export default function AdminLessons({ courseId, lessons, maxVideoMb }: Props) {
  const router = useRouter();
  useCourseEvents({ courseId, signedIn: true, initialLikes: 0, initialEnrolled: 0, refreshOnReconnect: true });
  const [editing, setEditing] = useState<LessonAdmin | "new" | null>(null);
  const [notice, setNotice] = useState<{ text: string; ok: boolean } | null>(null);
  const [pending, startTransition] = useTransition();

  function report(text: string, ok: boolean) {
    setNotice({ text, ok });
    router.refresh();
  }

  function onDelete(lesson: LessonAdmin) {
    if (!window.confirm(`Delete “${lesson.title}” with its video and progress marks? This cannot be undone.`)) return;
    startTransition(async () => {
      const result = await deleteLesson(lesson.id);
      report(result.ok ? `“${lesson.title}” was deleted.` : result.message, result.ok);
    });
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-ink-soft">
          {lessons.length} lessons · {lessons.filter((l) => l.hasVideo).length} with video · MP4 or WebM up to {maxVideoMb} MB
        </p>
        <button type="button" className="btn-primary" onClick={() => setEditing("new")}>
          <Plus className="h-4 w-4" aria-hidden /> New lesson
        </button>
      </div>
      <div aria-live="polite">
        {notice && (
          <p className={`rounded-md p-3 text-sm font-semibold ${notice.ok ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-800"}`}>
            {notice.text}
          </p>
        )}
      </div>

      {lessons.length === 0 ? (
        <div className="rounded-lg border border-dashed border-line p-10 text-center">
          <p className="font-bold">No lessons yet</p>
          <p className="text-ink-soft">Create a lesson, then upload its video. Students see a lesson once it has a video.</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-line">
          <table className="w-full min-w-[820px] text-left text-[15px]">
            <thead className="bg-surface text-sm text-ink-soft">
              <tr>
                <th scope="col" className="px-4 py-3 font-semibold">#</th>
                <th scope="col" className="px-4 py-3 font-semibold">Lesson</th>
                <th scope="col" className="px-4 py-3 font-semibold">Duration</th>
                <th scope="col" className="px-4 py-3 font-semibold">Size</th>
                <th scope="col" className="px-4 py-3 font-semibold">Video</th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {lessons.map((lesson) => (
                <tr key={lesson.id} className="align-middle">
                  <td className="px-4 py-3 text-ink-soft">{lesson.position}</td>
                  <td className="px-4 py-3">
                    <p className="font-semibold">{lesson.title}</p>
                    {lesson.isPreview && (
                      <span className="chip mt-1 gap-1 bg-brand-50 text-brand-700">
                        <Eye className="h-3.5 w-3.5" aria-hidden /> Preview
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 tabular-nums">{clock(lesson.durationSeconds)}</td>
                  <td className="px-4 py-3 tabular-nums">{fileSize(lesson.videoSize)}</td>
                  <td className="px-4 py-3">
                    <StatusBadge lesson={lesson} />
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center justify-end gap-1">
                      <RowUpload lesson={lesson} maxVideoMb={maxVideoMb} onDone={report} />
                      <button type="button" onClick={() => setEditing(lesson)} className="btn-ghost !px-2.5 !py-1.5 text-sm" aria-label={`Edit ${lesson.title}`}>
                        <Pencil className="h-4 w-4" aria-hidden /> Edit
                      </button>
                      <button
                        type="button"
                        disabled={pending}
                        onClick={() => onDelete(lesson)}
                        className="btn-ghost !px-2.5 !py-1.5 text-sm !text-red-700 hover:!bg-red-50"
                        aria-label={`Delete ${lesson.title}`}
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

      <Modal open={editing !== null} title={editing === "new" ? "New lesson" : "Edit lesson"} onClose={() => setEditing(null)}>
        {editing !== null && (
          <LessonEditor
            key={editing === "new" ? "new" : editing.id}
            courseId={courseId}
            lesson={editing === "new" ? null : lessons.find((lesson) => lesson.id === editing.id) ?? editing}
            maxVideoMb={maxVideoMb}
            onSaved={(text, close) => {
              if (close) setEditing(null);
              report(text, close);
            }}
          />
        )}
      </Modal>
    </div>
  );
}
