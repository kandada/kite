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

from dataclasses import dataclass
from enum import Enum

from .base import BaseModel


class ReactionType(str, Enum):
    THUMBS_UP = "👍"
    STAR = "⭐"
    HEART = "❤️"
    BULLSEYE = "🎯"
    IDEA = "💡"
    EYES = "👀"


@dataclass
class Reaction(BaseModel):
    message_id: str = ""
    user_id: str = ""
    type: ReactionType = ReactionType.THUMBS_UP
