"""Download tokenizer assets into the cache directory.

Usage:
    uv run python -m scripts.fetch_tokenizers            # public assets + tiktoken encodings
    HF_TOKEN=hf_... uv run python -m scripts.fetch_tokenizers --gated   # also Meta Llama

Llama tokenizers are gated: the Hugging Face account behind HF_TOKEN must have accepted
Meta's licence for the repositories listed in app/modules/tokenization/assets.py.
The token is used only for these downloads and is never stored.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

import tiktoken

from app.core.config import get_settings
from app.modules.tokenization.assets import ASSETS, AssetStore, download
from app.modules.tokenization.base import TokenizerUnavailable


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gated", action="store_true", help="also fetch gated Llama tokenizers")
    args = parser.parse_args()

    settings = get_settings()
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", str(settings.tokenizer_cache_dir / "tiktoken"))
    for name in ("o200k_base", "cl100k_base"):
        tiktoken.get_encoding(name)
        print(f"ok   tiktoken/{name}")

    store = AssetStore(settings.tokenizer_cache_dir, auto_download=True)
    failures = 0
    for asset in ASSETS.values():
        if store.present(asset):
            print(f"ok   {asset.name} (cached)")
            continue
        if asset.gated and not args.gated:
            print(f"skip {asset.name} (gated; pass --gated with HF_TOKEN)")
            continue
        headers = None
        if asset.gated:
            token = os.environ.get("HF_TOKEN")
            if not token:
                print(f"fail {asset.name}: HF_TOKEN is not set", file=sys.stderr)
                failures += 1
                continue
            headers = {"Authorization": f"Bearer {token}"}
        try:
            digest = await download(asset, store.path(asset), headers=headers)
            print(f"ok   {asset.name} sha256={digest}")
        except TokenizerUnavailable as exc:
            print(f"fail {asset.name}: {exc.message}", file=sys.stderr)
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
