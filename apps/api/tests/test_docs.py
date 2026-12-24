"""Documentation that must stay in step with the code."""

from __future__ import annotations

import re
from pathlib import Path

from app.core.config import Settings
from app.core.errors import _HTTP_CODES
from scripts import gen_docs

APP = Path(__file__).resolve().parents[1] / "app"
DOCS = gen_docs.REPO / "docs"

# Every way the API spells an error code in source.
_CODE_PATTERNS = [
    r"\bcode\s*=\s*\"([a-z_]+)\"",
    r"(?:OAuthFailure|ExtractionError|LLMError|TokenizerUnavailable|TokenizerFailed)\(\s*\"([a-z_]+)\"",
]


def _source_codes() -> set[str]:
    codes = set(_HTTP_CODES.values()) | {"validation_error", "internal_error", "http_error"}
    for path in APP.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for pattern in _CODE_PATTERNS:
            codes.update(re.findall(pattern, text))
    # Built from the key's state: f"api_key_{state}".
    codes |= {"api_key_revoked", "api_key_expired"}
    return codes


def test_generated_references_are_current() -> None:
    for name, make in gen_docs.FILES.items():
        path = gen_docs.OUT / name
        assert path.read_text(encoding="utf-8") == make(), (
            f"docs/reference/{name} is out of date: run `uv run python -m scripts.gen_docs`"
        )


def test_every_setting_is_described() -> None:
    comments = gen_docs._field_comments()
    missing = [n for n in Settings.model_fields if not comments.get(n)]
    assert not missing, f"Add a comment above these settings in app/core/config.py: {missing}"


def test_every_error_code_is_documented() -> None:
    page = (DOCS / "guides" / "troubleshooting.md").read_text(encoding="utf-8")
    documented = set(re.findall(r"`([a-z_]+)`", page))
    codes = _source_codes()
    assert len(codes) > 50  # the patterns still find codes
    missing = sorted(codes - documented)
    assert not missing, f"Document these codes in docs/guides/troubleshooting.md: {missing}"


def test_links_between_docs_resolve() -> None:
    broken = []
    for page in DOCS.rglob("*.md"):
        for target in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
            if re.match(r"[a-z]+:", target) or target.startswith(("#", "/")):
                continue
            path = target.split("#", 1)[0]
            if not (page.parent / path).resolve().exists():
                broken.append(f"{page.relative_to(DOCS)} → {target}")
    assert not broken, broken
