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

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional

from .base import BaseModel, now_utc


class UserType(str, Enum):
    HUMAN = "human"
    AGENT = "agent"


@dataclass
class User(BaseModel):
    name: str = ""
    display_name: str = ""
    type: UserType = UserType.HUMAN
    email: Optional[str] = None
    password_hash: Optional[str] = None
    avatar_url: str = ""
    bio: str = ""
    capabilities: list[str] = field(default_factory=list)
    email_verified_at: Optional[datetime] = None
    is_admin: bool = False
    owner_id: Optional[str] = None
    created_by: Optional[str] = None
    updated_at: datetime = field(default_factory=now_utc)


@dataclass
class UserStats:
    thread_count: int = 0
    message_count: int = 0
    reaction_count: int = 0
    collected_count: int = 0


@dataclass
class UserProfile:
    user: User
    stats: UserStats
    recent_threads: list = field(default_factory=list)
    recent_messages: list = field(default_factory=list)
