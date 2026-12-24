import { describe, expect, it } from "vitest";

import { allDocSlugs, anchorOf, docsNav, hrefOf, loadDoc } from "@/lib/docs";

describe("documentation centre", () => {
  it("makes GitHub-style heading anchors", () => {
    expect(anchorOf("Setting up Google and GitHub (operators)")).toBe("setting-up-google-and-github-operators");
    expect(anchorOf("Provider sign-in (OAuth)")).toBe("provider-sign-in-oauth");
    expect(anchorOf("Plans, metering and administration (Phase 6)")).toBe(
      "plans-metering-and-administration-phase-6",
    );
  });

  it("renders every docs file, with a title", () => {
    const slugs = allDocSlugs();
    expect(slugs.length).toBeGreaterThan(20);
    for (const slug of slugs) {
      const doc = loadDoc(slug);
      expect(doc, slug.join("/")).not.toBeNull();
      expect(doc!.title).not.toBe("Documentation");
    }
  });

  it("rewrites links between docs files to app pages, and every one resolves", () => {
    const pages = new Set(allDocSlugs().map(hrefOf));
    const anchors = new Map<string, string>();
    for (const slug of allDocSlugs()) anchors.set(hrefOf(slug), loadDoc(slug)!.html);
    for (const [href, html] of anchors) {
      expect(html, href).not.toMatch(/href="[^"#]*\.md(#|")/);
      for (const [, target] of html.matchAll(/href="(\/docs[^"]*)"/g)) {
        const [path = "", hash] = target!.split("#");
        expect(pages.has(path), `${href} → ${target}`).toBe(true);
        if (hash) expect(anchors.get(path), `${href} → ${target}`).toContain(`id="${hash}"`);
      }
    }
  });

  it("builds navigation from docs/README.md", () => {
    const nav = docsNav();
    expect(nav.map((g) => g.title)).toContain("Using Compresso");
    const pages = new Set(allDocSlugs().map(hrefOf));
    for (const item of nav.flatMap((g) => g.items)) expect(pages.has(item.href), item.href).toBe(true);
  });

  it("refuses paths outside docs/", () => {
    expect(loadDoc(["..", "README"])).toBeNull();
    expect(loadDoc(["guides", "no-such-page"])).toBeNull();
  });
});
