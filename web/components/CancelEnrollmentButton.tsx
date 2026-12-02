"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { cancelEnrollment } from "@/app/courses/[id]/actions";
import { loginUrl } from "@/lib/safe-next";

export default function CancelEnrollmentButton({ enrollmentId, courseId }: { enrollmentId: number; courseId: string }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);

  function onClick() {
    if (!window.confirm("Cancel this enrollment? Your progress is kept.")) return;
    setError(null);
    startTransition(async () => {
      const result = await cancelEnrollment(enrollmentId, courseId);
      if (result.ok) router.refresh();
      else if (result.status === 401) router.push(loginUrl("/my-courses", "expired"));
      else setError(result.message);
    });
  }

  return (
    <div className="flex flex-col items-start gap-1 sm:items-end">
      <button type="button" onClick={onClick} disabled={pending} className="btn-ghost !py-2 text-sm !text-red-700 hover:!bg-red-50">
        {pending ? "Cancelling…" : "Cancel enrollment"}
      </button>
      {error && (
        <p role="alert" className="text-sm font-semibold text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}
