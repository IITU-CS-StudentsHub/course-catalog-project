import type { Metadata } from "next";
import Link from "next/link";
import FavoriteButton from "@/components/FavoriteButton";
import { getFavorites } from "@/lib/courses";
import { verifySession } from "@/lib/dal";

export const metadata: Metadata = { title: "Favorites" };

export default async function FavoritesPage() {
  const { token, user } = await verifySession("/favorites");
  if (user.role !== "student") {
    return (
      <div role="alert" className="container-page py-12">
        <h1 className="text-3xl font-bold">Insufficient permissions</h1>
        <p className="mt-2 text-ink-soft">Favorites are available to student accounts.</p>
      </div>
    );
  }
  const courses = await getFavorites(token);
  return (
    <div className="container-page flex flex-col gap-5 py-10">
      <h1 className="text-3xl font-bold">Favorites</h1>
      {courses.length ? (
        <ul className="grid max-w-2xl gap-3">
          {courses.map((course) => (
            <li className="card flex flex-wrap items-center justify-between gap-3 p-4" key={course.courseId}>
              <Link href={`/courses/${encodeURIComponent(course.courseId)}`} className="link font-semibold">
                {course.title}
              </Link>
              <FavoriteButton courseId={course.courseId} saved />
            </li>
          ))}
        </ul>
      ) : (
        <div className="card flex max-w-xl flex-col items-start gap-3 p-5">
          <p className="text-ink-soft">You have no favorite courses yet.</p>
          <Link href="/courses" className="btn-primary">Explore courses</Link>
        </div>
      )}
    </div>
  );
}
