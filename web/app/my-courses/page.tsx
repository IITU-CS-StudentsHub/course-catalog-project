import type { Metadata } from "next";
import Link from "next/link";
import { BookOpen, Calendar } from "lucide-react";
import CancelEnrollmentButton from "@/components/CancelEnrollmentButton";
import CourseThumb from "@/components/CourseThumb";
import ProgressBar from "@/components/ProgressBar";
import { levelLabel } from "@/components/CourseCard";
import { verifySession } from "@/lib/dal";
import { lessonPath } from "@/lib/courses";
import { gql } from "@/lib/graphql";
import type { Level } from "@/lib/types";
import CertificateButton from "@/components/CertificateButton";
import { apiJson } from "@/lib/api";
import type { CertificateRecord } from "@/lib/types";

export const metadata: Metadata = { title: "My Learning" };

// FR-05: one GraphQL query; the owner comes from the token, not from a URL parameter.
const MY_COURSES = `
  query MyCourses {
    me {
      student {
        name
        enrollments {
          id
          enrolledAt
          course { id title credits level }
          progress { completedLessons totalLessons percent nextLessonId resumeLessonId resumePositionSeconds }
        }
      }
    }
  }
`;

type MyCourses = {
  me: {
    student: {
      name: string;
      enrollments: {
        id: string;
        enrolledAt: string;
        course: { id: string; title: string; credits: number; level: Level } | null;
        progress: {
          completedLessons: number;
          totalLessons: number;
          percent: number;
          nextLessonId: string | null;
          resumeLessonId: string | null;
          resumePositionSeconds: number;
        };
      }[];
    } | null;
  };
};

const dateFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium" });

export default async function MyCoursesPage() {
  const { token, user } = await verifySession("/my-courses");
  const [{ me }, certificates] = await Promise.all([
    gql<MyCourses>(MY_COURSES, undefined, token),
    user.studentId !== null ? apiJson<CertificateRecord[]>("/certificates/me", { token }) : [],
  ]);
  const student = me.student;
  const enrollments = (student?.enrollments ?? []).filter((e) => e.course !== null);
  const certificatesByCourse = new Map(certificates.map((certificate) => [certificate.courseId, certificate]));

  return (
    <>
      <section className="border-b border-line bg-brand-50">
        <div className="container-page py-8">
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">My Learning</h1>
          {student && <p className="mt-1 text-ink-soft">Welcome back, {student.name.split(" ")[0]}.</p>}
        </div>
      </section>

      <div className="container-page py-8">
        {!student ? (
          <div className="card max-w-2xl p-6">
            <p className="font-bold">This account has no student profile.</p>
            <p className="mt-1 text-ink-soft">
              Administrators manage the catalog in the{" "}
              <Link href="/admin/courses" className="link">
                admin panel
              </Link>
              .
            </p>
          </div>
        ) : enrollments.length === 0 ? (
          <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-line px-6 py-14 text-center">
            <BookOpen className="h-10 w-10 text-brand-600" aria-hidden />
            <p className="text-lg font-bold">You haven’t enrolled in any courses yet</p>
            <p className="max-w-md text-ink-soft">Explore the catalog and enroll for free — your courses will appear here.</p>
            <Link href="/courses" className="btn-primary mt-2">
              Explore courses
            </Link>
          </div>
        ) : (
          <>
            <h2 className="mb-4 text-xl font-bold">
              Enrolled courses <span className="font-normal text-muted">({enrollments.length})</span>
            </h2>
            <ul className="flex flex-col gap-4">
              {enrollments.map(({ id, enrolledAt, course, progress }) => {
                const certificate = certificatesByCourse.get(course!.id);
                const lessonId = progress.resumeLessonId ?? progress.nextLessonId;
                const link = lessonId
                  ? lessonPath(course!.id, lessonId, progress.resumeLessonId ? progress.resumePositionSeconds : undefined)
                  : `/courses/${course!.id}`;
                return (
                <li key={id} className="card flex flex-col gap-4 p-4 sm:flex-row sm:items-center">
                  <CourseThumb id={course!.id} className="aspect-[16/9] w-full shrink-0 rounded-md sm:w-48" />
                  <div className="flex min-w-0 flex-1 flex-col gap-1">
                    <p className="text-sm text-muted">
                      {levelLabel(course!.level)} · {course!.credits} credits
                    </p>
                    <Link href={`/courses/${course!.id}`} className="text-lg font-bold leading-snug hover:underline">
                      {course!.title}
                    </Link>
                    <p className="flex items-center gap-1.5 text-sm text-muted">
                      <Calendar className="h-4 w-4" aria-hidden /> Enrolled {dateFormat.format(new Date(enrolledAt))}
                    </p>
                    <ProgressBar {...progress} />
                  </div>
                  <div className="flex flex-wrap items-center gap-2 sm:flex-col sm:items-end">
                    <Link
                      href={link}
                      className="btn-primary"
                    >
                      {lessonId ? (progress.resumeLessonId || progress.completedLessons ? "Continue" : "Start course") : "Go to course"}
                    </Link>
                    {certificate ? (
                      <Link className="btn-outline" href={`/certificates/${encodeURIComponent(certificate.code)}`}>
                        View certificate
                      </Link>
                    ) : progress.percent === 100 && <CertificateButton courseId={course!.id} />}
                    {!certificate && <CancelEnrollmentButton enrollmentId={Number(id)} courseId={course!.id} />}
                  </div>
                </li>
                );
              })}
            </ul>
          </>
        )}
        {certificates.length > 0 && (
          <section aria-labelledby="issued-certificates" className="mt-8">
            <h2 id="issued-certificates" className="text-xl font-bold">Certificates</h2>
            <ul className="mt-3 flex flex-col gap-2">
              {certificates.map((certificate) => <li key={certificate.code}>
                <Link className="link" href={`/certificates/${encodeURIComponent(certificate.code)}`}>{certificate.courseTitle}</Link>
              </li>)}
            </ul>
          </section>
        )}
      </div>
    </>
  );
}
