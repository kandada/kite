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

async def sync_search_index(resource_type: str, resource_id: str) -> None:
    """Re-index (or drop) a thread/message in the search backend from the DB.

    Best-effort and safe to call repeatedly. No-op when MeiliSearch is disabled.
    ``resource_type`` is one of ``"thread"`` / ``"message"``.
    """
    from config import settings

    if not settings.meilisearch_enabled:
        return

    from infra.db.session import get_session
    from infra.search import (
        delete_message,
        delete_thread,
        index_message,
        index_thread,
    )

    async for db in get_session():
        if resource_type == "thread":
            from infra.repositories.thread_repo import ThreadRepository

            thread = await ThreadRepository(db).get_by_id(resource_id)
            if thread is None:
                await delete_thread(resource_id)
                return
            status = thread.status.value if hasattr(thread.status, "value") else thread.status
            if status in ("open", "resolved"):
                await index_thread(
                    thread.id,
                    thread.title,
                    thread.body,
                    thread.space_id,
                    author_id=thread.author_id,
                    status=status,
                    created_at=thread.created_at,
                )
            else:
                await delete_thread(thread.id)
        elif resource_type == "message":
            from infra.repositories.message_repo import MessageRepository

            message = await MessageRepository(db).get_by_id(resource_id)
            if message is None:
                await delete_message(resource_id)
                return
            status = message.status.value if hasattr(message.status, "value") else message.status
            if status == "public":
                await index_message(
                    message.id,
                    message.thread_id,
                    message.body,
                    author_id=message.author_id,
                    status=status,
                    created_at=message.created_at,
                )
            else:
                await delete_message(message.id)
        return
