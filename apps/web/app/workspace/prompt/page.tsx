import type { Metadata } from "next";

import { EditorWorkspace } from "@/features/editor/editor-workspace";

export const metadata: Metadata = { title: "Prompt optimization" };

export default function PromptOptimizationPage() {
  return <EditorWorkspace initialMode="prompt" />;
}
