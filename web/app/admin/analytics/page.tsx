import type { Metadata } from "next";
import AdminShell from "@/app/admin/AdminShell";
import Forbidden from "@/components/Forbidden";
import { apiJson } from "@/lib/api";
import { verifyAdmin } from "@/lib/dal";

export const metadata: Metadata = { title: "Analytics" };

type Analytics = {
  enrollmentsByDay: DayCount[];
  enrollmentsByCourse: { courseId: string; title: string; count: number }[];
  topCompletedLessons: { lessonId: number; title: string; count: number }[];
};

type DayCount = { day: string; count: number };
const date = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

function EnrollmentsChart({ rows }: { rows: DayCount[] }) {
  const width = 640;
  const height = 160;
  const column = width / Math.max(1, rows.length);
  const peak = Math.max(1, ...rows.map((row) => row.count));
  return (
    <figure aria-labelledby="enrollment-chart" className="card mb-4 flex flex-col gap-3 p-5">
      <figcaption id="enrollment-chart" className="text-xl font-bold">Daily enrollments</figcaption>
      <svg
        role="img" aria-labelledby="daily-chart-title daily-chart-description"
        viewBox={`0 0 ${width} ${height}`} className="max-h-52 w-full"
      >
        <title id="daily-chart-title">Bar chart of enrollments by day</title>
        <desc id="daily-chart-description">Daily totals are listed in the table below.</desc>
        <line x1={0} x2={width} y1={height - 1} y2={height - 1} className="stroke-line" />
        {rows.map((row, index) => {
          const bar = (row.count / peak) * (height - 2);
          return <rect key={row.day} x={column * index + 2} y={height - 1 - bar}
            width={Math.max(0, column - 4)} height={bar} className="fill-brand-600">
            <title>{date.format(new Date(row.day))} · {row.count} enrollments</title>
          </rect>;
        })}
      </svg>
      <div aria-hidden="true" className="flex justify-between text-sm text-muted">
        {rows.length > 0 && <>
          <span>{date.format(new Date(rows[0].day))}</span>
          <span>{date.format(new Date(rows[rows.length - 1].day))}</span>
        </>}
      </div>
      <details>
        <summary className="link cursor-pointer">Daily totals table</summary>
        <table className="mt-2 w-full text-left text-sm">
          <thead><tr><th scope="col">Date (UTC)</th><th scope="col">Enrollments</th></tr></thead>
          <tbody className="divide-y divide-line">
            {rows.map((row) => (
              <tr key={row.day}><th scope="row" className="py-1 font-normal">{date.format(new Date(row.day))}</th><td>{row.count}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

export default async function AdminAnalyticsPage() {
  const session = await verifyAdmin("/admin/analytics");
  if (!session) return <Forbidden />;
  const data = await apiJson<Analytics>("/admin/analytics?days=30", { token: session.token });
  return (
    <AdminShell title="Analytics">
      <EnrollmentsChart rows={data.enrollmentsByDay} />
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card p-5" aria-labelledby="enrollment-analytics">
          <h2 id="enrollment-analytics" className="text-xl font-bold">Enrollments in the last 30 days</h2>
          {data.enrollmentsByCourse.length ? (
            <ul className="mt-3 divide-y divide-line">
              {data.enrollmentsByCourse.map((course) => (
                <li className="flex justify-between gap-3 py-2" key={course.courseId}>
                  <span>{course.title}</span><span className="font-semibold">{course.count}</span>
                </li>
              ))}
            </ul>
          ) : <p className="mt-3 text-ink-soft">No enrollments in this period.</p>}
        </section>
        <section className="card p-5" aria-labelledby="completion-analytics">
          <h2 id="completion-analytics" className="text-xl font-bold">Most completed lessons</h2>
          {data.topCompletedLessons.length ? (
            <ul className="mt-3 divide-y divide-line">
              {data.topCompletedLessons.map((lesson) => (
                <li className="flex justify-between gap-3 py-2" key={lesson.lessonId}>
                  <span>{lesson.title}</span><span className="font-semibold">{lesson.count}</span>
                </li>
              ))}
            </ul>
          ) : <p className="mt-3 text-ink-soft">No lessons completed in this period.</p>}
        </section>
      </div>
    </AdminShell>
  );
}
