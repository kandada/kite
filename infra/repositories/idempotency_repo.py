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

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.ports.repositories import (
    IdempotencyRepository as IdempotencyRepositoryPort,
)

from ..db.models import IdempotencyORM
from .base import BaseRepository


class IdempotencyRepository(BaseRepository, IdempotencyRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    async def get(self, key: str) -> Optional[dict]:
        stmt = select(IdempotencyORM).where(IdempotencyORM.key == key)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            return None
        return orm.response

    async def set(self, key: str, response: dict, ttl_days: int = 7) -> None:
        stmt = select(IdempotencyORM).where(IdempotencyORM.key == key)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            orm.response = response
            orm.created_at = datetime.now(timezone.utc).isoformat()
        else:
            orm = IdempotencyORM(
                key=key,
                response=response,
                created_at=datetime.now(timezone.utc).isoformat(),
            )
            self.session.add(orm)
