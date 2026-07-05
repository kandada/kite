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

from abc import ABC, abstractmethod
from typing import Optional


class SearchEngine(ABC):
    @abstractmethod
    async def index_thread(self, thread_id: str, title: str, body: str, space_id: str) -> None:
        pass

    @abstractmethod
    async def index_message(self, message_id: str, thread_id: str, body: str) -> None:
        pass

    @abstractmethod
    async def search(
        self,
        q: str,
        *,
        type: str = "all",
        space_id: Optional[str] = None,
        author_id: Optional[str] = None,
        after: Optional[str] = None,
        limit: int = 20,
    ) -> dict:
        pass

    @abstractmethod
    async def delete_thread(self, thread_id: str) -> None:
        pass

    @abstractmethod
    async def delete_message(self, message_id: str) -> None:
        pass
