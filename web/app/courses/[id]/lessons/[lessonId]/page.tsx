import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import LessonPlayer, { LessonEnrollButton } from "@/components/LessonPlayer";
import ProgressBar from "@/components/ProgressBar";
import { apiFetch, apiJson, ApiError, readProblem } from "@/lib/api";
import { getCourse, lessonPath } from "@/lib/courses";
import { verifySession } from "@/lib/dal";
import { clock } from "@/lib/format";
import type { CourseProgress, LessonDetail, LessonPublic } from "@/lib/types";

export const metadata: Metadata = { title: "Course lesson" };

export default async function LessonPage({ params, searchParams }: PageProps<"/courses/[id]/lessons/[lessonId]">) {
  const { id, lessonId } = await params;
  if (!/^[1-9]\d{0,15}$/.test(lessonId) || !Number.isSafeInteger(Number(lessonId))) notFound();
  const time = (await searchParams).t;
  const requestedTime = typeof time === "string" && /^\d{1,5}$/.test(time) ? Number(time) : undefined;
  const { token, user } = await verifySession(lessonPath(id, lessonId, requestedTime));
  const course = await getCourse(id);
  if (!course) notFound();

  const path = `/courses/${encodeURIComponent(course.id)}`;
  const [lessons, response, progress] = await Promise.all([
    apiJson<LessonPublic[]>(`${path}/lessons`, user.role === "admin" ? { token } : {}),
    apiFetch(`/lessons/${lessonId}`, { token }),
    apiJson<CourseProgress>(`${path}/progress`, { token }),
  ]);
  const index = lessons.findIndex((lesson) => lesson.id === Number(lessonId));
  if (index < 0 || response.status === 404) notFound();
  const lesson = lessons[index];
  const previous = lessons[index - 1];
  const next = lessons[index + 1];
  const needsEnrollment = response.status === 403;
  if (!needsEnrollment && !response.ok) throw new ApiError(response.status, await readProblem(response));
  const details = needsEnrollment ? null : (await response.json()) as LessonDetail;
  if (details && details.courseId !== course.id) notFound();
  const position = details?.hasVideo && progress.totalLessons > 0
    ? await apiJson<{ positionSeconds: number }>(`/lessons/${lessonId}/position`, { token })
    : null;
  const resume = position && {
    seconds: Math.min(requestedTime ?? position.positionSeconds, lesson.durationSeconds),
    maxSeconds: lesson.durationSeconds,
  };

  return (
    <div className="container-page flex max-w-5xl flex-col gap-6 py-8 md:py-12">
      <nav aria-label="Breadcrumb" className="text-sm">
        <Link href={path} className="link">{course.title}</Link>
      </nav>
      <header>
        <p className="text-sm font-semibold text-muted">Lesson {lesson.position} · {clock(lesson.durationSeconds)}</p>
        <h1 className="mt-1 text-3xl font-bold tracking-tight sm:text-4xl">{lesson.title}</h1>
      </header>
      {needsEnrollment ? (
        <div className="card flex flex-col gap-3 p-5">
          <h2 className="text-xl font-bold">Enrollment required</h2>
          <p className="text-ink-soft">Enroll in this course to watch the lesson.</p>
          <LessonEnrollButton courseId={course.id} />
        </div>
      ) : details?.hasVideo ? (
        <>
          <LessonPlayer
            key={`${lesson.id}:${requestedTime ?? ""}`}
            title={lesson.title}
            lessonId={lesson.id}
            completed={progress.totalLessons > 0 ? progress.completedLessonIds.includes(lesson.id) : null}
            resume={resume}
            hasPoster={details.hasPoster}
          />
          <ProgressBar {...progress} />
          {details.description && <p className="whitespace-pre-line text-ink-soft">{details.description}</p>}
        </>
      ) : (
        <p className="card p-5 text-ink-soft">This lesson has no video yet.</p>
      )}
      <nav aria-label="Lessons" className="flex flex-wrap gap-3">
        {previous && <Link href={lessonPath(course.id, previous.id)} className="btn-outline">Previous lesson</Link>}
        {next && <Link href={lessonPath(course.id, next.id)} className="btn-outline">Next lesson</Link>}
      </nav>
    </div>
  );
}
