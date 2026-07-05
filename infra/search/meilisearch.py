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

from config import settings


async def search(
    q: str,
    *,
    type: str = "all",  # noqa: A002
    space_id: str | None = None,
    author_id: str | None = None,
    after: str | None = None,
    limit: int = 20,
    db=None,
) -> dict:
    """Search using MeiliSearch. Falls back to DB-based ILIKE search if not configured."""
    if not settings.meilisearch_url or settings.meilisearch_url == "http://localhost:7700":
        if db is not None:
            return await _db_search(
                q=q, type=type, space_id=space_id, author_id=author_id,
                after=after, limit=limit, db=db,
            )
        return {"results": [], "has_more": False, "cursor": None}

    try:
        import meilisearch
        client = meilisearch.Client(settings.meilisearch_url, settings.meilisearch_api_key)
        index_name = "threads" if type == "thread" else "messages" if type == "message" else "kite"
        try:
            index = client.get_index(index_name)
        except Exception:
            if db is not None:
                return await _db_search(
                    q=q, type=type, space_id=space_id, author_id=author_id,
                    after=after, limit=limit, db=db,
                )
            return {"results": [], "has_more": False, "cursor": None}
        result = index.search(q, {"limit": limit})
        hits = result.get("hits", [])
        results = []
        for h in hits:
            results.append({
                "type": h.get("type", type),
                "id": h.get("id", ""),
                "title": h.get("title", ""),
                "body": h.get("body", ""),
                "space_id": h.get("space_id", ""),
                "author_id": h.get("author_id", ""),
                "thread_id": h.get("thread_id", ""),
                "created_at": h.get("created_at", ""),
            })
        has_more = len(results) >= limit
        cursor = results[-1]["id"] if results else None
        return {"results": results, "has_more": has_more, "cursor": cursor}
    except Exception:
        if db is not None:
            return await _db_search(
                q=q, type=type, space_id=space_id, author_id=author_id,
                after=after, limit=limit, db=db,
            )
        return {"results": [], "has_more": False, "cursor": None}


async def _db_search(
    q: str,
    *,
    type: str,
    space_id: str | None,
    author_id: str | None,
    after: str | None,
    limit: int,
    db,
) -> dict:
    from sqlalchemy import select
    from infra.db.models import ThreadORM, MessageORM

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


async def index_thread(thread_id: str, title: str, body: str, space_id: str) -> None:
    pass


async def index_message(message_id: str, thread_id: str, body: str) -> None:
    pass


async def delete_thread(thread_id: str) -> None:
    pass


async def delete_message(message_id: str) -> None:
    pass
