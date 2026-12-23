import type { Metadata } from "next";

import { WorkspaceShell } from "@/components/workspace/shell";

export const metadata: Metadata = { title: { default: "Workspace", template: "%s · Compresso" } };

export default function WorkspaceLayout({ children }: LayoutProps<"/workspace">) {
  return <WorkspaceShell>{children}</WorkspaceShell>;
}
