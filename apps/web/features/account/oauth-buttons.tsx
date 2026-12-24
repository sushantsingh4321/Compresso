"use client";

import { useSearchParams } from "next/navigation";

import { safeNext } from "@/features/auth/session";

import { oauthErrorMessage, oauthStartUrl, useOAuthProviders } from "./api";

const LINK =
  "inline-flex h-9 flex-1 items-center justify-center rounded-md border border-border bg-surface px-3 text-sm font-medium transition-colors";

/** Sign in with a provider. Providers without server credentials are shown, disabled, and say so. */
export function OAuthButtons({ invite }: { invite?: string | null } = {}) {
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const error = oauthErrorMessage(params.get("oauth_error"));
  const providers = useOAuthProviders();
  const list = providers.data?.providers ?? [];
  const anyConfigured = list.some((p) => p.configured);

  return (
    <div className="flex flex-col gap-3">
      {error ? (
        <div role="alert" className="rounded-md border border-danger/30 bg-danger-soft px-3 py-2 text-[13px] text-danger">
          {error}
        </div>
      ) : null}
      {list.length > 0 ? (
        <div className="flex gap-2">
          {list.map((p) =>
            p.configured ? (
              <a key={p.id} href={oauthStartUrl(p.id, next, invite)} className={`${LINK} hover:border-border-strong hover:bg-surface-2`}>
                Continue with {p.name}
              </a>
            ) : (
              <span
                key={p.id}
                aria-disabled="true"
                title={`${p.name} sign-in is not configured on this server`}
                className={`${LINK} cursor-not-allowed text-fg-subtle`}
              >
                {p.name} · not configured
              </span>
            ),
          )}
        </div>
      ) : null}
      {list.length > 0 && !anyConfigured ? (
        <p className="text-[12px] text-fg-subtle">
          Provider sign-in needs OAuth credentials on the server. Use email and password for now.
        </p>
      ) : null}
      <div className="flex items-center gap-3 text-[12px] text-fg-subtle" aria-hidden="true">
        <span className="h-px flex-1 bg-border" />
        or
        <span className="h-px flex-1 bg-border" />
      </div>
    </div>
  );
}
