import type { Metadata } from "next";

import { PageHeader } from "@/components/workspace/page-header";
import { HistoryView } from "@/features/history/history-view";

export const metadata: Metadata = { title: "History" };

export default function HistoryPage() {
  return (
    <div className="flex h-[calc(100dvh-3rem)] flex-col lg:h-dvh">
      <PageHeader title="History" description="Results you saved, with token counts recounted by the server." />
      <HistoryView />
    </div>
  );
}
