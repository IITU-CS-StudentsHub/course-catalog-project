import Link from "next/link";
import type { ReactNode } from "react";

export default function EmptyPage({ code, title, text, action }: { code?: string; title: string; text: string; action?: ReactNode }) {
  return (
    <div className="container-page flex flex-col items-center gap-4 py-20 text-center">
      {code && <p className="text-6xl font-bold text-brand-200">{code}</p>}
      <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
      <p className="max-w-md text-lg text-ink-soft">{text}</p>
      {action ?? (
        <Link href="/courses" className="btn-primary mt-2">
          Explore courses
        </Link>
      )}
    </div>
  );
}
