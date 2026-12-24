"use client";

import type { CredentialOut } from "@compresso/shared-contracts";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ApiError } from "@/lib/api";

import { PROVIDER_LABELS, useCredentials, useDeleteCredential, useSetCredential } from "./api";

function errorText(error: unknown): string | null {
  if (!error) return null;
  return error instanceof ApiError ? error.message : "Something went wrong. Try again.";
}

function dateText(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString(undefined, { dateStyle: "medium" }) : "";
}

function ProviderKey({ item }: { item: CredentialOut }) {
  const save = useSetCredential();
  const remove = useDeleteCredential();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState("");
  const label = PROVIDER_LABELS[item.provider] ?? item.provider;
  const hasKey = item.status !== "none";

  return (
    <div className="py-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium">{label}</span>
        {item.status === "active" ? (
          <Badge tone="success">connected · ends in {item.hint}</Badge>
        ) : item.status === "unreadable" ? (
          <Badge tone="warning">can&apos;t be read · add it again</Badge>
        ) : (
          <Badge>not connected</Badge>
        )}
      </div>
      <p className="mt-1 text-[13px] text-fg-muted">Used for: {item.used_for.join(", ")}.</p>
      {hasKey && item.updated_at ? (
        <p className="mt-0.5 text-[12px] text-fg-subtle">
          {item.created_at === item.updated_at ? "Added" : "Replaced"} {dateText(item.updated_at)}
        </p>
      ) : null}

      {editing ? (
        <form
          className="mt-3 flex max-w-md flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate(
              { provider: item.provider, apiKey: value },
              {
                onSuccess: () => {
                  setEditing(false);
                  setValue("");
                },
              },
            );
          }}
        >
          <TextField
            label={`${label} API key`}
            type="password"
            autoComplete="off"
            spellCheck={false}
            placeholder="sk-ant-…"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            hint="Compresso checks the key with the provider once, then stores it encrypted. It is never shown again."
            error={save.isError ? (errorText(save.error) ?? undefined) : undefined}
          />
          <div className="flex gap-2">
            <Button type="submit" size="sm" loading={save.isPending} disabled={value.trim().length < 20}>
              Check and save
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => {
                setEditing(false);
                setValue("");
                save.reset();
              }}
            >
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <div className="mt-3 flex gap-2">
          <Button size="sm" variant={hasKey ? "secondary" : "primary"} onClick={() => setEditing(true)}>
            {hasKey ? "Replace key" : "Add key"}
          </Button>
          {hasKey ? (
            <Button size="sm" variant="danger" loading={remove.isPending} onClick={() => remove.mutate(item.provider)}>
              Remove
            </Button>
          ) : null}
        </div>
      )}
      {remove.isError ? <p className="mt-2 text-[13px] text-danger">{errorText(remove.error)}</p> : null}
    </div>
  );
}

export function ProviderKeys() {
  const credentials = useCredentials();
  return (
    <section aria-labelledby="provider-keys" className="mt-10">
      <h2 id="provider-keys" className="text-[13px] font-medium tracking-wide text-fg-subtle uppercase">
        Provider keys
      </h2>
      <p className="mt-3 max-w-xl text-sm leading-relaxed text-fg-muted">
        Connect your own provider key to use Claude features with your account at that provider. Calls made with your key
        are billed by the provider to you and don&apos;t count against your Compresso Claude allowance.
      </p>
      {credentials.isPending ? null : credentials.isError ? (
        <p className="mt-3 text-[13px] text-danger">{errorText(credentials.error)}</p>
      ) : !credentials.data.enabled ? (
        <p className="mt-3 text-[13px] text-fg-muted">
          <Badge tone="warning">not configured</Badge>{" "}
          This server has no encryption secret for stored keys, so provider keys can&apos;t be added here.
        </p>
      ) : (
        <div className="mt-2 divide-y divide-border border-y border-border">
          {credentials.data.items.map((item) => (
            <ProviderKey key={item.provider} item={item} />
          ))}
        </div>
      )}
    </section>
  );
}
