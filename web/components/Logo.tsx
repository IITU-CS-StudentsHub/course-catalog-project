import Link from "next/link";

/** An original mark: an open book whose pages form an upward arrow. */
export function LogoMark({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden focusable="false">
      <rect width="32" height="32" rx="8" fill="#0056d2" />
      <path d="M7 10.5c3-1.2 6-.9 9 1v12c-3-1.9-6-2.2-9-1z" fill="#fff" opacity=".95" />
      <path d="M25 10.5c-3-1.2-6-.9-9 1v12c3-1.9 6-2.2 9-1z" fill="#b8d3ff" />
      <path d="M16 6.5l3.2 3.4h-2.2V13h-2V9.9h-2.2z" fill="#fff" />
    </svg>
  );
}

export default function Logo() {
  return (
    <Link href="/" className="flex shrink-0 items-center gap-2 rounded-md" aria-label="CourseCatalog home">
      <LogoMark />
      <span className="text-[22px] font-bold tracking-tight text-brand-600">
        course<span className="text-ink">catalog</span>
      </span>
    </Link>
  );
}
