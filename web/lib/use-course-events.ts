"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import type { Course } from "@/lib/types";

const API_ORIGIN = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const SOCKET_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";

type Props = {
  courseId: string; signedIn: boolean; initialLikes: number; initialEnrolled: number; refreshOnReconnect?: boolean;
};
type ConnectionState = "reconnecting" | "online" | "expired";

export function useCourseEvents({ courseId, signedIn, initialLikes, initialEnrolled, refreshOnReconnect = false }: Props) {
  const router = useRouter();
  const [likes, setLikes] = useState(initialLikes);
  const [enrolled, setEnrolled] = useState(initialEnrolled);
  const [connection, setConnection] = useState<ConnectionState>("reconnecting");

  useEffect(() => {
    if (!signedIn) return;
    const controller = new AbortController();
    let socket: WebSocket | undefined;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let delay = 1000;
    let likesRevision = 0;
    let enrollmentRevision = 0;

    function retry() {
      if (controller.signal.aborted) return;
      setConnection("reconnecting");
      retryTimer = setTimeout(connect, delay);
      delay = Math.min(delay * 2, 30_000);
    }

    async function resync(current: WebSocket) {
      const likeSnapshot = likesRevision;
      const enrollmentSnapshot = enrollmentRevision;
      try {
        const response = await fetch(`${API_ORIGIN}/courses/${encodeURIComponent(courseId)}`, {
          cache: "no-store",
          signal: controller.signal,
        });
        if (controller.signal.aborted || socket !== current || current.readyState !== WebSocket.OPEN) return;
        if (response.status === 404) router.refresh();
        if (!response.ok) return;
        const course = (await response.json()) as Course;
        if (controller.signal.aborted || socket !== current || current.readyState !== WebSocket.OPEN) return;
        if (likesRevision === likeSnapshot) setLikes((count) => Math.max(count, course.likes));
        if (enrollmentRevision === enrollmentSnapshot) setEnrolled(course.enrolledCount);
        delay = 1000;
      } catch {
        // The socket can still deliver events if the public REST request fails.
      }
    }

    async function connect() {
      try {
        const response = await fetch("/api/ws/ticket", { method: "POST", signal: controller.signal });
        if (controller.signal.aborted) return;
        if (response.status === 401) {
          setConnection("expired");
          return;
        }
        if (!response.ok) {
          retry();
          return;
        }
        const { ticket } = (await response.json()) as { ticket: string };
        if (controller.signal.aborted) return;
        const url = new URL(SOCKET_URL);
        url.searchParams.set("ticket", ticket);
        const current = new WebSocket(url);
        socket = current;
        current.onopen = () => {
          setConnection("online");
          if (refreshOnReconnect) router.refresh();
          void resync(current);
        };
        current.onmessage = ({ data }) => {
          if (typeof data !== "string" || controller.signal.aborted) return;
          try {
            const event = JSON.parse(data);
            if (event.courseId !== courseId) return;
            if (event.type === "course.liked" && typeof event.likes === "number") {
              const count = event.likes;
              likesRevision++;
              setLikes((previous) => Math.max(previous, count));
            } else if (
              (event.type === "enrollment.created" || event.type === "enrollment.deleted")
              && typeof event.enrolled === "number"
            ) {
              enrollmentRevision++;
              setEnrolled(event.enrolled);
            } else if (["course.updated", "course.deleted", "lesson.video_status"].includes(event.type)) {
              router.refresh();
            }
          } catch {
            // Ignore a message that is not a course event.
          }
        };
        current.onclose = retry;
      } catch {
        retry();
      }
    }

    void connect();
    return () => {
      controller.abort();
      clearTimeout(retryTimer);
      if (socket) {
        socket.onopen = socket.onmessage = socket.onclose = null;
        socket.close();
      }
    };
  }, [courseId, refreshOnReconnect, router, signedIn]);

  return { likes, enrolled, connection, setLikes, setEnrolled };
}
