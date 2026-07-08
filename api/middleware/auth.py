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

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from core.exceptions import AuthError
from infra.cache.redis import get_redis

PUBLIC_PATHS = [
    re.compile(r"^/api/v1/auth/(login|register|refresh|verify-email|resend-verification|captcha)$"),
    re.compile(r"^/api/v1/users$"),
    re.compile(r"^/api/v1/docs$"),
    re.compile(r"^/api/v1/openapi.json$"),
    re.compile(r"^/docs$"),
    re.compile(r"^/openapi.json$"),
    re.compile(r"^/$"),
    re.compile(r"^/assets/"),
    re.compile(r"^/favicon"),
]


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        request.state.current_user = None

        path = request.url.path
        if any(p.match(path) for p in PUBLIC_PATHS):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return await call_next(request)

        token = auth_header[7:]
        if not token:
            return await call_next(request)

        try:
            if token.startswith("kite_sk_"):
                from infra.db.session import get_session

                async for session in get_session():
                    from api.deps import make_user_service
                    user_svc = make_user_service(session, with_keys=True)
                    user, api_key = await user_svc.validate_api_key(token)
                    request.state.current_user = {
                        "id": user.id,
                        "name": user.name,
                        "type": user.type.value,
                        "is_admin": user.is_admin,
                        "api_key_id": api_key.id,
                    }
                    break
            else:
                from jose import JWTError, jwt

                from config import settings
                payload = jwt.decode(
                    token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
                )
                jti = payload.get("jti", "")
                if jti:
                    try:
                        redis = await get_redis()
                        if await redis.exists(f"jwt_blacklist:{jti}"):
                            request.state.current_user = None
                            return await call_next(request)
                    except Exception:
                        pass
                request.state.current_user = {
                    "id": payload["sub"],
                    "name": payload.get("name", ""),
                    "type": payload.get("type", "human"),
                    "is_admin": payload.get("is_admin", False),
                }
        except (AuthError, JWTError):
            request.state.current_user = None

        return await call_next(request)


class IdempotencyMiddleware(BaseHTTPMiddleware):
    _memory_cache: dict = {}
    _redis_available: Optional[bool] = None

    async def _get_redis_safe(self):
        if self._redis_available is False:
            return None
        try:
            redis = await get_redis()
            await redis.ping()
            self._redis_available = True
            return redis
        except Exception as e:
            self._redis_available = False
            logging.getLogger("kite").warning(
                "Redis unavailable, falling back to in-memory idempotency cache: %s", e
            )
            return None

    async def dispatch(self, request, call_next):
        if request.method not in ("POST", "PUT", "PATCH"):
            return await call_next(request)

        idempotency_key = request.headers.get("X-Idempotency-Key")
        if not idempotency_key:
            return await call_next(request)

        redis = await self._get_redis_safe()
        if redis is not None:
            cache_key = f"idempotency:{idempotency_key}"
            cached = await redis.get(cache_key)
            if cached:
                import json as _json
                return JSONResponse(content=_json.loads(cached))
        else:
            import json as _json

            from config import settings
            now = datetime.now(timezone.utc)
            entry = self._memory_cache.get(idempotency_key)
            if entry:
                cached_at, cached_response = entry
                if now - cached_at < timedelta(days=settings.idempotency_key_ttl_days):
                    return JSONResponse(content=cached_response)

        response = await call_next(request)

        if 200 <= response.status_code < 300:
            import json as _json

            from config import settings
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
            body_str = body.decode() if isinstance(body, bytes) else body
            body_json = _json.loads(body_str)

            if redis is not None:
                await redis.setex(
                    f"idempotency:{idempotency_key}",
                    settings.idempotency_key_ttl_days * 86400,
                    body_str,
                )
            else:
                self._memory_cache[idempotency_key] = (datetime.now(timezone.utc), body_json)

            return JSONResponse(
                content=body_json,
                status_code=response.status_code,
                headers=dict(response.headers),
            )

        return response
