/**
 * Deterministic text statistics computed in the browser.
 * Token counts are NOT computed here: they require a real tokenizer (Phase 1).
 */
export interface TextStats {
  /** User-perceived characters (grapheme clusters), so emoji and accents count once. */
  characters: number;
  words: number;
  lines: number;
}

const graphemes = new Intl.Segmenter(undefined, { granularity: "grapheme" });
const words = new Intl.Segmenter(undefined, { granularity: "word" });

export function textStats(text: string): TextStats {
  if (text.length === 0) return { characters: 0, words: 0, lines: 0 };
  const characters = Array.from(graphemes.segment(text)).length;
  let wordCount = 0;
  for (const s of words.segment(text)) if (s.isWordLike) wordCount++;
  return { characters, words: wordCount, lines: text.split(/\r\n|\r|\n/).length };
}

export function formatCount(n: number): string {
  return new Intl.NumberFormat("en").format(n);
}
