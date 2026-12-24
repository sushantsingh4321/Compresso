/**
 * The documentation centre renders the repository's docs/ folder, so the docs in the app
 * and in the repository are the same files. Read at build time (pages are prerendered).
 */
import { readFileSync, statSync } from "node:fs";
import path from "node:path";

import { Marked, type Tokens } from "marked";

import { DOCS_ROOT, allDocSlugs, hrefOf, slugOf } from "./docs-files";

export { allDocSlugs, hrefOf };

const ROOT = DOCS_ROOT;

export interface DocPage {
  slug: string[];
  title: string;
  html: string;
}

export interface NavGroup {
  title: string;
  items: { title: string; href: string }[];
}

function fileFor(slug: string[]): string | null {
  if (slug.some((s) => !/^[a-z0-9-]+$/i.test(s))) return null;
  const candidates = slug.length ? [`${slug.join("/")}.md`, `${slug.join("/")}/README.md`] : ["README.md"];
  for (const candidate of candidates) {
    const full = path.join(ROOT, candidate);
    if (full.startsWith(ROOT + path.sep) && safeIsFile(full)) return full;
  }
  return null;
}

function safeIsFile(full: string): boolean {
  try {
    return statSync(full).isFile();
  } catch {
    return false;
  }
}

/** GitHub's heading anchors, so links written for the repository work here too. */
export function anchorOf(text: string): string {
  return text
    .toLowerCase()
    .replace(/<[^>]+>/g, "")
    .replace(/[^\p{L}\p{N}\s_-]/gu, "")
    .trim()
    .replace(/\s/g, "-");
}

/** A link between docs files, rewritten to its page in the app. */
export function rewriteHref(href: string, fromFile: string): string {
  if (/^[a-z]+:/i.test(href) || href.startsWith("#") || href.startsWith("/")) return href;
  const [target = "", hash] = href.split("#", 2);
  if (!target.endsWith(".md")) return href;
  const resolved = path.relative(ROOT, path.resolve(path.dirname(fromFile), target));
  if (resolved.startsWith("..")) return href;
  return hrefOf(slugOf(resolved)) + (hash ? `#${hash}` : "");
}

function render(markdown: string, file: string): string {
  const marked = new Marked({ gfm: true });
  marked.use({
    renderer: {
      heading(this: { parser: { parseInline(t: Tokens.Generic[]): string } }, token: Tokens.Heading) {
        const inner = this.parser.parseInline(token.tokens);
        const id = anchorOf(token.text);
        return `<h${token.depth} id="${id}"><a href="#${id}">${inner}</a></h${token.depth}>\n`;
      },
      link(this: { parser: { parseInline(t: Tokens.Generic[]): string } }, token: Tokens.Link) {
        const inner = this.parser.parseInline(token.tokens);
        const href = rewriteHref(token.href, file).replace(/"/g, "&quot;");
        return `<a href="${href}">${inner}</a>`;
      },
    },
  });
  return marked.parse(markdown, { async: false });
}

export function loadDoc(slug: string[]): DocPage | null {
  const file = fileFor(slug);
  if (!file) return null;
  const markdown = readFileSync(/* turbopackIgnore: true */ file, "utf8");
  const title = /^#\s+(.+)$/m.exec(markdown)?.[1]?.trim() ?? "Documentation";
  return { slug, title, html: render(markdown, file) };
}

/** Navigation follows docs/README.md: its "##" headings and the links under them. */
export function docsNav(): NavGroup[] {
  const index = path.join(ROOT, "README.md");
  const groups: NavGroup[] = [];
  for (const line of readFileSync(index, "utf8").split("\n")) {
    const heading = /^##\s+(.+)$/.exec(line)?.[1];
    if (heading) {
      groups.push({ title: heading.trim(), items: [] });
      continue;
    }
    const [, title, target] = /^-\s+\[([^\]]+)\]\(([^)]+\.md)\)/.exec(line) ?? [];
    const group = groups.at(-1);
    if (title && target && group) group.items.push({ title, href: rewriteHref(target, index) });
  }
  return groups;
}
