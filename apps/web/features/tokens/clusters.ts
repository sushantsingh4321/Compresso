import type { TokenOut, WordOut } from "@compresso/shared-contracts";

/**
 * A run of text rendered as one unit. Usually one token; several tokens when they share
 * characters (a multi-byte character split across tokens), because those tokens cannot
 * be attributed to separate characters.
 */
export interface Cluster {
  start: number;
  end: number;
  tokens: number[]; // token indices
}

export function clusterTokens(tokens: readonly TokenOut[]): Cluster[] {
  const out: Cluster[] = [];
  for (const t of tokens) {
    const last = out[out.length - 1];
    if (last && t.start < last.end) {
      last.end = Math.max(last.end, t.end);
      last.tokens.push(t.i);
    } else {
      out.push({ start: t.start, end: t.end, tokens: [t.i] });
    }
  }
  return out;
}

/** Index of the word containing a character offset, or -1. Words are sorted. */
export function wordAt(words: readonly WordOut[], offset: number): number {
  let lo = 0;
  let hi = words.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    const w = words[mid]!;
    if (offset < w.start) hi = mid - 1;
    else if (offset >= w.end) lo = mid + 1;
    else return mid;
  }
  return -1;
}

/** Tokens overlapping the character range [start, end). */
export function tokensInRange(tokens: readonly TokenOut[], start: number, end: number): TokenOut[] {
  return tokens.filter((t) => t.start < end && t.end > start);
}

/**
 * Make whitespace and control characters visible. Newlines keep a real line break after
 * the marker, inside the token, so lines break exactly where the text does.
 */
export function visible(text: string): string {
  return text.replace(/\r\n|\n|\r/g, (m) => (m === "\r\n" ? "␍↵\n" : m === "\n" ? "↵\n" : "␍\n")).replace(/\t/g, "→");
}

/** Human-readable representation of a token's text for the details panel. */
export function tokenRepr(text: string): string {
  return JSON.stringify(text);
}
