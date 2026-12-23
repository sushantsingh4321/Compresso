import type { Metadata } from "next";

import { PageHeader } from "@/components/workspace/page-header";
import { PlanView } from "@/features/plans/plan-view";

export const metadata: Metadata = { title: "Plan & usage" };

export default function PlanPage() {
  return (
    <>
      <PageHeader title="Plan & usage" description="This month's metered usage against your plan's limits." />
      <PlanView />
    </>
  );
}
