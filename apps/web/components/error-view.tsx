"use client";

import Link from "next/link";
import { useEffect } from "react";

import { Button, buttonClasses } from "@/components/ui/button";
import { reportError } from "@/lib/report-error";

/**
 * Shown when a page fails to render. The error is reported to Compresso's own error
 * log; the reference helps support find it.
 */
export function ErrorView({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    reportError("render", error, error.digest);
  }, [error]);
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
