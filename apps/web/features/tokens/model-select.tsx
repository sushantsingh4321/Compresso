"use client";

import type { ModelOut } from "@compresso/shared-contracts";
import { useId } from "react";

import { PROVIDER_LABEL } from "./api";

const ORDER: ModelOut["provider"][] = ["openai", "anthropic", "google", "meta"];

export function ModelSelect({
  models,
  value,
  onChange,
}: {
  models: readonly ModelOut[];
  value: string;
  onChange: (id: string) => void;
}) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[11px] font-medium tracking-wide text-fg-subtle uppercase">
        Model
      </label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-8 rounded-md border border-border bg-surface px-2 text-[13px] text-fg outline-none hover:border-border-strong focus:border-accent focus:ring-2 focus:ring-accent-ring"
      >
        {ORDER.map((provider) => (
          <optgroup key={provider} label={PROVIDER_LABEL[provider]}>
            {models
              .filter((m) => m.provider === provider)
              .map((m) => (
                <option key={m.id} value={m.id} disabled={m.availability !== "available"}>
                  {m.display_name}
                  {m.availability === "needs_credentials"
                    ? " — needs provider credentials"
                    : m.availability === "not_installed"
                      ? " — tokenizer not installed"
                      : ""}
                </option>
              ))}
          </optgroup>
        ))}
      </select>
    </div>
  );
}
