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

import asyncio
import json
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from api.deps import get_current_user, get_db
from api.routes._utils import err, ok
from api.schemas.common import PaginationMeta, ResponseEnvelope
from api.schemas.notification import (
    NotificationListResponse,
    NotificationResponse,
)
from core.exceptions import KiteError

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _notification_to_response(notification) -> NotificationResponse:
    return NotificationResponse(
        id=notification.id,
        user_id=notification.user_id,
        type=notification.type.value if hasattr(notification.type, "value") else notification.type,
        payload=notification.payload,
        is_read=notification.is_read,
        created_at=notification.created_at,
    )


async def _get_notification_service(db: AsyncSession):
    from core.services.notification_service import NotificationService
    from infra.id_generator import id_generator
    from infra.repositories.notification_repo import NotificationRepository

    return NotificationService(
        id_generator=id_generator,
        notification_repo=NotificationRepository(db),
    )


@router.get("", response_model=ResponseEnvelope)
async def list_notifications(
    after: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_notification_service(db)
        notifications = await svc.list_notifications(user["id"], after=after, limit=limit)
        notif_responses = [_notification_to_response(n) for n in notifications]
        has_more = len(notif_responses) >= limit
        cursor = notif_responses[-1].id if notif_responses else None
        return ok(
            NotificationListResponse(notifications=notif_responses),
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.patch("/{notification_id}/read", response_model=ResponseEnvelope)
async def mark_read(
    notification_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_notification_service(db)
        await svc.mark_read(notification_id)
        return ok({"read": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/unread-count", response_model=ResponseEnvelope)
async def unread_count(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_notification_service(db)
        count = await svc.get_unread_count(user["id"])
        return ok({"count": count})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/stream")
async def event_stream(
    request: Request,
    user: dict = Depends(get_current_user),
):
    async def _generate():
        from infra.cache.redis import get_redis
        try:
            redis = await get_redis()
            pubsub = redis.pubsub()
            channel = f"kite:notifications:{user['id']}"
            await pubsub.subscribe(channel)
            try:
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        message = await asyncio.wait_for(
                            pubsub.get_message(ignore_subscribe_messages=True),
                            timeout=3,
                        )
                        if message and message.get("data"):
                            yield {"event": "message", "data": message["data"]}
                        else:
                            yield {
                                "event": "message",
                                "data": json.dumps({"type": "ping", "payload": {}}),
                            }
                    except asyncio.TimeoutError:
                        yield {
                            "event": "message",
                            "data": json.dumps({"type": "ping", "payload": {}}),
                        }
            finally:
                await pubsub.unsubscribe(channel)
        except Exception:
            while True:
                if await request.is_disconnected():
                    break
                yield {"event": "message", "data": json.dumps({"type": "ping", "payload": {}})}
                await asyncio.sleep(3)

    return EventSourceResponse(_generate())
