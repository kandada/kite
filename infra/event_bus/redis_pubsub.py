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

import json
from typing import AsyncIterator

from core.events import DomainEvent
from core.ports import EventBus

from ..cache.redis import get_redis


class RedisEventBus(EventBus):
    async def publish(self, event: DomainEvent) -> None:
        redis = await get_redis()
        data = json.dumps({
            "type": event.type.value,
            "payload": event.payload,
            "timestamp": event.timestamp.isoformat(),
        })
        await redis.publish(f"kite:events:{event.type.value}", data)

    async def subscribe(self, channel: str) -> AsyncIterator[DomainEvent]:
        redis = await get_redis()
        pubsub = redis.pubsub()
        await pubsub.subscribe(f"kite:events:{channel}")
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = json.loads(message["data"])
                    from datetime import datetime
                    yield DomainEvent(
                        type=channel,
                        payload=data["payload"],
                        timestamp=datetime.fromisoformat(data["timestamp"]),
                    )
        finally:
            await pubsub.unsubscribe(f"kite:events:{channel}")
