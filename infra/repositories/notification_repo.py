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

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.domain.notification import EventType, Notification
from core.ports.repositories import (
    NotificationRepository as NotificationRepositoryPort,
)

from ..db.models import NotificationORM
from ..id_generator import id_generator
from .base import BaseRepository


class NotificationRepository(BaseRepository, NotificationRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    @staticmethod
    def _to_domain(orm: NotificationORM) -> Notification:
        return Notification(
            id=orm.id,
            created_at=orm.created_at,
            user_id=orm.user_id,
            type=EventType(orm.type),
            payload=orm.payload or {},
            is_read=orm.is_read,
        )

    async def create(self, notification: Notification) -> None:
        orm = NotificationORM(
            id=notification.id or id_generator.generate(),
            user_id=notification.user_id,
            type=notification.type.value,
            payload=notification.payload or {},
            is_read=notification.is_read,
        )
        self.session.add(orm)
        if not notification.id:
            notification.id = orm.id

    async def list_by_user(
        self, user_id: str, *, after: Optional[str] = None, limit: int = 50
    ) -> list[Notification]:
        stmt = (
            select(NotificationORM)
            .where(NotificationORM.user_id == user_id)
            .order_by(NotificationORM.id.desc())
        )
        if after:
            stmt = stmt.where(NotificationORM.id < after)
        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._to_domain(o) for o in orms]

    async def mark_read(self, notification_id: str) -> None:
        stmt = select(NotificationORM).where(NotificationORM.id == notification_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            orm.is_read = True

    async def unread_count(self, user_id: str) -> int:
        stmt = (
            select(func.count(NotificationORM.id))
            .where(NotificationORM.user_id == user_id)
            .where(NotificationORM.is_read.is_(False))
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0
