import AdminShell from "@/app/admin/AdminShell";
import Forbidden from "@/components/Forbidden";
import { apiJson } from "@/lib/api";
import { verifyAdmin } from "@/lib/dal";
import type { AdminCertificate } from "@/lib/types";
import RevokeButton from "./RevokeButton";

export default async function AdminCertificates() {
  const session = await verifyAdmin("/admin/certificates");
  if (!session) return <Forbidden />;
  const records = await apiJson<AdminCertificate[]>("/admin/certificates", { token: session.token });
  return (
    <AdminShell title="Certificates">
      {records.length > 0 ? (
        <ul className="grid gap-3">
          {records.map((record) => <li key={record.code} className="card flex flex-wrap items-center justify-between gap-3 p-4">
            <div><p className="font-semibold">{record.studentName}</p><p className="text-ink-soft">{record.courseTitle}</p></div>
            {record.revokedAt ? <span className="text-sm text-muted">Revoked</span> : <RevokeButton code={record.code} />}
          </li>)}
        </ul>
      ) : <p className="text-ink-soft">No certificates have been issued yet.</p>}
    </AdminShell>
  );
}
