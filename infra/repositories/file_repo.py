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

from core.domain.file import FileAttachment
from core.ports.file_repo import FileRepository as FileRepositoryPort

from ..db.models import FileORM
from ..id_generator import id_generator
from .base import BaseRepository


class FileRepository(BaseRepository, FileRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    @staticmethod
    def _to_domain(orm: FileORM) -> FileAttachment:
        return FileAttachment(
            id=orm.id,
            created_at=orm.created_at,
            message_id=orm.message_id,
            original_name=orm.original_name,
            storage_name=orm.storage_name,
            content_type=orm.content_type,
            size=orm.size,
            storage_path=orm.storage_path,
        )

    async def create(self, file: FileAttachment) -> None:
        orm = FileORM(
            id=file.id or id_generator.generate(),
            message_id=file.message_id,
            original_name=file.original_name,
            storage_name=file.storage_name,
            content_type=file.content_type,
            size=file.size,
            storage_path=file.storage_path,
        )
        self.session.add(orm)
        if not file.id:
            file.id = orm.id

    async def get_by_id(self, file_id: str) -> Optional[FileAttachment]:
        stmt = select(FileORM).where(FileORM.id == file_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return self._to_domain(orm) if orm else None

    async def list_by_message(
        self, message_id: str, *, after: Optional[str] = None, limit: int = 50
    ) -> list[FileAttachment]:
        stmt = (
            select(FileORM)
            .where(FileORM.message_id == message_id)
            .order_by(FileORM.created_at.asc())
        )
        if after:
            after_stmt = select(FileORM.created_at).where(FileORM.id == after)
            after_result = await self.session.execute(after_stmt)
            after_ts = after_result.scalar_one_or_none()
            if after_ts is not None:
                stmt = stmt.where(FileORM.created_at > after_ts)
        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._to_domain(o) for o in orms]
