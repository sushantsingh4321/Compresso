import type { Metadata } from "next";

import { NotYetBuilt } from "@/components/workspace/not-yet-built";
import { PageHeader } from "@/components/workspace/page-header";

export const metadata: Metadata = { title: "Saved projects" };

export default function ProjectsPage() {
  return (
    <>
      <PageHeader title="Saved projects" description="Group related optimizations and documents." />
      <NotYetBuilt phase={4} what="Saved projects and document uploads" />
    </>
  );
}
