import type { Metadata } from "next";
import AdminShell from "@/app/admin/AdminShell";
import AdminCourses from "@/components/admin/AdminCourses";
import Forbidden from "@/components/Forbidden";
import { getCoursePage } from "@/lib/courses";
import { verifyAdmin } from "@/lib/dal";

export const metadata: Metadata = { title: "Manage courses" };

export default async function AdminCoursesPage() {
  if (!(await verifyAdmin("/admin/courses"))) return <Forbidden />;
  const { courses } = await getCoursePage({ sort: "title", page: 1, pageSize: 100 });
  return (
    <AdminShell title="Courses">
      <AdminCourses courses={courses} />
    </AdminShell>
  );
}
