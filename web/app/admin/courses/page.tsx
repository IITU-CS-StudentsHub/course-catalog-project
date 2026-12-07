import type { Metadata } from "next";
import AdminShell from "@/app/admin/AdminShell";
import AdminCourses from "@/components/admin/AdminCourses";
import AdminTags from "@/components/admin/AdminTags";
import Forbidden from "@/components/Forbidden";
import { getCoursePage } from "@/lib/courses";
import { verifyAdmin } from "@/lib/dal";
import { apiJson } from "@/lib/api";
import type { PopularTag } from "@/lib/types";

export const metadata: Metadata = { title: "Manage courses" };

export default async function AdminCoursesPage() {
  if (!(await verifyAdmin("/admin/courses"))) return <Forbidden />;
  const [{ courses }, tags] = await Promise.all([
    getCoursePage({ sort: "title", page: 1, pageSize: 100 }),
    apiJson<PopularTag[]>("/tags?limit=100"),
  ]);
  return (
    <AdminShell title="Courses">
      <AdminCourses courses={courses} />
      <AdminTags courses={courses} tags={tags} />
    </AdminShell>
  );
}
