import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "About" };

export default function About() {
  return (
    <>
      <section className="border-b border-line bg-brand-50">
        <div className="container-page py-10">
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">About CourseCatalog</h1>
          <p className="mt-2 max-w-2xl text-lg text-ink-soft">
            A team project for the Advanced Web Technologies course.
          </p>
        </div>
      </section>
      <div className="container-page max-w-3xl py-10 text-lg text-ink-soft">
        <p>
          CourseCatalog is a university course catalog with video lessons, progress tracking, live updates and AI-assisted
          search. Students register, enroll for free and learn at their own pace; administrators manage courses and
          upload lessons.
        </p>
        <p className="mt-4">Built with Next.js, FastAPI, PostgreSQL and Docker.</p>
        <Link href="/courses" className="btn-primary mt-8">
          Explore courses
        </Link>
      </div>
    </>
  );
}
