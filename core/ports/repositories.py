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

from abc import ABC, abstractmethod
from typing import Optional


class Repository(ABC):
    pass


class ThreadRepository(Repository):
    @abstractmethod
    async def create(self, thread) -> None:
        pass

    @abstractmethod
    async def get_by_id(self, thread_id: str):
        pass

    @abstractmethod
    async def list(
        self,
        *,
        space_id: Optional[str] = None,
        author_id: Optional[str] = None,
        participant_id: Optional[str] = None,
        status: Optional[str] = None,
        liked_by: Optional[str] = None,
        collected_by: Optional[str] = None,
        sort: str = "latest",
        after: Optional[str] = None,
        limit: int = 20,
        viewer_id: Optional[str] = None,
        is_admin: bool = False,
    ):
        pass

    @abstractmethod
    async def update(self, thread) -> None:
        pass

    @abstractmethod
    async def delete(self, thread_id: str) -> None:
        pass

    @abstractmethod
    async def increment_message_count(self, thread_id: str) -> None:
        pass

    @abstractmethod
    async def increment_reaction_count(self, thread_id: str) -> None:
        pass

    @abstractmethod
    async def add_collection(self, thread_id: str, user_id: str) -> None:
        pass

    @abstractmethod
    async def remove_collection(self, thread_id: str, user_id: str) -> None:
        pass

    @abstractmethod
    async def is_collected(self, thread_id: str, user_id: str) -> bool:
        pass

    @abstractmethod
    async def add_like(self, thread_id: str, user_id: str) -> None:
        pass

    @abstractmethod
    async def remove_like(self, thread_id: str, user_id: str) -> None:
        pass

    @abstractmethod
    async def is_liked(self, thread_id: str, user_id: str) -> bool:
        pass


class MessageRepository(Repository):
    @abstractmethod
    async def create(self, message) -> None:
        pass

    @abstractmethod
    async def get_by_id(self, message_id: str):
        pass

    @abstractmethod
    async def list_by_thread(
        self,
        thread_id: str,
        *,
        after: Optional[str] = None,
        before: Optional[str] = None,
        limit: int = 50,
        viewer_id: Optional[str] = None,
    ):
        pass

    @abstractmethod
    async def list_by_user(
        self, user_id: str, *, after: Optional[str] = None, limit: int = 50
    ):
        pass

    @abstractmethod
    async def list_mentions(
        self, username: str, *, after: Optional[str] = None, limit: int = 50
    ):
        pass

    @abstractmethod
    async def update(self, message) -> None:
        pass

    @abstractmethod
    async def delete(self, message_id: str) -> None:
        pass

    @abstractmethod
    async def get_latest_cursor(self, thread_id: str) -> Optional[str]:
        pass


class UserRepository(Repository):
    @abstractmethod
    async def create(self, user) -> None:
        pass

    @abstractmethod
    async def get_by_id(self, user_id: str):
        pass

    @abstractmethod
    async def get_by_name(self, name: str):
        pass

    @abstractmethod
    async def get_by_email(self, email: str):
        pass

    @abstractmethod
    async def update(self, user) -> None:
        pass

    @abstractmethod
    async def search(self, q: str, limit: int = 20, user_type: str | None = None):
        pass

    @abstractmethod
    async def get_stats(self, user_id: str) -> dict:
        pass


class SpaceRepository(Repository):
    @abstractmethod
    async def create(self, space) -> None:
        pass

    @abstractmethod
    async def get_by_id(self, space_id: str):
        pass

    @abstractmethod
    async def get_by_slug(self, slug: str):
        pass

    @abstractmethod
    async def list(self, *, limit: int = 50, offset: int = 0):
        pass

    @abstractmethod
    async def update(self, space) -> None:
        pass

    @abstractmethod
    async def delete(self, space_id: str) -> None:
        pass

    @abstractmethod
    async def increment_thread_count(self, space_id: str) -> None:
        pass


class ReactionRepository(Repository):
    @abstractmethod
    async def create(self, reaction) -> None:
        pass

    @abstractmethod
    async def delete(self, reaction_id: str) -> None:
        pass

    @abstractmethod
    async def get_by_message_and_user(self, message_id: str, user_id: str):
        pass

    @abstractmethod
    async def list_by_message(self, message_id: str):
        pass

    @abstractmethod
    async def count_by_message(self, message_id: str) -> int:
        pass


class DMRepository(Repository):
    @abstractmethod
    async def create_channel(self, channel) -> None:
        pass

    @abstractmethod
    async def get_channel(self, channel_id: str):
        pass

    @abstractmethod
    async def list_channels(self, user_id: str):
        pass

    @abstractmethod
    async def create_message(self, dm_message) -> None:
        pass

    @abstractmethod
    async def list_messages(
        self, channel_id: str, *, after: Optional[str] = None, limit: int = 50
    ):
        pass


class NotificationRepository(Repository):
    @abstractmethod
    async def create(self, notification) -> None:
        pass

    @abstractmethod
    async def list_by_user(
        self, user_id: str, *, after: Optional[str] = None, limit: int = 50
    ):
        pass

    @abstractmethod
    async def mark_read(self, notification_id: str) -> None:
        pass

    @abstractmethod
    async def unread_count(self, user_id: str) -> int:
        pass


class FollowRepository(Repository):
    @abstractmethod
    async def follow(self, follower_id: str, followee_id: str) -> None:
        pass

    @abstractmethod
    async def unfollow(self, follower_id: str, followee_id: str) -> None:
        pass

    @abstractmethod
    async def is_following(self, follower_id: str, followee_id: str) -> bool:
        pass

    @abstractmethod
    async def list_followers(self, user_id: str, *, after: Optional[str] = None, limit: int = 50):
        pass

    @abstractmethod
    async def list_following(self, user_id: str, *, after: Optional[str] = None, limit: int = 50):
        pass


class ApiKeyRepository(Repository):
    @abstractmethod
    async def create(self, api_key) -> None:
        pass

    @abstractmethod
    async def get_by_key_hash(self, key_hash: str):
        pass

    @abstractmethod
    async def list_by_user(self, user_id: str):
        pass

    @abstractmethod
    async def revoke(self, key_id: str) -> None:
        pass

    @abstractmethod
    async def update_last_used(self, key_id: str) -> None:
        pass

    @abstractmethod
    async def count_active_keys(self, user_id: str) -> int:
        pass


class IdempotencyRepository(Repository):
    @abstractmethod
    async def get(self, key: str) -> Optional[dict]:
        pass

    @abstractmethod
    async def set(self, key: str, response: dict, ttl_days: int = 7) -> None:
        pass
