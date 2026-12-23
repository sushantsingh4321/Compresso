import Link from "next/link";

import { Logo } from "@/components/brand/logo";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { ThemeIconButton } from "@/components/ui/theme-toggle";
import { ROADMAP } from "@/lib/roadmap";

const PILLARS: readonly { title: string; body: string; phase: number; live?: boolean }[] = [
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
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-10 border-b border-border/60 bg-bg/80 backdrop-blur">
        <nav className="mx-auto flex h-14 max-w-6xl items-center justify-between px-6" aria-label="Main">
          <Logo />
          <div className="flex items-center gap-1">
            <a href="/api/docs" className={buttonClasses("ghost", "sm")}>
              API
            </a>
            <ThemeIconButton />
            <Link href="/login" className={buttonClasses("ghost", "sm")}>
              Sign in
            </Link>
            <Link href="/signup" className={buttonClasses("primary", "sm", "ml-1")}>
              Get started
            </Link>
          </div>
        </nav>
      </header>

      <main className="flex-1">
        <section className="mx-auto max-w-6xl px-6 pt-24 pb-20 sm:pt-32">
          <Badge tone="accent">Private beta · in development</Badge>
          <h1 className="mt-6 max-w-3xl text-4xl font-semibold tracking-[-0.03em] text-balance sm:text-6xl">
            Same meaning.
            <br />
            <span className="text-fg-muted">Fewer tokens.</span>
          </h1>
          <p className="mt-6 max-w-xl text-base leading-relaxed text-fg-muted sm:text-lg">
            Compresso shows how tokenizers split your text, finds expressions that cost more than
            they should, and rewrites them — only when the meaning provably survives.
          </p>
          <div className="mt-10 flex flex-wrap gap-3">
            <Link href="/signup" className={buttonClasses("primary")}>
              Start optimizing
            </Link>
            <a href="/api/docs" className={buttonClasses("secondary")}>
              Explore the API
            </a>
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
              We publish what works today and what doesn&apos;t yet. No sample numbers, no mock
              results.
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
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-6 py-8 text-[13px] text-fg-subtle sm:flex-row sm:justify-between">
          <span>© {"2026"} Compresso</span>
          <span>Your prompts and documents are never used for model training.</span>
        </div>
      </footer>
    </div>
  );
}
