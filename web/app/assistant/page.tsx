import type { Metadata } from "next";
import { verifySession } from "@/lib/dal";
import RecommendationForm from "./RecommendationForm";
import RetrievalForm from "./RetrievalForm";

export const metadata: Metadata = { title: "Course assistant" };

export default async function AssistantPage() {
  await verifySession("/assistant");
  return (
    <div className="container-page flex flex-col gap-6 py-9 sm:py-12">
      <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">Course assistant</h1>
      <RecommendationForm />
      <div className="grid gap-4 lg:grid-cols-2">
        <RetrievalForm kind="search" />
        <RetrievalForm kind="ask" />
      </div>
    </div>
  );
}
