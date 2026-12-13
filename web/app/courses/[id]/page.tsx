import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Award, BarChart3, Clock, Eye, Heart, Lock, MonitorPlay, PlayCircle, Shapes, Users } from "lucide-react";
import CourseActions from "@/components/CourseActions";
import CourseCard, { levelLabel } from "@/components/CourseCard";
import CourseThumb from "@/components/CourseThumb";
import { LogoMark } from "@/components/Logo";
import { apiJson } from "@/lib/api";
import { clock, humanDuration, plural } from "@/lib/format";
import { getCourse, getCoursePage } from "@/lib/courses";
import { getSession } from "@/lib/dal";
import type { EnrollmentDetail, LessonPublic } from "@/lib/types";

type Params = Promise<{ id: string }>;

const learners = (n: number) => `${n} ${n === 1 ? "learner" : "learners"}`;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const course = await getCourse((await params).id).catch(() => undefined);
  return { title: course?.title ?? "Course", description: course?.description.slice(0, 160) };
}

export default async function CoursePage({ params }: { params: Params }) {
  const { id } = await params;
  const course = await getCourse(id);
  if (!course) notFound();

  const session = await getSession();
  const user = session.status === "ok" ? session.user : null;
  let enrollmentId: number | null = null;
  if (session.status === "ok" && session.user.studentId !== null) {
    const mine = await apiJson<EnrollmentDetail[]>(`/students/${session.user.studentId}/enrollments`, {
      token: session.token,
    });
    enrollmentId = mine.find((e) => e.courseId === course.id)?.id ?? null;
  }
  // The public list: only lessons with a video, only public fields (Table 5.1).
  const lessons = await apiJson<LessonPublic[]>(`/courses/${encodeURIComponent(course.id)}/lessons`);
  const related = (await getCoursePage({ sort: "popular", page: 1, pageSize: 5, level: course.level })).courses
    .filter((c) => c.id !== course.id)
    .slice(0, 4);

  const facts = [
    { icon: BarChart3, title: `${levelLabel(course.level)} level`, text: course.level === "beginner" ? "No prior experience required" : "Some experience recommended" },
    { icon: Award, title: `${course.credits} credits`, text: "Counts toward your program" },
    { icon: Shapes, title: course.isElective ? "Elective" : "Required course", text: course.isElective ? "Choose it freely" : "Part of the core curriculum" },
    { icon: Heart, title: `${course.likes} likes`, text: `${learners(course.enrolledCount)} enrolled` },
  ];

  return (
    <>
      {/* Banner */}
      <section className="bg-gradient-to-br from-brand-50 via-white to-brand-50">
        <div className="container-page grid gap-10 pb-20 pt-8 lg:grid-cols-[1fr_380px] lg:pt-10">
          <div className="flex flex-col gap-5">
            <nav aria-label="Breadcrumb" className="text-sm text-ink-soft">
              <Link href="/" className="hover:underline">
                Home
              </Link>{" "}
              ›{" "}
              <Link href="/courses" className="hover:underline">
                Explore
              </Link>{" "}
              ›{" "}
              <Link href={`/courses?level=${course.level}`} className="hover:underline">
                {levelLabel(course.level)}
              </Link>
            </nav>
            <div className="flex items-center gap-2 text-ink-soft">
              <LogoMark className="h-6 w-6" />
              <span className="font-semibold">University Catalog</span>
            </div>
            <h1 className="text-3xl font-bold leading-tight tracking-tight sm:text-[44px]">{course.title}</h1>
            {/* User text is rendered as text, never as HTML (SEC-05). */}
            <p className="max-w-2xl text-lg text-ink-soft">{course.description}</p>
            <CourseActions
              courseId={course.id}
              initialLikes={course.likes}
              initialEnrolled={course.enrolledCount}
              signedIn={user !== null}
              canEnroll={user === null || user.studentId !== null}
              initialEnrollmentId={enrollmentId}
            />
          </div>
          <CourseThumb id={course.id} size="lg" className="hidden aspect-[4/3] w-full self-center rounded-xl shadow-[var(--shadow-card-hover)] lg:block" />
        </div>
      </section>

      {/* Key facts, overlapping the banner */}
      <div className="container-page -mt-12">
        <ul className="card grid divide-y divide-line shadow-[var(--shadow-card-hover)] sm:grid-cols-2 sm:divide-y-0 lg:grid-cols-4 lg:divide-x">
          {facts.map(({ icon: Icon, title, text }) => (
            <li key={title} className="flex items-start gap-3 p-5">
              <Icon className="mt-0.5 h-5 w-5 shrink-0 text-brand-600" aria-hidden />
              <div>
                <p className="font-bold">{title}</p>
                <p className="text-sm text-muted">{text}</p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      <div className="container-page grid gap-12 py-12 lg:grid-cols-[1fr_320px]">
        <div className="flex min-w-0 flex-col gap-12">
          <section aria-labelledby="about-title">
            <h2 id="about-title" className="text-2xl font-bold">
              About this course
            </h2>
            <p className="mt-3 whitespace-pre-line text-ink-soft">{course.description}</p>
          </section>

          <section aria-labelledby="lessons-title">
            <h2 id="lessons-title" className="text-2xl font-bold">
              Course content
            </h2>
            {lessons.length === 0 ? (
              <div className="mt-4 flex items-start gap-4 rounded-lg border border-dashed border-line p-6">
                <MonitorPlay className="h-8 w-8 shrink-0 text-brand-600" aria-hidden />
                <div>
                  <p className="font-bold">Video lessons are on the way</p>
                  <p className="text-ink-soft">Lessons appear here once the instructor publishes them.</p>
                </div>
              </div>
            ) : (
              <>
                <p className="mt-1 text-ink-soft">
                  {plural(lessons.length, "lesson")} · {humanDuration(course.durationSeconds)} of video
                </p>
                <ol className="mt-4 divide-y divide-line rounded-lg border border-line">
                  {lessons.map((lesson) => {
                    const open = lesson.isPreview || enrollmentId !== null;
                    return (
                      <li key={lesson.id} className="flex items-center gap-4 px-4 py-3.5">
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-sm font-semibold text-brand-700">
                          {lesson.position}
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="font-semibold">{lesson.title}</p>
                          {lesson.isPreview && (
                            <span className="chip mt-0.5 gap-1 bg-brand-50 text-brand-700">
                              <Eye className="h-3.5 w-3.5" aria-hidden /> Free preview
                            </span>
                          )}
                        </div>
                        <span className="text-sm tabular-nums text-ink-soft">{clock(lesson.durationSeconds)}</span>
                        {open ? (
                          <PlayCircle className="h-5 w-5 text-brand-600" aria-label="Available" />
                        ) : (
                          <Lock className="h-5 w-5 text-muted" aria-label="Enroll to unlock" />
                        )}
                      </li>
                    );
                  })}
                </ol>
              </>
            )}
          </section>
        </div>

        <aside className="flex flex-col gap-4" aria-label="Course details">
          <div className="card flex flex-col gap-3 p-5">
            <h2 className="text-lg font-bold">This course includes</h2>
            <ul className="flex flex-col gap-2 text-ink-soft">
              <li className="flex items-center gap-2">
                <MonitorPlay className="h-4 w-4 text-brand-600" aria-hidden />{" "}
                {course.lessonsCount ? `${plural(course.lessonsCount, "video lesson")} · ${humanDuration(course.durationSeconds)}` : "Video lessons"}
              </li>
              <li className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-brand-600" aria-hidden /> Learn at your own pace
              </li>
              <li className="flex items-center gap-2">
                <Users className="h-4 w-4 text-brand-600" aria-hidden /> {learners(course.enrolledCount)} already here
              </li>
              <li className="flex items-center gap-2">
                <Award className="h-4 w-4 text-brand-600" aria-hidden /> {course.credits} academic credits
              </li>
            </ul>
          </div>
        </aside>
      </div>

      {related.length > 0 && (
        <section className="container-page" aria-labelledby="related-title">
          <h2 id="related-title" className="text-2xl font-bold">
            More {levelLabel(course.level).toLowerCase()} courses
          </h2>
          <ul className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {related.map((c) => (
              <CourseCard key={c.id} course={c} />
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
