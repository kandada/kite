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

import re

from core.domain import AuthorType, Message, MessageStatus
from core.events import DomainEvent, DomainEventType
from core.exceptions import ForbiddenError, NotFoundError
from core.ports.event_bus import EventBus
from core.ports.repositories import MessageRepository, ThreadRepository

from .base import BaseService, content_needs_review, edit_allowed

_MENTION_RE = re.compile(r"@(\w+)")


class MessageService(BaseService):
    def __init__(
        self,
        id_generator,
        thread_repo: ThreadRepository,
        message_repo: MessageRepository,
        event_bus: EventBus,
        user_repo=None,
    ) -> None:
        super().__init__(id_generator)
        self.thread_repo = thread_repo
        self.message_repo = message_repo
        self.event_bus = event_bus
        self.user_repo = user_repo

    def parse_mentions(self, body: str) -> list[str]:
        return _MENTION_RE.findall(body)

    async def post_message(
        self,
        thread_id: str,
        author_id: str,
        author_type: str,
        body: str,
        reply_to: str | None = None,
        author_trusted: bool = False,
    ) -> Message:
        thread = await self.thread_repo.get_by_id(thread_id)
        if thread is None:
            raise NotFoundError("Thread", thread_id)

        if reply_to:
            parent = await self.message_repo.get_by_id(reply_to)
            if parent is None or parent.thread_id != thread_id:
                raise NotFoundError("Message", reply_to)

        mentions = self.parse_mentions(body)

        msg_status = MessageStatus.PUBLIC
        if content_needs_review(trusted=author_trusted):
            msg_status = MessageStatus.DRAFT

        message = Message(
            id=self.id_generator.generate("m_"),
            thread_id=thread_id,
            author_id=author_id,
            author_type=AuthorType(author_type),
            body=body,
            reply_to=reply_to,
            mentions=mentions,
            status=msg_status,
        )

        await self.message_repo.create(message)
        await self.thread_repo.increment_message_count(thread_id)

        await self.event_bus.publish(
            DomainEvent(
                type=DomainEventType.MESSAGE_POSTED,
                payload={
                    "message_id": message.id,
                    "thread_id": thread_id,
                    "author_id": author_id,
                    "mentions": mentions,
                },
            )
        )

        for mentioned_username in mentions:
            await self.event_bus.publish(
                DomainEvent(
                    type=DomainEventType.USER_MENTIONED,
                    payload={
                        "message_id": message.id,
                        "thread_id": thread_id,
                        "author_id": author_id,
                        "mentioned_username": mentioned_username,
                    },
                )
            )

        return message

    async def get_message(self, message_id: str) -> Message:
        message = await self.message_repo.get_by_id(message_id)
        if message is None:
            raise NotFoundError("Message", message_id)
        return message

    async def list_messages(
        self,
        thread_id: str,
        after: str | None = None,
        before: str | None = None,
        limit: int = 50,
        viewer_id: str | None = None,
        is_admin: bool = False,
    ):
        return await self.message_repo.list_by_thread(
            thread_id, after=after, before=before, limit=limit,
            viewer_id=viewer_id, is_admin=is_admin,
        )

    async def audit_message(
        self, message_id: str, action: str
    ) -> Message:
        message = await self.get_message(message_id)
        if message.status == MessageStatus.DRAFT:
            if action == "approve":
                message.status = MessageStatus.PUBLIC
            elif action == "reject":
                message.status = MessageStatus.REJECTED
            else:
                raise ValueError("action must be 'approve' or 'reject'")
            await self.message_repo.update(message)
            await self.event_bus.publish(
                DomainEvent(
                    type=DomainEventType.CONTENT_AUDITED,
                    payload={
                        "resource": "message",
                        "resource_id": message.id,
                        "action": action,
                        "author_id": message.author_id,
                    },
                )
            )
        return message

    async def update_message(
        self, message_id: str, user_id: str, body: str, author_trusted: bool = False
    ) -> Message:
        message = await self.get_message(message_id)
        if message.author_id != user_id:
            raise ForbiddenError("Only the author can update this message")
        if not edit_allowed(trusted=author_trusted):
            raise ForbiddenError("Editing messages is not allowed")

        message.body = body
        message.mentions = self.parse_mentions(body)
        await self.message_repo.update(message)
        return message

    async def delete_message(self, message_id: str, user_id: str, is_admin: bool = False) -> bool:
        message = await self.get_message(message_id)
        if message.author_id != user_id and not is_admin:
            raise ForbiddenError("Only the author or admin can delete this message")

        await self.message_repo.delete(message_id)
        return True

    async def list_user_messages(
        self, user_id: str, after: str | None = None, limit: int = 50
    ):
        return await self.message_repo.list_by_user(user_id, after=after, limit=limit)

    async def list_user_mentions(
        self, user_id: str, after: str | None = None, limit: int = 50
    ):
        username = user_id
        if self.user_repo is not None:
            user = await self.user_repo.get_by_id(user_id)
            if user:
                username = user.name
        return await self.message_repo.list_mentions(username, after=after, limit=limit)

    async def batch_get_messages(
        self, threads_data: list[dict], viewer_id: str | None = None
    ) -> dict[str, list]:
        result: dict[str, list] = {}
        for item in threads_data:
            thread_id = item["thread_id"]
            after = item.get("after")
            limit = item.get("limit", 50)
            msgs = await self.message_repo.list_by_thread(
                thread_id, after=after, limit=limit, viewer_id=viewer_id,
            )
            result[thread_id] = msgs
        return result
