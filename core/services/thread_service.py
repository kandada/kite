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

from core.domain import Thread, ThreadStatus
from core.events import DomainEvent, DomainEventType
from core.exceptions import ForbiddenError, NotFoundError, ValidationError
from core.ports.event_bus import EventBus
from core.ports.repositories import SpaceRepository, ThreadRepository

from .base import BaseService, content_needs_review, edit_allowed


class ThreadService(BaseService):
    def __init__(
        self,
        id_generator,
        thread_repo: ThreadRepository,
        space_repo: SpaceRepository,
        event_bus: EventBus,
    ) -> None:
        super().__init__(id_generator)
        self.thread_repo = thread_repo
        self.space_repo = space_repo
        self.event_bus = event_bus

    async def create_thread(
        self,
        space_id: str,
        author_id: str,
        author_type: str,
        title: str,
        body: str,
        tags: list[str] | None = None,
        author_trusted: bool = False,
    ) -> Thread:
        space = await self.space_repo.get_by_id(space_id)
        if space is None:
            raise NotFoundError("Space", space_id)

        thread_status = ThreadStatus.OPEN
        if content_needs_review(trusted=author_trusted):
            thread_status = ThreadStatus.DRAFT

        thread = Thread(
            id=self.id_generator.generate("thd_"),
            space_id=space_id,
            author_id=author_id,
            author_type=author_type,
            title=title,
            body=body,
            status=thread_status,
            tags=tags or [],
        )
        await self.thread_repo.create(thread)
        await self.space_repo.increment_thread_count(space_id)
        await self.event_bus.publish(
            DomainEvent(
                type=DomainEventType.THREAD_CREATED,
                payload={"thread_id": thread.id, "space_id": space_id, "author_id": author_id},
            )
        )
        return thread

    async def get_thread(self, thread_id: str) -> Thread:
        thread = await self.thread_repo.get_by_id(thread_id)
        if thread is None:
            raise NotFoundError("Thread", thread_id)
        return thread

    async def list_threads(
        self,
        space_id: str | None = None,
        author_id: str | None = None,
        participant_id: str | None = None,
        status: str | None = None,
        liked_by: str | None = None,
        collected_by: str | None = None,
        sort: str = "latest",
        after: str | None = None,
        limit: int = 20,
        viewer_id: str | None = None,
        is_admin: bool = False,
    ):
        return await self.thread_repo.list(
            space_id=space_id,
            author_id=author_id,
            participant_id=participant_id,
            status=status,
            liked_by=liked_by,
            collected_by=collected_by,
            sort=sort,
            after=after,
            limit=limit,
            viewer_id=viewer_id,
            is_admin=is_admin,
        )

    async def audit_thread(
        self, thread_id: str, action: str
    ) -> Thread:
        thread = await self.get_thread(thread_id)
        if thread.status == ThreadStatus.DRAFT:
            if action == "approve":
                thread.status = ThreadStatus.OPEN
            elif action == "reject":
                thread.status = ThreadStatus.REJECTED
            else:
                raise ValueError("action must be 'approve' or 'reject'")
            await self.thread_repo.update(thread)
            await self.event_bus.publish(
                DomainEvent(
                    type=DomainEventType.CONTENT_AUDITED,
                    payload={
                        "resource": "thread",
                        "resource_id": thread.id,
                        "action": action,
                        "author_id": thread.author_id,
                    },
                )
            )
        return thread

    async def update_thread(
        self, thread_id: str, user_id: str, title: str | None = None, body: str | None = None,
        author_trusted: bool = False,
    ) -> Thread:
        thread = await self.get_thread(thread_id)
        if thread.author_id != user_id:
            raise ForbiddenError("Only the author can update this thread")
        if not edit_allowed(trusted=author_trusted):
            raise ForbiddenError("Editing threads is not allowed")

        if title is not None:
            thread.title = title
        if body is not None:
            thread.body = body
        await self.thread_repo.update(thread)
        return thread

    async def resolve_thread(self, thread_id: str, user_id: str) -> Thread:
        thread = await self.get_thread(thread_id)
        if thread.author_id != user_id:
            raise ForbiddenError("Only the author can resolve this thread")
        if thread.status not in (ThreadStatus.OPEN, ThreadStatus.DRAFT):
            raise ValidationError("Thread is not open or draft")

        thread.status = ThreadStatus.RESOLVED
        await self.thread_repo.update(thread)
        await self.event_bus.publish(
            DomainEvent(
                type=DomainEventType.THREAD_RESOLVED,
                payload={"thread_id": thread.id},
            )
        )
        return thread

    async def reopen_thread(self, thread_id: str, user_id: str) -> Thread:
        thread = await self.get_thread(thread_id)
        if thread.author_id != user_id:
            raise ForbiddenError("Only the author can reopen this thread")
        if thread.status != ThreadStatus.RESOLVED:
            raise ValidationError("Thread is not resolved")

        thread.status = ThreadStatus.OPEN
        await self.thread_repo.update(thread)
        return thread

    async def delete_thread(self, thread_id: str, user_id: str, is_admin: bool = False) -> Thread:
        thread = await self.get_thread(thread_id)
        if thread.author_id != user_id and not is_admin:
            raise ForbiddenError("Only the author or admin can delete this thread")

        await self.thread_repo.delete(thread_id)
        return thread

    async def get_participants(self, thread_id: str) -> list[dict]:
        thread = await self.get_thread(thread_id)
        participants = [{"id": thread.author_id, "type": "author"}]
        return participants

    async def collect_thread(self, thread_id: str, user_id: str) -> bool:
        await self.get_thread(thread_id)
        await self.thread_repo.add_collection(thread_id, user_id)
        return True

    async def uncollect_thread(self, thread_id: str, user_id: str) -> bool:
        await self.get_thread(thread_id)
        await self.thread_repo.remove_collection(thread_id, user_id)
        return True

    async def like_thread(self, thread_id: str, user_id: str) -> bool:
        await self.get_thread(thread_id)
        await self.thread_repo.add_like(thread_id, user_id)
        return True

    async def unlike_thread(self, thread_id: str, user_id: str) -> bool:
        await self.get_thread(thread_id)
        await self.thread_repo.remove_like(thread_id, user_id)
        return True
