# Models and token counts

Each model is counted with its own tokenizer. A count is labelled with how it was made:

| Label | Meaning |
|---|---|
| **Exact** (`exact_local`) | Produced on the server by the provider's published tokenizer. |
| **Provider-reported** (`provider_reported`) | Returned by the provider's counting API. Anthropic's count includes the few tokens it adds to frame a message. |
| **Unavailable** | The count can't be made here (no credentials, tokenizer not installed). Compresso does not estimate instead. |

| Provider | Models | Counted by | Sends text out? |
|---|---|---|---|
| OpenAI | GPT-5, GPT-4.1, GPT-4o, o3, o4-mini, GPT-4, GPT-3.5 Turbo | tiktoken, on the server | No |
| Google | Gemini 2.0 – 3.5 | Google's published Gemma tokenizers, on the server | No |
| Meta | Llama 3.x, Llama 4 | Meta's tokenizers, on the server, **once an operator installs them** | No |
| Anthropic | Claude Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable 5.2 | Anthropic's `count_tokens` API | Yes, to Anthropic, only when you choose a Claude model |

`GET /api/v1/models` lists what this server can count right now. The full matrix,
caveats and how each tokenizer is verified: [tokenizer support](../architecture/tokenizer-support.md).

## Counts across models

Different tokenizers split text differently, so "1,200 tokens for GPT-4o" and "1,350 for
Gemini" are not the same unit and aren't compared as such. **Compare models** shows each
model's count beside the input cost of sending the text once at the provider's list price,
which is comparable. Prices are read from the providers' pages on the date shown with
them (`GET /api/v1/pricing`).

## Your own Anthropic key

In Settings → Provider keys you can add an Anthropic key. Claude counts and Claude rewrites
for your workspace then use it instead of the server's, and don't count against your plan's
Claude limit. It is stored encrypted and never shown again: see
[provider keys](../security/provider-keys.md).
