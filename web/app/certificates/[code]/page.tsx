import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { apiFetch, ApiError, readProblem } from "@/lib/api";

export const metadata: Metadata = { title: "Course certificate", robots: { index: false, follow: false } };

type Certificate = { studentName: string; courseTitle: string; issuedAt: string };
const date = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" });

export default async function CertificatePage({ params }: PageProps<"/certificates/[code]">) {
  const { code } = await params;
  if (!/^[A-Za-z0-9_-]{22}$/.test(code)) notFound();
  const response = await apiFetch(`/certificates/${encodeURIComponent(code)}`);
  if (response.status === 404) notFound();
  if (!response.ok) throw new ApiError(response.status, await readProblem(response));
  const certificate = (await response.json()) as Certificate;
  return (
    <div className="container-page max-w-3xl py-12">
      <div className="card p-6 sm:p-10">
        <h1 className="text-3xl font-bold">Certificate of completion</h1>
        <p className="mt-4 text-lg text-ink-soft">
          <strong className="text-ink">{certificate.studentName}</strong> completed {certificate.courseTitle}.
        </p>
        <p className="mt-2 text-sm text-muted">{date.format(new Date(certificate.issuedAt))}</p>
        <a className="btn-primary mt-5 w-fit" href={`/api/certificates/${code}/pdf`}>Download PDF</a>
      </div>
    </div>
  );
}
