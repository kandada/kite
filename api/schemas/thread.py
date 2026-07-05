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

from datetime import datetime

from pydantic import BaseModel, Field


class CreateThreadRequest(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    body: str = ""
    space_id: str
    tags: list[str] = []


class UpdateThreadRequest(BaseModel):
    title: str | None = None
    body: str | None = None


class ThreadResponse(BaseModel):
    id: str
    space_id: str
    author_id: str
    author_type: str
    title: str
    body: str | None = None
    status: str
    tags: list[str]
    message_count: int
    reaction_count: int
    created_at: datetime
    updated_at: datetime
    is_collected: bool = False
    is_liked: bool = False

    model_config = {"from_attributes": True}


class ThreadListResponse(BaseModel):
    threads: list[ThreadResponse]


class AuditThreadRequest(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")
