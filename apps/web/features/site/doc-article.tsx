import type { DocPage } from "@/lib/docs";

/** A docs page. The HTML comes from the repository's own markdown files, rendered at build time. */
export function DocArticle({ doc }: { doc: DocPage }) {
  return (
    <article
      className="doc-content"
      // Rendered from markdown in this repository (docs/), not from user input.
      dangerouslySetInnerHTML={{ __html: doc.html }}
    />
  );
}
