import type { PriceOut } from "@compresso/shared-contracts";
import { describe, expect, it } from "vitest";

import { formatUsd, inputCost, inputRate, parsePrice } from "@/features/pricing/cost";

const haiku: PriceOut = {
  input_per_mtok: 0.1,
  output_per_mtok: 0.5,
  source: "https://platform.claude.com/docs/en/about-claude/pricing",
  checked_on: "2026-12-23",
  note: null,
  tier_above_tokens: 100_000,
  tier_input_per_mtok: 0.5,
  tier_output_per_mtok: 2.5,
};

describe("cost", () => {
  it("applies long-prompt tiers", () => {
    expect(inputRate(haiku, 100_000)).toBe(0.1);
    expect(inputRate(haiku, 100_001)).toBe(0.5);
    expect(inputRate({ ...haiku, tier_above_tokens: null, tier_input_per_mtok: null }, 10_000_000)).toBe(0.1);
  });

  it("computes input cost per request volume", () => {
    expect(inputCost(1_000_000, 2.5)).toBe(2.5);
    expect(inputCost(84, 2.5, 1000)).toBeCloseTo(0.21, 10);
  });

  it("parses user prices strictly", () => {
    expect(parsePrice("1.25")).toBe(1.25);
    expect(parsePrice("$0.4")).toBe(0.4);
    expect(parsePrice("1,000")).toBe(1000);
    expect(parsePrice("")).toBeNull();
    expect(parsePrice("-1")).toBeNull();
    expect(parsePrice("abc")).toBeNull();
  });

  it("formats small amounts without rounding them to zero", () => {
    expect(formatUsd(0)).toBe("$0");
    expect(formatUsd(1234.5)).toBe("$1,234.50");
    expect(formatUsd(0.21)).toBe("$0.21");
    expect(formatUsd(0.000123)).toBe("$0.00012");
    expect(formatUsd(-0.5)).toBe("−$0.50");
  });
});
