import type { EditOut } from "@compresso/shared-contracts";
import { describe, expect, it } from "vitest";

import { compose, initialReview, reviewReducer, segments, type ReviewState } from "@/features/optimize/review";

function edit(id: string, start: number, end: number, original: string, replacement: string, safe = true): EditOut {
  return {
    id,
    start,
    end,
    original,
    replacement,
    source: "rules",
    category: "wordy_phrase",
    category_label: "Wordy phrase",
    level: "conservative",
    rule_id: "test",
    reason: "test",
    tokens_saved: 1,
    issues: safe ? [] : ["Negations: removed “not”"],
    needs_review: false,
    default_accepted: safe,
  };
}

const TEXT = "We met in order to plan prior to launch.";
const EDITS = [edit("r0", 7, 18, "in order to", "to"), edit("r1", 24, 32, "prior to", "before")];

describe("compose", () => {
  it("applies accepted edits only", () => {
    expect(compose(TEXT, EDITS, { r0: "accepted", r1: "accepted" })).toBe("We met to plan before launch.");
    expect(compose(TEXT, EDITS, { r0: "rejected", r1: "accepted" })).toBe("We met in order to plan before launch.");
    expect(compose(TEXT, EDITS, { r0: "rejected", r1: "rejected" })).toBe(TEXT);
  });

  it("slices UTF-16 offsets correctly after emoji", () => {
    const text = "👋🏽 in order to go";
    // "👋🏽" is four UTF-16 code units, then a space.
    const e = edit("r0", 5, 16, "in order to", "to");
    expect(text.slice(5, 16)).toBe("in order to");
    expect(compose(text, [e], { r0: "accepted" })).toBe("👋🏽 to go");
  });

  it("handles insertions and deletions", () => {
    const edits = [edit("l0", 0, 0, "", "So, "), edit("l1", 3, 7, "met ", "")];
    expect(compose("We met here.", edits, { l0: "accepted", l1: "accepted" })).toBe("So, We here.");
  });
});

describe("review", () => {
  it("starts from the server's defaults: unsafe edits rejected", () => {
    const state = initialReview([...EDITS, edit("r2", 33, 39, "launch", "go", false)]);
    expect(state.decisions).toEqual({ r0: "accepted", r1: "accepted", r2: "rejected" });
  });

  it("supports accept, reject, undo, redo and reset", () => {
    let s: ReviewState = initialReview(EDITS);
    s = reviewReducer(s, { type: "set", id: "r0", decision: "rejected" });
    s = reviewReducer(s, { type: "toggle", id: "r1" });
    expect(s.decisions).toEqual({ r0: "rejected", r1: "rejected" });
    s = reviewReducer(s, { type: "undo" });
    expect(s.decisions).toEqual({ r0: "rejected", r1: "accepted" });
    s = reviewReducer(s, { type: "redo" });
    expect(s.decisions).toEqual({ r0: "rejected", r1: "rejected" });
    s = reviewReducer(s, { type: "defaults", edits: EDITS });
    expect(s.decisions).toEqual({ r0: "accepted", r1: "accepted" });
    s = reviewReducer(s, { type: "all", decision: "rejected" });
    expect(compose(TEXT, EDITS, s.decisions)).toBe(TEXT);
    // A new decision clears the redo stack.
    s = reviewReducer(s, { type: "undo" });
    s = reviewReducer(s, { type: "set", id: "r0", decision: "rejected" });
    expect(s.future).toHaveLength(0);
  });

  it("does not record no-op changes", () => {
    const s = initialReview(EDITS);
    const same = reviewReducer(s, { type: "set", id: "r0", decision: "accepted" });
    expect(same).toBe(s);
    expect(reviewReducer(s, { type: "undo" })).toBe(s);
  });
});

describe("segments", () => {
  it("splits the original into text and edits that rebuild it", () => {
    const parts = segments(TEXT, EDITS, { r0: "accepted", r1: "rejected" });
    expect(parts.map((p) => p.kind)).toEqual(["text", "edit", "text", "edit", "text"]);
    const rebuilt = parts.map((p) => (p.kind === "text" ? p.text : p.edit.original)).join("");
    expect(rebuilt).toBe(TEXT);
  });
});
