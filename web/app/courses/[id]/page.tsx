import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Award, BarChart3, CheckCircle2, Clock, Eye, Lock, MonitorPlay, PlayCircle, Shapes, Star } from "lucide-react";
import CourseActions from "@/components/CourseActions";
import { levelLabel } from "@/components/CourseCard";
import CourseReviews from "@/components/CourseReviews";
import CertificateButton from "@/components/CertificateButton";
import Image from "next/image";
import CourseThumb from "@/components/CourseThumb";
import { LogoMark } from "@/components/Logo";
import FavoriteButton from "@/components/FavoriteButton";
import ProgressBar from "@/components/ProgressBar";
import { apiFetch, apiJson, ApiError, readProblem } from "@/lib/api";
import { clock, humanDuration, plural } from "@/lib/format";
import { getCourse, getFavorites, lessonPath } from "@/lib/courses";
import { getSession } from "@/lib/dal";
import type { CertificateRecord, CourseMatch, CourseProgress, EnrollmentDetail, LessonPublic, OwnReview, Review } from "@/lib/types";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const course = await getCourse((await params).id).catch(() => undefined);
  return { title: course?.title ?? "Course", description: course?.description.slice(0, 160) };
}

export default async function CoursePage({ params }: { params: Params }) {
  const { id } = await params;
  const course = await getCourse(id);
  if (!course) notFound();
  const coursePath = `/courses/${encodeURIComponent(course.id)}`;

  const session = await getSession();
  const user = session.status === "ok" ? session.user : null;
  const hasStudentProfile = user?.studentId != null;
  const canLike = user === null || user.role !== "admin";
  let enrollmentId: number | null = null;
  let progress: CourseProgress | null = null;
  let ownReview: OwnReview | null = null;
  let certificate: CertificateRecord | null = null;
  if (session.status === "ok" && session.user.studentId !== null) {
    const mine = await apiJson<EnrollmentDetail[]>(`/students/${session.user.studentId}/enrollments`, {
      token: session.token,
    });
    enrollmentId = mine.find((e) => e.courseId === course.id)?.id ?? null;
    if (enrollmentId !== null) {
      const options = { token: session.token };
      const [currentProgress, review, certificates] = await Promise.all([
        apiJson<CourseProgress>(`${coursePath}/progress`, options),
        apiFetch(`${coursePath}/reviews/me`, options),
        apiJson<CertificateRecord[]>("/certificates/me", options),
      ]);
      progress = currentProgress;
      certificate = certificates.find((item) => item.courseId === course.id) ?? null;
      if (review.ok) ownReview = (await review.json()) as OwnReview;
      else if (![403, 404].includes(review.status)) throw new ApiError(review.status, await readProblem(review));
    }
  }
  const [lessons, reviews, favorites, related, likeStatus] = await Promise.all([
    apiJson<LessonPublic[]>(`${coursePath}/lessons`),
    apiJson<Review[]>(`${coursePath}/reviews`),
    session.status === "ok" && hasStudentProfile ? getFavorites(session.token) : null,
    apiJson<CourseMatch[]>(`${coursePath}/similar`),
    session.status === "ok" && canLike ? apiJson<{ liked: boolean }>(`${coursePath}/like`, { token: session.token }) : null,
  ]);
  const favoriteIds = favorites ? new Set(favorites.map((favorite) => favorite.courseId)) : null;

  const facts = [
    { icon: BarChart3, title: `${levelLabel(course.level)} level`, text: course.level === "beginner" ? "No prior experience required" : "Some experience recommended" },
    { icon: Award, title: `${course.credits} credits`, text: "Counts toward your program" },
    { icon: Shapes, title: course.isElective ? "Elective" : "Required course", text: course.isElective ? "Choose it freely" : "Part of the core curriculum" },
  ];

  return (
    <>
      {/* Banner */}
      <section className="bg-gradient-to-br from-brand-50 via-canvas to-brand-50">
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
            {course.averageRating !== null && (
              <div className="flex flex-wrap items-center gap-2 text-[15px] text-ink-soft">
                <span className="inline-flex items-center gap-1.5 font-bold text-ink">
                  <Star className="h-5 w-5 fill-amber-400 text-amber-500" aria-hidden />
                  {course.averageRating.toFixed(1)} / 5
                </span>
                <a href="#reviews-title" className="link font-normal">
                  ({plural(course.reviewsCount, "review")})
                </a>
              </div>
            )}
            {/* User text is rendered as text, never as HTML (SEC-05). */}
            <p className="max-w-2xl text-lg text-ink-soft">{course.description}</p>
            <CourseActions
              key={`${course.id}:${user?.id ?? "guest"}`}
              courseId={course.id}
              initialLikes={course.likes}
              initialLiked={likeStatus?.liked ?? false}
              initialEnrolled={course.enrolledCount}
              signedIn={user !== null}
              canEnroll={user === null || hasStudentProfile}
              canLike={canLike}
              hasCertificate={certificate !== null}
              initialEnrollmentId={enrollmentId}
            />
            {favoriteIds && <FavoriteButton courseId={course.id} saved={favoriteIds.has(course.id)} />}
          </div>
          <CourseThumb id={course.id} size="lg" className="hidden aspect-[4/3] w-full self-center rounded-xl shadow-[var(--shadow-card-hover)] lg:block" />
        </div>
      </section>

      {/* Key facts, overlapping the banner */}
      <div className="container-page -mt-12">
        <ul className="card grid divide-y divide-line shadow-[var(--shadow-card-hover)] sm:grid-cols-3 sm:divide-x sm:divide-y-0">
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
            {course.tags.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {course.tags.map((tag) => (
                  <Link key={tag.slug} href={`/courses?tag=${encodeURIComponent(tag.slug)}`} className="chip bg-brand-50 text-brand-700">
                    {tag.name}
                  </Link>
                ))}
              </div>
            )}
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
                {progress && (
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                    <div className="w-full max-w-sm"><ProgressBar {...progress} /></div>
                    {progress.nextLessonId !== null && (
                      <Link href={lessonPath(course.id, progress.nextLessonId)} className="btn-primary">
                        {progress.completedLessons ? "Continue" : "Start course"}
                      </Link>
                    )}
                    {progress.percent === 100 && (
                      certificate ? (
                        <div className="flex flex-wrap gap-2">
                          <Link href={`/certificates/${encodeURIComponent(certificate.code)}`} className="btn-primary">
                            View certificate
                          </Link>
                          <a href={`/api/certificates/${encodeURIComponent(certificate.code)}/pdf`} className="btn-outline">
                            Download PDF
                          </a>
                        </div>
                      ) : (
                        <CertificateButton courseId={course.id} />
                      )
                    )}
                  </div>
                )}
                <ol className="mt-4 divide-y divide-line rounded-lg border border-line">
                  {lessons.map((lesson) => {
                    const open = lesson.isPreview || enrollmentId !== null || user?.role === "admin";
                    const completed = progress?.completedLessonIds.includes(lesson.id);
                    return (
                      <li key={lesson.id} className="flex items-center gap-4 px-4 py-3.5">
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-sm font-semibold text-brand-700">
                          {lesson.position}
                        </span>
                        {lesson.hasPoster && <Image src={`/api/lessons/${lesson.id}/poster`} alt="" width={64} height={36}
                          unoptimized className="h-9 w-16 shrink-0 rounded object-cover" />}
                        <div className="min-w-0 flex-1">
                          <Link href={lessonPath(course.id, lesson.id)} className="link font-semibold" prefetch={false}>
                            {lesson.title}
                          </Link>
                          {lesson.isPreview && (
                            <span className="chip mt-0.5 gap-1 bg-brand-50 text-brand-700">
                              <Eye className="h-3.5 w-3.5" aria-hidden /> Free preview
                            </span>
                          )}
                        </div>
                        <span className="text-sm tabular-nums text-ink-soft">{clock(lesson.durationSeconds)}</span>
                        {completed ? (
                          <CheckCircle2 className="h-5 w-5 text-emerald-700" aria-label="Completed" />
                        ) : open ? (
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
          <CourseReviews courseId={course.id} reviews={reviews} ownReview={ownReview} canReview={enrollmentId !== null} />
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
                <Award className="h-4 w-4 text-brand-600" aria-hidden /> {course.credits} academic credits
              </li>
            </ul>
          </div>
        </aside>
      </div>

      <section className="container-page pb-10" aria-labelledby="related-title">
        <h2 id="related-title" className="text-2xl font-bold">Similar courses</h2>
        {related.length > 0 ? (
          <ul className="mt-4 grid gap-3 sm:grid-cols-2">
            {related.map((match) => (
              <li key={match.courseId} className="card p-4">
                <Link className="link font-semibold" href={`/courses/${encodeURIComponent(match.courseId)}`}>{match.title}</Link>
              </li>
            ))}
          </ul>
        ) : <p className="mt-2 text-ink-soft">No similar courses are available yet.</p>}
      </section>
    </>
  );
}
