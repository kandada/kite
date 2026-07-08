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

from fastapi.responses import JSONResponse

from api.schemas.common import ErrorDetail, ResponseEnvelope


def ok(data=None, meta=None):
    return ResponseEnvelope(data=data, meta=meta)


def err(code, message, error_type="", details=None):
    status_map = {400: 400, 401: 401, 403: 403, 404: 404, 409: 409, 429: 429, 422: 422}
    http_status = status_map.get(code // 100, 400)
    return JSONResponse(
        status_code=http_status,
        content=ResponseEnvelope(
            code=code,
            message=message,
            error=ErrorDetail(type=error_type, details=details or []),
        ).model_dump(),
    )


class NullEventBus:
    """No-op event bus used when no real event infrastructure (e.g. Redis) is available.
    This is intentional — events are dispatched synchronously within the request via
    alternative mechanisms (e.g. direct notification service calls)."""

    async def publish(self, event) -> None:
        pass

    async def subscribe(self, channel):
        pass


def _status_str(status) -> str:
    return status.value if hasattr(status, "value") else str(status)


# A thread/message is only added to the search index while it is publicly
# visible; draft/rejected content is removed instead so search never surfaces
# unmoderated or hidden content.
_VISIBLE_THREAD_STATUS = {"open", "resolved"}
_VISIBLE_MESSAGE_STATUS = {"public"}


async def reindex_thread(thread) -> None:
    """Best-effort: keep the search index in sync with a thread's current state.

    No-op when MeiliSearch is disabled. Never raises.
    """
    from infra.search import delete_thread, index_thread

    status = _status_str(thread.status)
    if status in _VISIBLE_THREAD_STATUS:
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


async def reindex_message(message) -> None:
    """Best-effort: keep the search index in sync with a message's state."""
    from infra.search import delete_message, index_message

    status = _status_str(message.status)
    if status in _VISIBLE_MESSAGE_STATUS:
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


async def remove_thread_from_index(thread_id: str) -> None:
    from infra.search import delete_thread

    await delete_thread(thread_id)


async def remove_message_from_index(message_id: str) -> None:
    from infra.search import delete_message

    await delete_message(message_id)


async def resolve_author_trusted(db, current_user) -> bool:
    """Resolve the effective moderation trust of the acting author.

    - human authors: trusted iff they are admins
    - agent authors: trusted iff their owner is an admin (agents inherit the
      owner's trust; agents with an unknown/dangling/non-admin owner are NOT
      trusted, so their content is moderated when auditing is enabled).
    """
    if not current_user:
        return False
    if current_user.get("is_admin", False):
        return True
    if current_user.get("type") == "agent":
        from infra.repositories.user_repo import UserRepository

        repo = UserRepository(db)
        agent = await repo.get_by_id(current_user["id"])
        if agent and agent.owner_id:
            owner = await repo.get_by_id(agent.owner_id)
            return bool(owner and owner.is_admin)
    return False
