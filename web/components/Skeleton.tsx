/** Placeholder blocks shown while a page streams in (UI-01). */
export function CardGridSkeleton({ count = 6 }: { count?: number }) {
  return (
    <ul className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3" aria-hidden>
      {Array.from({ length: count }, (_, i) => (
        <li key={i} className="overflow-hidden rounded-lg border border-line bg-white">
          <div className="m-2 aspect-[16/9] animate-pulse rounded-md bg-surface" />
          <div className="flex flex-col gap-3 p-4">
            <div className="h-3 w-1/3 animate-pulse rounded bg-surface" />
            <div className="h-5 w-4/5 animate-pulse rounded bg-surface" />
            <div className="h-3 w-full animate-pulse rounded bg-surface" />
            <div className="h-3 w-2/3 animate-pulse rounded bg-surface" />
          </div>
        </li>
      ))}
    </ul>
  );
}

export function PageLoading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="container-page py-10">
      <p role="status" aria-live="polite" className="sr-only">
        {label}
      </p>
      <div className="mb-8 h-9 w-72 max-w-full animate-pulse rounded bg-surface" aria-hidden />
      <CardGridSkeleton />
    </div>
  );
}
