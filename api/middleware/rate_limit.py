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

import re

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from infra.cache.redis import get_redis

_RATE_LIMITS = {
    re.compile(r"^/api/v1/auth/register$"): {"max": 3, "window": 60},
    re.compile(r"^/api/v1/auth/login$"): {"max": 10, "window": 60},
    re.compile(r"^/api/v1/auth/resend-verification$"): {"max": 3, "window": 60},
}


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        path = request.url.path
        limit_config = None
        for pattern, config in _RATE_LIMITS.items():
            if pattern.match(path):
                limit_config = config
                break
        if limit_config is None:
            return await call_next(request)

        try:
            redis = await get_redis()
            client_ip = request.client.host if request.client else "unknown"
            key = f"rate_limit:{path}:{client_ip}"
            current = await redis.incr(key)
            if current == 1:
                await redis.expire(key, limit_config["window"])
            if current > limit_config["max"]:
                return JSONResponse(
                    status_code=429,
                    content={
                        "code": 42900,
                        "message": "Too many requests",
                        "error": {"type": "RateLimitError"},
                    },
                )
        except Exception:
            pass

        return await call_next(request)
