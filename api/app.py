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

from contextlib import asynccontextmanager
from pathlib import Path
import logging
import stat

import anyio
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from config import settings
from core.exceptions import KiteError

logger = logging.getLogger("kite")


class SPAStaticFiles(StaticFiles):
    """StaticFiles with SPA fallback: serves index.html for any 404 on non-API paths."""

    async def get_response(self, path: str, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code == 404:
                full_path, stat_result = await anyio.to_thread.run_sync(
                    self.lookup_path, "index.html"
                )
                if stat_result is not None and stat.S_ISREG(stat_result.st_mode):
                    return self.file_response(full_path, stat_result, scope)
            raise


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.jwt_secret_is_default:
        logger.warning(
            "JWT_SECRET is using the default value. "
            "Set JWT_SECRET in your .env file for production deployments."
        )
    if not settings.registration_enabled:
        logger.warning(
            "REGISTRATION_ENABLED=false — public registration is disabled. "
            "Use 'kite init --admin-name <name> --admin-email <email> --admin-password <password>' "
            "to create the first admin, or enable registration in .env."
        )
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.2.2",
        lifespan=lifespan,
    )

    @app.exception_handler(KiteError)
    async def kite_error_handler(request: Request, exc: KiteError) -> JSONResponse:
        status_code_map = {
            400: 400, 401: 401, 403: 403, 404: 404, 409: 409, 429: 429,
        }
        http_code = status_code_map.get(exc.code // 100, 400)
        from api.schemas.common import ErrorDetail, ResponseEnvelope
        return JSONResponse(
            status_code=http_code,
            content=ResponseEnvelope(
                code=exc.code,
                message=exc.message,
                error=ErrorDetail(type=type(exc).__name__),
            ).model_dump(),
        )

    from .middleware.auth import AuthMiddleware, IdempotencyMiddleware
    from .middleware.logging_ import LoggingMiddleware
    from .middleware.rate_limit import RateLimitMiddleware

    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(IdempotencyMiddleware)
    app.add_middleware(AuthMiddleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins.split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from .routes import (
        auth,
        dms,
        files,
        follows,
        messages,
        notifications,
        reactions,
        search,
        spaces,
        threads,
        users,
    )

    app.include_router(threads.router, prefix="/api/v1")
    app.include_router(messages.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(users.router, prefix="/api/v1")
    app.include_router(spaces.router, prefix="/api/v1")
    app.include_router(reactions.router, prefix="/api/v1")
    app.include_router(search.router, prefix="/api/v1")
    app.include_router(notifications.router, prefix="/api/v1")
    app.include_router(dms.router, prefix="/api/v1")
    app.include_router(follows.router, prefix="/api/v1")
    app.include_router(files.router, prefix="/api/v1")
    app.include_router(users._admin_router, prefix="/api/v1")

    web_dir = Path(__file__).parent.parent / "web" / "dist"
    if web_dir.exists():
        app.mount("/", SPAStaticFiles(directory=str(web_dir), html=True), name="web")

    return app
