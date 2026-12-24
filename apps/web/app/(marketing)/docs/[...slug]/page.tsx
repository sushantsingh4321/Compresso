import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { DocArticle } from "@/features/site/doc-article";
import { allDocSlugs, loadDoc } from "@/lib/docs";

// Every docs file is prerendered. Another path renders the not-found page; with Cache
// Components that is streamed, so the status is 200 with a noindex tag (a soft 404).
export function generateStaticParams() {
  return allDocSlugs()
    .filter((slug) => slug.length > 0)
    .map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: PageProps<"/docs/[...slug]">): Promise<Metadata> {
  const { slug } = await params;
  return { title: loadDoc(slug)?.title ?? "Documentation" };
}

export default async function DocPage({ params }: PageProps<"/docs/[...slug]">) {
  const { slug } = await params;
  const doc = loadDoc(slug);
  if (!doc) notFound();
  return <DocArticle doc={doc} />;
}
