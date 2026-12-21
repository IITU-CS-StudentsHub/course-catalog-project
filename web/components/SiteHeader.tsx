"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { ChevronDown, Heart, LogOut, Menu, Search, Settings, ShieldCheck, Sparkles, User, X } from "lucide-react";
import Logo from "@/components/Logo";
import ThemeToggle, { type Theme } from "@/components/ThemeToggle";
import { logout } from "@/app/account/actions";
import { cx } from "@/lib/cx";

export type HeaderUser = {
  email: string; role: "student" | "admin"; name: string | null; hasStudentProfile: boolean;
} | null;

const EXPLORE = [
  { href: "/courses", label: "All courses", hint: "Browse the full catalog" },
  { href: "/courses?level=beginner", label: "Beginner", hint: "No experience needed" },
  { href: "/courses?level=intermediate", label: "Intermediate", hint: "Build on the basics" },
  { href: "/courses?level=advanced", label: "Advanced", hint: "Go deep into a topic" },
  { href: "/courses?elective=true", label: "Electives", hint: "Courses you can choose freely" },
];

function initials(user: NonNullable<HeaderUser>): string {
  const source = user.name ?? user.email;
  const parts = source.split(/[\s@._-]+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "") + (parts[1]?.[0] ?? "")).toUpperCase() || "U";
}

/** Closes a popup on outside click and on Escape. */
function useDismiss(open: boolean, close: () => void) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    function onPointer(e: PointerEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) close();
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") close();
    }
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open, close]);
  return ref;
}

function SearchBox({ id, className }: { id: string; className?: string }) {
  const params = useSearchParams();
  const pathname = usePathname();
  const current = pathname === "/courses" ? (params.get("q") ?? "") : "";
  return (
    // A plain GET form: search works even before JavaScript loads.
    <form action="/courses" role="search" className={cx("relative flex w-full items-center", className)}>
      <label htmlFor={id} className="sr-only">
        Search courses
      </label>
      <input
        id={id}
        key={current}
        name="q"
        type="search"
        autoComplete="off"
        defaultValue={current}
        minLength={2}
        maxLength={100}
        placeholder="What do you want to learn?"
        className="h-11 w-full rounded-full border border-input-border bg-panel pl-5 pr-14 text-[15px] text-ink placeholder:text-muted outline-none focus:border-brand-600 focus:ring-2 focus:ring-brand-200"
      />
      <button
        type="submit"
        aria-label="Search"
        className="absolute right-1 flex h-9 w-9 items-center justify-center rounded-full bg-brand-600 text-white hover:bg-brand-700"
      >
        <Search className="h-4 w-4" aria-hidden />
      </button>
    </form>
  );
}

export default function SiteHeader({ user, initialTheme }: { user: HeaderUser; initialTheme: Theme }) {
  const pathname = usePathname();
  const [exploreOpen, setExploreOpen] = useState(false);
  const [userOpen, setUserOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const exploreRef = useDismiss(exploreOpen, () => setExploreOpen(false));
  const userRef = useDismiss(userOpen, () => setUserOpen(false));

  // Close every popup after navigation.
  const [lastPath, setLastPath] = useState(pathname);
  if (lastPath !== pathname) {
    setLastPath(pathname);
    setExploreOpen(false);
    setUserOpen(false);
    setMobileOpen(false);
  }

  const navLink = (href: string) =>
    cx(
      "rounded-md px-3 py-2 text-[15px] font-semibold transition-colors",
      pathname === href || pathname.startsWith(`${href}/`) ? "text-brand-600" : "text-ink-soft hover:text-brand-600",
    );

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-panel/95 backdrop-blur supports-[backdrop-filter]:bg-panel/85">
      <div className="container-page flex h-[68px] items-center gap-3 lg:gap-5">
        <Logo />

        <div ref={exploreRef} className="relative hidden lg:block">
          <button
            type="button"
            onClick={() => setExploreOpen((v) => !v)}
            aria-expanded={exploreOpen}
            aria-controls="explore-menu"
            className="btn-primary !px-4 !py-2"
          >
            Explore <ChevronDown className={cx("h-4 w-4 transition-transform", exploreOpen && "rotate-180")} aria-hidden />
          </button>
          {exploreOpen && (
            <div id="explore-menu" className="absolute left-0 top-full mt-2 w-80 rounded-lg border border-line bg-panel p-2 shadow-[var(--shadow-card-hover)]">
              <p className="px-3 pb-1 pt-2 text-xs font-semibold uppercase tracking-wide text-muted">Explore by level</p>
              <ul>
                {EXPLORE.map((item) => (
                  <li key={item.href}>
                    <Link href={item.href} className="block rounded-md px-3 py-2 hover:bg-brand-50">
                      <span className="block font-semibold text-ink">{item.label}</span>
                      <span className="block text-sm text-muted">{item.hint}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <Suspense fallback={<div className="hidden h-11 max-w-xl flex-1 md:block" />}>
          <SearchBox id="search-desktop" className="hidden max-w-xl flex-1 md:flex" />
        </Suspense>

        <nav aria-label="Main" className="ml-auto hidden items-center gap-1 md:flex">
          <ThemeToggle initialTheme={initialTheme} />
          {user ? (
            <>
              <Link href="/my-courses" className={navLink("/my-courses")}>
                My Learning
              </Link>
              {user.role === "admin" && (
                <Link href="/admin/courses" className={navLink("/admin")}>
                  Admin
                </Link>
              )}
              <div ref={userRef} className="relative ml-2">
                <button
                  type="button"
                  onClick={() => setUserOpen((v) => !v)}
                  aria-expanded={userOpen}
                  aria-controls="user-menu"
                  aria-label="Account menu"
                  className="flex items-center gap-1 rounded-full p-0.5 hover:bg-surface"
                >
                  <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-800 text-sm font-semibold text-white">
                    {initials(user)}
                  </span>
                  <ChevronDown className="h-4 w-4 text-muted" aria-hidden />
                </button>
                {userOpen && (
                  <div id="user-menu" className="absolute right-0 top-full mt-2 w-64 rounded-lg border border-line bg-panel py-2 shadow-[var(--shadow-card-hover)]">
                    <div className="border-b border-line px-4 pb-3">
                      <p className="truncate font-semibold">{user.name ?? "Administrator"}</p>
                      <p className="truncate text-sm text-muted">{user.email}</p>
                    </div>
                    <ul className="py-1">
                      <li>
                        <Link href="/my-courses" className="flex items-center gap-3 px-4 py-2 hover:bg-surface">
                          <User className="h-4 w-4 text-muted" aria-hidden /> My Learning
                        </Link>
                      </li>
                      <li>
                        <Link href="/assistant" className="flex items-center gap-3 px-4 py-2 hover:bg-surface">
                          <Sparkles className="h-4 w-4 text-muted" aria-hidden /> Course assistant
                        </Link>
                      </li>
                      {user.hasStudentProfile && (
                        <li>
                          <Link href="/favorites" className="flex items-center gap-3 px-4 py-2 hover:bg-surface">
                            <Heart className="h-4 w-4 text-muted" aria-hidden /> Favorites
                          </Link>
                        </li>
                      )}
                      {user.role === "admin" && (
                        <li>
                          <Link href="/admin/courses" className="flex items-center gap-3 px-4 py-2 hover:bg-surface">
                            <ShieldCheck className="h-4 w-4 text-muted" aria-hidden /> Admin panel
                          </Link>
                        </li>
                      )}
                      <li>
                        <Link href="/account" className="flex items-center gap-3 px-4 py-2 hover:bg-surface">
                          <Settings className="h-4 w-4 text-muted" aria-hidden /> Account
                        </Link>
                      </li>
                    </ul>
                    <form action={logout} className="border-t border-line pt-1">
                      <button className="flex w-full items-center gap-3 px-4 py-2 text-left hover:bg-surface">
                        <LogOut className="h-4 w-4 text-muted" aria-hidden /> Log out
                      </button>
                    </form>
                  </div>
                )}
              </div>
            </>
          ) : (
            <>
              <Link href="/login" className="rounded-md px-3 py-2 text-[15px] font-semibold text-brand-600 hover:underline">
                Log In
              </Link>
              <Link href="/register" className="btn-primary ml-1">
                Join for Free
              </Link>
            </>
          )}
        </nav>

        <div className="ml-auto flex items-center gap-2 md:hidden">
          <ThemeToggle initialTheme={initialTheme} />
          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-expanded={mobileOpen}
            aria-controls="mobile-menu"
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            className="rounded-md p-2 text-ink hover:bg-surface"
          >
            {mobileOpen ? <X className="h-6 w-6" aria-hidden /> : <Menu className="h-6 w-6" aria-hidden />}
          </button>
        </div>
      </div>

      <div className="container-page pb-3 md:hidden">
        <Suspense fallback={<div className="h-11" />}>
          <SearchBox id="search-mobile" />
        </Suspense>
      </div>

      {mobileOpen && (
        <div id="mobile-menu" className="border-t border-line bg-panel md:hidden">
          <nav aria-label="Mobile" className="container-page flex flex-col py-3">
            <p className="px-3 pb-1 pt-1 text-xs font-semibold uppercase tracking-wide text-muted">Explore</p>
            {EXPLORE.map((item) => (
              <Link key={item.href} href={item.href} className="rounded-md px-3 py-2.5 font-semibold hover:bg-surface">
                {item.label}
              </Link>
            ))}
            <div className="my-2 border-t border-line" />
            {user ? (
              <>
                <Link href="/my-courses" className="rounded-md px-3 py-2.5 font-semibold hover:bg-surface">
                  My Learning
                </Link>
                <Link href="/assistant" className="rounded-md px-3 py-2.5 font-semibold hover:bg-surface">
                  Course assistant
                </Link>
                {user.hasStudentProfile && (
                  <Link href="/favorites" className="rounded-md px-3 py-2.5 font-semibold hover:bg-surface">
                    Favorites
                  </Link>
                )}
                {user.role === "admin" && (
                  <Link href="/admin/courses" className="rounded-md px-3 py-2.5 font-semibold hover:bg-surface">
                    Admin panel
                  </Link>
                )}
                <Link href="/account" className="rounded-md px-3 py-2.5 font-semibold hover:bg-surface">
                  Account
                </Link>
                <form action={logout}>
                  <button className="w-full rounded-md px-3 py-2.5 text-left font-semibold hover:bg-surface">Log out</button>
                </form>
              </>
            ) : (
              <div className="flex gap-3 px-3 pt-1">
                <Link href="/login" className="btn-outline flex-1">
                  Log In
                </Link>
                <Link href="/register" className="btn-primary flex-1">
                  Join for Free
                </Link>
              </div>
            )}
          </nav>
        </div>
      )}
    </header>
  );
}
