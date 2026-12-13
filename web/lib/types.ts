export type Level = "beginner" | "intermediate" | "advanced";
export type SortOrder = "popular" | "title";

export type Course = {
  id: string;
  title: string;
  description: string;
  credits: number;
  isElective: boolean;
  likes: number;
  level: Level;
  enrolledCount: number;
  lessonsCount: number;
  durationSeconds: number;
};

export type LessonPublic = {
  id: number;
  position: number;
  title: string;
  durationSeconds: number;
  isPreview: boolean;
};

export type LessonAdmin = LessonPublic & {
  courseId: string;
  description: string;
  hasVideo: boolean;
  videoType: "mp4" | "webm" | null;
  videoSize: number | null;
  videoStatus: "draft" | "processing" | "ready" | "failed";
};

export type CurrentUser = {
  id: number;
  email: string;
  role: "student" | "admin";
  studentId: number | null;
  name: string | null;
};

export type EnrollmentDetail = {
  id: number;
  courseId: string;
  studentId: number;
  enrolledAt: string;
  courseTitle: string;
  studentName: string;
};

/** RFC 9457 Problem Details as returned by the API. */
export type Problem = {
  type: string;
  title: string;
  status: number;
  detail?: string;
  errors?: { field: string; message: string }[];
};

/** Result of a Server Action that a Client Component renders. */
export type ActionResult<T = undefined> =
  | { ok: true; data: T }
  | { ok: false; status: number; message: string; fieldErrors?: Record<string, string> };

export type CatalogQuery = {
  q?: string;
  isElective?: boolean;
  level?: Level;
  sort: SortOrder;
  page: number;
  pageSize: number;
};
