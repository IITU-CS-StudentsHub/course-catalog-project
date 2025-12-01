export default function Loading() {
  return (
    <div className="bg-brand-50">
      <div className="container-page flex flex-col gap-4 py-12" aria-hidden>
        <div className="h-4 w-48 animate-pulse rounded bg-white" />
        <div className="h-11 w-2/3 animate-pulse rounded bg-white" />
        <div className="h-5 w-1/2 animate-pulse rounded bg-white" />
        <div className="mt-2 h-14 w-52 animate-pulse rounded-md bg-white" />
      </div>
      <p role="status" aria-live="polite" className="sr-only">
        Loading course…
      </p>
    </div>
  );
}
