"""Which provider credentials a request uses: the workspace's own key, else the server's."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from dataclasses import dataclass
from typing import Literal

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import NotAuthenticated
from app.models import Workspace
from app.modules.auth.deps import get_current_user
from app.modules.auth.service import personal_workspace
from app.modules.credentials.schemas import ProviderName
from app.modules.credentials.service import load_key
from app.modules.optimization.llm import AnthropicRewriter, Rewriter
from app.modules.tokenization.registry import TokenizerRegistry

#: Clients built for workspace keys, reused across requests. Keyed by credential id and
#: update time, so a replaced key gets a new client.
MAX_CACHED = 256


@dataclass(frozen=True, slots=True)
class Providers:
    registry: TokenizerRegistry
    rewriter: Rewriter | None
    #: Whose Anthropic key is in use: the workspace's own, the server's, or none.
    anthropic_key: Literal["workspace", "server", "none"]


def _cache(request: Request) -> OrderedDict[str, tuple[TokenizerRegistry, AnthropicRewriter]]:
    state = request.app.state
    if getattr(state, "byok_clients", None) is None:
        state.byok_clients = OrderedDict()
    cache: OrderedDict[str, tuple[TokenizerRegistry, AnthropicRewriter]] = state.byok_clients
    return cache


async def providers_for(request: Request, db: AsyncSession, workspace: Workspace) -> Providers:
    state = request.app.state
    loaded = await load_key(db, workspace, ProviderName.ANTHROPIC, state.credential_cipher)
    if loaded is None:
        rewriter: Rewriter | None = state.rewriter
        return Providers(state.tokenizers, rewriter, "server" if rewriter else "none")
    key, tag = loaded
    cache = _cache(request)
    entry = cache.get(tag)
    if entry is None:
        registry: TokenizerRegistry = state.tokenizers
        entry = (
            registry.with_anthropic_key(key),
            AnthropicRewriter(key, state.llm_model, owner="workspace"),
        )
        cache[tag] = entry
        while len(cache) > MAX_CACHED:
            _, (_, old) = cache.popitem(last=False)
            task = asyncio.get_running_loop().create_task(old.aclose())
            state.background_tasks = getattr(state, "background_tasks", set())
            state.background_tasks.add(task)
            task.add_done_callback(state.background_tasks.discard)
    else:
        cache.move_to_end(tag)
    return Providers(entry[0], entry[1], "workspace")


async def optional_workspace(
    request: Request, db: AsyncSession, settings: Settings
) -> Workspace | None:
    """The signed-in user's workspace for a public endpoint, or None when signed out."""
    try:
        user = await get_current_user(request, db, settings)
    except NotAuthenticated:
        return None
    return await personal_workspace(db, user)
