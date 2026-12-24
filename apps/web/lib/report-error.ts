import type { ClientErrorRequest } from "@compresso/shared-contracts";

/** At most this many reports per page load, so a loop can't flood the server. */
const MAX_REPORTS = 5;
let sent = 0;
const seen = new Set<string>();

/**
 * Send a browser error to Compresso's own error log (Administration → Operations).
 * Only the first line of the message, the page path (no query string) and the error
 * digest are sent: never page content or form values. Fails silently.
 */
export function reportError(kind: ClientErrorRequest["kind"], error: unknown, digest?: string): void {
  if (typeof window === "undefined" || sent >= MAX_REPORTS) return;
  const raw = error instanceof Error ? `${error.name}: ${error.message}` : String(error ?? "");
  const message = raw.split("\n")[0]!.slice(0, 300) || "(no message)";
  const key = `${kind}|${message}`;
  if (seen.has(key)) return;
  seen.add(key);
  sent += 1;
  const body: ClientErrorRequest = {
    kind,
    message,
    page: window.location.pathname.slice(0, 200),
    digest: digest?.slice(0, 64) ?? null,
    release: process.env.NEXT_PUBLIC_RELEASE?.slice(0, 64) ?? null,
  };
  void fetch("/api/v1/client-errors", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    keepalive: true,
  }).catch(() => undefined);
}
