import Link from "next/link";
import { LogoMark } from "@/components/Logo";

const COLUMNS = [
  {
    title: "Explore",
    links: [
      { href: "/courses", label: "All courses" },
      { href: "/courses?level=beginner", label: "Beginner courses" },
      { href: "/courses?level=advanced", label: "Advanced courses" },
      { href: "/courses?elective=true", label: "Electives" },
    ],
  },
  {
    title: "Learners",
    links: [
      { href: "/register", label: "Create an account" },
      { href: "/login", label: "Log in" },
      { href: "/my-courses", label: "My Learning" },
      { href: "/account", label: "Account" },
    ],
  },
  {
    title: "About",
    links: [
      { href: "/about", label: "About the project" },
      { href: "/courses?sort=title", label: "Catalog A–Z" },
    ],
  },
];

export default function SiteFooter() {
  return (
    <footer className="border-t border-line bg-surface">
      <div className="container-page grid gap-10 py-12 sm:grid-cols-2 lg:grid-cols-4">
        <div className="flex flex-col gap-3">
          <div className="flex items-center gap-2">
            <LogoMark className="h-7 w-7" />
            <span className="text-lg font-bold text-brand-600">
              course<span className="text-ink">catalog</span>
            </span>
          </div>
          <p className="max-w-xs text-sm text-muted">
            University courses with video lessons, progress tracking and AI-assisted search.
          </p>
        </div>
        {COLUMNS.map((column) => (
          <nav key={column.title} aria-label={column.title}>
            <h2 className="mb-3 text-base font-bold text-ink">{column.title}</h2>
            <ul className="flex flex-col gap-2">
              {column.links.map((link) => (
                <li key={link.href}>
                  <Link href={link.href} className="text-sm text-ink-soft hover:text-brand-600 hover:underline">
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="border-t border-line">
        <p className="container-page py-5 text-sm text-muted">
          © {new Date().getFullYear()} CourseCatalog · Advanced Web Technologies final project
        </p>
      </div>
    </footer>
  );
}
