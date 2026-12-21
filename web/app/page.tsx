import Link from "next/link";
import { ArrowRight, BarChart3, GraduationCap, Layers, MonitorPlay, Sparkles, Users } from "lucide-react";
import CourseCard from "@/components/CourseCard";
import CourseThumb from "@/components/CourseThumb";
import { getOptionalUser } from "@/lib/dal";
import { getCoursePage } from "@/lib/courses";
import type { Level } from "@/lib/types";

const LEVELS: { level: Level; title: string; text: string }[] = [
  { level: "beginner", title: "Beginner", text: "Start from zero with friendly, practical courses." },
  { level: "intermediate", title: "Intermediate", text: "Turn the basics into real projects and habits." },
  { level: "advanced", title: "Advanced", text: "Go deep: systems, machine learning and the cloud." },
];

const BENEFITS = [
  { icon: MonitorPlay, title: "Learn with video lessons", text: "Watch short lessons, seek to any moment and pick up where you left off." },
  { icon: BarChart3, title: "Track your progress", text: "Mark lessons as completed and see how far you are in every course." },
  { icon: Sparkles, title: "Find courses with AI", text: "Describe your interests and get recommendations and answers from the catalog." },
];

export default async function Home() {
  const [user, popular, ...levelTotals] = await Promise.all([
    getOptionalUser(),
    getCoursePage({ sort: "popular", page: 1, pageSize: 8 }),
    ...LEVELS.map((l) => getCoursePage({ sort: "popular", page: 1, pageSize: 1, level: l.level })),
  ]);
  const heroCourses = popular.courses.slice(0, 3);

  return (
    <>
      {/* Hero */}
      <section className="overflow-hidden bg-gradient-to-b from-brand-50 to-canvas">
        <div className="container-page grid items-center gap-10 py-12 md:py-16 lg:grid-cols-2">
          <div className="flex flex-col gap-6">
            <p className="inline-flex w-fit items-center gap-2 rounded-full bg-panel px-3 py-1 text-sm font-semibold text-brand-700 shadow-[var(--shadow-card)]">
              <GraduationCap className="h-4 w-4" aria-hidden /> {popular.total} university courses
            </p>
            <h1 className="text-4xl font-bold leading-[1.1] tracking-tight text-ink sm:text-5xl lg:text-[56px]">
              Build skills that <span className="text-brand-600">move you forward</span>
            </h1>
            <p className="max-w-xl text-lg text-ink-soft">
              Enroll for free in courses from our university catalog, learn with video lessons and track your progress
              from the first lesson to the certificate.
            </p>
            <div className="flex flex-wrap gap-3">
              {user ? (
                <Link href="/my-courses" className="btn-primary btn-lg">
                  Continue learning <ArrowRight className="h-5 w-5" aria-hidden />
                </Link>
              ) : (
                <Link href="/register" className="btn-primary btn-lg">
                  Join for Free
                </Link>
              )}
              <Link href="/courses" className="btn-outline btn-lg">
                Explore courses
              </Link>
            </div>
            <dl className="mt-2 flex flex-wrap gap-x-10 gap-y-4">
              {[
                { icon: Layers, value: popular.total, label: "courses" },
                { icon: Users, value: popular.courses.reduce((n, c) => n + c.enrolledCount, 0), label: "enrollments in top courses" },
              ].map(({ icon: Icon, value, label }) => (
                <div key={label} className="flex items-center gap-3">
                  <Icon className="h-6 w-6 text-brand-600" aria-hidden />
                  <div>
                    <dt className="sr-only">{label}</dt>
                    <dd className="text-2xl font-bold leading-none">{value}</dd>
                    <dd className="text-sm text-muted">{label}</dd>
                  </div>
                </div>
              ))}
            </dl>
          </div>

          {/* A collage of real course covers */}
          <div className="relative hidden h-[420px] lg:block" aria-hidden>
            <div className="absolute right-4 top-6 h-[380px] w-[380px] rounded-full bg-brand-100" />
            {heroCourses.map((course, i) => (
              <div
                key={course.id}
                className="absolute w-64 overflow-hidden rounded-xl border border-line bg-panel shadow-[var(--shadow-card-hover)]"
                style={{ top: [24, 0, 232][i], left: [0, 296, 150][i], rotate: `${[-2, 2, -1][i]}deg` }}
              >
                <CourseThumb id={course.id} className="h-28 w-full" />
                <div className="p-3">
                  <p className="line-clamp-1 font-bold">{course.title}</p>
                  <p className="text-sm text-muted">
                    {course.enrolledCount} {course.enrolledCount === 1 ? "learner" : "learners"} · {course.credits} credits
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Explore by level */}
      <section className="container-page py-12" aria-labelledby="levels-title">
        <h2 id="levels-title" className="text-[28px] font-bold tracking-tight">
          Explore by level
        </h2>
        <p className="mt-1 text-ink-soft">Pick a starting point that matches your experience.</p>
        <ul className="mt-6 grid gap-4 sm:grid-cols-3">
          {LEVELS.map((l, i) => (
            <li key={l.level}>
              <Link
                href={`/courses?level=${l.level}`}
                className="group flex h-full items-center gap-4 rounded-lg border border-line bg-panel p-5 shadow-[var(--shadow-card)] transition-shadow hover:shadow-[var(--shadow-card-hover)]"
              >
                <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-lg font-bold text-brand-700">
                  {i + 1}
                </span>
                <span className="flex-1">
                  <span className="block text-lg font-bold group-hover:underline">{l.title}</span>
                  <span className="block text-sm text-muted">{l.text}</span>
                  <span className="mt-1 block text-sm font-semibold text-brand-600">{levelTotals[i].total} courses</span>
                </span>
                <ArrowRight className="h-5 w-5 text-brand-600 transition-transform group-hover:translate-x-1" aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
      </section>

      {/* Most popular */}
      <section className="container-page py-6" aria-labelledby="popular-title">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 id="popular-title" className="text-[28px] font-bold tracking-tight">
              Most popular courses
            </h2>
            <p className="mt-1 text-ink-soft">The courses learners like and join the most.</p>
          </div>
          <Link href="/courses" className="link inline-flex items-center gap-1">
            View all <ArrowRight className="h-4 w-4" aria-hidden />
          </Link>
        </div>
        <ul className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {popular.courses.map((course) => (
            <CourseCard key={course.id} course={course} />
          ))}
        </ul>
      </section>

      {/* Benefits */}
      <section className="mt-12 bg-surface py-14" aria-labelledby="benefits-title">
        <div className="container-page">
          <h2 id="benefits-title" className="text-[28px] font-bold tracking-tight">
            Learning that fits your schedule
          </h2>
          <ul className="mt-8 grid gap-6 md:grid-cols-3">
            {BENEFITS.map(({ icon: Icon, title, text }) => (
              <li key={title} className="card flex flex-col gap-3 p-6">
                <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-brand-600 text-white">
                  <Icon className="h-6 w-6" aria-hidden />
                </span>
                <h3 className="text-lg font-bold">{title}</h3>
                <p className="text-ink-soft">{text}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Call to action */}
      {!user && (
        <section className="container-page pt-14">
          <div className="flex flex-col items-start gap-6 rounded-2xl bg-brand-800 px-8 py-10 text-white md:flex-row md:items-center md:justify-between md:px-12">
            <div>
              <h2 className="text-[28px] font-bold leading-tight">Take the next step toward your goals</h2>
              <p className="mt-2 text-brand-100">Create a free account and enroll in your first course today.</p>
            </div>
            <Link href="/register" className="btn btn-lg bg-white !text-[#00419e] hover:bg-brand-50 dark:hover:bg-white/90">
              Join for Free
            </Link>
          </div>
        </section>
      )}
    </>
  );
}
