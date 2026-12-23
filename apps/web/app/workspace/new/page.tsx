import type { Metadata } from "next";

import { EditorWorkspace } from "@/features/editor/editor-workspace";

export const metadata: Metadata = { title: "New optimization" };

export default function NewOptimizationPage() {
  return <EditorWorkspace />;
}
