import type { Metadata } from "next";
import { notFound } from "next/navigation";
import AdminShell from "@/app/admin/AdminShell";
import AdminLessons from "@/components/admin/AdminLessons";
import Forbidden from "@/components/Forbidden";
import { apiJson } from "@/lib/api";
import { getCourse } from "@/lib/courses";
import { verifyAdmin } from "@/lib/dal";
import type { LessonAdmin } from "@/lib/types";

export const metadata: Metadata = { title: "Manage lessons" };

type Params = Promise<{ id: string }>;

export default async function AdminLessonsPage({ params }: { params: Params }) {
  const { id } = await params;
  const session = await verifyAdmin(`/admin/courses/${id}/lessons`);
  if (!session) return <Forbidden />;
  const course = await getCourse(id);
  if (!course) notFound();
  const lessons = await apiJson<LessonAdmin[]>(`/courses/${encodeURIComponent(id)}/lessons`, { token: session.token });
  const maxVideoMb = Number(process.env.MAX_VIDEO_MB ?? "50") || 50;

  return (
    <AdminShell title={course.title} crumbs={[{ href: "/admin/courses", label: "Courses" }, { href: `/admin/courses/${id}/lessons`, label: "Lessons" }]}>
      <AdminLessons courseId={course.id} lessons={lessons} maxVideoMb={maxVideoMb} />
    </AdminShell>
  );
}
