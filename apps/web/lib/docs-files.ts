/** Which documentation pages exist: the markdown files in the repository's docs/ folder. */
import { readdirSync, statSync } from "node:fs";
import path from "node:path";

// Read only at build time, so the docs folder needn't be traced into the server bundle.
export const DOCS_ROOT = path.resolve(/* turbopackIgnore: true */ process.cwd(), "../../docs");

/** "guides/api-tutorial.md" → ["guides", "api-tutorial"]; "api/README.md" → ["api"]. */
export function slugOf(relative: string): string[] {
  const parts = relative.replace(/\.md$/, "").split(path.sep);
  if (parts.at(-1) === "README") parts.pop();
  return parts;
}

export function hrefOf(slug: string[]): string {
  return slug.length ? `/docs/${slug.join("/")}` : "/docs";
}

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) return walk(full);
    return name.endsWith(".md") ? [path.relative(DOCS_ROOT, full)] : [];
  });
}

export function allDocSlugs(): string[][] {
  return walk(DOCS_ROOT).map(slugOf);
}
