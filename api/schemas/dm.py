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


class CreateDMRequest(BaseModel):
    participant_ids: list[str] = Field(min_length=0, max_length=50)


class DMSendRequest(BaseModel):
    body: str


class DMChannelResponse(BaseModel):
    id: str
    participant_ids: list[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class DMMessageResponse(BaseModel):
    id: str
    channel_id: str
    author_id: str
    body: str
    created_at: datetime

    model_config = {"from_attributes": True}
