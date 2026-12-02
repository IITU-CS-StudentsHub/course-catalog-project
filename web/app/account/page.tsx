import type { Metadata } from "next";
import Link from "next/link";
import { verifySession } from "@/lib/dal";
import { logout } from "./actions";

export const metadata: Metadata = { title: "Account" };

export default async function AccountPage() {
  const { user } = await verifySession("/account");
  const rows = [
    ...(user.name ? [{ label: "Full name", value: user.name }] : []),
    { label: "Email", value: user.email },
    { label: "Role", value: user.role === "admin" ? "Administrator" : "Student" },
  ];

  return (
    <>
      <section className="border-b border-line bg-brand-50">
        <div className="container-page py-8">
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">Account</h1>
        </div>
      </section>
      <div className="container-page py-8">
        <div className="card max-w-2xl p-6">
          <h2 className="text-xl font-bold">Profile</h2>
          <dl className="mt-4 divide-y divide-line">
            {rows.map((row) => (
              <div key={row.label} className="grid gap-1 py-3 sm:grid-cols-[160px_1fr]">
                <dt className="text-muted">{row.label}</dt>
                <dd className="break-all font-semibold">{row.value}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href="/my-courses" className="btn-primary">
              My Learning
            </Link>
            <form action={logout}>
              <button className="btn-outline">Log out</button>
            </form>
          </div>
        </div>
      </div>
    </>
  );
}
