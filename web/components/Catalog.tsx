"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { ChevronLeft, ChevronRight, SearchX, SlidersHorizontal, X } from "lucide-react";
import CourseCard from "@/components/CourseCard";
import { apiQueryString, LEVELS, pageQueryString } from "@/lib/catalog";
import { cx } from "@/lib/cx";
import type { CatalogQuery, Course, Level, PopularTag, SortOrder } from "@/lib/types";

// Public reads go straight to the API from the browser (CORS, section 4 of the spec).
const PUBLIC_API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Data = { courses: Course[]; total: number };
type Status = "idle" | "loading" | "error";

const LEVEL_NAMES: Record<Level, string> = { beginner: "Beginner", intermediate: "Intermediate", advanced: "Advanced" };

function pageNumbers(current: number, pages: number): (number | "…")[] {
  const result: (number | "…")[] = [];
  for (let p = 1; p <= pages; p++) {
    if (p === 1 || p === pages || Math.abs(p - current) <= 1) result.push(p);
    else if (result[result.length - 1] !== "…") result.push("…");
  }
  return result;
}

function Radio({
  name,
  checked,
  onChange,
  children,
}: {
  name: string;
  checked: boolean;
  onChange: () => void;
  children: React.ReactNode;
}) {
  return (
    <label className="flex cursor-pointer items-center gap-3 rounded-md py-1.5 text-[15px] text-ink hover:text-brand-700">
      <input type="radio" name={name} checked={checked} onChange={onChange} className="h-4 w-4 accent-brand-600" />
      {children}
    </label>
  );
}

export default function Catalog({
  initialQuery, initialData, tags, favoriteIds,
}: { initialQuery: CatalogQuery; initialData: Data; tags: PopularTag[]; favoriteIds: string[] | null }) {
  const [query, setQuery] = useState<CatalogQuery>(initialQuery);
  const [data, setData] = useState<Data>(initialData);
  const [status, setStatus] = useState<Status>("idle");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const requestId = useRef(0);
  const resultsRef = useRef<HTMLDivElement>(null);

  async function load(next: CatalogQuery, scroll = false) {
    setQuery(next);
    window.history.replaceState(null, "", `/courses${pageQueryString(next)}`);
    const id = ++requestId.current;
    setStatus("loading");
    if (scroll) resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    try {
      const res = await fetch(`${PUBLIC_API}/courses?${apiQueryString(next)}`);
      if (!res.ok) throw new Error(String(res.status));
      const courses = (await res.json()) as Course[];
      const total = Number(res.headers.get("X-Total-Count") ?? courses.length);
      if (id !== requestId.current) return; // a newer request has started
      setData({ courses, total });
      setStatus("idle");
    } catch {
      if (id === requestId.current) setStatus("error");
    }
  }

  const pages = Math.max(1, Math.ceil(data.total / query.pageSize));
  const activeFilters = Number(Boolean(query.level)) + Number(query.isElective !== undefined) + Number(Boolean(query.tag));
  const reset = () => load({ q: query.q, sort: "popular", page: 1, pageSize: query.pageSize });

  const filters = (
    <div className="flex flex-col gap-6">
      <fieldset>
        <legend className="mb-2 text-base font-bold text-ink">Level</legend>
        <Radio name="level" checked={!query.level} onChange={() => load({ ...query, level: undefined, page: 1 })}>
          All levels
        </Radio>
        {LEVELS.map((level) => (
          <Radio key={level} name="level" checked={query.level === level} onChange={() => load({ ...query, level, page: 1 })}>
            {LEVEL_NAMES[level]}
          </Radio>
        ))}
      </fieldset>
      <fieldset>
        <legend className="mb-2 text-base font-bold text-ink">Course type</legend>
        <Radio name="type" checked={query.isElective === undefined} onChange={() => load({ ...query, isElective: undefined, page: 1 })}>
          All courses
        </Radio>
        <Radio name="type" checked={query.isElective === true} onChange={() => load({ ...query, isElective: true, page: 1 })}>
          Electives
        </Radio>
        <Radio name="type" checked={query.isElective === false} onChange={() => load({ ...query, isElective: false, page: 1 })}>
          Required courses
        </Radio>
      </fieldset>
      {activeFilters > 0 && (
        <button type="button" onClick={reset} className="btn-ghost w-fit !px-0">
          Clear all filters
        </button>
      )}
    </div>
  );

  return (
    <div className="grid gap-8 lg:grid-cols-[240px_1fr]">
      {/* Sidebar (desktop) */}
      <aside aria-label="Filters" className="hidden lg:block">
        <div className="sticky top-24 flex flex-col gap-4">
          <h2 className="flex items-center gap-2 text-lg font-bold">
            <SlidersHorizontal className="h-5 w-5" aria-hidden /> Filter by
          </h2>
          {filters}
        </div>
      </aside>

      <div ref={resultsRef} className="flex min-w-0 scroll-mt-24 flex-col gap-5">
        <h2 className="sr-only">Course results</h2>
        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
          <p aria-live="polite" className="text-[15px] text-ink-soft">
            {status === "loading" ? (
              "Loading…"
            ) : (
              <>
                Showing <strong className="text-ink">{data.total}</strong> {data.total === 1 ? "result" : "results"}
                {query.q && (
                  <>
                    {" "}
                    for <strong className="text-ink">“{query.q}”</strong>
                  </>
                )}
              </>
            )}
          </p>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setFiltersOpen((v) => !v)}
              aria-expanded={filtersOpen}
              aria-controls="mobile-filters"
              className="btn-outline !py-2 lg:hidden"
            >
              <SlidersHorizontal className="h-4 w-4" aria-hidden />
              Filters{activeFilters > 0 && ` (${activeFilters})`}
            </button>
            <label className="flex items-center gap-2 text-[15px] text-ink-soft">
              Sort by
              <select
                value={query.sort}
                onChange={(e) => load({ ...query, sort: e.target.value as SortOrder, page: 1 })}
                className="rounded-md border border-input-border bg-panel px-3 py-2 font-semibold text-ink focus:border-brand-600 focus:ring-2 focus:ring-brand-200 focus:outline-none"
              >
                <option value="popular">Most popular</option>
                <option value="title">Title (A–Z)</option>
              </select>
            </label>
          </div>
        </div>

        {filtersOpen && (
          <div id="mobile-filters" className="card p-5 lg:hidden">
            {filters}
          </div>
        )}

        {tags.length > 0 && (
          <div aria-label="Popular tags" className="flex flex-wrap gap-2">
            {tags.map((tag) => (
              <button
                key={tag.slug}
                type="button"
                aria-pressed={query.tag === tag.slug}
                className={cx("chip gap-1 !py-1 text-sm", query.tag === tag.slug ? "bg-brand-700 text-white" : "bg-brand-50 text-brand-700")}
                onClick={() => load({ ...query, tag: query.tag === tag.slug ? undefined : tag.slug, page: 1 })}
              >
                {tag.name}
              </button>
            ))}
          </div>
        )}

        {/* Active chips */}
        {(query.q || activeFilters > 0) && (
          <div className="flex flex-wrap gap-2">
            {query.q && (
              <Link href="/courses" className="chip gap-1 bg-brand-50 !py-1 text-sm text-brand-700 hover:bg-brand-100">
                Search: {query.q} <X className="h-3.5 w-3.5" aria-label="Clear search" />
              </Link>
            )}
            {query.level && (
              <button
                type="button"
                onClick={() => load({ ...query, level: undefined, page: 1 })}
                className="chip gap-1 bg-brand-50 !py-1 text-sm text-brand-700 hover:bg-brand-100"
              >
                {LEVEL_NAMES[query.level]} <X className="h-3.5 w-3.5" aria-label="Remove filter" />
              </button>
            )}
            {query.isElective !== undefined && (
              <button
                type="button"
                onClick={() => load({ ...query, isElective: undefined, page: 1 })}
                className="chip gap-1 bg-brand-50 !py-1 text-sm text-brand-700 hover:bg-brand-100"
              >
                {query.isElective ? "Electives" : "Required courses"} <X className="h-3.5 w-3.5" aria-label="Remove filter" />
              </button>
            )}
            {query.tag && !tags.some((tag) => tag.slug === query.tag) && (
              <button
                type="button"
                onClick={() => load({ ...query, tag: undefined, page: 1 })}
                className="chip gap-1 bg-brand-50 !py-1 text-sm text-brand-700 hover:bg-brand-100"
              >
                {query.tag} <X className="h-3.5 w-3.5" aria-label="Remove filter" />
              </button>
            )}
          </div>
        )}

        {status === "error" && (
          <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-red-800">
            We couldn’t load courses. Check your connection and try again.
            <button type="button" onClick={() => load(query)} className="btn-danger !py-1.5">
              Retry
            </button>
          </div>
        )}

        {data.courses.length === 0 && status !== "loading" ? (
          <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-line px-6 py-14 text-center">
            <SearchX className="h-10 w-10 text-muted" aria-hidden />
            <p className="text-lg font-bold">No courses match your search</p>
            <p className="max-w-md text-ink-soft">Try other words, remove a filter or browse the whole catalog.</p>
            <Link href="/courses" className="btn-primary mt-2">
              Browse all courses
            </Link>
          </div>
        ) : (
          <ul
            aria-busy={status === "loading"}
            className={cx("grid gap-5 sm:grid-cols-2 xl:grid-cols-3", status === "loading" && "pointer-events-none opacity-60")}
          >
            {data.courses.map((course) => (
              <CourseCard key={course.id} course={course} favorite={favoriteIds?.includes(course.id)} />
            ))}
          </ul>
        )}

        {pages > 1 && (
          <nav aria-label="Pagination" className="mt-4 flex items-center justify-center gap-1">
            <button
              type="button"
              aria-label="Previous page"
              disabled={query.page <= 1 || status === "loading"}
              onClick={() => load({ ...query, page: query.page - 1 }, true)}
              className="flex h-10 w-10 items-center justify-center rounded-full text-brand-600 hover:bg-brand-50 disabled:text-line"
            >
              <ChevronLeft className="h-5 w-5" aria-hidden />
            </button>
            {pageNumbers(query.page, pages).map((p, i) =>
              p === "…" ? (
                <span key={`gap-${i}`} className="px-2 text-muted">
                  …
                </span>
              ) : (
                <button
                  key={p}
                  type="button"
                  aria-label={`Page ${p}`}
                  aria-current={p === query.page ? "page" : undefined}
                  onClick={() => load({ ...query, page: p }, true)}
                  className={cx(
                    "h-10 min-w-10 rounded-full px-3 font-semibold",
                    p === query.page ? "bg-brand-600 text-white" : "text-ink hover:bg-brand-50",
                  )}
                >
                  {p}
                </button>
              ),
            )}
            <button
              type="button"
              aria-label="Next page"
              disabled={query.page >= pages || status === "loading"}
              onClick={() => load({ ...query, page: query.page + 1 }, true)}
              className="flex h-10 w-10 items-center justify-center rounded-full text-brand-600 hover:bg-brand-50 disabled:text-line"
            >
              <ChevronRight className="h-5 w-5" aria-hidden />
            </button>
          </nav>
        )}
      </div>
    </div>
  );
}
