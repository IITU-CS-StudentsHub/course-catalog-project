import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { AuthCard } from "@/components/form";
import { getOptionalUser } from "@/lib/dal";
import { safeNext } from "@/lib/safe-next";
import RegisterForm from "./RegisterForm";

export const metadata: Metadata = { title: "Join for free" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function RegisterPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  const next = safeNext(typeof params.next === "string" ? params.next : undefined);

  if (await getOptionalUser()) redirect("/my-courses");

  return (
    <AuthCard
      title="Sign up"
      subtitle="Learn on your own time from university courses."
      footer={
        <>
          Already have an account?{" "}
          <Link href={`/login?next=${encodeURIComponent(next)}`} className="link">
            Log in
          </Link>
        </>
      }
    >
      <RegisterForm next={next} />
    </AuthCard>
  );
}
