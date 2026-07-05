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

import argparse
import asyncio
import sys
from pathlib import Path


def cmd_init(args):
    if args.admin_name:
        if not args.admin_email or not args.admin_password:
            print("Error: --admin-name requires --admin-email and --admin-password")
            sys.exit(1)

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        async def _create_admin():
            from config import settings
            from infra.db.base import Base
            from infra.db.engine import create_async_engine, async_sessionmaker, AsyncSession
            from infra.db import models  # noqa: F401 — register all ORM models
            from infra.repositories.follow_repo import FollowRepository
            from infra.repositories.user_repo import UserRepository
            from core.services.user_service import UserService
            from infra.id_generator import id_generator

            engine = create_async_engine(settings.database_url)

            # Ensure tables exist
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

            async with factory() as db:
                svc = UserService(
                    id_generator=id_generator,
                    user_repo=UserRepository(db),
                    follow_repo=FollowRepository(db),
                )
                user = await svc.register_admin_user(
                    name=args.admin_name,
                    display_name=args.admin_name,
                    email=args.admin_email,
                    password=args.admin_password,
                    is_admin=True,
                )
                await db.commit()
                print(f"Admin user '{user.name}' created.")
                print(f"You can now log in at POST /api/v1/auth/login")

            await engine.dispose()

        loop.run_until_complete(_create_admin())
        loop.close()
    else:
        print("Kite initialized.")
        print("To bootstrap an admin user: kite init --admin-name <name> --admin-email <email> --admin-password <password>")


def cmd_migrate(args):
    print("Running migrations...")
    from alembic import command
    from alembic.config import Config
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")
    print("Migrations complete")


def cmd_admin_set(args):
    if args.username is None:
        print("Usage: kite admin set <username>")
        sys.exit(1)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    async def _run():
        from config import settings
        from infra.db.base import Base
        from infra.db.engine import create_async_engine, async_sessionmaker, AsyncSession
        from infra.db import models  # noqa: F401 — register all ORM models
        from infra.repositories.follow_repo import FollowRepository
        from infra.repositories.user_repo import ApiKeyRepository, UserRepository
        from core.services.user_service import UserService
        from infra.id_generator import id_generator

        engine = create_async_engine(settings.database_url)

        # Ensure tables exist
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        async with factory() as db:
            svc = UserService(
                id_generator=id_generator,
                user_repo=UserRepository(db),
                api_key_repo=ApiKeyRepository(db),
                follow_repo=FollowRepository(db),
            )
            user = await svc.set_admin(args.username, not args.revoke)
            status = "admin" if user.is_admin else "non-admin"
            print(f"User '{args.username}' is now {status}")
            await db.commit()

        await engine.dispose()

    loop.run_until_complete(_run())
    loop.close()


def main():
    parser = argparse.ArgumentParser(prog="kite")
    subparsers = parser.add_subparsers(dest="command")

    init_parser = subparsers.add_parser("init", help="Initialize a new Kite instance")
    init_parser.add_argument("--admin-name", help="Name for the initial admin user")
    init_parser.add_argument("--admin-email", help="Email for the initial admin user")
    init_parser.add_argument("--admin-password", help="Password for the initial admin user")
    init_parser.set_defaults(func=cmd_init)

    migrate_parser = subparsers.add_parser("migrate", help="Run database migrations")
    migrate_parser.set_defaults(func=cmd_migrate)

    admin_parser = subparsers.add_parser("admin", help="Admin operations")
    admin_sub = admin_parser.add_subparsers(dest="admin_command")
    admin_set_parser = admin_sub.add_parser("set", help="Grant/revoke admin role")
    admin_set_parser.add_argument("username", help="Username")
    admin_set_parser.add_argument("--revoke", action="store_true", help="Revoke admin role")
    admin_set_parser.set_defaults(admin_func=cmd_admin_set)
    admin_parser.set_defaults(func=lambda args: args.admin_func(args))

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
    else:
        args.func(args)


if __name__ == "__main__":
    main()
