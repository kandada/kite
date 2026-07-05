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

from collections import Counter

from core.domain import Reaction, ReactionType
from core.events import DomainEvent, DomainEventType
from core.exceptions import ConflictError, NotFoundError
from core.ports.event_bus import EventBus
from core.ports.repositories import MessageRepository, ReactionRepository

from .base import BaseService


class ReactionService(BaseService):
    def __init__(
        self,
        id_generator,
        message_repo: MessageRepository,
        reaction_repo: ReactionRepository,
        event_bus: EventBus,
    ) -> None:
        super().__init__(id_generator)
        self.message_repo = message_repo
        self.reaction_repo = reaction_repo
        self.event_bus = event_bus

    async def add_reaction(
        self, message_id: str, user_id: str, reaction_type: str
    ) -> Reaction:
        message = await self.message_repo.get_by_id(message_id)
        if message is None:
            raise NotFoundError("Message", message_id)

        existing = await self.reaction_repo.get_by_message_and_user(message_id, user_id)
        if existing is not None:
            raise ConflictError("Reaction already exists for this user on this message")

        reaction = Reaction(
            id=self.id_generator.generate("rxn_"),
            message_id=message_id,
            user_id=user_id,
            type=ReactionType(reaction_type),
        )
        await self.reaction_repo.create(reaction)

        await self.event_bus.publish(
            DomainEvent(
                type=DomainEventType.REACTION_ADDED,
                payload={
                    "reaction_id": reaction.id,
                    "message_id": message_id,
                    "user_id": user_id,
                    "type": reaction_type,
                },
            )
        )

        return reaction

    async def remove_reaction(self, message_id: str, user_id: str) -> None:
        reaction = await self.reaction_repo.get_by_message_and_user(message_id, user_id)
        if reaction is not None:
            await self.reaction_repo.delete(reaction.id)

    async def list_reactions(self, message_id: str) -> dict:
        reactions = await self.reaction_repo.list_by_message(message_id)
        summary = Counter(r.type.value for r in reactions)
        return {"reactions": reactions, "summary": dict(summary)}
