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

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from api.routes._utils import NullEventBus, err, ok
from api.schemas.common import ResponseEnvelope
from api.schemas.reaction import (
    AddReactionRequest,
    ReactionResponse,
)
from core.exceptions import KiteError

router = APIRouter(prefix="/reactions", tags=["reactions"])


def _reaction_to_response(reaction) -> ReactionResponse:
    return ReactionResponse(
        id=reaction.id,
        message_id=reaction.message_id,
        user_id=reaction.user_id,
        type=reaction.type.value if hasattr(reaction.type, "value") else reaction.type,
        created_at=reaction.created_at,
    )


async def _get_reaction_service(db: AsyncSession):
    from core.services.reaction_service import ReactionService
    from infra.id_generator import id_generator
    from infra.repositories.message_repo import MessageRepository
    from infra.repositories.reaction_repo import ReactionRepository

    return ReactionService(
        id_generator=id_generator,
        message_repo=MessageRepository(db),
        reaction_repo=ReactionRepository(db),
        event_bus=NullEventBus(),
    )


@router.post("/messages/{message_id}/reactions", response_model=ResponseEnvelope)
async def add_reaction(
    message_id: str,
    body: AddReactionRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_reaction_service(db)
        reaction = await svc.add_reaction(message_id, user["id"], body.type)
        return ok(_reaction_to_response(reaction))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.delete("/messages/{message_id}/reactions/{reaction_id}", response_model=ResponseEnvelope)
async def delete_reaction(
    message_id: str,
    reaction_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        svc = await _get_reaction_service(db)
        await svc.remove_reaction(message_id, user["id"])
        return ok({"deleted": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/messages/{message_id}/reactions", response_model=ResponseEnvelope)
async def list_reactions(
    message_id: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_reaction_service(db)
        result = await svc.list_reactions(message_id)
        reactions = result.get("reactions", [])
        summary = result.get("summary", {})
        return ok({
            "reactions": [_reaction_to_response(r) for r in reactions],
            "summary": summary,
        })
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)
