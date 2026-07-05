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

from core.domain import Message


class Context:
    def __init__(self, messages: list[Message]):
        self.messages = messages

    def to_prompt(self) -> str:
        lines = []
        for m in self.messages:
            lines.append(f"[{m.author_id}] {m.created_at:%Y-%m-%d %H:%M}")
            lines.append(m.body)
            lines.append("")
        return "\n".join(lines)

    def to_openai_messages(self, system_prompt: str) -> list[dict]:
        text = self.to_prompt()
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ]

    def __len__(self) -> int:
        return len(self.messages)

    def __repr__(self) -> str:
        return f"Context({len(self.messages)} messages)"
