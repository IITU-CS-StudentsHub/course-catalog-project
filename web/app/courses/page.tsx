import type { Metadata } from "next";
import Link from "next/link";
import Catalog from "@/components/Catalog";
import { apiJson } from "@/lib/api";
import { parseCatalogQuery } from "@/lib/catalog";
import { getCoursePage, getFavorites } from "@/lib/courses";
import { getSession } from "@/lib/dal";
import type { PopularTag } from "@/lib/types";

export const metadata: Metadata = { title: "Explore courses" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

// FR-01: the first page is rendered on the server; filters and sorting run in the Client Component.
export default async function CoursesPage({ searchParams }: { searchParams: SearchParams }) {
  const query = parseCatalogQuery(await searchParams);
  const [initialData, tags, session] = await Promise.all([
    getCoursePage(query),
    apiJson<PopularTag[]>("/tags"),
    getSession(),
  ]);
  const favoriteIds = session.status === "ok" && session.user.role === "student"
    ? (await getFavorites(session.token)).map((course) => course.courseId)
    : null;

  return (
    <>
      <section className="border-b border-line bg-brand-50">
        <div className="container-page py-8">
          <nav aria-label="Breadcrumb" className="mb-2 text-sm text-ink-soft">
            <Link href="/" className="hover:underline">
              Home
            </Link>{" "}
            › <span className="text-ink">Explore</span>
          </nav>
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
            {query.q ? `Results for “${query.q}”` : "Explore courses"}
          </h1>
          <p className="mt-2 max-w-2xl text-ink-soft">
            Find a course by level and type, sort by popularity, and enroll for free.
          </p>
        </div>
      </section>
      <div className="container-page py-8">
        <Catalog key={JSON.stringify(query)} initialQuery={query} initialData={initialData} tags={tags} favoriteIds={favoriteIds} />
      </div>
    </>
  );
}
