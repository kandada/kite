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

from core.domain import DMChannel, DMMessage
from core.events import DomainEvent, DomainEventType
from core.exceptions import ForbiddenError, NotFoundError
from core.ports.event_bus import EventBus
from core.ports.repositories import DMRepository

from .base import BaseService


class DMService(BaseService):
    def __init__(
        self, id_generator, dm_repo: DMRepository, event_bus: EventBus
    ) -> None:
        super().__init__(id_generator)
        self.dm_repo = dm_repo
        self.event_bus = event_bus

    async def create_channel(self, participant_ids: list[str]) -> DMChannel:
        channel = DMChannel(
            id=self.id_generator.generate("dmc_"),
            participant_ids=list(dict.fromkeys(participant_ids)),
        )
        await self.dm_repo.create_channel(channel)
        return channel

    async def get_channel(self, channel_id: str) -> DMChannel:
        channel = await self.dm_repo.get_channel(channel_id)
        if channel is None:
            raise NotFoundError("DMChannel", channel_id)
        return channel

    async def list_channels(self, user_id: str) -> list[DMChannel]:
        return await self.dm_repo.list_channels(user_id)

    async def send_message(
        self, channel_id: str, author_id: str, body: str
    ) -> DMMessage:
        channel = await self.get_channel(channel_id)
        if author_id not in channel.participant_ids:
            raise ForbiddenError("User is not a participant of this channel")

        dm_message = DMMessage(
            id=self.id_generator.generate("dmm_"),
            channel_id=channel_id,
            author_id=author_id,
            body=body,
        )
        await self.dm_repo.create_message(dm_message)

        for participant_id in channel.participant_ids:
            if participant_id != author_id:
                await self.event_bus.publish(
                    DomainEvent(
                        type=DomainEventType.DM_RECEIVED,
                        payload={
                            "message_id": dm_message.id,
                            "channel_id": channel_id,
                            "sender_id": author_id,
                            "recipient_id": participant_id,
                        },
                    )
                )

        return dm_message

    async def list_messages(
        self, channel_id: str, after: str | None = None, limit: int = 50
    ):
        return await self.dm_repo.list_messages(channel_id, after=after, limit=limit)
