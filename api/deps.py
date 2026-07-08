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

from typing import Optional

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from core.exceptions import AuthError
from infra.db.session import get_session
from infra.id_generator import id_generator
from infra.repositories.follow_repo import FollowRepository
from infra.repositories.user_repo import ApiKeyRepository, UserRepository

security = HTTPBearer(auto_error=False)


async def get_db():
    async for session in get_session():
        yield session


def make_user_service(db: AsyncSession, *, with_keys: bool = False, with_follows: bool = True):
    from core.services.user_service import UserService

    return UserService(
        id_generator=id_generator,
        user_repo=UserRepository(db),
        api_key_repo=ApiKeyRepository(db) if with_keys else None,
        follow_repo=FollowRepository(db) if with_follows else None,
    )


async def get_current_user_optional(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> Optional[dict]:
    if credentials is None:
        return None
    token = credentials.credentials

    # API Key authentication
    if token.startswith(settings.api_key_prefix):
        try:
            user_svc = make_user_service(db, with_keys=True, with_follows=False)
            user, api_key = await user_svc.validate_api_key(token)
            return {
                "id": user.id,
                "name": user.name,
                "type": user.type.value,
                "is_admin": user.is_admin,
                "api_key_id": api_key.id,
            }
        except AuthError:
            return None

    # JWT authentication
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        jti = payload.get("jti", "")
        if jti:
            try:
                from infra.cache.redis import get_redis
                redis = await get_redis()
                if await redis.exists(f"jwt_blacklist:{jti}"):
                    return None
            except Exception:
                pass
        return {
            "id": payload["sub"],
            "name": payload.get("name", ""),
            "type": payload.get("type", "human"),
            "is_admin": payload.get("is_admin", False),
        }
    except JWTError:
        return None


async def get_current_user(
    current_user: Optional[dict] = Depends(get_current_user_optional),
) -> dict:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return current_user
