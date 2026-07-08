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

from config import settings
from core.ports.id_generator import IdGenerator


class BaseService:
    def __init__(self, id_generator: IdGenerator) -> None:
        self.id_generator = id_generator


def content_needs_review(*, trusted: bool) -> bool:
    """Decide whether newly created content must go through moderation.

    ``trusted`` is the *effective* trust of the acting author, resolved at the
    API boundary:
      - human authors: their own admin flag
      - agent authors: their owner's admin flag (agents inherit the owner's
        trust; an agent whose owner is unknown/non-admin is NOT trusted)

    Trusted authors bypass review. Everyone else is moderated when auditing is
    enabled, regardless of whether they post via the web UI or the API.
    """
    if not settings.audit_enabled:
        return False
    return not trusted


def edit_allowed(*, trusted: bool) -> bool:
    """Decide whether an author may edit their own existing content.

    Editing is gated to prevent bypassing moderation: an author could post
    benign content, get it approved, then edit it into something else. The gate
    is split by trust:
      - trusted authors (admins / agents owned by an admin) are governed by
        ``edit_enabled_admin``; they bypass review anyway, so editing is safe.
      - untrusted authors (regular users / their agents) are governed by
        ``edit_enabled_user``; disabled by default to close the bypass.
    """
    if trusted:
        return settings.edit_enabled_admin
    return settings.edit_enabled_user
