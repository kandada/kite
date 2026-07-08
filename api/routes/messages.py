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
    reindex_message,
    remove_message_from_index,
    resolve_author_trusted,
)
from api.schemas.common import PaginationMeta, ResponseEnvelope
from api.schemas.message import (
    AuditMessageRequest,
    BatchMessagesRequest,
    BatchMessagesResponse,
    MessageListResponse,
    MessageResponse,
    PostMessageRequest,
    UpdateMessageRequest,
)
from core.exceptions import KiteError

router = APIRouter(prefix="", tags=["messages"])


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


async def _get_message_service(db: AsyncSession):
    from core.services.message_service import MessageService
    from infra.id_generator import id_generator
    from infra.repositories.message_repo import MessageRepository
    from infra.repositories.thread_repo import ThreadRepository
    from infra.repositories.user_repo import UserRepository

    return MessageService(
        id_generator=id_generator,
        thread_repo=ThreadRepository(db),
        message_repo=MessageRepository(db),
        event_bus=NullEventBus(),
        user_repo=UserRepository(db),
    )


@router.post("/threads/{thread_id}/messages", response_model=ResponseEnvelope)
async def post_message(
    thread_id: str,
    body: PostMessageRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_message_service(db)
        trusted = await resolve_author_trusted(db, user)
        message = await svc.post_message(
            thread_id=thread_id,
            author_id=user["id"],
            author_type=user["type"],
            body=body.body,
            reply_to=body.reply_to,
            author_trusted=trusted,
        )
        await reindex_message(message)
        return ok(_message_to_response(message))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/threads/{thread_id}/messages", response_model=ResponseEnvelope)
async def list_messages(
    thread_id: str,
    after: Optional[str] = Query(None),
    before: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    request: Request = None,
):
    try:
        current_user = getattr(request.state, "current_user", None)
        viewer_id = current_user["id"] if current_user else None
        is_admin = current_user.get("is_admin", False) if current_user else False
        svc = await _get_message_service(db)
        messages = await svc.list_messages(
            thread_id=thread_id,
            after=after,
            before=before,
            limit=limit,
            viewer_id=viewer_id,
            is_admin=is_admin,
        )
        message_responses = [_message_to_response(m) for m in messages]
        has_more = len(message_responses) >= limit
        cursor = message_responses[-1].id if message_responses else None
        return ok(
            MessageListResponse(messages=message_responses),
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/threads/{thread_id}/messages/{message_id}", response_model=ResponseEnvelope)
async def get_message(
    thread_id: str,
    message_id: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_message_service(db)
        message = await svc.get_message(message_id)
        return ok(_message_to_response(message))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.patch("/threads/{thread_id}/messages/{message_id}", response_model=ResponseEnvelope)
async def update_message(
    thread_id: str,
    message_id: str,
    body: UpdateMessageRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_message_service(db)
        trusted = await resolve_author_trusted(db, user)
        message = await svc.update_message(
            message_id, user["id"], body.body, author_trusted=trusted
        )
        await reindex_message(message)
        return ok(_message_to_response(message))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.delete("/threads/{thread_id}/messages/{message_id}", response_model=ResponseEnvelope)
async def delete_message(
    thread_id: str,
    message_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_message_service(db)
        await svc.delete_message(message_id, user["id"], is_admin=user.get("is_admin", False))
        await remove_message_from_index(message_id)
        return ok({"deleted": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/batch", response_model=ResponseEnvelope)
async def batch_messages(
    body: BatchMessagesRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_message_service(db)
        raw_result = await svc.batch_get_messages(body.threads)
        data: dict[str, list[MessageResponse]] = {}
        for thread_id, msgs in raw_result.items():
            data[thread_id] = [_message_to_response(m) for m in msgs]
        return ok(BatchMessagesResponse(data=data))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/threads/{thread_id}/messages/{message_id}/audit", response_model=ResponseEnvelope)
async def audit_message(
    thread_id: str,
    message_id: str,
    body: AuditMessageRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        if not user.get("is_admin", False):
            return err(40300, "Only admins can audit content", "ForbiddenError")
        svc = await _get_message_service(db)
        message = await svc.audit_message(message_id, body.action)
        await reindex_message(message)
        return ok(_message_to_response(message))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)
