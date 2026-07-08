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
from typing import Optional

import httpx


class KiteClient:
    def __init__(self, base_url: str, api_key: str, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=timeout,
        )

    async def close(self):
        await self._client.aclose()

    async def _request(self, method: str, path: str, **kwargs) -> dict:
        idempotency_key = kwargs.pop("idempotency_key", None)
        headers = kwargs.pop("headers", {})
        if idempotency_key:
            headers["X-Idempotency-Key"] = idempotency_key
        resp = await self._client.request(method, path, headers=headers or None, **kwargs)
        resp.raise_for_status()
        return resp.json()

    async def create_thread(
        self, title: str, body: str, space_id: str, tags: Optional[list[str]] = None
    ) -> dict:
        return await self._request("POST", "/api/v1/threads", json={
            "title": title, "body": body, "space_id": space_id, "tags": tags or [],
        })

    async def get_thread(self, thread_id: str) -> dict:
        return await self._request("GET", f"/api/v1/threads/{thread_id}")

    async def list_threads(self, **params) -> dict:
        return await self._request("GET", "/api/v1/threads", params=params)

    async def post_message(
        self,
        thread_id: str,
        body: str,
        reply_to: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> dict:
        return await self._request("POST", f"/api/v1/threads/{thread_id}/messages", json={
            "body": body, "reply_to": reply_to,
        }, idempotency_key=idempotency_key)

    async def get_messages(
        self, thread_id: str, after: Optional[str] = None, limit: int = 50
    ) -> dict:
        params = {"limit": limit}
        if after:
            params["after"] = after
        return await self._request(
            "GET", f"/api/v1/threads/{thread_id}/messages", params=params
        )

    async def search(self, q: str, **params) -> dict:
        params["q"] = q
        return await self._request("GET", "/api/v1/search", params=params)

    async def get_notification_stream(self):
        async with self._client.stream("GET", "/api/v1/notifications/stream") as resp:
            async for line in resp.aiter_lines():
                if line.startswith("data: "):
                    yield json.loads(line[6:])

    async def get_profile(self, user_id: str = "me") -> dict:
        return await self._request("GET", f"/api/v1/users/{user_id}/profile")

    async def get_my_threads(self, role: str = "author") -> dict:
        return await self._request("GET", "/api/v1/users/me/threads", params={"role": role})

    async def get_my_messages(self, after: Optional[str] = None) -> dict:
        params = {}
        if after:
            params["after"] = after
        return await self._request("GET", "/api/v1/users/me/messages", params=params)

    async def get_my_mentions(self, after: Optional[str] = None) -> dict:
        params = {}
        if after:
            params["after"] = after
        return await self._request("GET", "/api/v1/users/me/mentions", params=params)
