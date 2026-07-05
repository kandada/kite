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

"""Kite entry point — run with: python main.py"""

import argparse
import asyncio
import logging
import sys


async def _ensure_db_tables():
    """Create database tables if they don't exist (idempotent, safe to run repeatedly)."""
    from infra.db.base import Base
    from infra.db.engine import engine
    from infra.db import models  # noqa: F401 — register all ORM models

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print("[kite] Database tables ensured")


def main():
    parser = argparse.ArgumentParser(prog="kite", description="Kite server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None, help="Listen port (default: 8520)")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload for development")
    parser.add_argument("--init-db", action="store_true",
                        help="Only initialize database tables, then exit")
    parser.add_argument("--skip-db-init", action="store_true",
                        help="Skip automatic table creation on startup")
    args = parser.parse_args()

    from config import settings

    if args.init_db:
        asyncio.run(_ensure_db_tables())
        return

    if not args.skip_db_init:
        asyncio.run(_ensure_db_tables())

    import uvicorn

    port = args.port if args.port is not None else settings.app_port
    print(f"[kite] Starting on http://{args.host}:{port}")

    if settings.jwt_secret_is_default:
        logging.warning(
            "JWT_SECRET is using the default value. "
            "Set JWT_SECRET in .env for production deployments."
        )
    if not settings.registration_enabled:
        logging.warning(
            "REGISTRATION_ENABLED=false — public registration is disabled."
        )

    uvicorn.run(
        "api.app:create_app",
        factory=True,
        host=args.host,
        port=port,
        reload=args.reload,
        log_level="info",
    )


if __name__ == "__main__":
    main()
