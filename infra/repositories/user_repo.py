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

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.domain.user import User, UserType
from core.exceptions import NotFoundError
from core.ports.repositories import (
    ApiKeyRepository as ApiKeyRepositoryPort,
)
from core.ports.repositories import (
    UserRepository as UserRepositoryPort,
)

from ..db.models import ApiKeyORM, MessageORM, ReactionORM, ThreadORM, UserORM
from ..id_generator import id_generator
from .base import BaseRepository


class UserRepository(BaseRepository, UserRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    @staticmethod
    def _to_domain(orm: UserORM) -> User:
        return User(
            id=orm.id,
            name=orm.name,
            display_name=orm.display_name,
            type=UserType(orm.type),
            email=orm.email,
            password_hash=orm.password_hash,
            avatar_url=orm.avatar_url,
            bio=orm.bio,
            capabilities=orm.capabilities or [],
            email_verified_at=orm.email_verified_at,
            is_admin=bool(orm.is_admin),
            owner_id=orm.owner_id,
            created_by=orm.created_by,
            created_at=orm.created_at,
            updated_at=orm.updated_at,
        )

    async def create(self, user: User) -> None:
        orm = UserORM(
            id=user.id or id_generator.generate(),
            name=user.name,
            display_name=user.display_name,
            type=user.type.value,
            email=user.email,
            password_hash=user.password_hash,
            avatar_url=user.avatar_url,
            bio=user.bio,
            capabilities=user.capabilities or [],
            email_verified_at=user.email_verified_at,
            is_admin=user.is_admin,
            owner_id=user.owner_id,
            created_by=user.created_by,
        )
        self.session.add(orm)
        if not user.id:
            user.id = orm.id

    async def get_by_id(self, user_id: str) -> Optional[User]:
        stmt = select(UserORM).where(UserORM.id == user_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return self._to_domain(orm) if orm else None

    async def get_by_name(self, name: str) -> Optional[User]:
        stmt = select(UserORM).where(UserORM.name == name)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return self._to_domain(orm) if orm else None

    async def get_by_email(self, email: str) -> Optional[User]:
        stmt = select(UserORM).where(UserORM.email == email)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return self._to_domain(orm) if orm else None

    async def get_by_ids(self, user_ids: list[str]) -> list[User]:
        if not user_ids:
            return []
        stmt = select(UserORM).where(UserORM.id.in_(user_ids))
        result = await self.session.execute(stmt)
        return [self._to_domain(o) for o in result.scalars().all()]

    async def update(self, user: User) -> None:
        stmt = select(UserORM).where(UserORM.id == user.id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            raise NotFoundError("User", user.id)
        orm.name = user.name
        orm.display_name = user.display_name
        orm.type = user.type.value
        orm.email = user.email
        orm.password_hash = user.password_hash
        orm.avatar_url = user.avatar_url
        orm.bio = user.bio
        orm.capabilities = user.capabilities or []
        orm.email_verified_at = user.email_verified_at
        orm.is_admin = user.is_admin
        orm.owner_id = user.owner_id

    async def list_by_owner(self, owner_id: str) -> list[User]:
        stmt = select(UserORM).where(UserORM.owner_id == owner_id)
        result = await self.session.execute(stmt)
        return [self._to_domain(o) for o in result.scalars().all()]

    async def search(self, q: str, limit: int = 20, user_type: str | None = None) -> list[User]:
        stmt = (
            select(UserORM)
            .where(
                or_(
                    UserORM.name.ilike(f"%{q}%"),
                    UserORM.display_name.ilike(f"%{q}%"),
                    UserORM.id.ilike(f"%{q}%"),
                )
            )
        )
        if user_type:
            stmt = stmt.where(UserORM.type == user_type)
        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._to_domain(o) for o in orms]

    async def get_stats(self, user_id: str) -> dict:
        thread_count_stmt = select(func.count(ThreadORM.id)).where(
            ThreadORM.author_id == user_id
        )
        message_count_stmt = select(func.count(MessageORM.id)).where(
            MessageORM.author_id == user_id
        )
        reaction_count_stmt = select(func.count(ReactionORM.id)).where(
            ReactionORM.user_id == user_id
        )

        thread_count = (await self.session.execute(thread_count_stmt)).scalar() or 0
        message_count = (await self.session.execute(message_count_stmt)).scalar() or 0
        reaction_count = (await self.session.execute(reaction_count_stmt)).scalar() or 0

        return {
            "thread_count": thread_count,
            "message_count": message_count,
            "reaction_count": reaction_count,
            "collected_count": 0,
        }


class ApiKeyRepository(BaseRepository, ApiKeyRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    async def create(self, api_key) -> None:
        orm = ApiKeyORM(
            id=api_key.id or id_generator.generate(),
            user_id=api_key.user_id,
            created_by=getattr(api_key, "created_by", None),
            key_hash=api_key.key_hash,
            key_prefix=api_key.key_prefix,
            name=getattr(api_key, "name", ""),
            permissions=getattr(api_key, "permissions", {}),
            last_used_at=getattr(api_key, "last_used_at", None),
            expires_at=getattr(api_key, "expires_at", None),
            revoked_at=getattr(api_key, "revoked_at", None),
        )
        self.session.add(orm)

    async def get_by_key_hash(self, key_hash: str):
        stmt = select(ApiKeyORM).where(ApiKeyORM.key_hash == key_hash)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_user(self, user_id: str):
        stmt = select(ApiKeyORM).where(
            ApiKeyORM.user_id == user_id,
            ApiKeyORM.revoked_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def revoke(self, key_id: str) -> None:
        stmt = select(ApiKeyORM).where(ApiKeyORM.id == key_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            raise NotFoundError("ApiKey", key_id)
        orm.revoked_at = datetime.now(timezone.utc)

    async def update_last_used(self, key_id: str) -> None:
        stmt = select(ApiKeyORM).where(ApiKeyORM.id == key_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is not None:
            orm.last_used_at = datetime.now(timezone.utc)

    async def count_active_keys(self, user_id: str) -> int:
        from sqlalchemy import func
        stmt = select(func.count(ApiKeyORM.id)).where(
            ApiKeyORM.user_id == user_id,
            ApiKeyORM.revoked_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0
