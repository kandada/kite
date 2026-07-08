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

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import ConflictError
from core.ports.repositories import FollowRepository as FollowRepositoryPort

from ..db.models import FollowORM
from .base import BaseRepository


class FollowRepository(BaseRepository, FollowRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    async def follow(self, follower_id: str, followee_id: str) -> None:
        if follower_id == followee_id:
            raise ConflictError("Cannot follow yourself")
        existing = await self.session.execute(
            select(FollowORM).where(
                FollowORM.follower_id == follower_id,
                FollowORM.followee_id == followee_id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            return
        orm = FollowORM(
            follower_id=follower_id,
            followee_id=followee_id,
        )
        self.session.add(orm)

    async def unfollow(self, follower_id: str, followee_id: str) -> None:
        stmt = select(FollowORM).where(
            FollowORM.follower_id == follower_id,
            FollowORM.followee_id == followee_id,
        )
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            await self.session.delete(orm)

    async def is_following(self, follower_id: str, followee_id: str) -> bool:
        stmt = select(FollowORM).where(
            FollowORM.follower_id == follower_id,
            FollowORM.followee_id == followee_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def list_followers(
        self, user_id: str, *, after: Optional[str] = None, limit: int = 50
    ) -> list[str]:
        stmt = (
            select(FollowORM.follower_id)
            .where(FollowORM.followee_id == user_id)
            .order_by(FollowORM.follower_id.asc())
        )
        if after:
            stmt = stmt.where(FollowORM.follower_id > after)
        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return [row[0] for row in result.all()]

    async def list_following(
        self, user_id: str, *, after: Optional[str] = None, limit: int = 50
    ) -> list[str]:
        stmt = (
            select(FollowORM.followee_id)
            .where(FollowORM.follower_id == user_id)
            .order_by(FollowORM.followee_id.asc())
        )
        if after:
            stmt = stmt.where(FollowORM.followee_id > after)
        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return [row[0] for row in result.all()]
