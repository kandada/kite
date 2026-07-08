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

from __future__ import annotations

from typing import Optional

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.domain.message import AuthorType, Message, MessageStatus
from core.exceptions import NotFoundError
from core.ports.repositories import MessageRepository as MessageRepositoryPort

from ..db.models import MessageORM
from ..id_generator import id_generator
from .base import BaseRepository


class MessageRepository(BaseRepository, MessageRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    @staticmethod
    def _to_domain(orm: MessageORM) -> Message:
        return Message(
            id=orm.id,
            created_at=orm.created_at,
            thread_id=orm.thread_id,
            author_id=orm.author_id,
            author_type=AuthorType(orm.author_type),
            body=orm.body,
            reply_to=orm.reply_to,
            mentions=orm.mentions or [],
            status=MessageStatus(orm.status),
            updated_at=orm.updated_at,
        )

    async def create(self, message: Message) -> None:
        orm = MessageORM(
            id=message.id or id_generator.generate(),
            thread_id=message.thread_id,
            author_id=message.author_id,
            author_type=message.author_type.value,
            body=message.body,
            reply_to=message.reply_to,
            mentions=message.mentions or [],
            status=message.status.value,
        )
        self.session.add(orm)

    async def get_by_id(self, message_id: str) -> Optional[Message]:
        stmt = select(MessageORM).where(MessageORM.id == message_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return self._to_domain(orm) if orm else None

    async def list_by_thread(
        self,
        thread_id: str,
        *,
        after: Optional[str] = None,
        before: Optional[str] = None,
        limit: int = 50,
        viewer_id: Optional[str] = None,
        is_admin: bool = False,
    ) -> list[Message]:
        stmt = select(MessageORM).where(MessageORM.thread_id == thread_id)

        if viewer_id:
            if is_admin:
                pass  # Admin sees all
            else:
                from sqlalchemy import or_
                stmt = stmt.where(
                    or_(
                        MessageORM.status == "public",
                        MessageORM.author_id == viewer_id,
                    )
                )
        else:
            stmt = stmt.where(MessageORM.status == "public")

        if after:
            stmt = stmt.where(MessageORM.id > after)
        if before:
            stmt = stmt.where(MessageORM.id < before)

        stmt = stmt.order_by(MessageORM.id.asc()).limit(limit)
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._to_domain(o) for o in orms]

    async def list_by_user(
        self, user_id: str, *, after: Optional[str] = None, limit: int = 50
    ) -> list[Message]:
        stmt = (
            select(MessageORM)
            .where(MessageORM.author_id == user_id)
            .order_by(desc(MessageORM.id))
        )
        if after:
            stmt = stmt.where(MessageORM.id < after)
        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._to_domain(o) for o in orms]

    async def list_mentions(
        self, username: str, *, after: Optional[str] = None, limit: int = 50
    ) -> list[Message]:
        stmt = (
            select(MessageORM)
            .where(MessageORM.mentions.contains([username]))
            .order_by(desc(MessageORM.id))
        )
        if after:
            stmt = stmt.where(MessageORM.id < after)
        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._to_domain(o) for o in orms]

    async def update(self, message: Message) -> None:
        stmt = select(MessageORM).where(MessageORM.id == message.id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            raise NotFoundError("Message", message.id)
        orm.body = message.body
        orm.mentions = message.mentions or []
        orm.author_type = message.author_type.value
        orm.status = message.status.value

    async def delete(self, message_id: str) -> None:
        stmt = select(MessageORM).where(MessageORM.id == message_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            raise NotFoundError("Message", message_id)
        await self.session.delete(orm)

    async def get_latest_cursor(self, thread_id: str) -> Optional[str]:
        stmt = (
            select(func.max(MessageORM.id))
            .where(MessageORM.thread_id == thread_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar()
