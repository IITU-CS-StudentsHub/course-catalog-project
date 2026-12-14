"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { revokeCertificate } from "@/app/admin/actions";

export default function RevokeButton({ code }: { code: string }) {
  const router = useRouter();
  const [error, setError] = useState("");
  const [pending, startTransition] = useTransition();
  return (
    <div>
      <button type="button" disabled={pending} className="btn-outline" onClick={() => {
        if (!window.confirm("Revoke this certificate permanently?")) return;
        setError("");
        startTransition(async () => {
          const result = await revokeCertificate(code);
          if (result.ok) router.refresh();
          else setError(result.message);
        });
      }}>{pending ? "Revoking…" : "Revoke"}</button>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    </div>
  );
}
