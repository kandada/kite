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

import uuid
from pathlib import Path

from core.domain.file import FileAttachment
from core.domain.message import MessageStatus
from core.exceptions import ForbiddenError, NotFoundError
from core.ports.file_repo import FileRepository
from core.ports.repositories import MessageRepository
from core.services.base import BaseService


class FileService(BaseService):
    def __init__(
        self,
        id_generator,
        file_repo: FileRepository,
        message_repo: MessageRepository,
        upload_dir: str,
    ) -> None:
        super().__init__(id_generator)
        self.file_repo = file_repo
        self.message_repo = message_repo
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def upload(
        self,
        message_id: str,
        original_name: str,
        content_type: str,
        content: bytes,
    ) -> FileAttachment:
        from config import settings

        message = await self.message_repo.get_by_id(message_id)
        if message is None:
            raise NotFoundError("Message", message_id)

        max_bytes = settings.max_file_size_mb * 1024 * 1024
        if len(content) > max_bytes:
            from core.exceptions import ValidationError
            raise ValidationError(f"File size exceeds {settings.max_file_size_mb}MB limit")

        ext = Path(original_name).suffix or ""
        storage_name = f"{uuid.uuid4().hex}{ext}"
        storage_path = self.upload_dir / storage_name

        try:
            with open(storage_path, "wb") as f:
                f.write(content)
        except OSError as e:
            from core.exceptions import KiteError
            raise KiteError(500, f"Failed to write file: {e}")

        file_attachment = FileAttachment(
            id=self.id_generator.generate("file_"),
            message_id=message_id,
            original_name=original_name,
            storage_name=storage_name,
            content_type=content_type,
            size=len(content),
            storage_path=str(storage_path),
        )
        await self.file_repo.create(file_attachment)
        return file_attachment

    async def get_file(
        self, file_id: str, viewer_id: str | None = None
    ) -> FileAttachment:
        file_attachment = await self.file_repo.get_by_id(file_id)
        if file_attachment is None:
            raise NotFoundError("File", file_id)

        message = await self.message_repo.get_by_id(file_attachment.message_id)
        if message is None:
            raise NotFoundError("Message", file_attachment.message_id)

        if message.status == MessageStatus.DRAFT or message.status == MessageStatus.REJECTED:
            if viewer_id is None or message.author_id != viewer_id:
                raise ForbiddenError("File not available for this content status")

        return file_attachment

    async def list_files(
        self,
        message_id: str,
        viewer_id: str | None = None,
        after: str | None = None,
        limit: int = 50,
    ) -> list[FileAttachment]:
        message = await self.message_repo.get_by_id(message_id)
        if message is None:
            raise NotFoundError("Message", message_id)

        if message.status == MessageStatus.DRAFT or message.status == MessageStatus.REJECTED:
            if viewer_id is None or message.author_id != viewer_id:
                raise ForbiddenError("File not available for this content status")

        return await self.file_repo.list_by_message(
            message_id, after=after, limit=limit
        )
