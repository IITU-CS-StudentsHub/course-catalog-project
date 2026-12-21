"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, Heart } from "lucide-react";
import { cancelEnrollment, enrollInCourse, likeCourse, unlikeCourse } from "@/app/courses/[id]/actions";
import { loginUrl } from "@/lib/safe-next";
import { useCourseEvents } from "@/lib/use-course-events";

type Props = {
  courseId: string;
  initialLikes: number;
  initialLiked: boolean;
  initialEnrolled: number;
  signedIn: boolean;
  canEnroll: boolean; // false for an admin account (no student profile)
  canLike: boolean; // hidden in UI for admins; REST/GraphQL remain signed-in per Table 5.1
  hasCertificate: boolean;
  initialEnrollmentId: number | null;
};

export default function CourseActions(props: Props) {
  const router = useRouter();
  const { likes, enrolled, connection, setLikes, setEnrolled } = useCourseEvents(props);
  const [liked, setLiked] = useState(props.initialLiked);
  const [enrollmentId, setEnrollmentId] = useState(props.initialEnrollmentId);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();
  const next = `/courses/${props.courseId}`;

  function toLogin(expired = false) {
    router.push(loginUrl(next, expired ? "expired" : "signin"));
  }

  function onLike() {
    if (!props.signedIn) return toLogin();
    const removing = liked;
    setError(null);
    startTransition(async () => {
      const result = removing ? await unlikeCourse(props.courseId) : await likeCourse(props.courseId);
      if (result.ok) {
        setLikes(result.data.likes);
        setLiked(!removing);
      } else if (result.status === 401) toLogin(true);
      else setError(result.message);
    });
  }

  function onEnroll() {
    if (!props.signedIn) return toLogin();
    setError(null);
    startTransition(async () => {
      const result = await enrollInCourse(props.courseId);
      if (result.ok) {
        setEnrollmentId(result.data.enrollmentId);
        setEnrolled(result.data.enrolledCount);
        router.refresh(); // update the lesson list and progress for this student
      } else if (result.status === 401) toLogin(true);
      else setError(result.message);
    });
  }

  function onCancel() {
    if (enrollmentId === null) return;
    if (!window.confirm("Cancel your enrollment in this course? Your progress is kept.")) return;
    setError(null);
    startTransition(async () => {
      const result = await cancelEnrollment(enrollmentId, props.courseId);
      if (result.ok) {
        setEnrollmentId(null);
        setEnrolled(result.data.enrolledCount);
        router.refresh();
      } else if (result.status === 401) toLogin(true);
      else setError(result.message);
    });
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        {props.canEnroll &&
          (enrollmentId === null ? (
            <button type="button" onClick={onEnroll} disabled={pending} className="btn-primary btn-lg min-w-52 flex-col !gap-0 !py-2.5">
              <span>Enroll for free</span>
              <span className="text-sm font-normal text-brand-100">Starts today</span>
            </button>
          ) : (
            <>
              <span className="inline-flex items-center gap-2 rounded-md bg-emerald-50 px-4 py-3 font-semibold text-emerald-800 ring-1 ring-emerald-200">
                <CheckCircle2 className="h-5 w-5" aria-hidden /> You are enrolled
              </span>
              {!props.hasCertificate && (
                <button type="button" onClick={onCancel} disabled={pending} className="btn-ghost !text-red-700 hover:!bg-red-50">
                  Cancel enrollment
                </button>
              )}
            </>
          ))}
        {props.canLike && (
          <button
            type="button"
            onClick={onLike}
            disabled={pending}
            aria-label={`${liked ? "Remove like from" : "Like"} this course (${likes} likes)`}
            aria-pressed={liked}
            className="btn-outline btn-lg"
          >
            <Heart className={liked ? "h-5 w-5 fill-current" : "h-5 w-5"} aria-hidden /> {liked ? "Liked" : "Like"}
          </button>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <p aria-live="polite" className="text-[15px] text-ink-soft">
          <strong className="text-ink">{enrolled.toLocaleString("en-US")}</strong> already enrolled ·{" "}
          <strong className="text-ink">{likes.toLocaleString("en-US")}</strong> likes
        </p>
        {props.signedIn && (
          <span className="text-sm text-muted" role="status">
            {connection === "online" ? "Online" : connection === "expired" ? "Sign in to reconnect" : "Reconnecting…"}
          </span>
        )}
      </div>
      {error && (
        <p role="alert" className="text-sm font-semibold text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}
