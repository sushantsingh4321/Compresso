"""Supported models, the tokenizer each one uses, and what that tokenizer can show.

Every mapping here comes from the provider's own tooling:
- OpenAI: tiktoken's model -> encoding table (verified in tests).
- Gemini: google-genai's LocalTokenizer model -> Gemma tokenizer table (verified in tests).
- Llama: Meta's published tokenizer for each generation (3.1/3.2/3.3 share one).
- Claude: per-model counts from Anthropic's API (tokenizers differ across generations).
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from app.modules.tokenization.adapters import (
    AnthropicCountAdapter,
    HuggingFaceAdapter,
    SentencePieceAdapter,
    TiktokenAdapter,
)
from app.modules.tokenization.assets import ASSETS, AssetStore
from app.modules.tokenization.base import CountKind, Tokenizer


class Provider(enum.StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    META = "meta"


class Availability(enum.StrEnum):
    AVAILABLE = "available"
    NEEDS_CREDENTIALS = "needs_credentials"
    NOT_INSTALLED = "not_installed"


@dataclass(frozen=True)
class TokenizerSpec:
    id: str
    display_name: str
    implementation: str
    count_kind: CountKind
    provides_ids: bool
    provides_boundaries: bool
    source: str
    asset: str | None = None
    encoding: str | None = None


@dataclass(frozen=True)
class ModelSpec:
    id: str
    display_name: str
    provider: Provider
    tokenizer_id: str


GEMINI_NOTE = (
    "Counted locally with the Gemma tokenizer that Google's own SDK uses for Gemini text "
    "token counting (Google marks local counting experimental). Text only; the Gemini API "
    "may add framing tokens."
)
LLAMA_NOTE = "Counted locally with Meta's official tokenizer. Excludes chat-template tokens."

TOKENIZERS: dict[str, TokenizerSpec] = {
    t.id: t
    for t in [
        TokenizerSpec(
            "openai/o200k_base",
            "o200k_base",
            "tiktoken",
            CountKind.EXACT_LOCAL,
            True,
            True,
            "tiktoken (OpenAI)",
            encoding="o200k_base",
        ),
        TokenizerSpec(
            "openai/cl100k_base",
            "cl100k_base",
            "tiktoken",
            CountKind.EXACT_LOCAL,
            True,
            True,
            "tiktoken (OpenAI)",
            encoding="cl100k_base",
        ),
        TokenizerSpec(
            "google/gemma3",
            "Gemma 3 SentencePiece",
            "sentencepiece",
            CountKind.EXACT_LOCAL,
            True,
            True,
            ASSETS["gemma3"].source,
            asset="gemma3",
        ),
        TokenizerSpec(
            "google/gemma4",
            "Gemma 4",
            "tokenizers",
            CountKind.EXACT_LOCAL,
            True,
            True,
            ASSETS["gemma4"].source,
            asset="gemma4",
        ),
        TokenizerSpec(
            "meta/llama-3",
            "Llama 3",
            "tokenizers",
            CountKind.EXACT_LOCAL,
            True,
            True,
            ASSETS["llama-3"].source,
            asset="llama-3",
        ),
        TokenizerSpec(
            "meta/llama-4",
            "Llama 4",
            "tokenizers",
            CountKind.EXACT_LOCAL,
            True,
            True,
            ASSETS["llama-4"].source,
            asset="llama-4",
        ),
        TokenizerSpec(
            "anthropic/count-tokens",
            "Anthropic token counting API",
            "provider-api",
            CountKind.PROVIDER_REPORTED,
            False,
            False,
            "api.anthropic.com /v1/messages/count_tokens",
        ),
    ]
}

_O200K, _CL100K = "openai/o200k_base", "openai/cl100k_base"
_G3, _G4 = "google/gemma3", "google/gemma4"

MODELS: dict[str, ModelSpec] = {
    m.id: m
    for m in [
        # OpenAI
        ModelSpec("gpt-5", "GPT-5", Provider.OPENAI, _O200K),
        ModelSpec("gpt-4.1", "GPT-4.1", Provider.OPENAI, _O200K),
        ModelSpec("gpt-4o", "GPT-4o", Provider.OPENAI, _O200K),
        ModelSpec("o3", "o3", Provider.OPENAI, _O200K),
        ModelSpec("o4-mini", "o4-mini", Provider.OPENAI, _O200K),
        ModelSpec("gpt-4", "GPT-4", Provider.OPENAI, _CL100K),
        ModelSpec("gpt-3.5-turbo", "GPT-3.5 Turbo", Provider.OPENAI, _CL100K),
        # Anthropic (counted per model by the provider)
        ModelSpec(
            "claude-opus-5-5", "Claude Opus 5.5", Provider.ANTHROPIC, "anthropic/count-tokens"
        ),
        ModelSpec(
            "claude-sonnet-5-5", "Claude Sonnet 5.5", Provider.ANTHROPIC, "anthropic/count-tokens"
        ),
        ModelSpec(
            "claude-haiku-5-5", "Claude Haiku 5.5", Provider.ANTHROPIC, "anthropic/count-tokens"
        ),
        ModelSpec(
            "claude-fable-5-2", "Claude Fable 5.2", Provider.ANTHROPIC, "anthropic/count-tokens"
        ),
        # Google Gemini
        ModelSpec("gemini-3.5-flash", "Gemini 3.5 Flash", Provider.GOOGLE, _G4),
        ModelSpec("gemini-3.1-pro-preview", "Gemini 3.1 Pro (preview)", Provider.GOOGLE, _G4),
        ModelSpec("gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite", Provider.GOOGLE, _G4),
        ModelSpec("gemini-3-pro-preview", "Gemini 3 Pro (preview)", Provider.GOOGLE, _G3),
        ModelSpec("gemini-3-flash-preview", "Gemini 3 Flash (preview)", Provider.GOOGLE, _G3),
        ModelSpec("gemini-2.5-pro", "Gemini 2.5 Pro", Provider.GOOGLE, _G3),
        ModelSpec("gemini-2.5-flash", "Gemini 2.5 Flash", Provider.GOOGLE, _G3),
        ModelSpec("gemini-2.5-flash-lite", "Gemini 2.5 Flash-Lite", Provider.GOOGLE, _G3),
        ModelSpec("gemini-2.0-flash", "Gemini 2.0 Flash", Provider.GOOGLE, _G3),
        # Meta Llama
        ModelSpec("llama-4-maverick", "Llama 4 Maverick", Provider.META, "meta/llama-4"),
        ModelSpec("llama-4-scout", "Llama 4 Scout", Provider.META, "meta/llama-4"),
        ModelSpec("llama-3.3", "Llama 3.3", Provider.META, "meta/llama-3"),
        ModelSpec("llama-3.2", "Llama 3.2", Provider.META, "meta/llama-3"),
        ModelSpec("llama-3.1", "Llama 3.1", Provider.META, "meta/llama-3"),
    ]
}


class TokenizerRegistry:
    """Builds adapters lazily and reports availability without loading anything heavy."""

    def __init__(
        self,
        store: AssetStore,
        anthropic_api_key: str | None,
        *,
        parent: TokenizerRegistry | None = None,
        key_owner: str = "server",
    ) -> None:
        self.store = store
        self.anthropic_api_key = anthropic_api_key
        self.key_owner = key_owner
        self._parent = parent
        self._adapters: dict[str, Tokenizer] = {}

    def with_anthropic_key(self, api_key: str) -> TokenizerRegistry:
        """A view that counts Claude tokens with a workspace's own key.

        Local tokenizers are shared with this registry, so nothing is loaded twice.
        """
        return TokenizerRegistry(self.store, api_key, parent=self, key_owner="workspace")

    def availability(self, model: ModelSpec) -> tuple[Availability, str | None]:
        spec = TOKENIZERS[model.tokenizer_id]
        if spec.implementation == "provider-api":
            if not self.anthropic_api_key:
                return Availability.NEEDS_CREDENTIALS, (
                    "Needs an Anthropic API key: add yours in Settings."
                )
            if self.key_owner == "workspace":
                return Availability.AVAILABLE, (
                    "Sends the text to Anthropic to count it, with your Anthropic key."
                )
            return Availability.AVAILABLE, "Sends the text to Anthropic to count it."
        if spec.asset is not None:
            asset = ASSETS[spec.asset]
            if self.store.present(asset):
                return Availability.AVAILABLE, None
            if self.store.obtainable(asset):
                return Availability.AVAILABLE, "Tokenizer downloads on first use."
            if asset.gated:
                return Availability.NOT_INSTALLED, (
                    "Meta's tokenizer is gated by its licence; an operator must install it."
                )
            return Availability.NOT_INSTALLED, "Tokenizer is not installed on this server."
        return Availability.AVAILABLE, None

    def adapter(self, model: ModelSpec) -> Tokenizer:
        # Provider adapters are per model (each Claude model has its own count);
        # local adapters are shared by every model that uses the same tokenizer.
        key = model.id if model.provider is Provider.ANTHROPIC else model.tokenizer_id
        if self._parent is not None and model.provider is not Provider.ANTHROPIC:
            return self._parent.adapter(model)
        if key not in self._adapters:
            self._adapters[key] = self._build(model)
        return self._adapters[key]

    def _build(self, model: ModelSpec) -> Tokenizer:
        spec = TOKENIZERS[model.tokenizer_id]
        if spec.implementation == "tiktoken":
            assert spec.encoding is not None
            return TiktokenAdapter(spec.id, spec.encoding)
        if spec.implementation == "sentencepiece":
            assert spec.asset is not None
            return SentencePieceAdapter(spec.id, ASSETS[spec.asset], self.store, GEMINI_NOTE)
        if spec.implementation == "tokenizers":
            assert spec.asset is not None
            note = GEMINI_NOTE if model.provider is Provider.GOOGLE else LLAMA_NOTE
            return HuggingFaceAdapter(spec.id, ASSETS[spec.asset], self.store, note)
        if spec.implementation == "provider-api":
            return AnthropicCountAdapter(spec.id, model.id, self.anthropic_api_key)
        raise ValueError(f"Unknown tokenizer implementation {spec.implementation}")
