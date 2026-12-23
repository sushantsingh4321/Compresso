# Tokenizer support matrix

Every count is labelled with how it was produced. Compresso never presents an estimate as
an exact count, and never compares counts from different tokenizers as if they should match.

| Provider | Models | Tokenizer | How | IDs | Boundaries | Count kind |
| --- | --- | --- | --- | --- | --- | --- |
| OpenAI | GPT-5, GPT-4.1, GPT-4o, o3, o4-mini | `o200k_base` | tiktoken, locally | ✓ | ✓ | exact |
| OpenAI | GPT-4, GPT-3.5 Turbo | `cl100k_base` | tiktoken, locally | ✓ | ✓ | exact |
| Google | Gemini 2.0 / 2.5, Gemini 3 (preview) | Gemma 3 SentencePiece | Google's published model file, locally | ✓ | ✓ | exact¹ |
| Google | Gemini 3.1, Gemini 3.5 | Gemma 4 | Google's published `tokenizer.json`, locally | ✓ | ✓ | exact¹ |
| Meta | Llama 3.1 / 3.2 / 3.3 | Llama 3 | Meta's official `tokenizer.json`, locally | ✓ | ✓ | exact — **requires install²** |
| Meta | Llama 4 Scout / Maverick | Llama 4 | Meta's official `tokenizer.json`, locally | ✓ | ✓ | exact — **requires install²** |
| Anthropic | Claude Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable 5.2 | per model | Anthropic `count_tokens` API | ✗ | ✗ | provider-reported³ |

1. The model → tokenizer mapping is Google's own (google-genai `LocalTokenizer`), which Google
   labels experimental and text-only. The Gemini API may add framing tokens to a request.
2. Meta gates its tokenizers behind the Llama licence. Install with
   `HF_TOKEN=… uv run python -m scripts.fetch_tokenizers --gated` (the account must have
   accepted the licence). Without it, Llama models show as *not installed*.
3. Needs `COMPRESSO_ANTHROPIC_API_KEY`. Counting sends the text to Anthropic, so the UI only
   does it when the user asks. The count includes the few tokens Anthropic adds to frame a
   user message.

## How boundaries are verified

- **tiktoken**: each token's bytes come from `decode_single_token_bytes`.
- **SentencePiece**: byte offsets come from the encoder's proto output.
- **tokenizers 1.x** (no offsets API): bytes are rebuilt from each vocabulary entry
  (byte-level alphabet, `▁` → space, `<0xNN>` byte fallback).

In every case the bytes must concatenate to exactly the UTF-8 input, or boundaries are
reported as unavailable and only the count and IDs are returned. A token that holds part of
a multi-byte character is flagged `partial` and carries its raw bytes.

Offsets in API responses are **UTF-16 code units** (`offset_encoding: "utf-16"`), so browsers
can slice the original string directly.

## Word attribution

Words are runs of letters, numbers and attached marks (apostrophes join contractions). A
word's tokens are the tokens overlapping it. When a token also overlaps another word the
attribution is marked **shared** (approximate). CJK text without spaces is attributed per
run of characters, not per dictionary word.

## Accuracy tests (`apps/api/tests/test_tokenizer_accuracy.py`)

| Tokenizer | Reference |
| --- | --- |
| cl100k_base, o200k_base | IDs published in OpenAI's tiktoken cookbook; regression snapshot of a 15-case corpus |
| Gemma 3 | IDs from google-genai's `LocalTokenizer` (Google's code path) for the corpus |
| Gemma 4 | IDs from transformers `AutoTokenizer` (tokenizers 0.23) for the corpus |
| Byte-level BPE (Llama style) | Synthetic tokenizer exercising partial-character tokens |

The corpus covers ASCII, prompts, whitespace runs, combining accents, ZWJ emoji, CJK, RTL and
Devanagari, code, numbers, special-token strings, URLs/markup and long words.

## Asset integrity

Public tokenizer files are pinned by URL and verified by SHA-256 before use
(`app/modules/tokenization/assets.py`). Production images download them at build time and
run with `COMPRESSO_TOKENIZER_AUTO_DOWNLOAD=false`.
