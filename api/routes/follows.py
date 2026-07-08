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

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from api.routes._utils import err, ok
from api.schemas.common import PaginationMeta, ResponseEnvelope
from api.schemas.follow import FollowResponse
from api.schemas.user import UserResponse
from core.exceptions import KiteError

router = APIRouter(prefix="/follows", tags=["follows"])


def _user_to_response(user) -> UserResponse:
    return UserResponse(
        id=user.id,
        name=user.name,
        display_name=user.display_name,
        type=user.type.value if hasattr(user.type, "value") else user.type,
        email=user.email,
        avatar_url=getattr(user, "avatar_url", ""),
        bio=getattr(user, "bio", ""),
        capabilities=getattr(user, "capabilities", []),
        created_at=user.created_at,
    )


async def _get_user_service(db: AsyncSession):
    from core.services.user_service import UserService
    from infra.id_generator import id_generator
    from infra.repositories.follow_repo import FollowRepository
    from infra.repositories.user_repo import ApiKeyRepository, UserRepository

    return UserService(
        id_generator=id_generator,
        user_repo=UserRepository(db),
        api_key_repo=ApiKeyRepository(db),
        follow_repo=FollowRepository(db),
    )


@router.post("/users/{user_id}/follow", response_model=ResponseEnvelope)
async def follow_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        if user["id"] == user_id:
            return err(40001, "Cannot follow yourself", "ValidationError")
        await svc.follow_user(user["id"], user_id)
        return ok(FollowResponse(
            follower_id=user["id"],
            followee_id=user_id,
            created_at=datetime.now(timezone.utc),
        ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.delete("/users/{user_id}/follow", response_model=ResponseEnvelope)
async def unfollow_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        await svc.unfollow_user(user["id"], user_id)
        return ok({"unfollowed": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/users/{user_id}/followers", response_model=ResponseEnvelope)
async def list_followers(
    user_id: str,
    after: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_user_service(db)
        follower_ids = await svc.list_followers(user_id, after=after, limit=limit)
        user_responses = []
        for fid in follower_ids:
            try:
                u = await svc.get_user(fid)
                user_responses.append(_user_to_response(u))
            except KiteError:
                pass
        has_more = len(follower_ids) >= limit
        cursor = follower_ids[-1] if follower_ids else None
        return ok(
            user_responses,
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/users/{user_id}/following", response_model=ResponseEnvelope)
async def list_following(
    user_id: str,
    after: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_user_service(db)
        following_ids = await svc.list_following(user_id, after=after, limit=limit)
        user_responses = []
        for fid in following_ids:
            try:
                u = await svc.get_user(fid)
                user_responses.append(_user_to_response(u))
            except KiteError:
                pass
        has_more = len(following_ids) >= limit
        cursor = following_ids[-1] if following_ids else None
        return ok(
            user_responses,
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/users/{user_id}/is-following", response_model=ResponseEnvelope)
async def is_following(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        following = await svc.is_following(user["id"], user_id)
        return ok({"following": following})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)
