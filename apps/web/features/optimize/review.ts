/**
 * Manual review of suggested edits: accept, reject, undo, redo, restore.
 *
 * Edits are non-overlapping ranges in the original text, in UTF-16 code units (the API
 * reports offsets that way so they can be sliced with JavaScript string methods).
 */
import type { EditOut } from "@compresso/shared-contracts";

export type Decision = "accepted" | "rejected";
export type Decisions = Readonly<Record<string, Decision>>;

export interface ReviewState {
  decisions: Decisions;
  past: readonly Decisions[];
  future: readonly Decisions[];
}

export type ReviewAction =
  | { type: "set"; id: string; decision: Decision }
  | { type: "toggle"; id: string }
  | { type: "all"; decision: Decision }
  | { type: "defaults"; edits: readonly EditOut[] }
  | { type: "undo" }
  | { type: "redo" };

const HISTORY_LIMIT = 200;

export function defaultDecisions(edits: readonly EditOut[]): Decisions {
  return Object.fromEntries(edits.map((e) => [e.id, e.default_accepted ? "accepted" : "rejected"]));
}

export function initialReview(edits: readonly EditOut[]): ReviewState {
  return { decisions: defaultDecisions(edits), past: [], future: [] };
}

function commit(state: ReviewState, next: Decisions): ReviewState {
  const same = Object.keys(next).every((k) => next[k] === state.decisions[k]);
  if (same) return state;
  return { decisions: next, past: [...state.past, state.decisions].slice(-HISTORY_LIMIT), future: [] };
}

export function reviewReducer(state: ReviewState, action: ReviewAction): ReviewState {
  switch (action.type) {
    case "set":
      return commit(state, { ...state.decisions, [action.id]: action.decision });
    case "toggle": {
      const current = state.decisions[action.id];
      if (!current) return state;
      return commit(state, { ...state.decisions, [action.id]: current === "accepted" ? "rejected" : "accepted" });
    }
    case "all":
      return commit(
        state,
        Object.fromEntries(Object.keys(state.decisions).map((k) => [k, action.decision])),
      );
    case "defaults":
      return commit(state, defaultDecisions(action.edits));
    case "undo": {
      const previous = state.past.at(-1);
      if (!previous) return state;
      return { decisions: previous, past: state.past.slice(0, -1), future: [state.decisions, ...state.future] };
    }
    case "redo": {
      const [next, ...rest] = state.future;
      if (!next) return state;
      return { decisions: next, past: [...state.past, state.decisions], future: rest };
    }
  }
}

/** The original with every accepted edit applied. */
export function compose(original: string, edits: readonly EditOut[], decisions: Decisions): string {
  let out = "";
  let pos = 0;
  for (const e of [...edits].sort((a, b) => a.start - b.start)) {
    if (decisions[e.id] !== "accepted") continue;
    out += original.slice(pos, e.start) + e.replacement;
    pos = e.end;
  }
  return out + original.slice(pos);
}

export type Segment =
  | { kind: "text"; text: string }
  | { kind: "edit"; edit: EditOut; decision: Decision };

/** The original split into unchanged text and edits, for rendering an inline diff. */
export function segments(original: string, edits: readonly EditOut[], decisions: Decisions): Segment[] {
  const out: Segment[] = [];
  let pos = 0;
  for (const e of [...edits].sort((a, b) => a.start - b.start)) {
    if (e.start > pos) out.push({ kind: "text", text: original.slice(pos, e.start) });
    out.push({ kind: "edit", edit: e, decision: decisions[e.id] ?? "rejected" });
    pos = e.end;
  }
  if (pos < original.length) out.push({ kind: "text", text: original.slice(pos) });
  return out;
}
