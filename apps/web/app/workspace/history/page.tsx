import type { Metadata } from "next";

import { NotYetBuilt } from "@/components/workspace/not-yet-built";
import { PageHeader } from "@/components/workspace/page-header";

export const metadata: Metadata = { title: "History" };

export default function HistoryPage() {
  return (
    <>
      <PageHeader title="History" description="Every optimization you run, with versions and savings." />
      <NotYetBuilt phase={3} what="Optimization history" />
    </>
  );
}
