import Link from "next/link";
import { ShieldAlert } from "lucide-react";

export default function Forbidden() {
  return (
    <div role="alert" className="container-page flex flex-col items-center gap-4 py-20 text-center">
      <ShieldAlert className="h-12 w-12 text-brand-600" aria-hidden />
      <h1 className="text-3xl font-bold tracking-tight">Insufficient permissions</h1>
      <p className="max-w-md text-lg text-ink-soft">This page is available to administrators only.</p>
      <Link href="/" className="btn-primary mt-2">
        Go home
      </Link>
    </div>
  );
}
