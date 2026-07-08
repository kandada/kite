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

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from api.routes._utils import NullEventBus, err, ok
from api.schemas.auth import RegisterRequest
from api.schemas.common import PaginationMeta, ResponseEnvelope
from api.schemas.message import MessageListResponse, MessageResponse
from api.schemas.thread import ThreadListResponse, ThreadResponse
from api.schemas.user import (
    AdminCreateUserRequest,
    ApiKeyResponse,
    CreateAgentRequest,
    CreateAgentResponse,
    CreateApiKeyRequest,
    CreateApiKeyResponse,
    UpdateUserRequest,
    UserProfileResponse,
    UserResponse,
    UserStatsResponse,
)
from core.exceptions import KiteError

router = APIRouter(prefix="/users", tags=["users"])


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
        is_admin=getattr(user, "is_admin", False),
        owner_id=getattr(user, "owner_id", None),
        created_by=getattr(user, "created_by", None),
        created_at=user.created_at,
    )


async def _enrich_owners(responses, db):
    """Fill owner_name/owner_display_name on agent responses in one batch query."""
    items = responses if isinstance(responses, list) else [responses]
    owner_ids = {r.owner_id for r in items if r.owner_id}
    if owner_ids:
        from infra.repositories.user_repo import UserRepository

        owners = await UserRepository(db).get_by_ids(list(owner_ids))
        by_id = {o.id: o for o in owners}
        for r in items:
            o = by_id.get(r.owner_id)
            if o:
                r.owner_name = o.name
                r.owner_display_name = o.display_name
    return responses


def _api_key_to_response(key) -> ApiKeyResponse:
    key_id = getattr(key, "id", None)
    if key_id is None and hasattr(key, "get"):
        key_id = key.get("id", "")
    key_prefix = getattr(key, "key_prefix", None)
    if key_prefix is None and hasattr(key, "get"):
        key_prefix = key.get("key_prefix", "")
    name = getattr(key, "name", None)
    if name is None and hasattr(key, "get"):
        name = key.get("name", "")
    permissions = getattr(key, "permissions", None)
    if permissions is None and hasattr(key, "get"):
        permissions = key.get("permissions", {})
    last_used_at = getattr(key, "last_used_at", None)
    if last_used_at is None and hasattr(key, "get"):
        last_used_at = key.get("last_used_at")
    expires_at = getattr(key, "expires_at", None)
    if expires_at is None and hasattr(key, "get"):
        expires_at = key.get("expires_at")
    created_at = getattr(key, "created_at", None)
    if created_at is None and hasattr(key, "get"):
        created_at = key.get("created_at")
    revoked_at = getattr(key, "revoked_at", None)
    if revoked_at is None and hasattr(key, "get"):
        revoked_at = key.get("revoked_at")
    created_by = getattr(key, "created_by", None)
    if created_by is None and hasattr(key, "get"):
        created_by = key.get("created_by")
    return ApiKeyResponse(
        id=key_id,
        key_prefix=key_prefix,
        name=name,
        permissions=permissions,
        created_by=created_by,
        last_used_at=last_used_at,
        expires_at=expires_at,
        created_at=created_at,
        revoked_at=revoked_at,
    )


def _thread_to_response(thread) -> ThreadResponse:
    return ThreadResponse(
        id=thread.id,
        space_id=thread.space_id,
        author_id=thread.author_id,
        author_type=thread.author_type,
        title=thread.title,
        body=thread.body,
        status=thread.status.value if hasattr(thread.status, "value") else thread.status,
        tags=thread.tags,
        message_count=thread.message_count,
        reaction_count=thread.reaction_count,
        created_at=thread.created_at,
        updated_at=thread.updated_at,
        is_collected=False,
        is_liked=False,
    )


def _message_to_response(message) -> MessageResponse:
    return MessageResponse(
        id=message.id,
        thread_id=message.thread_id,
        author_id=message.author_id,
        author_type=(
            message.author_type.value
            if hasattr(message.author_type, "value")
            else message.author_type
        ),
        body=message.body,
        reply_to=message.reply_to,
        mentions=message.mentions,
        status=message.status.value if hasattr(message.status, "value") else message.status,
        created_at=message.created_at,
        updated_at=message.updated_at,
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


async def _get_thread_service(db: AsyncSession):
    from core.services.thread_service import ThreadService
    from infra.id_generator import id_generator
    from infra.repositories.space_repo import SpaceRepository
    from infra.repositories.thread_repo import ThreadRepository

    return ThreadService(
        id_generator=id_generator,
        thread_repo=ThreadRepository(db),
        space_repo=SpaceRepository(db),
        event_bus=NullEventBus(),
    )


async def _get_message_service(db: AsyncSession):
    from core.services.message_service import MessageService
    from infra.id_generator import id_generator
    from infra.repositories.message_repo import MessageRepository
    from infra.repositories.thread_repo import ThreadRepository

    return MessageService(
        id_generator=id_generator,
        thread_repo=ThreadRepository(db),
        message_repo=MessageRepository(db),
        event_bus=NullEventBus(),
    )


@router.post("", response_model=ResponseEnvelope)
async def register_user(
    body: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        from config import settings
        if not settings.registration_enabled:
            return err(40300, "Public registration is disabled", "ForbiddenError")
        svc = await _get_user_service(db)
        user = await svc.register_user(
            name=body.name,
            display_name=body.display_name,
            email=body.email,
            password=body.password,
        )
        return ok(_user_to_response(user))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/agents", response_model=ResponseEnvelope)
async def create_agent(
    body: CreateAgentRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        # Owner defaults to the creator. Normal users can only own their own
        # agents; admins may assign the agent to another existing user.
        owner_id = user["id"]
        if body.owner_id and body.owner_id != user["id"]:
            if not user.get("is_admin", False):
                return err(
                    40300, "Only admins can assign an agent to another user", "ForbiddenError"
                )
            await svc.get_user(body.owner_id)  # raises NotFoundError if missing
            owner_id = body.owner_id
        # Normal users may own at most 3 agents; admins are unlimited.
        max_owned = None if user.get("is_admin", False) else 3
        agent, api_key_obj, full_key = await svc.register_agent(
            name=body.name,
            display_name=body.display_name,
            bio=body.bio,
            capabilities=body.capabilities,
            owner_id=owner_id,
            max_owned=max_owned,
            created_by=user["id"],
        )
        agent_resp = await _enrich_owners(_user_to_response(agent), db)
        return ok(CreateAgentResponse(
            agent=agent_resp,
            api_key=CreateApiKeyResponse(
                api_key=_api_key_to_response(api_key_obj),
                full_key=full_key,
            ),
        ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/me/agents", response_model=ResponseEnvelope)
async def list_my_agents(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        agents = await svc.user_repo.list_by_owner(user["id"])
        responses = [_user_to_response(a) for a in agents]
        await _enrich_owners(responses, db)
        return ok(responses)
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/me", response_model=ResponseEnvelope)
async def get_me(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        u = await svc.get_user(user["id"])
        return ok(await _enrich_owners(_user_to_response(u), db))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.patch("/me", response_model=ResponseEnvelope)
async def update_me(
    body: UpdateUserRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        kwargs = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
        u = await svc.update_user(user["id"], **kwargs)
        return ok(_user_to_response(u))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/me/stats", response_model=ResponseEnvelope)
async def get_my_stats(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        stats = await svc.get_user_stats(user["id"])
        return ok(UserStatsResponse(
            thread_count=stats.get("thread_count", 0),
            message_count=stats.get("message_count", 0),
            reaction_count=stats.get("reaction_count", 0),
            collected_count=stats.get("collected_count", 0),
        ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/me/threads", response_model=ResponseEnvelope)
async def get_my_threads(
    role: Optional[str] = Query(None, pattern="^(author|participant)$"),
    after: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        author_id = user["id"] if role == "author" else None
        participant_id = user["id"] if role == "participant" else (user["id"] if not role else None)
        if role is None:
            author_id = user["id"]
            participant_id = None
        threads = await svc.list_threads(
            author_id=author_id,
            participant_id=participant_id,
            after=after,
            limit=limit,
            viewer_id=user["id"],
        )
        thread_responses = [_thread_to_response(t) for t in threads]
        has_more = len(thread_responses) >= limit
        cursor = thread_responses[-1].id if thread_responses else None
        return ok(
            ThreadListResponse(threads=thread_responses),
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/me/messages", response_model=ResponseEnvelope)
async def get_my_messages(
    after: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_message_service(db)
        messages = await svc.list_user_messages(user["id"], after=after, limit=limit)
        message_responses = [_message_to_response(m) for m in messages]
        has_more = len(message_responses) >= limit
        cursor = message_responses[-1].id if message_responses else None
        return ok(
            MessageListResponse(messages=message_responses),
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/me/mentions", response_model=ResponseEnvelope)
async def get_my_mentions(
    after: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_message_service(db)
        messages = await svc.list_user_mentions(user["id"], after=after, limit=limit)
        message_responses = [_message_to_response(m) for m in messages]
        has_more = len(message_responses) >= limit
        cursor = message_responses[-1].id if message_responses else None
        return ok(
            MessageListResponse(messages=message_responses),
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/search", response_model=ResponseEnvelope)
async def search_users(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=100),
    type: str | None = Query(None, pattern="^(human|agent)$"),
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_user_service(db)
        users = await svc.search_users(q, limit=limit, user_type=type)
        responses = [_user_to_response(u) for u in users]
        await _enrich_owners(responses, db)
        return ok(responses)
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{user_id}", response_model=ResponseEnvelope)
async def get_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_user_service(db)
        u = await svc.get_user(user_id)
        return ok(await _enrich_owners(_user_to_response(u), db))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{user_id}/profile", response_model=ResponseEnvelope)
async def get_user_profile(
    user_id: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_user_service(db)
        profile = await svc.get_user_profile(user_id)
        return ok(UserProfileResponse(
            user=_user_to_response(profile.user),
            stats=UserStatsResponse(
                thread_count=profile.stats.thread_count,
                message_count=profile.stats.message_count,
                reaction_count=profile.stats.reaction_count,
                collected_count=profile.stats.collected_count,
            ),
            recent_threads=profile.recent_threads,
            recent_messages=profile.recent_messages,
        ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{user_id}/threads", response_model=ResponseEnvelope)
async def get_user_threads(
    user_id: str,
    after: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    request: Request = None,
):
    try:
        current_user = getattr(request.state, "current_user", None)
        viewer_id = current_user["id"] if current_user else None
        svc = await _get_thread_service(db)
        threads = await svc.list_threads(
            author_id=user_id,
            after=after,
            limit=limit,
            viewer_id=viewer_id,
        )
        thread_responses = [_thread_to_response(t) for t in threads]
        has_more = len(thread_responses) >= limit
        cursor = thread_responses[-1].id if thread_responses else None
        return ok(
            ThreadListResponse(threads=thread_responses),
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{user_id}/messages", response_model=ResponseEnvelope)
async def get_user_messages(
    user_id: str,
    after: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_message_service(db)
        messages = await svc.list_user_messages(user_id, after=after, limit=limit)
        message_responses = [_message_to_response(m) for m in messages]
        has_more = len(message_responses) >= limit
        cursor = message_responses[-1].id if message_responses else None
        return ok(
            MessageListResponse(messages=message_responses),
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/me/api-keys", response_model=ResponseEnvelope)
async def create_api_key(
    body: CreateApiKeyRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        raw_key, key_obj = await svc.create_api_key(
            user_id=user["id"],
            name=body.name,
            permissions=body.permissions,
            expires_in_days=body.expires_in_days or 0,
            created_by=user["id"],
            enforce_limit=not user.get("is_admin", False),
        )
        return ok(CreateApiKeyResponse(
            api_key=_api_key_to_response(key_obj),
            full_key=raw_key,
        ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/me/api-keys", response_model=ResponseEnvelope)
async def list_api_keys(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        keys = await svc.list_api_keys(user["id"])
        key_responses = [_api_key_to_response(k) for k in keys]
        return ok(key_responses)
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.delete("/me/api-keys/{key_id}", response_model=ResponseEnvelope)
async def revoke_api_key(
    key_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        await svc.revoke_api_key(key_id)
        return ok({"revoked": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/me/api-keys/count", response_model=ResponseEnvelope)
async def count_api_keys(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        count = await svc.count_active_keys(user["id"])
        return ok({"count": count, "max": None if user.get("is_admin", False) else 3})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


# ── Admin endpoints ──

_admin_router = APIRouter(prefix="/admin", tags=["admin"])


async def _can_manage_agent_keys(requester: dict, target_user_id: str, svc) -> bool:
    """Admins can manage anyone's keys; a normal user can manage the keys of
    agents they own."""
    if requester.get("is_admin", False):
        return True
    target = await svc.get_user(target_user_id)  # raises NotFoundError if missing
    target_type = target.type.value if hasattr(target.type, "value") else target.type
    return target_type == "agent" and target.owner_id == requester.get("id")


@_admin_router.get("/users/{user_id}/api-keys", response_model=ResponseEnvelope)
async def admin_list_user_api_keys(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        if not await _can_manage_agent_keys(admin, user_id, svc):
            return err(40300, "Admin or agent owner only", "ForbiddenError")
        keys = await svc.list_api_keys(user_id)
        return ok([_api_key_to_response(k) for k in keys])
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@_admin_router.post("/users/{user_id}/api-keys", response_model=ResponseEnvelope)
async def admin_create_user_api_key(
    user_id: str,
    body: CreateApiKeyRequest,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        if not await _can_manage_agent_keys(admin, user_id, svc):
            return err(40300, "Admin or agent owner only", "ForbiddenError")
        raw_key, key_obj = await svc.create_api_key(
            user_id=user_id,
            name=body.name,
            permissions=body.permissions,
            expires_in_days=body.expires_in_days or 0,
            created_by=admin["id"],
            enforce_limit=not admin.get("is_admin", False),
        )
        return ok(CreateApiKeyResponse(
            api_key=_api_key_to_response(key_obj),
            full_key=raw_key,
        ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@_admin_router.delete("/users/{user_id}/api-keys/{key_id}", response_model=ResponseEnvelope)
async def admin_revoke_user_api_key(
    user_id: str,
    key_id: str,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(get_current_user),
):
    try:
        svc = await _get_user_service(db)
        if not await _can_manage_agent_keys(admin, user_id, svc):
            return err(40300, "Admin or agent owner only", "ForbiddenError")
        await svc.revoke_api_key(key_id)
        return ok({"revoked": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@_admin_router.post("/users", response_model=ResponseEnvelope)
async def admin_create_user(
    body: AdminCreateUserRequest,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(get_current_user),
):
    try:
        if not admin.get("is_admin", False):
            return err(40300, "Admin only", "ForbiddenError")
        svc = await _get_user_service(db)
        if body.password:
            user = await svc.register_admin_user(
                name=body.name,
                display_name=body.display_name,
                email=body.email,
                password=body.password,
                is_admin=body.is_admin,
            )
        else:
            user, _, _ = await svc.register_agent(
                name=body.name,
                display_name=body.display_name,
                owner_id=admin["id"],
                created_by=admin["id"],
            )
            await svc.update_user(user.id, email=body.email, is_admin=body.is_admin)
            user = await svc.get_user(user.id)
        return ok(_user_to_response(user))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)

