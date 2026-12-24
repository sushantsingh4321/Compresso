"use client";

import Link from "next/link";

import { Button, buttonClasses } from "@/components/ui/button";

/**
 * Shown when a page fails to render. Error tracking is not configured on this
 * server, so nothing is reported automatically; the reference helps support find
 * the server log entry.
 */
export function ErrorView({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="flex min-h-[60dvh] flex-col items-center justify-center gap-4 px-6 text-center">
      <h1 className="text-xl font-semibold tracking-tight">Something went wrong on this page</h1>
      <p className="max-w-md text-sm text-fg-muted">
        Try again. If it keeps happening, use Send feedback in the sidebar and include the reference below.
      </p>
      {error.digest ? <p className="font-mono text-[12px] text-fg-subtle">Reference: {error.digest}</p> : null}
      <div className="flex gap-2">
        <Button size="sm" variant="primary" onClick={reset}>
          Try again
        </Button>
        <Link href="/workspace" className={buttonClasses("secondary", "sm")}>
          Go to overview
        </Link>
      </div>
    </main>
  );
}
