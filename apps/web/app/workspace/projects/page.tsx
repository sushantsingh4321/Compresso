import type { Metadata } from "next";

import { PageHeader } from "@/components/workspace/page-header";
import { ProjectsView } from "@/features/projects/projects-view";

export const metadata: Metadata = { title: "Saved projects" };

export default function ProjectsPage() {
  return (
    <div className="flex h-[calc(100dvh-3rem)] flex-col lg:h-dvh">
      <PageHeader title="Saved projects" description="Group saved results. Deleting a project keeps its results in History." />
      <ProjectsView />
    </div>
  );
}
