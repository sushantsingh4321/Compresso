"""Official list prices for text tokens, with their source and the date they were read.

Only prices read from the provider's own pricing page are listed. A model whose page
does not list it has no price here, and the UI asks the user for one instead of
guessing. Prices change: re-read the sources and update ``CHECKED_ON`` when they do.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

OPENAI_SOURCE = "https://developers.openai.com/api/docs/pricing"
GOOGLE_SOURCE = "https://aistudio.google.com/docs/pricing"
ANTHROPIC_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
CHECKED_ON = date(2026, 12, 23)

MILLION = Decimal(1_000_000)


@dataclass(frozen=True)
class Tier:
    """Prices that apply once a prompt is longer than ``above_tokens``."""

    above_tokens: int
    input_per_mtok: Decimal
    output_per_mtok: Decimal


@dataclass(frozen=True)
class Price:
    input_per_mtok: Decimal
    output_per_mtok: Decimal
    source: str
    checked_on: date
    note: str | None = None
    tier: Tier | None = None

    def input_rate(self, prompt_tokens: int) -> Decimal:
        if self.tier and prompt_tokens > self.tier.above_tokens:
            return self.tier.input_per_mtok
        return self.input_per_mtok

    def input_cost(self, prompt_tokens: int) -> Decimal:
        """USD for sending ``prompt_tokens`` input tokens once."""
        return self.input_rate(prompt_tokens) * prompt_tokens / MILLION


def _p(
    inp: str,
    out: str,
    source: str,
    note: str | None = None,
    tier: Tier | None = None,
) -> Price:
    return Price(Decimal(inp), Decimal(out), source, CHECKED_ON, note, tier)


_OPENAI_NOTE = "Standard tier, prompts up to 272K tokens."
_GEMINI_NOTE = "Paid tier, text input. Output price includes thinking tokens."

PRICES: dict[str, Price] = {
    "gpt-4.1": _p("2.00", "8.00", OPENAI_SOURCE, _OPENAI_NOTE),
    "gpt-4o": _p("2.50", "10.00", OPENAI_SOURCE, _OPENAI_NOTE),
    "gemini-3.1-pro-preview": _p(
        "2.00",
        "12.00",
        GOOGLE_SOURCE,
        "Paid tier. Prompts over 200K tokens cost $4.00 input / $18.00 output.",
        Tier(200_000, Decimal("4.00"), Decimal("18.00")),
    ),
    "gemini-3.1-flash-lite": _p("0.25", "1.50", GOOGLE_SOURCE, _GEMINI_NOTE),
    "gemini-3-flash-preview": _p("0.50", "3.00", GOOGLE_SOURCE, _GEMINI_NOTE),
    "gemini-2.5-flash-lite": _p("0.10", "0.40", GOOGLE_SOURCE, _GEMINI_NOTE),
    "claude-opus-5-5": _p("4", "20", ANTHROPIC_SOURCE),
    "claude-sonnet-5-5": _p("2", "10", ANTHROPIC_SOURCE),
    "claude-haiku-5-5": _p(
        "0.10",
        "0.50",
        ANTHROPIC_SOURCE,
        "Prompts over 100K tokens cost $0.50 input / $2.50 output.",
        Tier(100_000, Decimal("0.50"), Decimal("2.50")),
    ),
    "claude-fable-5-2": _p("8", "40", ANTHROPIC_SOURCE),
}

#: Why a supported model has no price.
NO_PRICE_REASON = {
    "openai": "Not listed on OpenAI's current pricing page.",
    "google": "Not listed on Google's current Gemini API pricing page.",
    "meta": "Open-weight model: the price depends on where you run it.",
    "anthropic": "Not listed on Anthropic's pricing page.",
}
