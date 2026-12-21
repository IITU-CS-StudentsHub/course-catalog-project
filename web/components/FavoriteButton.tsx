"use client";

import { useState, useTransition } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Heart } from "lucide-react";
import { changeFavorite } from "@/app/courses/[id]/actions";
import { cx } from "@/lib/cx";
import { loginUrl } from "@/lib/safe-next";

export default function FavoriteButton({
  courseId, saved, compact = false,
}: { courseId: string; saved: boolean; compact?: boolean }) {
  const router = useRouter();
  const pathname = usePathname();
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);
  const label = saved ? "Remove from favorites" : "Add to favorites";

  function toggle() {
    setError(null);
    startTransition(async () => {
      const result = await changeFavorite(courseId, !saved);
      if (result.ok) router.refresh();
      else if (result.status === 401) router.push(loginUrl(pathname, "expired"));
      else setError(result.message);
    });
  }

  return (
    <div className={cx("flex flex-col items-start gap-1", compact && "items-end")}>
      <button
        type="button"
        onClick={toggle}
        aria-label={label}
        aria-pressed={saved}
        title={label}
        disabled={pending}
        className={cx(
          "btn-outline bg-panel",
          compact && "h-10 w-10 !rounded-full !p-0 shadow-sm",
          saved && "text-red-700",
        )}
      >
        <Heart className={cx("h-5 w-5", saved && "fill-current")} aria-hidden />
        {!compact && label}
      </button>
      {error && <p role="alert" className="rounded bg-panel px-2 text-sm font-semibold text-red-700">{error}</p>}
    </div>
  );
}
