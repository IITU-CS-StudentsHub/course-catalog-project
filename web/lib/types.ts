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
  averageRating: number | null;
  reviewsCount: number;
  tags: CourseTag[];
};

export type CourseTag = { slug: string; name: string };
export type PopularTag = CourseTag & { coursesCount: number };
export type FavoriteCourse = { courseId: string; title: string; createdAt: string };
export type Review = { id: number; rating: number; comment: string; createdAt: string };
export type OwnReview = Review & { isHidden: boolean };
export type AdminReview = OwnReview & { courseId: string; courseTitle: string };

export type LessonPublic = {
  id: number;
  position: number;
  title: string;
  durationSeconds: number;
  isPreview: boolean;
  hasPoster: boolean;
};

export type CourseMatch = { courseId: string; title: string; score: number };
export type CertificateRecord = { code: string; courseId: string | null; studentName: string; courseTitle: string; issuedAt: string };
export type AdminCertificate = CertificateRecord & { revokedAt: string | null };

export type LessonDetail = LessonPublic & {
  courseId: string;
  description: string;
  hasVideo: boolean;
  videoType: "mp4" | "webm" | null;
};

export type LessonAdmin = LessonDetail & {
  videoSize: number | null;
  videoStatus: "draft" | "processing" | "ready" | "failed";
};

export type CourseProgress = {
  completedLessonIds: number[];
  completedLessons: number;
  totalLessons: number;
  percent: number;
  nextLessonId: number | null;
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
  tag?: string;
  isElective?: boolean;
  level?: Level;
  sort: SortOrder;
  page: number;
  pageSize: number;
};
