"use client";

import ErrorState from "@/components/ErrorState";

export default function LessonError({ error, retry }: { error: Error & { digest?: string }; retry: () => void }) {
  return <ErrorState error={error} retry={retry} title="Could not load this lesson" />;
}
