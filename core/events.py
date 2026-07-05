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
from datetime import datetime, timezone
from enum import Enum


class DomainEventType(str, Enum):
    MESSAGE_POSTED = "message.posted"
    THREAD_CREATED = "thread.created"
    THREAD_RESOLVED = "thread.resolved"
    USER_MENTIONED = "user.mentioned"
    REACTION_ADDED = "reaction.added"
    DM_RECEIVED = "dm.received"
    CONTENT_AUDITED = "content.audited"


@dataclass
class DomainEvent:
    type: DomainEventType
    payload: dict = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
