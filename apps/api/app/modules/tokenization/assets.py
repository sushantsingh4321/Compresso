"""Tokenizer files that are not bundled with a Python package.

Public assets are pinned by URL and verified by SHA-256. Gated assets (Meta's Llama
tokenizers require accepting Meta's licence on Hugging Face) are never downloaded at
request time: an operator fetches them with ``scripts/fetch_tokenizers.py`` using their
own ``HF_TOKEN``, or places the official file in the cache directory.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import httpx

from app.modules.tokenization.base import TokenizerUnavailable


@dataclass(frozen=True)
class Asset:
    name: str
    filename: str
    url: str
    #: Expected SHA-256 of the file. None for gated assets whose content we cannot pin.
    sha256: str | None
    gated: bool
    source: str


ASSETS: dict[str, Asset] = {
    "gemma3": Asset(
        name="gemma3",
        filename="gemma3.spiece.model",
        # Same file and hash that google-genai's LocalTokenizer pins for Gemini 2.x / 3 preview.
        url=(
            "https://raw.githubusercontent.com/google/gemma_pytorch/"
            "014acb7ac4563a5f77c76d7ff98f31b568c16508/tokenizer/gemma3_cleaned_262144_v2.spiece.model"
        ),
        sha256="1299c11d7cf632ef3b4e11937501358ada021bbdf7c47638d13c0ee982f2e79c",
        gated=False,
        source="google/gemma_pytorch @014acb7 (used by google-genai LocalTokenizer)",
    ),
    "gemma4": Asset(
        name="gemma4",
        filename="gemma4.tokenizer.json",
        # google-genai's LocalTokenizer maps Gemini 3.1 / 3.5 to google/gemma-4-E4B-it.
        url=(
            "https://huggingface.co/google/gemma-4-E4B-it/resolve/"
            "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c/tokenizer.json"
        ),
        sha256="91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc",
        gated=False,
        source="huggingface.co/google/gemma-4-E4B-it @4ecc2ba",
    ),
    "llama-3": Asset(
        name="llama-3",
        filename="llama-3.tokenizer.json",
        url="https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct/resolve/main/tokenizer.json",
        sha256=None,
        gated=True,
        source="huggingface.co/meta-llama/Llama-3.1-8B-Instruct (gated, Llama licence)",
    ),
    "llama-4": Asset(
        name="llama-4",
        filename="llama-4.tokenizer.json",
        url="https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct/resolve/main/tokenizer.json",
        sha256=None,
        gated=True,
        source="huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct (gated, Llama licence)",
    ),
}


class AssetStore:
    def __init__(self, cache_dir: Path, *, auto_download: bool) -> None:
        self.dir = cache_dir / "tokenizers"
        self.auto_download = auto_download
        self._locks: dict[str, asyncio.Lock] = {}

    def path(self, asset: Asset) -> Path:
        return self.dir / asset.filename

    def present(self, asset: Asset) -> bool:
        return self.path(asset).is_file()

    def obtainable(self, asset: Asset) -> bool:
        return self.present(asset) or (self.auto_download and not asset.gated)

    async def ensure(self, asset: Asset) -> Path:
        path = self.path(asset)
        if path.is_file():
            return path
        if asset.gated:
            raise TokenizerUnavailable(
                "tokenizer_not_installed",
                f"The official {asset.name} tokenizer is gated by its publisher and is not "
                "installed on this server. An operator can install it with "
                "scripts/fetch_tokenizers.py and a Hugging Face token.",
            )
        if not self.auto_download:
            raise TokenizerUnavailable(
                "tokenizer_not_installed",
                f"The {asset.name} tokenizer is not installed on this server.",
            )
        lock = self._locks.setdefault(asset.name, asyncio.Lock())
        async with lock:
            if not path.is_file():
                await download(asset, path)
        return path


async def download(asset: Asset, dest: Path, *, headers: dict[str, str] | None = None) -> str:
    """Download to a temp file, verify the hash when pinned, then move into place."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    fd, tmp_name = tempfile.mkstemp(dir=dest.parent, prefix=f".{asset.filename}.")
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=120) as client:
            async with client.stream("GET", asset.url, headers=headers) as response:
                if response.status_code in (401, 403):
                    raise TokenizerUnavailable(
                        "tokenizer_access_denied",
                        f"Access to the {asset.name} tokenizer was denied by its host.",
                    )
                response.raise_for_status()
                with os.fdopen(fd, "wb") as fh:
                    async for chunk in response.aiter_bytes():
                        digest.update(chunk)
                        fh.write(chunk)
        actual = digest.hexdigest()
        if asset.sha256 is not None and actual != asset.sha256:
            raise TokenizerUnavailable(
                "tokenizer_integrity_failed",
                f"The downloaded {asset.name} tokenizer does not match its pinned hash.",
            )
        Path(tmp_name).replace(dest)  # noqa: ASYNC240 - one-off atomic rename
        return actual
    except httpx.HTTPError as exc:
        raise TokenizerUnavailable(
            "tokenizer_download_failed", f"Could not download the {asset.name} tokenizer."
        ) from exc
    finally:
        Path(tmp_name).unlink(missing_ok=True)  # noqa: ASYNC240 - cleanup of temp file
