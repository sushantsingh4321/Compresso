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
  { phase: 1, title: "Tokenization engine and token microscope", status: "planned" },
  { phase: 2, title: "Text and prompt optimization with semantic verification", status: "planned" },
  { phase: 3, title: "Multi-model comparison, cost calculator and history", status: "planned" },
  { phase: 4, title: "Documents, OAuth sign-in, saved projects and privacy controls", status: "planned" },
  { phase: 5, title: "Developer platform: API keys, public API, usage", status: "planned" },
  { phase: 6, title: "Plans, metering and administration", status: "planned" },
  { phase: 7, title: "Production deployment on AWS", status: "planned" },
] as const;

export function phase(n: number): Phase {
  const found = ROADMAP.find((p) => p.phase === n);
  if (!found) throw new Error(`Unknown phase ${n}`);
  return found;
}
