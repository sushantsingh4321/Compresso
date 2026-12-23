import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { NotYetBuilt } from "@/components/workspace/not-yet-built";
import { ROADMAP } from "@/lib/roadmap";

describe("NotYetBuilt", () => {
  it("names the phase and states nothing is simulated", () => {
    render(<NotYetBuilt phase={3} what="Optimization history" />);
    expect(screen.getByText(/Phase 3 · not built yet/)).toBeTruthy();
    expect(screen.getByText(/Nothing on this screen is simulated/)).toBeTruthy();
  });

  it("throws for an unknown phase instead of inventing one", () => {
    expect(() => render(<NotYetBuilt phase={99} what="x" />)).toThrow();
  });

  it("roadmap phases are unique and ordered", () => {
    const phases = ROADMAP.map((p) => p.phase);
    expect(phases).toEqual([...phases].sort((a, b) => a - b));
    expect(new Set(phases).size).toBe(phases.length);
  });
});
