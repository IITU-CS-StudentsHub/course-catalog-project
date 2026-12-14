import type { Metadata } from "next";
import AdminShell from "@/app/admin/AdminShell";
import AdminReviews from "@/components/admin/AdminReviews";
import Forbidden from "@/components/Forbidden";
import { apiJson } from "@/lib/api";
import { verifyAdmin } from "@/lib/dal";
import type { AdminReview } from "@/lib/types";

export const metadata: Metadata = { title: "Moderate reviews" };

export default async function AdminReviewsPage() {
  const session = await verifyAdmin("/admin/reviews");
  if (!session) return <Forbidden />;
  const reviews = await apiJson<AdminReview[]>("/admin/reviews", { token: session.token });
  return <AdminShell title="Reviews"><AdminReviews reviews={reviews} /></AdminShell>;
}
