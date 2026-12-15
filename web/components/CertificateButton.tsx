"use client";

import { useState, useTransition } from "react";
import { usePathname, useRouter } from "next/navigation";
import { claimCertificate } from "@/app/courses/[id]/actions";
import { loginUrl } from "@/lib/safe-next";

export default function CertificateButton({ courseId }: { courseId: string }) {
  const router = useRouter();
  const pathname = usePathname();
  const [error, setError] = useState("");
  const [pending, startTransition] = useTransition();
  return (
    <div className="flex flex-col items-start gap-1">
      <button type="button" className="btn-outline" disabled={pending} onClick={() => {
        setError("");
        startTransition(async () => {
          const result = await claimCertificate(courseId);
          if (result.ok) router.push(`/certificates/${encodeURIComponent(result.data.code)}`);
          else if (result.status === 401) router.push(loginUrl(pathname, "expired"));
          else setError(result.message);
        });
      }}>
        {pending ? "Opening certificate…" : "Get certificate"}
      </button>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    </div>
  );
}
