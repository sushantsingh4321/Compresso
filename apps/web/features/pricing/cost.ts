import type { PriceOut } from "@compresso/shared-contracts";

/** USD per million input tokens for a prompt of this length, honouring long-prompt tiers. */
export function inputRate(price: PriceOut, promptTokens: number): number {
  if (price.tier_above_tokens != null && price.tier_input_per_mtok != null && promptTokens > price.tier_above_tokens) {
    return price.tier_input_per_mtok;
  }
  return price.input_per_mtok;
}

/** USD for sending a prompt of `tokens` tokens `requests` times at `ratePerMtok`. */
export function inputCost(tokens: number, ratePerMtok: number, requests = 1): number {
  return (tokens * ratePerMtok * requests) / 1_000_000;
}

/** Parses a user-entered price ("$1.25", "1.25"). Null when empty or not a non-negative number. */
export function parsePrice(raw: string): number | null {
  const cleaned = raw.trim().replace(/^\$/, "").replace(/,/g, "");
  if (!cleaned) return null;
  if (!/^\d*\.?\d+$/.test(cleaned)) return null;
  const value = Number(cleaned);
  return Number.isFinite(value) ? value : null;
}

/** Money with enough precision that small per-request amounts are not shown as $0.00. */
export function formatUsd(value: number): string {
  const abs = Math.abs(value);
  const sign = value < 0 ? "−" : "";
  if (abs === 0) return "$0";
  if (abs >= 1) return `${sign}$${abs.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  if (abs >= 0.01) return `${sign}$${abs.toFixed(2)}`;
  // Two significant digits for fractions of a cent.
  return `${sign}$${abs.toPrecision(2).replace(/\.?0+$/, "")}`;
}

export function formatPct(value: number, digits = 1): string {
  return `${value.toFixed(digits)}%`;
}
