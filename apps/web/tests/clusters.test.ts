import type { TokenOut } from "@compresso/shared-contracts";
import { describe, expect, it } from "vitest";

import { clusterTokens, tokensInRange, visible, wordAt } from "@/features/tokens/clusters";

const t = (i: number, start: number, end: number, partial = false): TokenOut => ({ i, id: i, start, end, partial });

describe("clusterTokens", () => {
  it("keeps aligned tokens separate", () => {
    expect(clusterTokens([t(0, 0, 3), t(1, 3, 5)])).toEqual([
      { start: 0, end: 3, tokens: [0] },
      { start: 3, end: 5, tokens: [1] },
    ]);
  });

  it("merges tokens that share a character", () => {
    // a multi-byte char at [1,2) split across tokens 1 and 2
    expect(clusterTokens([t(0, 0, 1), t(1, 1, 2, true), t(2, 1, 3, true), t(3, 3, 4)])).toEqual([
      { start: 0, end: 1, tokens: [0] },
      { start: 1, end: 3, tokens: [1, 2] },
      { start: 3, end: 4, tokens: [3] },
    ]);
  });
});

describe("helpers", () => {
  const words = [
    { start: 0, end: 3, token_start: 0, token_end: 1, shared: false },
    { start: 4, end: 9, token_start: 1, token_end: 3, shared: false },
  ];
  it("finds the word at an offset", () => {
    expect(wordAt(words, 0)).toBe(0);
    expect(wordAt(words, 3)).toBe(-1);
    expect(wordAt(words, 8)).toBe(1);
  });
  it("selects overlapping tokens", () => {
    expect(tokensInRange([t(0, 0, 3), t(1, 3, 6), t(2, 6, 9)], 2, 4).map((x) => x.i)).toEqual([0, 1]);
  });
  it("makes whitespace visible", () => {
    expect(visible("a\tb\nc")).toBe("a→b↵\nc");
    expect(visible("x\r\ny")).toBe("x␍↵\ny");
  });
});
