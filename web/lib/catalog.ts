import type { CatalogQuery, Level, SortOrder } from "@/lib/types";

export const LEVELS: Level[] = ["beginner", "intermediate", "advanced"];
export const PAGE_SIZE = 12;

type RawParams = Record<string, string | string[] | undefined>;

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

/** Reads catalog filters from the page URL; unknown values fall back to defaults. */
export function parseCatalogQuery(params: RawParams): CatalogQuery {
  const level = first(params.level);
  const sort = first(params.sort);
  const elective = first(params.elective);
  const tag = first(params.tag);
  const page = Number.parseInt(first(params.page) ?? "1", 10);
  const q = (first(params.q) ?? "").trim().slice(0, 100);
  return {
    q: q.length >= 2 ? q : undefined,
    tag: tag && tag.length <= 40 && /^[a-z0-9]+(-[a-z0-9]+)*$/.test(tag) ? tag : undefined,
    level: LEVELS.includes(level as Level) ? (level as Level) : undefined,
    sort: sort === "title" ? "title" : ("popular" as SortOrder),
    isElective: elective === "true" ? true : elective === "false" ? false : undefined,
    page: Number.isFinite(page) && page >= 1 ? page : 1,
    pageSize: PAGE_SIZE,
  };
}

/** Query string for the API (snake_case parameters). */
export function apiQueryString(q: CatalogQuery): string {
  const params = new URLSearchParams({
    sort: q.sort,
    page: String(q.page),
    page_size: String(q.pageSize),
  });
  if (q.level) params.set("level", q.level);
  if (q.isElective !== undefined) params.set("is_elective", String(q.isElective));
  if (q.q) params.set("q", q.q);
  if (q.tag) params.set("tag", q.tag);
  return params.toString();
}

/** Query string for the page URL (only non-default values). */
export function pageQueryString(q: CatalogQuery): string {
  const params = new URLSearchParams();
  if (q.q) params.set("q", q.q);
  if (q.tag) params.set("tag", q.tag);
  if (q.level) params.set("level", q.level);
  if (q.isElective !== undefined) params.set("elective", String(q.isElective));
  if (q.sort !== "popular") params.set("sort", q.sort);
  if (q.page > 1) params.set("page", String(q.page));
  const text = params.toString();
  return text ? `?${text}` : "";
}
