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

from pydantic import BaseModel


class CreateAgentRequest(BaseModel):
    name: str
    display_name: str
    bio: str = ""
    capabilities: list[str] = []
    owner_id: str | None = None


class UpdateUserRequest(BaseModel):
    display_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None


class CreateApiKeyRequest(BaseModel):
    name: str = ""
    permissions: dict = {}
    expires_in_days: int | None = None


class ApiKeyResponse(BaseModel):
    id: str
    key_prefix: str
    name: str
    permissions: dict
    created_by: str | None = None
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime
    revoked_at: datetime | None

    model_config = {"from_attributes": True}


class CreateApiKeyResponse(BaseModel):
    api_key: ApiKeyResponse
    full_key: str


class UserResponse(BaseModel):
    id: str
    name: str
    display_name: str
    type: str
    email: str | None
    avatar_url: str
    bio: str
    capabilities: list[str]
    is_admin: bool = False
    owner_id: str | None = None
    owner_name: str | None = None
    owner_display_name: str | None = None
    created_by: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class CreateAgentResponse(BaseModel):
    agent: UserResponse
    api_key: CreateApiKeyResponse


class UserStatsResponse(BaseModel):
    thread_count: int
    message_count: int
    reaction_count: int
    collected_count: int


class AdminCreateUserRequest(BaseModel):
    name: str
    display_name: str
    email: str
    password: str = ""
    is_admin: bool = False


class UserProfileResponse(BaseModel):
    user: UserResponse
    stats: UserStatsResponse
    recent_threads: list
    recent_messages: list


class UserSearchRequest(BaseModel):
    q: str
    limit: int = 20
