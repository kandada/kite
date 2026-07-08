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

from sqlalchemy import JSON, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, IdMixin, TimestampMixin


class ThreadORM(Base, IdMixin, TimestampMixin):
    __tablename__ = "threads"

    space_id: Mapped[str] = mapped_column(String, ForeignKey("spaces.id"), nullable=False)
    author_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), nullable=False)
    author_type: Mapped[str] = mapped_column(String(10), default="human")
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open")
    tags: Mapped[list[str]] = mapped_column(JSON, default=[])
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    reaction_count: Mapped[int] = mapped_column(Integer, default=0)

    messages = relationship("MessageORM", back_populates="thread", cascade="all, delete-orphan")
    space = relationship("SpaceORM", back_populates="threads")

    __table_args__ = (
        Index("idx_threads_space", "space_id", "created_at"),
        Index("idx_threads_author", "author_id"),
        Index("idx_threads_status", "status"),
        Index("idx_threads_created", "created_at"),
    )


class ThreadCollectionORM(Base, IdMixin, TimestampMixin):
    __tablename__ = "thread_collections"

    thread_id: Mapped[str] = mapped_column(
        String, ForeignKey("threads.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    __table_args__ = (
        Index("idx_thread_collections_user", "user_id", "created_at"),
        Index("idx_thread_collections_thread", "thread_id"),
    )


class ThreadLikeORM(Base, IdMixin, TimestampMixin):
    __tablename__ = "thread_likes"

    thread_id: Mapped[str] = mapped_column(
        String, ForeignKey("threads.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    __table_args__ = (
        Index("idx_thread_likes_user", "user_id"),
        Index("idx_thread_likes_thread", "thread_id"),
    )
