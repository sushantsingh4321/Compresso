"use client";

import Link from "next/link";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/cn";

import { useOnboarding, useSetOnboarding } from "./api";

const STEPS: Record<string, { title: string; detail: string; href: string }> = {
  analyze: {
    title: "Count tokens for a text",
    detail: "See how a model's tokenizer splits your text, token by token.",
    href: "/workspace/text",
  },
  optimize: {
    title: "Optimize a text or prompt",
    detail: "Get edits that save tokens, each checked so the meaning stays the same.",
    href: "/workspace/new",
  },
  save: {
    title: "Save a result",
    detail: "Keep an original and its optimized version in History.",
    href: "/workspace/history",
  },
  compare: {
    title: "Compare models",
    detail: "Count the same text on several models and compare the cost.",
    href: "/workspace/text",
  },
  project: {
    title: "Group results in a project",
    detail: "Collect related saved results in one place.",
    href: "/workspace/projects",
  },
  api_key: {
    title: "Create an API key",
    detail: "Call Compresso from your own code.",
    href: "/workspace/developer",
  },
  provider_key: {
    title: "Add your Anthropic key",
    detail: "Turns on Claude rewrites and exact Claude token counts.",
    href: "/workspace/settings#provider-keys",
  },
};

/** Getting-started checklist. Steps are marked done from what the account has actually done. */
export function GettingStarted() {
  const onboarding = useOnboarding();
  const setDismissed = useSetOnboarding();
  const data = onboarding.data;
  if (!data) return null;
  const required = data.steps.filter((s) => !s.optional);
  const doneCount = required.filter((s) => s.done).length;
  const allDone = doneCount === required.length;

  if (data.dismissed) {
    return (
      <div className="px-6 pt-4">
        <button
          type="button"
          onClick={() => setDismissed.mutate(false)}
          className="text-[12px] text-fg-subtle underline-offset-4 hover:text-fg hover:underline"
        >
          Show getting started
        </button>
      </div>
    );
  }

  return (
    <section aria-labelledby="getting-started" className="mx-6 mt-4 rounded-lg border border-border bg-surface p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="getting-started" className="text-sm font-semibold">
          {allDone ? "You've tried everything" : "Getting started"}
        </h2>
        <span className="text-[12px] text-fg-subtle" data-testid="onboarding-progress">
          {doneCount} of {required.length} done
        </span>
      </div>
      <ol className="mt-3 grid gap-2 sm:grid-cols-2">
        {data.steps.map((step) => {
          const info = STEPS[step.id];
          if (!info) return null;
          return (
            <li key={step.id}>
              <Link
                href={info.href}
                className={cn(
                  "flex items-start gap-3 rounded-md border border-border px-3 py-2.5 transition-colors hover:border-border-strong hover:bg-surface-2",
                  step.done && "opacity-70",
                )}
              >
                <span
                  aria-hidden="true"
                  className={cn(
                    "mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-full border text-[10px]",
                    step.done ? "border-success bg-success text-bg" : "border-border-strong",
                  )}
                >
                  {step.done ? "✓" : ""}
                </span>
                <span className="min-w-0">
                  <span className={cn("block text-[13px] font-medium", step.done && "line-through decoration-fg-subtle")}>
                    {info.title}
                    {step.optional ? <span className="ml-1.5 text-[11px] font-normal text-fg-subtle">optional</span> : null}
                    <span className="sr-only">{step.done ? " (done)" : " (not done yet)"}</span>
                  </span>
                  <span className="block text-[12px] text-fg-muted">{info.detail}</span>
                </span>
              </Link>
            </li>
          );
        })}
      </ol>
      <div className="mt-3 flex justify-end">
        <Button size="sm" variant="ghost" loading={setDismissed.isPending} onClick={() => setDismissed.mutate(true)}>
          Hide
        </Button>
      </div>
    </section>
  );
}
