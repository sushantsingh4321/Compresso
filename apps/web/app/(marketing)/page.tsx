import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { ROADMAP } from "@/lib/roadmap";

const PILLARS: readonly {
  title: string;
  body: string;
  phase: number;
  live?: boolean;
}[] = [
  {
    title: "Token microscope",
    body: "See exactly where a tokenizer splits your text — fragments, IDs and boundaries — including tokens that straddle words.",
    phase: 1,
    live: true,
  },
  {
    title: "Meaning-preserving rewrites",
    body: "Every edit is measured with your model's tokenizer and checked: negations, numbers, names, conditions and constraints must survive. You accept or reject each one.",
    phase: 2,
    live: true,
  },
  {
    title: "Prompt optimization",
    body: "Trim request framing and wordy phrasing while leaving code, examples, schemas, tags and variables untouched.",
    phase: 2,
    live: true,
  },
  {
    title: "Per-model accuracy",
    body: "Exact local counts, provider-reported counts and estimates are always labelled as what they are.",
    phase: 1,
    live: true,
  },
];

export default function LandingPage() {
  return (
    <>
      <section className="mx-auto max-w-6xl px-6 pt-24 pb-20 sm:pt-32">
        <Badge tone="accent">Beta</Badge>
        <h1 className="mt-6 max-w-3xl text-4xl font-semibold tracking-[-0.03em] text-balance sm:text-6xl">
          Same meaning.
          <br />
          <span className="text-fg-muted">Fewer tokens.</span>
        </h1>
        <p className="mt-6 max-w-xl text-base leading-relaxed text-fg-muted sm:text-lg">
          Compresso shows how tokenizers split your text, finds expressions that cost more than they should, and
          rewrites them — only when its checks find the meaning intact. You see and approve every edit.
        </p>
        <div className="mt-10 flex flex-wrap gap-3">
          <Link href="/signup" className={buttonClasses("primary")}>
            Start optimizing
          </Link>
          <Link href="/docs" className={buttonClasses("secondary")}>
            Read the docs
          </Link>
        </div>
      </section>

      <section className="border-t border-border" aria-labelledby="pillars">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <h2 id="pillars" className="text-sm font-medium text-fg-subtle">
            What Compresso does
          </h2>
          <div className="mt-8 grid gap-px overflow-hidden rounded-lg border border-border bg-border sm:grid-cols-2">
            {PILLARS.map((p) => (
              <article key={p.title} className="bg-bg p-6 sm:p-8">
                <div className="flex items-center justify-between gap-4">
                  <h3 className="font-medium">{p.title}</h3>
                  {p.live ? <Badge tone="success">available</Badge> : <Badge>Phase {p.phase}</Badge>}
                </div>
                <p className="mt-3 text-sm leading-relaxed text-fg-muted">{p.body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="border-t border-border" aria-labelledby="status">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <h2 id="status" className="text-sm font-medium text-fg-subtle">
            Build status
          </h2>
          <p className="mt-2 max-w-xl text-sm text-fg-muted">
            We publish what works today and what doesn&apos;t yet. No sample numbers, no mock results.
          </p>
          <ol className="mt-8 divide-y divide-border border-y border-border">
            {ROADMAP.map((step) => (
              <li key={step.phase} className="flex items-center gap-4 py-3 text-sm">
                <span className="w-16 font-mono text-[12px] text-fg-subtle">Phase {step.phase}</span>
                <span className="flex-1">{step.title}</span>
                <Badge tone={step.status === "done" ? "success" : step.status === "active" ? "accent" : "neutral"}>
                  {step.status === "done" ? "shipped" : step.status === "active" ? "in progress" : "planned"}
                </Badge>
              </li>
            ))}
          </ol>
        </div>
      </section>
    </>
  );
}
