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
from api.routes._utils import (
    NullEventBus,
    err,
    ok,
    reindex_thread,
    remove_thread_from_index,
    resolve_author_trusted,
)
from api.schemas.common import PaginationMeta, ResponseEnvelope
from api.schemas.thread import (
    AuditThreadRequest,
    CreateThreadRequest,
    ThreadListResponse,
    ThreadResponse,
    UpdateThreadRequest,
)
from core.exceptions import KiteError

router = APIRouter(prefix="/threads", tags=["threads"])


def _thread_to_response(
    thread, is_collected: bool = False, is_liked: bool = False
) -> ThreadResponse:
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
        is_collected=is_collected,
        is_liked=is_liked,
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


@router.post("", response_model=ResponseEnvelope)
async def create_thread(
    body: CreateThreadRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        trusted = await resolve_author_trusted(db, user)
        thread = await svc.create_thread(
            space_id=body.space_id,
            author_id=user["id"],
            author_type=user["type"],
            title=body.title,
            body=body.body,
            tags=body.tags,
            author_trusted=trusted,
        )
        await reindex_thread(thread)
        return ok(_thread_to_response(thread))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("", response_model=ResponseEnvelope)
async def list_threads(
    space_id: Optional[str] = Query(None),
    author_id: Optional[str] = Query(None),
    participant_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    liked_by: Optional[str] = Query(None),
    collected_by: Optional[str] = Query(None),
    sort: str = Query("latest", pattern="^(latest|hot|recommended)$"),
    after: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    request: Request = None,
):
    try:
        current_user = getattr(request.state, "current_user", None)
        viewer_id = current_user["id"] if current_user else None
        is_admin = current_user.get("is_admin", False) if current_user else False
        svc = await _get_thread_service(db)
        threads = await svc.list_threads(
            space_id=space_id,
            author_id=author_id,
            participant_id=participant_id,
            status=status,
            liked_by=liked_by,
            collected_by=collected_by,
            sort=sort,
            after=after,
            limit=limit,
            viewer_id=viewer_id,
            is_admin=is_admin,
        )
        thread_responses = [_thread_to_response(t) for t in threads]
        has_more = len(thread_responses) >= limit
        cursor = thread_responses[-1].id if thread_responses else None
        return ok(
            ThreadListResponse(threads=thread_responses),
            PaginationMeta(cursor=cursor, has_more=has_more, total=None),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{thread_id}", response_model=ResponseEnvelope)
async def get_thread(
    thread_id: str,
    db: AsyncSession = Depends(get_db),
    request: Request = None,
):
    try:
        svc = await _get_thread_service(db)
        thread = await svc.get_thread(thread_id)

        is_collected = False
        is_liked = False
        current_user = getattr(request.state, "current_user", None)
        if current_user:
            is_collected = await svc.thread_repo.is_collected(thread_id, current_user["id"])
            is_liked = await svc.thread_repo.is_liked(thread_id, current_user["id"])

        return ok(_thread_to_response(thread, is_collected=is_collected, is_liked=is_liked))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.patch("/{thread_id}", response_model=ResponseEnvelope)
async def update_thread(
    thread_id: str,
    body: UpdateThreadRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        trusted = await resolve_author_trusted(db, user)
        thread = await svc.update_thread(
            thread_id=thread_id,
            user_id=user["id"],
            title=body.title,
            body=body.body,
            author_trusted=trusted,
        )
        await reindex_thread(thread)
        return ok(_thread_to_response(thread))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/{thread_id}/resolve", response_model=ResponseEnvelope)
async def resolve_thread(
    thread_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        thread = await svc.resolve_thread(thread_id, user["id"])
        await reindex_thread(thread)
        return ok(_thread_to_response(thread))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/{thread_id}/reopen", response_model=ResponseEnvelope)
async def reopen_thread(
    thread_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        thread = await svc.reopen_thread(thread_id, user["id"])
        await reindex_thread(thread)
        return ok(_thread_to_response(thread))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.delete("/{thread_id}", response_model=ResponseEnvelope)
async def delete_thread(
    thread_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        await svc.delete_thread(thread_id, user["id"], is_admin=user.get("is_admin", False))
        await remove_thread_from_index(thread_id)
        return ok({"deleted": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{thread_id}/participants", response_model=ResponseEnvelope)
async def get_participants(
    thread_id: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_thread_service(db)
        participants = await svc.get_participants(thread_id)
        return ok(participants)
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/{thread_id}/collect", response_model=ResponseEnvelope)
async def collect_thread(
    thread_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        await svc.collect_thread(thread_id, user["id"])
        return ok({"collected": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.delete("/{thread_id}/collect", response_model=ResponseEnvelope)
async def uncollect_thread(
    thread_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        await svc.uncollect_thread(thread_id, user["id"])
        return ok({"collected": False})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/{thread_id}/like", response_model=ResponseEnvelope)
async def like_thread(
    thread_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        await svc.like_thread(thread_id, user["id"])
        return ok({"liked": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.delete("/{thread_id}/like", response_model=ResponseEnvelope)
async def unlike_thread(
    thread_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_thread_service(db)
        await svc.unlike_thread(thread_id, user["id"])
        return ok({"liked": False})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/{thread_id}/audit", response_model=ResponseEnvelope)
async def audit_thread(
    thread_id: str,
    body: AuditThreadRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        if not user.get("is_admin", False):
            return err(40300, "Only admins can audit content", "ForbiddenError")
        svc = await _get_thread_service(db)
        thread = await svc.audit_thread(thread_id, body.action)
        await reindex_thread(thread)
        return ok(_thread_to_response(thread))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)
