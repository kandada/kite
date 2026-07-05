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


class AuthorType(str, Enum):
    HUMAN = "human"
    AGENT = "agent"


class MessageStatus(str, Enum):
    DRAFT = "draft"
    PUBLIC = "public"
    REJECTED = "rejected"


@dataclass
class Message(BaseModel):
    thread_id: str = ""
    author_id: str = ""
    author_type: AuthorType = AuthorType.HUMAN
    body: str = ""
    reply_to: Optional[str] = None
    mentions: list[str] = field(default_factory=list)
    status: MessageStatus = MessageStatus.PUBLIC
    updated_at: datetime = field(default_factory=now_utc)
