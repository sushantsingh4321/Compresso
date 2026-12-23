import Link from "next/link";

import { cn } from "@/lib/cn";

/** Wordmark: two bars compressing into one — the product in a glyph. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 20 20" className={cn("size-5", className)} aria-hidden="true">
      <rect x="2" y="4" width="16" height="3" rx="1" fill="currentColor" opacity="0.35" />
      <rect x="2" y="9" width="11" height="3" rx="1" fill="currentColor" opacity="0.6" />
      <rect x="2" y="14" width="6" height="3" rx="1" fill="var(--accent)" />
    </svg>
  );
}

export function Logo({ href = "/", className }: { href?: string; className?: string }) {
  return (
    <Link
      href={href}
      className={cn("inline-flex items-center gap-2 text-[15px] font-semibold tracking-tight", className)}
    >
      <LogoMark />
      Compresso
    </Link>
  );
}
