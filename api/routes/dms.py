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

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from api.routes._utils import NullEventBus, err, ok
from api.schemas.common import PaginationMeta, ResponseEnvelope
from api.schemas.dm import (
    CreateDMRequest,
    DMChannelResponse,
    DMMessageResponse,
    DMSendRequest,
)
from core.exceptions import KiteError

router = APIRouter(prefix="/dms", tags=["dms"])


def _channel_to_response(channel) -> DMChannelResponse:
    return DMChannelResponse(
        id=channel.id,
        participant_ids=channel.participant_ids,
        created_at=channel.created_at,
    )


def _dm_message_to_response(dm_msg) -> DMMessageResponse:
    return DMMessageResponse(
        id=dm_msg.id,
        channel_id=dm_msg.channel_id,
        author_id=dm_msg.author_id,
        body=dm_msg.body,
        created_at=dm_msg.created_at,
    )


async def _get_dm_service(db: AsyncSession):
    from core.services.dm_service import DMService
    from infra.id_generator import id_generator
    from infra.repositories.dm_repo import DMRepository

    return DMService(
        id_generator=id_generator,
        dm_repo=DMRepository(db),
        event_bus=NullEventBus(),
    )


@router.post("", response_model=ResponseEnvelope)
async def create_dm(
    body: CreateDMRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_dm_service(db)
        participant_ids = [user["id"]] + body.participant_ids
        channel = await svc.create_channel(participant_ids)
        return ok(_channel_to_response(channel))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("", response_model=ResponseEnvelope)
async def list_dms(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_dm_service(db)
        channels = await svc.list_channels(user["id"])
        return ok([_channel_to_response(c) for c in channels])
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{dm_id}", response_model=ResponseEnvelope)
async def get_dm(
    dm_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_dm_service(db)
        channel = await svc.get_channel(dm_id)
        return ok(_channel_to_response(channel))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{dm_id}/messages", response_model=ResponseEnvelope)
async def list_dm_messages(
    dm_id: str,
    after: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_dm_service(db)
        messages = await svc.list_messages(dm_id, after=after, limit=limit)
        msg_responses = [_dm_message_to_response(m) for m in messages]
        has_more = len(msg_responses) >= limit
        cursor = msg_responses[-1].id if msg_responses else None
        return ok(
            msg_responses,
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/{dm_id}/messages", response_model=ResponseEnvelope)
async def send_dm_message(
    dm_id: str,
    body: DMSendRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_dm_service(db)
        dm_msg = await svc.send_message(dm_id, user["id"], body.body)
        return ok(_dm_message_to_response(dm_msg))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)
