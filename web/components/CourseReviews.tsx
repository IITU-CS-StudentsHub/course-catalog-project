"use client";

import { useState, useTransition } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Star } from "lucide-react";
import { submitReview } from "@/app/courses/[id]/actions";
import { Field, inputClass } from "@/components/form";
import { cx } from "@/lib/cx";
import { loginUrl } from "@/lib/safe-next";
import type { OwnReview, Review } from "@/lib/types";

const STARS = [1, 2, 3, 4, 5];

export default function CourseReviews({
  courseId, reviews, ownReview, canReview,
}: { courseId: string; reviews: Review[]; ownReview: OwnReview | null; canReview: boolean }) {
  const router = useRouter();
  const pathname = usePathname();
  const [pending, startTransition] = useTransition();
  const [rating, setRating] = useState(ownReview?.rating ?? 0);
  const [comment, setComment] = useState(ownReview?.comment ?? "");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrors({});
    setMessage(null);
    setSaved(false);
    startTransition(async () => {
      const result = await submitReview(courseId, rating, comment, Boolean(ownReview));
      if (result.ok) {
        setSaved(true);
        router.refresh();
      } else if (result.status === 401) router.push(loginUrl(pathname, "expired"));
      else if (result.fieldErrors && Object.keys(result.fieldErrors).length) setErrors(result.fieldErrors);
      else {
        setMessage(result.message);
        if (result.status === 409) router.refresh();
      }
    });
  }

  return (
    <section aria-labelledby="reviews-title" className="flex flex-col gap-4">
      <h2 id="reviews-title" className="text-2xl font-bold">Student reviews</h2>
      {reviews.length ? (
        <ul className="divide-y divide-line rounded-lg border border-line">
          {reviews.map((review) => (
            <li key={review.id} className="flex flex-col gap-2 p-4">
              <span className="inline-flex items-center gap-1 text-sm font-semibold">
                <Star className="h-4 w-4 fill-amber-400 text-amber-600" aria-hidden /> {review.rating} / 5
              </span>
              <p className="whitespace-pre-wrap break-words text-ink-soft">{review.comment}</p>
            </li>
          ))}
        </ul>
      ) : <p className="text-ink-soft">This course has no published reviews yet.</p>}
      {canReview && (
        <form onSubmit={onSubmit} className="card flex flex-col gap-4 p-4">
          <fieldset>
            <legend className="font-semibold">Your rating</legend>
            <div className="mt-2 flex flex-wrap gap-2">
              {STARS.map((value) => (
                <label key={value} className="cursor-pointer rounded-md p-1 focus-within:ring-2 focus-within:ring-brand-600">
                  <input
                    className="sr-only"
                    type="radio"
                    name="rating"
                    value={value}
                    checked={rating === value}
                    onChange={() => { setRating(value); setSaved(false); }}
                    required
                  />
                  <span className="sr-only">{value} {value === 1 ? "star" : "stars"}</span>
                  <Star className={cx("h-6 w-6", value <= rating ? "fill-amber-400 text-amber-600" : "text-muted")} aria-hidden />
                </label>
              ))}
            </div>
            {errors.rating && <p role="alert" className="text-sm text-red-700">{errors.rating}</p>}
          </fieldset>
          <Field id="review-comment" label="Your review" error={errors.comment}>
            <textarea
              id="review-comment" rows={3} required maxLength={1000} autoComplete="off" value={comment}
              onChange={(event) => { setComment(event.target.value); setSaved(false); }}
              aria-invalid={Boolean(errors.comment)}
              aria-describedby={errors.comment ? "review-comment-error" : undefined}
              className={inputClass}
            />
          </Field>
          {ownReview?.isHidden && <p className="text-sm text-muted">An administrator has hidden this review.</p>}
          <button className="btn-primary w-fit" type="submit" disabled={pending}>
            {pending ? "Saving…" : ownReview ? "Update review" : "Post review"}
          </button>
          {saved && <p role="status" className="text-sm text-emerald-800">Review saved.</p>}
          {message && <p role="alert" className="text-sm text-red-700">{message}</p>}
        </form>
      )}
    </section>
  );
}
