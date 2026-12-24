import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { DocArticle } from "@/features/site/doc-article";
import { loadDoc } from "@/lib/docs";

export const metadata: Metadata = { title: "Documentation" };

export default function DocsIndexPage() {
  const doc = loadDoc([]);
  if (!doc) notFound();
  return <DocArticle doc={doc} />;
}
