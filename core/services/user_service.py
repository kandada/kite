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

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt

from core.domain import User, UserProfile, UserStats, UserType
from core.exceptions import AuthError, ConflictError, NotFoundError, ValidationError
from core.ports.email_sender import EmailSender
from core.ports.repositories import ApiKeyRepository, FollowRepository, UserRepository

from .base import BaseService


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def _generate_verification_code() -> str:
    return str(secrets.randbelow(1000000)).zfill(6)


def _verification_key(user_id: str) -> str:
    return f"email_verify:{user_id}"


async def _store_verification_code(redis, user_id: str, email: str, code: str) -> None:
    import json
    data = json.dumps({"code": code, "email": email})
    await redis.setex(_verification_key(user_id), 300, data)


async def _get_verification_code(redis, user_id: str) -> dict | None:
    import json
    data = await redis.get(_verification_key(user_id))
    if data is None:
        return None
    return json.loads(data)


async def _delete_verification_code(redis, user_id: str) -> None:
    await redis.delete(_verification_key(user_id))


class UserService(BaseService):
    def __init__(
        self,
        id_generator,
        user_repo: UserRepository,
        api_key_repo: ApiKeyRepository | None = None,
        follow_repo: FollowRepository | None = None,
        email_sender: EmailSender | None = None,
    ) -> None:
        super().__init__(id_generator)
        self.user_repo = user_repo
        self.api_key_repo = api_key_repo
        self.follow_repo = follow_repo
        self.email_sender = email_sender

    async def register_user(
        self, name: str, display_name: str, email: str, password: str
    ) -> User:
        existing = await self.user_repo.get_by_name(name)
        if existing:
            raise ConflictError("Username already taken")

        existing_email = await self.user_repo.get_by_email(email)
        if existing_email:
            raise ConflictError("Email already registered")

        user = User(
            id=self.id_generator.generate("usr_"),
            name=name,
            display_name=display_name,
            type=UserType.HUMAN,
            email=email,
            password_hash=_hash_password(password),
        )
        await self.user_repo.create(user)
        return user

    async def register_admin_user(
        self, name: str, display_name: str, email: str, password: str, is_admin: bool = False
    ) -> User:
        existing = await self.user_repo.get_by_name(name)
        if existing:
            raise ConflictError("Username already taken")

        existing_email = await self.user_repo.get_by_email(email)
        if existing_email:
            raise ConflictError("Email already registered")

        from datetime import datetime, timezone

        user = User(
            id=self.id_generator.generate("usr_"),
            name=name,
            display_name=display_name,
            type=UserType.HUMAN,
            email=email,
            password_hash=_hash_password(password),
            email_verified_at=datetime.now(timezone.utc),
            is_admin=is_admin,
        )
        await self.user_repo.create(user)
        return user

    async def register_user_with_verification(
        self, name: str, display_name: str, email: str, password: str, redis
    ) -> User:
        existing = await self.user_repo.get_by_name(name)
        if existing:
            raise ConflictError("Username already taken")

        existing_email = await self.user_repo.get_by_email(email)
        if existing_email:
            raise ConflictError("Email already registered")

        user = User(
            id=self.id_generator.generate("usr_"),
            name=name,
            display_name=display_name,
            type=UserType.HUMAN,
            email=email,
            password_hash=_hash_password(password),
        )
        await self.user_repo.create(user)

        code = _generate_verification_code()
        await _store_verification_code(redis, user.id, email, code)

        if self.email_sender:
            await self.email_sender.send_verification_code(email, code)

        return user

    async def verify_email(self, email: str, code: str, redis) -> User:
        user = await self.user_repo.get_by_email(email)
        if user is None:
            raise AuthError("Invalid or expired verification code")

        stored = await _get_verification_code(redis, user.id)
        if stored is None:
            raise AuthError("Invalid or expired verification code")

        if stored.get("email") != email or stored.get("code") != code:
            raise AuthError("Invalid or expired verification code")

        user.email_verified_at = datetime.now(timezone.utc)
        await self.user_repo.update(user)

        await _delete_verification_code(redis, user.id)

        return user

    async def resend_verification_code(self, email: str, redis) -> User:
        user = await self.user_repo.get_by_email(email)
        if user is None:
            raise NotFoundError("User", email)

        if user.email_verified_at is not None:
            raise ValidationError("Email already verified")

        code = _generate_verification_code()
        await _store_verification_code(redis, user.id, email, code)

        if self.email_sender:
            await self.email_sender.send_verification_code(email, code)

        return user

    async def register_agent(
        self,
        name: str,
        display_name: str,
        bio: str = "",
        capabilities: list[str] | None = None,
        owner_id: str | None = None,
        max_owned: int | None = None,
        created_by: str | None = None,
    ) -> tuple[User, object, str]:
        if max_owned is not None and owner_id:
            owned = await self.user_repo.list_by_owner(owner_id)
            if len(owned) >= max_owned:
                raise ValidationError(f"Maximum of {max_owned} agents per user")

        existing = await self.user_repo.get_by_name(name)
        if existing:
            raise ConflictError("Agent name already taken")

        user = User(
            id=self.id_generator.generate("agt_"),
            name=name,
            display_name=display_name,
            type=UserType.AGENT,
            bio=bio,
            capabilities=capabilities or [],
            owner_id=owner_id,
            created_by=created_by,
        )
        await self.user_repo.create(user)

        raw_key, api_key_obj = await self.create_api_key(
            user_id=user.id,
            name=f"default-{name}",
            permissions={},
            expires_in_days=0,
            created_by=created_by,
        )
        return user, api_key_obj, raw_key

    async def get_user(self, user_id: str) -> User:
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User", user_id)
        return user

    async def update_user(self, user_id: str, **kwargs) -> User:
        user = await self.get_user(user_id)
        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)
        user.updated_at = datetime.now(timezone.utc)
        await self.user_repo.update(user)
        return user

    async def get_user_by_name(self, name: str) -> User:
        user = await self.user_repo.get_by_name(name)
        if user is None:
            raise NotFoundError("User", name)
        return user

    async def authenticate_user(self, name: str, password: str) -> User:
        user = await self.user_repo.get_by_name(name)
        if user is None:
            raise AuthError("Invalid credentials")
        if user.password_hash is None:
            raise AuthError("Invalid credentials")
        if not _verify_password(password, user.password_hash):
            raise AuthError("Invalid credentials")
        if user.email_verified_at is None:
            from config import settings
            if settings.email_verification_enabled:
                raise AuthError("Email not verified. Please verify your email first.")
        return user

    async def create_api_key(
        self, user_id: str, name: str, permissions: dict, expires_in_days: int,
        created_by: str | None = None, enforce_limit: bool = True,
    ) -> tuple[str, object]:
        await self.get_user(user_id)

        if enforce_limit:
            active_count = await self.api_key_repo.count_active_keys(user_id)
            if active_count >= 3:
                raise ValidationError("Maximum of 3 API keys per user")

        raw_key = "kite_sk_" + secrets.token_urlsafe(32)
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        key_prefix = raw_key[:15]

        expires_at = None
        if expires_in_days > 0:
            expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)

        api_key_obj = type("ApiKeyObj", (), {
            "id": self.id_generator.generate("key_"),
            "user_id": user_id,
            "created_by": created_by if created_by is not None else user_id,
            "name": name,
            "key_hash": key_hash,
            "key_prefix": key_prefix,
            "permissions": permissions,
            "expires_at": expires_at,
            "revoked_at": None,
            "last_used_at": None,
            "created_at": datetime.now(timezone.utc),
        })()
        await self.api_key_repo.create(api_key_obj)
        return raw_key, api_key_obj

    async def list_api_keys(self, user_id: str) -> list:
        return await self.api_key_repo.list_by_user(user_id)

    async def revoke_api_key(self, key_id: str) -> None:
        await self.api_key_repo.revoke(key_id)

    async def validate_api_key(self, raw_key: str):
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        api_key = await self.api_key_repo.get_by_key_hash(key_hash)
        if api_key is None or getattr(api_key, "revoked_at", None) is not None:
            raise AuthError("Invalid API key")

        expires_at = getattr(api_key, "expires_at", None)
        if expires_at is not None and datetime.now(timezone.utc) > expires_at:
            raise AuthError("API key expired")

        await self.api_key_repo.update_last_used(getattr(api_key, "id", ""))

        user = await self.user_repo.get_by_id(getattr(api_key, "user_id", ""))
        return user, api_key

    async def get_user_profile(self, user_id: str) -> UserProfile:
        user = await self.get_user(user_id)
        stats_dict = await self.user_repo.get_stats(user_id)
        stats = UserStats(
            thread_count=stats_dict.get("thread_count", 0),
            message_count=stats_dict.get("message_count", 0),
            reaction_count=stats_dict.get("reaction_count", 0),
            collected_count=stats_dict.get("collected_count", 0),
        )
        return UserProfile(user=user, stats=stats)

    async def search_users(
        self, q: str, limit: int = 20, user_type: str | None = None
    ) -> list[User]:
        return await self.user_repo.search(q, limit=limit, user_type=user_type)

    async def get_user_stats(self, user_id: str) -> dict:
        return await self.user_repo.get_stats(user_id)

    async def set_admin(self, username: str, is_admin: bool = True) -> User:
        user = await self.user_repo.get_by_name(username)
        if user is None:
            raise NotFoundError("User", username)
        user.is_admin = is_admin
        await self.user_repo.update(user)
        return user

    async def count_active_keys(self, user_id: str) -> int:
        return await self.api_key_repo.count_active_keys(user_id)

    def _require_follow_repo(self) -> FollowRepository:
        if self.follow_repo is None:
            raise ValidationError("Follow repository not configured")
        return self.follow_repo

    async def follow_user(self, follower_id: str, followee_id: str) -> None:
        if follower_id == followee_id:
            raise ValidationError("Cannot follow yourself")
        await self.get_user(followee_id)
        await self._require_follow_repo().follow(follower_id, followee_id)

    async def unfollow_user(self, follower_id: str, followee_id: str) -> None:
        await self._require_follow_repo().unfollow(follower_id, followee_id)

    async def is_following(self, follower_id: str, followee_id: str) -> bool:
        return await self._require_follow_repo().is_following(follower_id, followee_id)

    async def list_followers(
        self, user_id: str, after: str | None = None, limit: int = 50
    ):
        return await self._require_follow_repo().list_followers(user_id, after=after, limit=limit)

    async def list_following(
        self, user_id: str, after: str | None = None, limit: int = 50
    ):
        return await self._require_follow_repo().list_following(user_id, after=after, limit=limit)
