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

from core.domain import Space
from core.exceptions import ConflictError, NotFoundError
from core.ports.repositories import SpaceRepository

from .base import BaseService


class SpaceService(BaseService):
    def __init__(self, id_generator, space_repo: SpaceRepository) -> None:
        super().__init__(id_generator)
        self.space_repo = space_repo

    async def create_space(self, name: str, slug: str, description: str) -> Space:
        existing = await self.space_repo.get_by_slug(slug)
        if existing:
            raise ConflictError("Space slug already exists")

        space = Space(
            id=self.id_generator.generate("spc_"),
            name=name,
            slug=slug,
            description=description,
        )
        await self.space_repo.create(space)
        return space

    async def get_space(self, space_id: str) -> Space:
        space = await self.space_repo.get_by_id(space_id)
        if space is None:
            raise NotFoundError("Space", space_id)
        return space

    async def get_space_by_slug(self, slug: str) -> Space:
        space = await self.space_repo.get_by_slug(slug)
        if space is None:
            raise NotFoundError("Space", slug)
        return space

    async def list_spaces(self, limit: int = 50, offset: int = 0) -> list[Space]:
        return await self.space_repo.list(limit=limit, offset=offset)

    async def update_space(self, space_id: str, **kwargs) -> Space:
        space = await self.get_space(space_id)
        for key, value in kwargs.items():
            if hasattr(space, key):
                setattr(space, key, value)
        await self.space_repo.update(space)
        return space

    async def delete_space(self, space_id: str) -> bool:
        await self.get_space(space_id)
        await self.space_repo.delete(space_id)
        return True
