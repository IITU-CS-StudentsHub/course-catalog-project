import Link from "next/link";
import type { ReactNode } from "react";

/** The banner shared by admin pages. */
export default function AdminShell({
  title,
  crumbs = [],
  children,
}: {
  title: string;
  crumbs?: { href: string; label: string }[];
  children: ReactNode;
}) {
  return (
    <>
      <section className="border-b border-line bg-brand-50">
        <div className="container-page py-8">
          <nav aria-label="Breadcrumb" className="mb-2 text-sm text-ink-soft">
            <Link href="/admin/courses" className="hover:underline">
              Admin
            </Link>
            {crumbs.map((c) => (
              <span key={c.href}>
                {" "}
                ›{" "}
                <Link href={c.href} className="hover:underline">
                  {c.label}
                </Link>
              </span>
            ))}
          </nav>
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{title}</h1>
          <nav aria-label="Admin tools" className="mt-3 flex gap-4 text-sm font-semibold">
            <Link href="/admin/courses" className="link">Courses</Link>
            <Link href="/admin/analytics" className="link">Analytics</Link>
            <Link href="/admin/reviews" className="link">Reviews</Link>
            <Link href="/admin/certificates" className="link">Certificates</Link>
          </nav>
        </div>
      </section>
      <div className="container-page py-8">{children}</div>
    </>
  );
}
