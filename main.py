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


async def _ensure_db_tables():
    """Create database tables if they don't exist (idempotent, safe to run repeatedly).

    Retries briefly so the server can start alongside a database that is still
    accepting connections (e.g. a freshly booted PostgreSQL container).
    """
    from infra.db import models  # noqa: F401 — register all ORM models
    from infra.db.base import Base
    from infra.db.engine import engine

    attempts = 30
    for attempt in range(1, attempts + 1):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                await conn.run_sync(_migrate_add_owner_id)
                await conn.run_sync(_migrate_add_created_by)
            break
        except Exception as exc:  # noqa: BLE001
            if attempt == attempts:
                await engine.dispose()
                raise
            logging.warning(
                "[kite] Database not ready (attempt %d/%d): %s; retrying in 2s",
                attempt,
                attempts,
                exc,
            )
            await asyncio.sleep(2)
    await engine.dispose()
    print("[kite] Database tables ensured")


def _migrate_add_owner_id(sync_conn):
    """Add users.owner_id if missing and backfill existing agents to an admin.

    Existing agents were historically created by admins, so we keep their prior
    (bypass-review) behaviour by assigning them to the earliest admin. Agents
    that cannot be assigned stay NULL and are treated as needing review.
    """
    from sqlalchemy import inspect, text

    inspector = inspect(sync_conn)
    columns = [c["name"] for c in inspector.get_columns("users")]
    if "owner_id" in columns:
        return

    sync_conn.execute(text("ALTER TABLE users ADD COLUMN owner_id VARCHAR"))
    sync_conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_owner_id ON users (owner_id)"))
    admin_id = sync_conn.execute(
        text("SELECT id FROM users WHERE is_admin ORDER BY created_at LIMIT 1")
    ).scalar()
    if admin_id:
        sync_conn.execute(
            text("UPDATE users SET owner_id = :oid WHERE type = 'agent' AND owner_id IS NULL"),
            {"oid": admin_id},
        )
    print("[kite] Migration: added users.owner_id and backfilled existing agents")


def _migrate_add_created_by(sync_conn):
    """Add users.created_by and api_keys.created_by if missing.

    Records who performed the creation. For existing rows we backfill with the
    best-known actor: agents fall back to their owner_id; API keys fall back to
    their user_id. Rows that cannot be resolved stay NULL.
    """
    from sqlalchemy import inspect, text

    inspector = inspect(sync_conn)

    user_columns = [c["name"] for c in inspector.get_columns("users")]
    if "created_by" not in user_columns:
        sync_conn.execute(text("ALTER TABLE users ADD COLUMN created_by VARCHAR"))
        sync_conn.execute(
            text("CREATE INDEX IF NOT EXISTS ix_users_created_by ON users (created_by)")
        )
        sync_conn.execute(
            text(
                "UPDATE users SET created_by = owner_id "
                "WHERE type = 'agent' AND created_by IS NULL AND owner_id IS NOT NULL"
            )
        )
        print("[kite] Migration: added users.created_by")

    key_columns = [c["name"] for c in inspector.get_columns("api_keys")]
    if "created_by" not in key_columns:
        sync_conn.execute(text("ALTER TABLE api_keys ADD COLUMN created_by VARCHAR"))
        sync_conn.execute(
            text("CREATE INDEX IF NOT EXISTS ix_api_keys_created_by ON api_keys (created_by)")
        )
        sync_conn.execute(
            text("UPDATE api_keys SET created_by = user_id WHERE created_by IS NULL")
        )
        print("[kite] Migration: added api_keys.created_by")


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
