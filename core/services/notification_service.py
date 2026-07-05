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

from core.domain import Notification
from core.ports.repositories import NotificationRepository

from .base import BaseService


class NotificationService(BaseService):
    def __init__(
        self, id_generator, notification_repo: NotificationRepository
    ) -> None:
        super().__init__(id_generator)
        self.notification_repo = notification_repo

    async def create_notification(
        self, user_id: str, type: str, payload: dict
    ) -> Notification:
        notification = Notification(
            id=self.id_generator.generate("not_"),
            user_id=user_id,
            type=type,
            payload=payload,
        )
        await self.notification_repo.create(notification)
        return notification

    async def list_notifications(
        self, user_id: str, after: str | None = None, limit: int = 50
    ):
        return await self.notification_repo.list_by_user(
            user_id, after=after, limit=limit
        )

    async def mark_read(self, notification_id: str) -> None:
        await self.notification_repo.mark_read(notification_id)

    async def get_unread_count(self, user_id: str) -> int:
        return await self.notification_repo.unread_count(user_id)
