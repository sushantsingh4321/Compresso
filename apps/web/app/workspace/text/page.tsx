import type { Metadata } from "next";

import { EditorWorkspace } from "@/features/editor/editor-workspace";

export const metadata: Metadata = { title: "Text optimization" };

export default function TextOptimizationPage() {
  return <EditorWorkspace initialMode="text" />;
}
