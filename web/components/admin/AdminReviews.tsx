"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { setReviewVisibility } from "@/app/admin/actions";
import type { AdminReview } from "@/lib/types";

export default function AdminReviews({ reviews }: { reviews: AdminReview[] }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);

  function moderate(review: AdminReview) {
    setError(null);
    startTransition(async () => {
      const result = await setReviewVisibility(review.id, !review.isHidden);
      if (result.ok) router.refresh();
      else setError(result.message);
    });
  }

  if (reviews.length === 0) return <p className="text-ink-soft">There are no student reviews to moderate.</p>;

  return (
    <div className="flex flex-col gap-4">
      {error && <p role="alert" className="text-sm font-semibold text-red-700">{error}</p>}
      <ul className="divide-y divide-line rounded-lg border border-line">
        {reviews.map((review) => (
          <li key={review.id} className="flex flex-wrap items-start justify-between gap-3 p-4">
            <div className="min-w-0 max-w-2xl">
              <h2 className="font-bold">{review.courseTitle}</h2>
              <p className="text-sm text-muted">{review.rating} / 5 · {review.isHidden ? "Hidden" : "Visible"}</p>
              <p className="mt-2 whitespace-pre-wrap break-words text-ink-soft">{review.comment}</p>
            </div>
            <button type="button" disabled={pending} onClick={() => moderate(review)} className="btn-outline">
              {review.isHidden ? "Restore review" : "Hide review"}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
