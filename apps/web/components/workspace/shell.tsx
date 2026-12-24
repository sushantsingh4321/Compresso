"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { LogoMark } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { ThemeIconButton } from "@/components/ui/theme-toggle";
import { useLogout, useSession } from "@/features/auth/session";
import { FeedbackButton } from "@/features/beta/feedback-dialog";
import { cn } from "@/lib/cn";

import { isActive, NAV } from "./nav";

function NavList({ pathname, onNavigate }: { pathname: string; onNavigate?: () => void }) {
  const isAdmin = useSession().data?.user.is_admin ?? false;
  return (
    <ul className="flex flex-col gap-px">
      {NAV.filter((item) => !item.admin || isAdmin).map((item) => {
        const active = isActive(pathname, item.href);
        return (
          <li key={item.href}>
            <Link
              href={item.href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex h-8 items-center justify-between rounded-md px-2.5 text-[13px] transition-colors",
                active ? "bg-surface-3 text-fg" : "text-fg-muted hover:bg-surface-2 hover:text-fg",
              )}
            >
              {item.label}
              {item.phase !== undefined ? (
                <span className="font-mono text-[10px] text-fg-subtle">P{item.phase}</span>
              ) : null}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function Account() {
  const session = useSession();
  const logout = useLogout();
  const router = useRouter();
  const user = session.data?.user;
  if (!user) return null;
  return (
    <div className="flex items-center gap-2 border-t border-border p-3">
      <div className="flex size-7 shrink-0 items-center justify-center rounded-full bg-surface-3 text-[12px] font-medium uppercase">
        {(user.display_name ?? user.email).slice(0, 1)}
      </div>
      <div className="min-w-0 flex-1">
        <p className="truncate text-[13px] font-medium">{user.display_name ?? "Personal"}</p>
        <p className="truncate text-[12px] text-fg-subtle">{user.email}</p>
      </div>
      <Button
        variant="ghost"
        size="sm"
        loading={logout.isPending}
        onClick={() => logout.mutate(undefined, { onSuccess: () => router.replace("/login") })}
      >
        Sign out
      </Button>
    </div>
  );
}

function HelpLinks() {
  return (
    <div className="flex gap-3 px-2 pb-1 text-[12px] text-fg-subtle">
      <Link href="/docs" className="hover:text-fg">
        Docs
      </Link>
      <Link href="/support" className="hover:text-fg">
        Support
      </Link>
    </div>
  );
}

export function WorkspaceShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const session = useSession();
  const [mobileOpen, setMobileOpen] = useState(false);

  // The proxy only checks that a cookie exists; this handles expired or revoked sessions.
  useEffect(() => {
    if (session.isSuccess && session.data === null) {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    }
  }, [session.isSuccess, session.data, pathname, router]);

  if (session.isPending || (session.isSuccess && session.data === null)) {
    return (
      <div className="flex min-h-dvh items-center justify-center text-fg-muted">
        <Spinner className="size-5" />
        <span className="sr-only">Loading your workspace</span>
      </div>
    );
  }

  if (session.isError) {
    return (
      <div className="flex min-h-dvh flex-col items-center justify-center gap-3 px-6 text-center">
        <p className="font-medium">Couldn&apos;t load your workspace</p>
        <p className="max-w-sm text-sm text-fg-muted">{session.error.message}</p>
        <Button onClick={() => session.refetch()} loading={session.isRefetching}>
          Try again
        </Button>
      </div>
    );
  }

  return (
    <div className="flex min-h-dvh">
      <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r border-border bg-surface lg:flex">
        <div className="flex h-12 items-center justify-between px-3">
          <Link href="/workspace" className="flex items-center gap-2 px-1 text-sm font-semibold tracking-tight">
            <LogoMark /> Compresso
          </Link>
          <ThemeIconButton />
        </div>
        <nav className="flex-1 overflow-y-auto px-2 py-2" aria-label="Workspace">
          <NavList pathname={pathname} />
        </nav>
        <div className="px-2 pb-2">
          <HelpLinks />
          <FeedbackButton />
        </div>
        <Account />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-12 items-center justify-between border-b border-border bg-bg/90 px-3 backdrop-blur lg:hidden">
          <Link href="/workspace" className="flex items-center gap-2 text-sm font-semibold">
            <LogoMark /> Compresso
          </Link>
          <div className="flex items-center gap-1">
            <ThemeIconButton />
            <Button
              variant="ghost"
              size="sm"
              aria-expanded={mobileOpen}
              aria-controls="mobile-nav"
              onClick={() => setMobileOpen((o) => !o)}
            >
              {mobileOpen ? "Close" : "Menu"}
            </Button>
          </div>
        </header>
        {mobileOpen ? (
          <div id="mobile-nav" className="border-b border-border bg-surface lg:hidden">
            <nav className="p-2" aria-label="Workspace">
              <NavList pathname={pathname} onNavigate={() => setMobileOpen(false)} />
              <HelpLinks />
              <FeedbackButton />
            </nav>
            <Account />
          </div>
        ) : null}
        <main className="min-w-0 flex-1">{children}</main>
      </div>
    </div>
  );
}
