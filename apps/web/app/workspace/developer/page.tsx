import type { Metadata } from "next";

import { PageHeader } from "@/components/workspace/page-header";
import { DeveloperView } from "@/features/developer/developer-view";

export const metadata: Metadata = { title: "Developer API" };

export default function DeveloperPage() {
  return (
    <>
      <PageHeader title="Developer API" description="Call Compresso from your own code with an API key." />
      <DeveloperView />
    </>
  );
}
