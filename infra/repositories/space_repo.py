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

from core.domain.space import Space
from core.exceptions import NotFoundError
from core.ports.repositories import SpaceRepository as SpaceRepositoryPort

from ..db.models import SpaceORM
from ..id_generator import id_generator
from .base import BaseRepository


class SpaceRepository(BaseRepository, SpaceRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    @staticmethod
    def _to_domain(orm: SpaceORM) -> Space:
        return Space(
            id=orm.id,
            created_at=orm.created_at,
            name=orm.name,
            slug=orm.slug,
            description=orm.description,
            thread_count=orm.thread_count,
        )

    async def create(self, space: Space) -> None:
        orm = SpaceORM(
            id=space.id or id_generator.generate(),
            name=space.name,
            slug=space.slug,
            description=space.description,
            thread_count=space.thread_count,
        )
        self.session.add(orm)
        if not space.id:
            space.id = orm.id

    async def get_by_id(self, space_id: str) -> Optional[Space]:
        stmt = select(SpaceORM).where(SpaceORM.id == space_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return self._to_domain(orm) if orm else None

    async def get_by_slug(self, slug: str) -> Optional[Space]:
        stmt = select(SpaceORM).where(SpaceORM.slug == slug)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return self._to_domain(orm) if orm else None

    async def list(self, *, limit: int = 50, offset: int = 0) -> list[Space]:
        stmt = select(SpaceORM).order_by(SpaceORM.name.asc())
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._to_domain(o) for o in orms]

    async def update(self, space: Space) -> None:
        stmt = select(SpaceORM).where(SpaceORM.id == space.id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            raise NotFoundError("Space", space.id)
        orm.name = space.name
        orm.slug = space.slug
        orm.description = space.description

    async def delete(self, space_id: str) -> None:
        stmt = select(SpaceORM).where(SpaceORM.id == space_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            raise NotFoundError("Space", space_id)
        await self.session.delete(orm)

    async def increment_thread_count(self, space_id: str) -> None:
        stmt = select(SpaceORM).where(SpaceORM.id == space_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            orm.thread_count += 1
