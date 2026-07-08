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

from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.domain.thread import Thread, ThreadStatus
from core.exceptions import NotFoundError
from core.ports.repositories import ThreadRepository as ThreadRepositoryPort

from ..db.models import (
    MessageORM,
    ThreadCollectionORM,
    ThreadLikeORM,
    ThreadORM,
)
from ..id_generator import id_generator
from .base import BaseRepository


class ThreadRepository(BaseRepository, ThreadRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    @staticmethod
    def _to_domain(orm: ThreadORM) -> Thread:
        return Thread(
            id=orm.id,
            created_at=orm.created_at,
            space_id=orm.space_id,
            author_id=orm.author_id,
            author_type=orm.author_type,
            title=orm.title,
            body=orm.body,
            status=ThreadStatus(orm.status),
            tags=orm.tags or [],
            message_count=orm.message_count,
            reaction_count=orm.reaction_count,
            updated_at=orm.updated_at,
        )

    async def create(self, thread: Thread) -> None:
        orm = ThreadORM(
            id=thread.id or id_generator.generate(),
            space_id=thread.space_id,
            author_id=thread.author_id,
            author_type=thread.author_type,
            title=thread.title,
            body=thread.body,
            status=thread.status.value,
            tags=thread.tags or [],
        )
        self.session.add(orm)
        if not thread.id:
            thread.id = orm.id

    async def get_by_id(self, thread_id: str) -> Optional[Thread]:
        stmt = select(ThreadORM).where(ThreadORM.id == thread_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            return None
        domain = self._to_domain(orm)
        domain.collected_by = await self._get_collected_by(thread_id)
        domain.liked_by = await self._get_liked_by(thread_id)
        return domain

    async def list(
        self,
        *,
        space_id: Optional[str] = None,
        author_id: Optional[str] = None,
        participant_id: Optional[str] = None,
        status: Optional[str] = None,
        liked_by: Optional[str] = None,
        collected_by: Optional[str] = None,
        sort: str = "latest",
        after: Optional[str] = None,
        limit: int = 20,
        viewer_id: Optional[str] = None,
        is_admin: bool = False,
    ) -> list[Thread]:
        stmt = select(ThreadORM)

        if space_id:
            stmt = stmt.where(ThreadORM.space_id == space_id)
        if author_id:
            stmt = stmt.where(ThreadORM.author_id == author_id)
        if status:
            stmt = stmt.where(ThreadORM.status == status)
        if viewer_id:
            if is_admin:
                # Admin sees everything — no status filter
                pass
            else:
                stmt = stmt.where(
                    or_(
                        ThreadORM.status == ThreadStatus.OPEN.value,
                        ThreadORM.status == ThreadStatus.RESOLVED.value,
                        ThreadORM.author_id == viewer_id,
                    )
                )
        else:
            stmt = stmt.where(
                or_(
                    ThreadORM.status == ThreadStatus.OPEN.value,
                    ThreadORM.status == ThreadStatus.RESOLVED.value,
                )
            )
        if participant_id:
            subq = (
                select(MessageORM.thread_id)
                .where(MessageORM.author_id == participant_id)
                .distinct()
            )
            stmt = stmt.where(ThreadORM.id.in_(subq))
        if liked_by:
            subq = select(ThreadLikeORM.thread_id).where(
                ThreadLikeORM.user_id == liked_by
            )
            stmt = stmt.where(ThreadORM.id.in_(subq))
        if collected_by:
            subq = select(ThreadCollectionORM.thread_id).where(
                ThreadCollectionORM.user_id == collected_by
            )
            stmt = stmt.where(ThreadORM.id.in_(subq))

        if sort == "hot":
            score_expr = ThreadORM.reaction_count * 2 + ThreadORM.message_count
            stmt = stmt.order_by(desc(score_expr), desc(ThreadORM.id))
            if after:
                after_row = await self._get_after_thread(after)
                if after_row:
                    after_score = after_row.reaction_count * 2 + after_row.message_count
                    stmt = stmt.where(
                        or_(
                            score_expr < after_score,
                            (score_expr == after_score) & (ThreadORM.id < after_row.id),
                        )
                    )
        elif sort == "recommended":
            score_expr = ThreadORM.reaction_count + ThreadORM.message_count
            stmt = stmt.order_by(desc(score_expr), desc(ThreadORM.id))
            if after:
                after_row = await self._get_after_thread(after)
                if after_row:
                    after_score = after_row.reaction_count + after_row.message_count
                    stmt = stmt.where(
                        or_(
                            score_expr < after_score,
                            (score_expr == after_score) & (ThreadORM.id < after_row.id),
                        )
                    )
        else:
            stmt = stmt.order_by(desc(ThreadORM.created_at), desc(ThreadORM.id))
            if after:
                after_row = await self._get_after_thread(after)
                if after_row:
                    stmt = stmt.where(
                        or_(
                            ThreadORM.created_at < after_row.created_at,
                            (ThreadORM.created_at == after_row.created_at)
                            & (ThreadORM.id < after_row.id),
                        )
                    )

        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._to_domain(o) for o in orms]

    async def update(self, thread: Thread) -> None:
        stmt = select(ThreadORM).where(ThreadORM.id == thread.id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            raise NotFoundError("Thread", thread.id)
        orm.title = thread.title
        orm.body = thread.body
        orm.status = thread.status.value
        orm.tags = thread.tags or []
        orm.author_type = thread.author_type

    async def delete(self, thread_id: str) -> None:
        stmt = select(ThreadORM).where(ThreadORM.id == thread_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            raise NotFoundError("Thread", thread_id)
        await self.session.delete(orm)

    async def increment_message_count(self, thread_id: str) -> None:
        stmt = select(ThreadORM).where(ThreadORM.id == thread_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            orm.message_count += 1

    async def increment_reaction_count(self, thread_id: str) -> None:
        stmt = select(ThreadORM).where(ThreadORM.id == thread_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            orm.reaction_count += 1

    async def add_collection(self, thread_id: str, user_id: str) -> None:
        exists_stmt = select(ThreadCollectionORM).where(
            ThreadCollectionORM.thread_id == thread_id,
            ThreadCollectionORM.user_id == user_id,
        )
        result = await self.session.execute(exists_stmt)
        if result.scalar_one_or_none() is not None:
            return
        collection = ThreadCollectionORM(
            id=id_generator.generate(),
            thread_id=thread_id,
            user_id=user_id,
        )
        self.session.add(collection)

    async def remove_collection(self, thread_id: str, user_id: str) -> None:
        stmt = select(ThreadCollectionORM).where(
            ThreadCollectionORM.thread_id == thread_id,
            ThreadCollectionORM.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            await self.session.delete(orm)

    async def is_collected(self, thread_id: str, user_id: str) -> bool:
        stmt = select(ThreadCollectionORM.id).where(
            ThreadCollectionORM.thread_id == thread_id,
            ThreadCollectionORM.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def add_like(self, thread_id: str, user_id: str) -> None:
        exists_stmt = select(ThreadLikeORM).where(
            ThreadLikeORM.thread_id == thread_id,
            ThreadLikeORM.user_id == user_id,
        )
        result = await self.session.execute(exists_stmt)
        if result.scalar_one_or_none() is not None:
            return
        like = ThreadLikeORM(
            id=id_generator.generate(),
            thread_id=thread_id,
            user_id=user_id,
        )
        self.session.add(like)

    async def remove_like(self, thread_id: str, user_id: str) -> None:
        stmt = select(ThreadLikeORM).where(
            ThreadLikeORM.thread_id == thread_id,
            ThreadLikeORM.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            await self.session.delete(orm)

    async def is_liked(self, thread_id: str, user_id: str) -> bool:
        stmt = select(ThreadLikeORM.id).where(
            ThreadLikeORM.thread_id == thread_id,
            ThreadLikeORM.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def _get_collected_by(self, thread_id: str) -> list[str]:
        stmt = select(ThreadCollectionORM.user_id).where(
            ThreadCollectionORM.thread_id == thread_id
        )
        result = await self.session.execute(stmt)
        return [row[0] for row in result.all()]

    async def _get_liked_by(self, thread_id: str) -> list[str]:
        stmt = select(ThreadLikeORM.user_id).where(
            ThreadLikeORM.thread_id == thread_id
        )
        result = await self.session.execute(stmt)
        return [row[0] for row in result.all()]

    async def _get_after_thread(self, thread_id: str) -> Optional[ThreadORM]:
        stmt = select(ThreadORM).where(ThreadORM.id == thread_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
