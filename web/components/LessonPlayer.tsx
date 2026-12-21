"use client";

import { useCallback, useEffect, useRef, useState, useTransition } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Award } from "lucide-react";
import { enrollInCourse, setLessonCompleted } from "@/app/courses/[id]/actions";
import CertificateButton from "@/components/CertificateButton";
import { loginUrl } from "@/lib/safe-next";
import LessonQuestion from "@/components/LessonQuestion";

export function LessonEnrollButton({ courseId }: { courseId: string }) {
  const router = useRouter();
  const pathname = usePathname();
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);

  function enroll() {
    setError(null);
    startTransition(async () => {
      const result = await enrollInCourse(courseId);
      if (result.ok || result.status === 409) router.refresh();
      else if (result.status === 401) router.push(loginUrl(pathname, "expired"));
      else setError(result.message);
    });
  }

  return (
    <div className="flex flex-col items-start gap-2">
      <button type="button" className="btn-primary" disabled={pending} onClick={enroll}>
        {pending ? "Enrolling…" : "Enroll for free"}
      </button>
      {error && <p role="alert" className="text-sm font-semibold text-red-700">{error}</p>}
    </div>
  );
}

type Props = {
  courseId: string;
  lessonId: number;
  title: string;
  completed: boolean | null;
  resume: { seconds: number; maxSeconds: number } | null;
  hasPoster: boolean;
  courseCompleted?: boolean;
};

export default function LessonPlayer({
  courseId, lessonId, title, completed, resume, hasPoster, courseCompleted = false,
}: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const player = useRef<HTMLVideoElement>(null);
  const [videoError, setVideoError] = useState(false);
  const [progressError, setProgressError] = useState<string | null>(null);
  const [justCompletedCourse, setJustCompletedCourse] = useState(false);
  const [resumeError, setResumeError] = useState(false);
  const [pending, startTransition] = useTransition();
  const [initialSeconds] = useState(resume?.seconds ?? 0);
  const maxSeconds = resume?.maxSeconds;
  const position = useRef({ saved: initialSeconds, lastWrite: -Infinity, sending: false, queued: null as number | null });
  const appliedPosition = useRef(false);

  const seekToSavedPosition = useCallback((video: HTMLVideoElement) => {
    if (appliedPosition.current || position.current.saved === 0) return;
    appliedPosition.current = true;
    const duration = Number.isFinite(video.duration) ? video.duration : position.current.saved;
    video.currentTime = Math.min(position.current.saved, duration);
  }, []);

  const savePosition = useCallback((force: boolean) => {
    const video = player.current;
    if (maxSeconds === undefined || !video || video.readyState === 0) return;
    const state = position.current;
    const seconds = Math.min(maxSeconds, Math.floor(video.currentTime));
    const now = performance.now();
    if (!force && now - state.lastWrite < 15_000) return;
    if (!state.sending && seconds === state.saved) return;
    state.lastWrite = now;
    if (state.sending) {
      state.queued = seconds;
      return;
    }

    state.sending = true;
    async function send() {
      let next: number | null = seconds;
      while (next !== null) {
        if (next !== state.saved) {
          try {
            const response = await fetch(`/api/lessons/${lessonId}/position`, {
              method: "PUT",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ positionSeconds: next }),
              keepalive: true,
            });
            if (!response.ok) throw new Error("Could not save position");
            state.saved = next;
            setResumeError(false);
          } catch {
            setResumeError(true);
          }
        }
        next = state.queued;
        state.queued = null;
      }
      state.sending = false;
    }
    void send();
  }, [lessonId, maxSeconds]);

  useEffect(() => {
    if (maxSeconds === undefined) return;
    const saveWhenHidden = () => { if (document.visibilityState === "hidden") savePosition(true); };
    document.addEventListener("visibilitychange", saveWhenHidden);
    return () => document.removeEventListener("visibilitychange", saveWhenHidden);
  }, [maxSeconds, savePosition]);

  useEffect(() => {
    // Video metadata can arrive before the browser hydrates the player.
    const video = player.current;
    if (video && video.readyState >= 1) seekToSavedPosition(video);
  }, [seekToSavedPosition]);

  function toggleCompleted() {
    setProgressError(null);
    const marking = !completed;
    startTransition(async () => {
      const result = await setLessonCompleted(lessonId, marking);
      if (result.ok) {
        setJustCompletedCourse(marking && result.data.percent === 100);
        router.refresh();
      } else if (result.status === 401) router.push(loginUrl(pathname, "expired"));
      else setProgressError(result.message);
    });
  }

  return (
    <div className="flex flex-col gap-3">
      <video
        ref={player}
        aria-label={title}
        controls
        playsInline
        preload="metadata"
        src={`/api/lessons/${lessonId}/video`}
        poster={hasPoster ? `/api/lessons/${lessonId}/poster` : undefined}
        onError={() => setVideoError(true)}
        onLoadedMetadata={(event) => seekToSavedPosition(event.currentTarget)}
        onTimeUpdate={() => savePosition(false)}
        onPause={() => savePosition(true)}
        className="aspect-video w-full rounded-xl bg-neutral-950"
      >
        Your browser does not support video playback.
      </video>
      {videoError && (
        <div role="alert" className="card flex flex-wrap items-center justify-between gap-3 p-4">
          <p className="text-ink-soft">The video could not be loaded. Check your connection and try again.</p>
          <button type="button" className="btn-outline" onClick={() => {
            setVideoError(false);
            appliedPosition.current = false;
            player.current?.load();
          }}>
            Retry video
          </button>
        </div>
      )}
      {resumeError && <p role="status" className="text-sm text-ink-soft">Could not save your playback position. Playback can continue.</p>}
      <LessonQuestion lessonId={lessonId} seek={(seconds) => {
        const video = player.current;
        if (video && Number.isFinite(video.duration)) video.currentTime = Math.min(seconds, video.duration);
      }} />
      {completed !== null && (
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" className="btn-outline" disabled={pending} onClick={toggleCompleted}>
            {pending ? "Saving…" : completed ? "Mark as incomplete" : "Mark as completed"}
          </button>
          {completed && <span className="font-semibold text-emerald-800" role="status">Completed</span>}
          {progressError && <p role="alert" className="text-sm font-semibold text-red-700">{progressError}</p>}
        </div>
      )}
      {justCompletedCourse && !courseCompleted && (
        <div role="status" className="flex flex-wrap items-center justify-between gap-4 rounded-lg bg-emerald-50 p-4 ring-1 ring-emerald-200">
          <div className="flex items-center gap-3">
            <Award className="h-6 w-6 shrink-0 text-emerald-800" aria-hidden />
            <div>
              <p className="font-bold text-emerald-800">Course completed — your certificate is ready!</p>
              <p className="text-sm text-ink-soft">Open your certificate to view, share or download the PDF.</p>
            </div>
          </div>
          <CertificateButton courseId={courseId} />
        </div>
      )}
    </div>
  );
}
