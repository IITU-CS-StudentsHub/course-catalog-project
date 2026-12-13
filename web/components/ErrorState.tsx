"use client";

import { useEffect } from "react";
import Link from "next/link";
import { CloudOff } from "lucide-react";

/** UI-01: a clear message and a Retry button instead of a blank screen. */
export default function ErrorState({
  error,
  retry,
  title = "Something went wrong",
}: {
  error: Error & { digest?: string };
  retry: () => void;
  title?: string;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div role="alert" className="container-page flex flex-col items-center gap-4 py-20 text-center">
      <CloudOff className="h-12 w-12 text-brand-600" aria-hidden />
      <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
      <p className="max-w-md text-lg text-ink-soft">
        We couldn’t load this page. The service may be temporarily unavailable — please try again.
      </p>
      <div className="mt-2 flex gap-3">
        <button type="button" onClick={() => retry()} className="btn-primary">
          Retry
        </button>
        <Link href="/" className="btn-outline">
          Go home
        </Link>
      </div>
    </div>
  );
}
