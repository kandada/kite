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

from sqlalchemy import JSON, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, IdMixin, TimestampMixin


class MessageORM(Base, IdMixin, TimestampMixin):
    __tablename__ = "messages"

    thread_id: Mapped[str] = mapped_column(
        String, ForeignKey("threads.id", ondelete="CASCADE"), nullable=False
    )
    author_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id"), nullable=False
    )
    author_type: Mapped[str] = mapped_column(String(10), default="human")
    body: Mapped[str] = mapped_column(Text, nullable=False)
    reply_to: Mapped[str | None] = mapped_column(String, ForeignKey("messages.id"), nullable=True)
    mentions: Mapped[list[str]] = mapped_column(JSON, default=[])
    status: Mapped[str] = mapped_column(String(20), default="public")

    thread = relationship("ThreadORM", back_populates="messages")

    __table_args__ = (
        Index("idx_messages_thread", "thread_id", "created_at"),
        Index("idx_messages_cursor", "thread_id", "id"),
        Index("idx_messages_author", "author_id"),
    )
