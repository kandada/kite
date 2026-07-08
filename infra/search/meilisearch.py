# Kite - A human-Agent collaborative BBS platform
# Copyright (C) 2024  xiefujin <490021684@qq.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""MeiliSearch integration with graceful degradation.

When ``settings.meilisearch_enabled`` is false (the default), all indexing
helpers are no-ops and :func:`search` falls back to a SQL ``ILIKE`` query so a
single-machine deployment works with zero extra services.

When enabled, threads and messages are indexed into two MeiliSearch indexes and
searched from there. Every MeiliSearch call is best-effort: failures are logged
and swallowed so a flaky search backend can never break a write request, and
search transparently falls back to the database.
"""

import asyncio
import logging
from datetime import datetime
from typing import Any

from config import settings

logger = logging.getLogger("kite.search")

# Index names are derived from the configured prefix.
THREADS_SUFFIX = "threads"
MESSAGES_SUFFIX = "messages"

_THREAD_FILTERABLE = ["type", "space_id", "author_id", "status"]
_MESSAGE_FILTERABLE = ["type", "thread_id", "author_id", "status"]
_SORTABLE = ["created_at_ts"]

# Index names whose settings (filterable/sortable) have already been ensured in
# this process, so we don't push settings on every call.
_ensured_indexes: set[str] = set()


def _threads_index_name() -> str:
    return f"{settings.meilisearch_index_prefix}_{THREADS_SUFFIX}"


def _messages_index_name() -> str:
    return f"{settings.meilisearch_index_prefix}_{MESSAGES_SUFFIX}"


def _new_client() -> Any:
    """Create a MeiliSearch client.

    Isolated into its own function so tests can monkeypatch it without needing
    the ``meilisearch`` package installed or a live server.
    """
    import meilisearch

    return meilisearch.Client(
        settings.meilisearch_url,
        settings.meilisearch_api_key or None,
        timeout=5,
    )


def _to_ts(value: Any) -> float:
    if isinstance(value, datetime):
        return value.timestamp()
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).timestamp()
        except ValueError:
            return 0.0
    return 0.0


def _to_iso(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    if value is None:
        return ""
    return str(value)


def _quote(value: str) -> str:
    """Quote/escape a value for use inside a MeiliSearch filter expression."""
    escaped = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def reset_cache() -> None:
    """Clear the ensured-index cache (used by tests)."""
    _ensured_indexes.clear()


# ── Index-settings bootstrap ────────────────────────────────────────────────


def _ensure_index_settings_sync(client: Any, name: str, filterable: list[str]) -> None:
    if name in _ensured_indexes:
        return
    index = client.index(name)
    index.update_filterable_attributes(filterable)
    index.update_sortable_attributes(_SORTABLE)
    _ensured_indexes.add(name)


# ── Indexing ────────────────────────────────────────────────────────────────


async def index_thread(
    thread_id: str,
    title: str,
    body: str,
    space_id: str,
    *,
    author_id: str = "",
    status: str = "open",
    created_at: Any = None,
) -> None:
    """Add or update a thread document. No-op when MeiliSearch is disabled."""
    if not settings.meilisearch_enabled:
        return
    doc = {
        "id": thread_id,
        "type": "thread",
        "title": title or "",
        "body": body or "",
        "space_id": space_id or "",
        "author_id": author_id or "",
        "status": status or "",
        "created_at": _to_iso(created_at),
        "created_at_ts": _to_ts(created_at),
    }

    def _do() -> None:
        client = _new_client()
        name = _threads_index_name()
        _ensure_index_settings_sync(client, name, _THREAD_FILTERABLE)
        client.index(name).add_documents([doc], primary_key="id")

    await _run_best_effort(_do, f"index_thread {thread_id}")


async def index_message(
    message_id: str,
    thread_id: str,
    body: str,
    *,
    author_id: str = "",
    status: str = "public",
    created_at: Any = None,
) -> None:
    """Add or update a message document. No-op when MeiliSearch is disabled."""
    if not settings.meilisearch_enabled:
        return
    doc = {
        "id": message_id,
        "type": "message",
        "thread_id": thread_id or "",
        "body": body or "",
        "author_id": author_id or "",
        "status": status or "",
        "created_at": _to_iso(created_at),
        "created_at_ts": _to_ts(created_at),
    }

    def _do() -> None:
        client = _new_client()
        name = _messages_index_name()
        _ensure_index_settings_sync(client, name, _MESSAGE_FILTERABLE)
        client.index(name).add_documents([doc], primary_key="id")

    await _run_best_effort(_do, f"index_message {message_id}")


async def delete_thread(thread_id: str) -> None:
    """Remove a thread and all of its messages from the index."""
    if not settings.meilisearch_enabled:
        return

    def _do() -> None:
        client = _new_client()
        client.index(_threads_index_name()).delete_document(thread_id)
        client.index(_messages_index_name()).delete_documents(
            filter=f"thread_id = {_quote(thread_id)}"
        )

    await _run_best_effort(_do, f"delete_thread {thread_id}")


async def delete_message(message_id: str) -> None:
    """Remove a single message from the index."""
    if not settings.meilisearch_enabled:
        return

    def _do() -> None:
        client = _new_client()
        client.index(_messages_index_name()).delete_document(message_id)

    await _run_best_effort(_do, f"delete_message {message_id}")


async def _run_best_effort(fn: Any, label: str) -> None:
    try:
        await asyncio.to_thread(fn)
    except Exception as exc:  # pragma: no cover - defensive best-effort path
        logger.warning("MeiliSearch %s failed: %s", label, exc)


# ── Search ──────────────────────────────────────────────────────────────────


async def search(
    q: str,
    *,
    type: str = "all",  # noqa: A002
    space_id: str | None = None,
    author_id: str | None = None,
    after: str | None = None,
    limit: int = 20,
    db: Any = None,
) -> dict:
    """Search threads/messages.

    Uses MeiliSearch when enabled; otherwise (or on any error) falls back to a
    database ``ILIKE`` query when a session is provided.
    """
    if not settings.meilisearch_enabled:
        return await _fallback(q, type, space_id, author_id, after, limit, db)

    try:
        results = await asyncio.to_thread(
            _search_sync, q, type, space_id, author_id, limit
        )
    except Exception as exc:
        logger.warning("MeiliSearch search failed, falling back to db: %s", exc)
        return await _fallback(q, type, space_id, author_id, after, limit, db)

    has_more = len(results) >= limit
    cursor = results[-1]["id"] if results else None
    return {"results": results, "has_more": has_more, "cursor": cursor}


def _search_opts(filters: list[str], limit: int) -> dict:
    opts: dict[str, Any] = {"limit": limit, "sort": ["created_at_ts:desc"]}
    if filters:
        opts["filter"] = " AND ".join(filters)
    return opts


def _search_sync(
    q: str,
    type: str,  # noqa: A002
    space_id: str | None,
    author_id: str | None,
    limit: int,
) -> list[dict]:
    client = _new_client()
    collected: list[dict] = []

    if type in ("all", "thread"):
        filters = []
        if space_id:
            filters.append(f"space_id = {_quote(space_id)}")
        if author_id:
            filters.append(f"author_id = {_quote(author_id)}")
        name = _threads_index_name()
        _ensure_index_settings_sync(client, name, _THREAD_FILTERABLE)
        res = client.index(name).search(q, _search_opts(filters, limit))
        for h in res.get("hits", []):
            collected.append(
                {
                    "type": "thread",
                    "id": h.get("id", ""),
                    "title": h.get("title", ""),
                    "body": h.get("body", ""),
                    "space_id": h.get("space_id", ""),
                    "author_id": h.get("author_id", ""),
                    "created_at": h.get("created_at", ""),
                    "created_at_ts": h.get("created_at_ts", 0),
                }
            )

    if type in ("all", "message"):
        filters = []
        if author_id:
            filters.append(f"author_id = {_quote(author_id)}")
        name = _messages_index_name()
        _ensure_index_settings_sync(client, name, _MESSAGE_FILTERABLE)
        res = client.index(name).search(q, _search_opts(filters, limit))
        for h in res.get("hits", []):
            collected.append(
                {
                    "type": "message",
                    "id": h.get("id", ""),
                    "thread_id": h.get("thread_id", ""),
                    "body": h.get("body", ""),
                    "author_id": h.get("author_id", ""),
                    "created_at": h.get("created_at", ""),
                    "created_at_ts": h.get("created_at_ts", 0),
                }
            )

    collected.sort(key=lambda d: d.get("created_at_ts", 0), reverse=True)
    for d in collected:
        d.pop("created_at_ts", None)
    return collected[:limit]


async def _fallback(
    q: str,
    type: str,  # noqa: A002
    space_id: str | None,
    author_id: str | None,
    after: str | None,
    limit: int,
    db: Any,
) -> dict:
    if db is not None:
        return await _db_search(
            q=q,
            type=type,
            space_id=space_id,
            author_id=author_id,
            after=after,
            limit=limit,
            db=db,
        )
    return {"results": [], "has_more": False, "cursor": None}


async def _db_search(
    q: str,
    *,
    type: str,  # noqa: A002
    space_id: str | None,
    author_id: str | None,
    after: str | None,
    limit: int,
    db: Any,
) -> dict:
    from sqlalchemy import select

    from infra.db.models import MessageORM, ThreadORM

    like_pattern = f"%{q}%"
    results: list[dict] = []

    if type in ("all", "thread"):
        stmt = select(ThreadORM)
        stmt = stmt.where(ThreadORM.title.ilike(like_pattern) | ThreadORM.body.ilike(like_pattern))
        if space_id:
            stmt = stmt.where(ThreadORM.space_id == space_id)
        if author_id:
            stmt = stmt.where(ThreadORM.author_id == author_id)
        if after:
            stmt = stmt.where(ThreadORM.id < after)
        stmt = stmt.order_by(ThreadORM.created_at.desc()).limit(limit)
        r = await db.execute(stmt)
        for t in r.scalars().all():
            results.append({
                "type": "thread",
                "id": t.id,
                "title": t.title,
                "body": t.body,
                "space_id": t.space_id,
                "author_id": t.author_id,
                "created_at": t.created_at,
            })

    if type in ("all", "message"):
        stmt = select(MessageORM)
        stmt = stmt.where(MessageORM.body.ilike(like_pattern))
        if author_id:
            stmt = stmt.where(MessageORM.author_id == author_id)
        if after:
            stmt = stmt.where(MessageORM.id < after)
        stmt = stmt.order_by(MessageORM.created_at.desc()).limit(limit)
        r = await db.execute(stmt)
        for m in r.scalars().all():
            results.append({
                "type": "message",
                "id": m.id,
                "thread_id": m.thread_id,
                "body": m.body,
                "author_id": m.author_id,
                "created_at": m.created_at,
            })

    has_more = len(results) >= limit
    cursor = results[-1]["id"] if results else None
    return {"results": results, "has_more": has_more, "cursor": cursor}
