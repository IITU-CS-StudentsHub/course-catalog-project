import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { AuthCard } from "@/components/form";
import { getOptionalUser } from "@/lib/dal";
import { safeNext } from "@/lib/safe-next";
import LoginForm from "./LoginForm";

export const metadata: Metadata = { title: "Log in" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function LoginPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  const next = safeNext(typeof params.next === "string" ? params.next : undefined);
  const reason = typeof params.reason === "string" ? params.reason : undefined;

  if (await getOptionalUser()) redirect("/my-courses");

  return (
    <AuthCard
      title="Welcome back"
      subtitle={reason === "signin" ? "Log in to continue." : "Log in to keep learning."}
      footer={
        <>
          New here?{" "}
          <Link href={`/register?next=${encodeURIComponent(next)}`} className="link">
            Join for free
          </Link>
        </>
      }
    >
      {reason === "expired" && (
        <p role="alert" className="mb-5 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm font-semibold text-amber-900">
          Session expired. Please sign in again.
        </p>
      )}
      <LoginForm next={next} />
    </AuthCard>
  );
}
