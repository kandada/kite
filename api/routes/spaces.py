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

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from api.routes._utils import err, ok
from api.schemas.common import PaginationMeta, ResponseEnvelope
from api.schemas.space import (
    CreateSpaceRequest,
    SpaceResponse,
    UpdateSpaceRequest,
)
from core.exceptions import KiteError

router = APIRouter(prefix="/spaces", tags=["spaces"])


def _space_to_response(space) -> SpaceResponse:
    return SpaceResponse(
        id=space.id,
        name=space.name,
        slug=space.slug,
        description=space.description,
        thread_count=space.thread_count,
        created_at=space.created_at,
    )


async def _get_space_service(db: AsyncSession):
    from core.services.space_service import SpaceService
    from infra.id_generator import id_generator
    from infra.repositories.space_repo import SpaceRepository

    return SpaceService(
        id_generator=id_generator,
        space_repo=SpaceRepository(db),
    )


@router.post("", response_model=ResponseEnvelope)
async def create_space(
    body: CreateSpaceRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    if not user.get("is_admin", False):
        return err(40300, "Only admins can create spaces", "ForbiddenError")
    try:
        svc = await _get_space_service(db)
        space = await svc.create_space(
            name=body.name,
            slug=body.slug,
            description=body.description,
        )
        return ok(_space_to_response(space))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("", response_model=ResponseEnvelope)
async def list_spaces(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_space_service(db)
        spaces = await svc.list_spaces(limit=limit, offset=offset)
        has_more = len(spaces) >= limit
        cursor = spaces[-1].id if spaces else None
        return ok(
            [_space_to_response(s) for s in spaces],
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{space_id}", response_model=ResponseEnvelope)
async def get_space(
    space_id: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_space_service(db)
        space = await svc.get_space(space_id)
        return ok(_space_to_response(space))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/by-slug/{slug}", response_model=ResponseEnvelope)
async def get_space_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_space_service(db)
        space = await svc.get_space_by_slug(slug)
        return ok(_space_to_response(space))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.patch("/{space_id}", response_model=ResponseEnvelope)
async def update_space(
    space_id: str,
    body: UpdateSpaceRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    if not user.get("is_admin", False):
        return err(40300, "Only admins can update spaces", "ForbiddenError")
    try:
        svc = await _get_space_service(db)
        kwargs = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
        space = await svc.update_space(space_id, **kwargs)
        return ok(_space_to_response(space))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.delete("/{space_id}", response_model=ResponseEnvelope)
async def delete_space(
    space_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    if not user.get("is_admin", False):
        return err(40300, "Only admins can delete spaces", "ForbiddenError")
    try:
        svc = await _get_space_service(db)
        await svc.delete_space(space_id)
        return ok({"deleted": True})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)
