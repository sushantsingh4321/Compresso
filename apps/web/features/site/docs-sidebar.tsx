"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import type { NavGroup } from "@/lib/docs";
import { cn } from "@/lib/cn";

export function DocsSidebar({ groups }: { groups: NavGroup[] }) {
  const pathname = usePathname();
  return (
    <>
      <details className="mb-6 rounded-md border border-border md:hidden">
        <summary className="cursor-pointer px-3 py-2 text-sm font-medium">Documentation menu</summary>
        <ul className="space-y-1.5 px-3 pb-3 text-sm">
          {groups
            .flatMap((group) => group.items)
            .map((item) => (
              <li key={item.href}>
                <Link href={item.href} className="text-fg-muted hover:text-fg">
                  {item.title}
                </Link>
              </li>
            ))}
        </ul>
      </details>
      <nav aria-label="Documentation" className="hidden w-56 shrink-0 md:block">
        <div className="sticky top-20 max-h-[calc(100vh-6rem)] space-y-6 overflow-y-auto pb-10 text-sm">
          <Link
            href="/docs"
            className={cn("block font-medium", pathname === "/docs" ? "text-fg" : "text-fg-muted hover:text-fg")}
          >
            Overview
          </Link>
          {groups.map((group) => (
            <div key={group.title}>
              <p className="mb-2 text-[12px] font-medium uppercase tracking-wide text-fg-subtle">{group.title}</p>
              <ul className="space-y-1.5">
                {group.items.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      aria-current={pathname === item.href ? "page" : undefined}
                      className={cn(
                        "block leading-5",
                        pathname === item.href ? "font-medium text-fg" : "text-fg-muted hover:text-fg",
                      )}
                    >
                      {item.title}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </nav>
    </>
  );
}
