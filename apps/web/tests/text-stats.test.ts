import { describe, expect, it } from "vitest";

import { textStats } from "@/features/editor/text-stats";

describe("textStats", () => {
  it("is zero for empty input", () => {
    expect(textStats("")).toEqual({ characters: 0, words: 0, lines: 0 });
  });

  it("counts words, not punctuation", () => {
    expect(textStats("Use available resources, then stop.").words).toBe(5);
  });

  it("counts grapheme clusters as single characters", () => {
    // family emoji (ZWJ sequence) and a combining accent
    expect(textStats("👨‍👩‍👧 e\u0301").characters).toBe(3);
  });

  it("counts lines across newline styles", () => {
    expect(textStats("a\nb\r\nc\rd").lines).toBe(4);
  });
});
