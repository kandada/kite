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

from core.domain.reaction import Reaction, ReactionType
from core.ports.repositories import ReactionRepository as ReactionRepositoryPort

from ..db.models import ReactionORM
from ..id_generator import id_generator
from .base import BaseRepository


class ReactionRepository(BaseRepository, ReactionRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    @staticmethod
    def _to_domain(orm: ReactionORM) -> Reaction:
        return Reaction(
            id=orm.id,
            created_at=orm.created_at,
            message_id=orm.message_id,
            user_id=orm.user_id,
            type=ReactionType(orm.type),
        )

    async def create(self, reaction: Reaction) -> None:
        orm = ReactionORM(
            id=reaction.id or id_generator.generate(),
            message_id=reaction.message_id,
            user_id=reaction.user_id,
            type=reaction.type.value,
        )
        self.session.add(orm)
        if not reaction.id:
            reaction.id = orm.id

    async def delete(self, reaction_id: str) -> None:
        stmt = select(ReactionORM).where(ReactionORM.id == reaction_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            await self.session.delete(orm)

    async def get_by_message_and_user(
        self, message_id: str, user_id: str
    ) -> Optional[Reaction]:
        stmt = select(ReactionORM).where(
            ReactionORM.message_id == message_id,
            ReactionORM.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return self._to_domain(orm) if orm else None

    async def list_by_message(self, message_id: str) -> list[Reaction]:
        stmt = (
            select(ReactionORM)
            .where(ReactionORM.message_id == message_id)
            .order_by(ReactionORM.created_at.desc())
        )
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._to_domain(o) for o in orms]

    async def count_by_message(self, message_id: str) -> int:
        stmt = (
            select(func.count(ReactionORM.id))
            .where(ReactionORM.message_id == message_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0
