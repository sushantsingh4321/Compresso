/**
 * Single source of truth for what is and isn't built.
 * Used by the landing page and by every placeholder screen, so the UI never
 * implies a capability exists before it does.
 */
export type PhaseStatus = "done" | "active" | "planned";

export interface Phase {
  phase: number;
  title: string;
  status: PhaseStatus;
}

export const ROADMAP: readonly Phase[] = [
  { phase: 0, title: "Engineering foundation, accounts and workspace shell", status: "done" },
  { phase: 1, title: "Tokenization engine and token microscope", status: "done" },
  { phase: 2, title: "Text and prompt optimization with semantic verification", status: "done" },
  { phase: 3, title: "Multi-model comparison, cost calculator and history", status: "done" },
  { phase: 4, title: "Documents, OAuth sign-in, saved projects and privacy controls", status: "done" },
  { phase: 5, title: "Developer platform: API keys, public API, usage", status: "done" },
  { phase: 6, title: "Plans, metering and administration", status: "done" },
  { phase: 7, title: "Deployment-ready AWS infrastructure, CI/CD, security and load testing", status: "done" },
  { phase: 8, title: "Private beta: invitations, feedback and measured savings", status: "done" },
  { phase: 9, title: "Public launch: docs, pricing, privacy, support and error tracking", status: "done" },
] as const;

export function phase(n: number): Phase {
  const found = ROADMAP.find((p) => p.phase === n);
  if (!found) throw new Error(`Unknown phase ${n}`);
  return found;
}
