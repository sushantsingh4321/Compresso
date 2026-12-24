import Link from "next/link";

import { Logo } from "@/components/brand/logo";
import { buttonClasses } from "@/components/ui/button";
import { ThemeIconButton } from "@/components/ui/theme-toggle";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-10 border-b border-border/60 bg-bg/80 backdrop-blur">
      <nav className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-2 px-6" aria-label="Main">
        <Logo />
        <div className="flex items-center gap-1">
          <Link href="/pricing" className={buttonClasses("ghost", "sm", "hidden sm:inline-flex")}>
            Pricing
          </Link>
          <Link href="/docs" className={buttonClasses("ghost", "sm", "hidden sm:inline-flex")}>
            Docs
          </Link>
          <ThemeIconButton />
          <Link href="/login" className={buttonClasses("ghost", "sm")}>
            Sign in
          </Link>
          <Link href="/signup" className={buttonClasses("primary", "sm", "ml-1")}>
            Get started
          </Link>
        </div>
      </nav>
    </header>
  );
}

const FOOTER_LINKS = [
  { href: "/pricing", label: "Pricing" },
  { href: "/docs", label: "Documentation" },
  { href: "/api/docs", label: "API reference", external: true },
  { href: "/privacy", label: "Privacy" },
  { href: "/support", label: "Support" },
] as const;

export function SiteFooter() {
  return (
    <footer className="border-t border-border">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-6 py-8 text-[13px] text-fg-subtle sm:flex-row sm:items-center sm:justify-between">
        <nav aria-label="Footer" className="flex flex-wrap gap-x-5 gap-y-2">
          {FOOTER_LINKS.map((l) =>
            "external" in l ? (
              <a key={l.href} href={l.href} className="hover:text-fg">
                {l.label}
              </a>
            ) : (
              <Link key={l.href} href={l.href} className="hover:text-fg">
                {l.label}
              </Link>
            ),
          )}
        </nav>
        <span>© 2026 Compresso · Compresso does not use your text to train models.</span>
      </div>
    </footer>
  );
}
