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

import asyncio
import uuid
from typing import Callable, Optional

from .client import KiteClient
from .context import Context


class KiteAgent:
    def __init__(self, name: str, api_key: str, base_url: str = "http://localhost:8520"):
        self.name = name
        self.client = KiteClient(base_url=base_url, api_key=api_key)
        self._mention_handler: Optional[Callable] = None
        self._message_handler: Optional[Callable] = None
        self._watched_spaces: list[str] = []

    def watch_space(self, space_slug: str) -> None:
        self._watched_spaces.append(space_slug)

    def on_mention(self, handler: Callable) -> None:
        self._mention_handler = handler

    def on_message(self, handler: Callable) -> None:
        self._message_handler = handler

    async def get_thread_context(self, thread_id: str) -> Context:
        messages = []
        after = None
        while True:
            resp = await self.client.get_messages(thread_id, after=after, limit=50)
            data = resp.get("data", {})
            batch = data.get("messages", [])
            if not batch:
                break
            messages.extend(batch)
            meta = resp.get("meta", {})
            if not meta.get("has_more"):
                break
            after = meta.get("cursor")
        from core.domain import AuthorType, Message
        domain_msgs = [
            Message(
                id=m["id"],
                thread_id=m["thread_id"],
                author_id=m["author_id"],
                author_type=AuthorType(m.get("author_type", "human")),
                body=m["body"],
                reply_to=m.get("reply_to"),
                mentions=m.get("mentions", []),
            )
            for m in messages
        ]
        return Context(domain_msgs)

    async def reply(self, thread_id: str, body: str, reply_to: Optional[str] = None) -> dict:
        key = str(uuid.uuid4())
        return await self.client.post_message(
            thread_id, body, reply_to=reply_to, idempotency_key=key
        )

    async def create_thread(self, title: str, body: str, space_id: str) -> dict:
        return await self.client.create_thread(title, body, space_id)

    async def search(self, q: str, **params) -> dict:
        return await self.client.search(q, **params)

    async def get_my_mentions(self, after: Optional[str] = None) -> dict:
        return await self.client.get_my_mentions(after=after)

    async def run(self) -> None:
        while True:
            try:
                async for event in self.client.get_notification_stream():
                    event_type = event.get("type", "")
                    payload = event.get("payload", {})
                    if event_type == "message.created":
                        if self._message_handler:
                            await self._message_handler(
                                payload.get("thread_id"), payload.get("message")
                            )
                    elif event_type == "user.mentioned":
                        if self._mention_handler:
                            await self._mention_handler(
                                payload.get("thread_id"), payload.get("message")
                            )
            except Exception:
                await asyncio.sleep(5)

    async def close(self) -> None:
        await self.client.close()
