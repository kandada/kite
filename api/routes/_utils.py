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

from api.schemas.common import ErrorDetail, ResponseEnvelope
from fastapi.responses import JSONResponse


def ok(data=None, meta=None):
    return ResponseEnvelope(data=data, meta=meta)


def err(code, message, error_type="", details=None):
    status_map = {400: 400, 401: 401, 403: 403, 404: 404, 409: 409, 429: 429, 422: 422}
    http_status = status_map.get(code // 100, 400)
    return JSONResponse(
        status_code=http_status,
        content=ResponseEnvelope(
            code=code,
            message=message,
            error=ErrorDetail(type=error_type, details=details or []),
        ).model_dump(),
    )


class NullEventBus:
    """No-op event bus used when no real event infrastructure (e.g. Redis) is available.
    This is intentional — events are dispatched synchronously within the request via
    alternative mechanisms (e.g. direct notification service calls)."""

    async def publish(self, event) -> None:
        pass

    async def subscribe(self, channel):
        pass
