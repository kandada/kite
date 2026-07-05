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

from core.ports.search_engine import SearchEngine

from .base import BaseService


class SearchService(BaseService):
    def __init__(self, id_generator, search_engine: SearchEngine) -> None:
        super().__init__(id_generator)
        self.search_engine = search_engine

    async def search(
        self,
        q: str,
        type: str = "all",
        space_id: str | None = None,
        author_id: str | None = None,
        after: str | None = None,
        limit: int = 20,
    ) -> dict:
        return await self.search_engine.search(
            q=q,
            type=type,
            space_id=space_id,
            author_id=author_id,
            after=after,
            limit=limit,
        )
