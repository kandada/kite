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

import os
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, UploadFile
from fastapi.responses import FileResponse as FastAPIFileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from api.routes._utils import err, ok
from api.schemas.common import PaginationMeta, ResponseEnvelope
from api.schemas.file import FileListResponse, FileUploadResponse
from core.exceptions import KiteError

router = APIRouter(prefix="/files", tags=["files"])


def _file_to_response(f, base_url: str = "") -> FileUploadResponse:
    return FileUploadResponse(
        id=f.id,
        url=f"{base_url}/api/v1/files/{f.id}",
        original_name=f.original_name,
        content_type=f.content_type,
        size=f.size,
        created_at=f.created_at,
    )


async def _get_file_service(db: AsyncSession):
    from config import settings
    from core.services.file_service import FileService
    from infra.id_generator import id_generator
    from infra.repositories.file_repo import FileRepository
    from infra.repositories.message_repo import MessageRepository

    return FileService(
        id_generator=id_generator,
        file_repo=FileRepository(db),
        message_repo=MessageRepository(db),
        upload_dir=settings.upload_dir,
    )


@router.post("/upload", response_model=ResponseEnvelope)
async def upload_file(
    file: UploadFile,
    message_id: str = Query(..., description="Message ID to attach file to"),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    request: Request = None,
):
    try:
        content = await file.read()
        svc = await _get_file_service(db)
        f = await svc.upload(
            message_id=message_id,
            original_name=file.filename or "unnamed",
            content_type=file.content_type or "application/octet-stream",
            content=content,
        )
        base_url = str(request.base_url).rstrip("/")
        return ok(_file_to_response(f, base_url=base_url))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/{file_id}")
async def download_file(
    file_id: str,
    db: AsyncSession = Depends(get_db),
    request: Request = None,
):
    try:
        current_user = getattr(request.state, "current_user", None)
        viewer_id = current_user["id"] if current_user else None
        svc = await _get_file_service(db)
        f = await svc.get_file(file_id, viewer_id=viewer_id)
        if not os.path.exists(f.storage_path):
            return err(40400, "File not found on disk", "NotFoundError")
        return FastAPIFileResponse(
            path=f.storage_path,
            media_type=f.content_type,
            filename=f.original_name,
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.get("/messages/{message_id}/files", response_model=ResponseEnvelope)
async def list_files(
    message_id: str,
    after: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    request: Request = None,
):
    try:
        current_user = getattr(request.state, "current_user", None)
        viewer_id = current_user["id"] if current_user else None
        svc = await _get_file_service(db)
        files = await svc.list_files(
            message_id, viewer_id=viewer_id, after=after, limit=limit,
        )
        base_url = str(request.base_url).rstrip("/")
        file_responses = [_file_to_response(f, base_url=base_url) for f in files]
        has_more = len(file_responses) >= limit
        cursor = file_responses[-1].id if file_responses else None
        return ok(
            FileListResponse(files=file_responses),
            PaginationMeta(cursor=cursor, has_more=has_more),
        )
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)
