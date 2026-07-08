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

from api.deps import get_db
from api.routes._utils import err, ok
from api.schemas.common import ResponseEnvelope
from api.schemas.search import SearchResponse
from core.exceptions import KiteError

router = APIRouter(prefix="/search", tags=["search"])


async def _get_search_service(db: AsyncSession):
    from core.services.search_service import SearchService
    from infra.id_generator import id_generator
    from infra.search.meilisearch import search as meili_search

    class _SearchEngine:
        async def search(
            self, q, *, type="all", space_id=None, author_id=None, after=None, limit=20
        ):
            return await meili_search(
                q=q, type=type, space_id=space_id,
                author_id=author_id, after=after, limit=limit,
                db=db,
            )

    return SearchService(
        id_generator=id_generator,
        search_engine=_SearchEngine(),
    )


@router.get("", response_model=ResponseEnvelope)
async def search(
    q: str = Query(..., min_length=1),
    type: str = Query("all", pattern="^(all|thread|message)$"),
    space_id: Optional[str] = Query(None),
    author_id: Optional[str] = Query(None),
    after: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = await _get_search_service(db)
        result = await svc.search(
            q=q,
            type=type,
            space_id=space_id,
            author_id=author_id,
            after=after,
            limit=limit,
        )
        return ok(SearchResponse(
            results=result.get("results", []),
            cursor=result.get("cursor"),
            has_more=result.get("has_more", False),
        ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)
