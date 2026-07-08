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

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.domain.dm import DMChannel, DMMessage
from core.ports.repositories import DMRepository as DMRepositoryPort

from ..db.models import DMChannelORM, DMMessageORM, DMParticipantORM
from ..id_generator import id_generator
from .base import BaseRepository


class DMRepository(BaseRepository, DMRepositoryPort):

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    @staticmethod
    def _channel_to_domain(orm: DMChannelORM) -> DMChannel:
        return DMChannel(
            id=orm.id,
            created_at=orm.created_at,
        )

    @staticmethod
    def _message_to_domain(orm: DMMessageORM) -> DMMessage:
        return DMMessage(
            id=orm.id,
            created_at=orm.created_at,
            channel_id=orm.channel_id,
            author_id=orm.author_id,
            body=orm.body,
        )

    async def create_channel(self, channel: DMChannel) -> None:
        orm = DMChannelORM(
            id=channel.id or id_generator.generate(),
        )
        self.session.add(orm)
        if not channel.id:
            channel.id = orm.id
        for pid in channel.participant_ids:
            participant = DMParticipantORM(
                channel_id=orm.id,
                user_id=pid,
            )
            self.session.add(participant)

    async def get_channel(self, channel_id: str) -> Optional[DMChannel]:
        stmt = select(DMChannelORM).where(DMChannelORM.id == channel_id)
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        if orm is None:
            return None
        channel = self._channel_to_domain(orm)
        channel.participant_ids = await self._get_participant_ids(channel_id)
        return channel

    async def list_channels(self, user_id: str) -> list[DMChannel]:
        subq = select(DMParticipantORM.channel_id).where(
            DMParticipantORM.user_id == user_id
        )
        stmt = (
            select(DMChannelORM)
            .where(DMChannelORM.id.in_(subq))
            .order_by(DMChannelORM.updated_at.desc())
        )
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        if not orms:
            return []

        channel_ids = [orm.id for orm in orms]
        participant_stmt = select(DMParticipantORM).where(
            DMParticipantORM.channel_id.in_(channel_ids)
        )
        participant_result = await self.session.execute(participant_stmt)
        participant_rows = participant_result.scalars().all()
        pid_map: dict[str, list[str]] = {}
        for p in participant_rows:
            pid_map.setdefault(p.channel_id, []).append(p.user_id)

        channels = []
        for orm in orms:
            channel = self._channel_to_domain(orm)
            channel.participant_ids = pid_map.get(orm.id, [])
            channels.append(channel)
        return channels

    async def create_message(self, dm_message: DMMessage) -> None:
        orm = DMMessageORM(
            id=dm_message.id or id_generator.generate(),
            channel_id=dm_message.channel_id,
            author_id=dm_message.author_id,
            body=dm_message.body,
        )
        self.session.add(orm)
        if not dm_message.id:
            dm_message.id = orm.id

    async def list_messages(
        self, channel_id: str, *, after: Optional[str] = None, limit: int = 50
    ) -> list[DMMessage]:
        stmt = (
            select(DMMessageORM)
            .where(DMMessageORM.channel_id == channel_id)
            .order_by(DMMessageORM.id.asc())
        )
        if after:
            stmt = stmt.where(DMMessageORM.id > after)
        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        orms = result.scalars().all()
        return [self._message_to_domain(o) for o in orms]

    async def _get_participant_ids(self, channel_id: str) -> list[str]:
        stmt = select(DMParticipantORM.user_id).where(
            DMParticipantORM.channel_id == channel_id
        )
        result = await self.session.execute(stmt)
        return [row[0] for row in result.all()]
