import Link from "next/link";
import { Heart, Users } from "lucide-react";
import CourseThumb from "@/components/CourseThumb";
import { LogoMark } from "@/components/Logo";
import type { Course } from "@/lib/types";

const LEVEL_LABEL: Record<Course["level"], string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
};

export function levelLabel(level: Course["level"]): string {
  return LEVEL_LABEL[level];
}

export default function CourseCard({ course, as: Tag = "li" }: { course: Course; as?: "li" | "div" }) {
  return (
    <Tag className="h-full">
      <Link
        href={`/courses/${course.id}`}
        className="group flex h-full flex-col overflow-hidden rounded-lg border border-line bg-white shadow-[var(--shadow-card)] transition-shadow hover:shadow-[var(--shadow-card-hover)]"
      >
        <div className="p-2 pb-0">
          <CourseThumb id={course.id} className="aspect-[16/9] w-full rounded-md" />
        </div>
        <div className="flex flex-1 flex-col gap-2 p-4">
          <div className="flex items-center gap-2 text-sm text-ink-soft">
            <LogoMark className="h-5 w-5" />
            <span>University Catalog</span>
          </div>
          <h3 className="text-lg font-bold leading-snug text-ink group-hover:underline">{course.title}</h3>
          <p className="line-clamp-2 text-sm text-muted">
            <span className="font-semibold text-ink-soft">You will learn: </span>
            {course.description}
          </p>
          <div className="mt-auto flex flex-col gap-1.5 pt-2">
            <div className="flex items-center gap-3 text-sm text-ink-soft">
              <span className="inline-flex items-center gap-1">
                <Heart className="h-4 w-4 fill-current text-brand-600" aria-hidden />
                <span className="font-semibold">{course.likes}</span>
                <span className="sr-only">likes</span>
              </span>
              <span className="inline-flex items-center gap-1">
                <Users className="h-4 w-4" aria-hidden />
                {course.enrolledCount} {course.enrolledCount === 1 ? "learner" : "learners"}
              </span>
            </div>
            <p className="text-sm text-muted">
              {levelLabel(course.level)} · {course.isElective ? "Elective" : "Required"} · {course.credits} credits
              {course.lessonsCount > 0 && ` · ${course.lessonsCount} ${course.lessonsCount === 1 ? "lesson" : "lessons"}`}
            </p>
          </div>
        </div>
      </Link>
    </Tag>
  );
}
