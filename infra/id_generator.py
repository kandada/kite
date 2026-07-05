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

import secrets
import time

from core.ports.id_generator import IdGenerator


_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _crockford_encode(value: int, length: int) -> str:
    chars = []
    for _ in range(length):
        chars.append(_CROCKFORD[value & 0x1F])
        value >>= 5
    return "".join(reversed(chars))


def _ulid() -> str:
    timestamp = int(time.time() * 1000)
    random_bytes = secrets.randbits(80)
    return _crockford_encode(timestamp, 10) + _crockford_encode(random_bytes, 16)


class ULIDGenerator(IdGenerator):
    def generate(self, prefix: str = "") -> str:
        ulid = _ulid()
        return f"{prefix}{ulid}" if prefix else ulid


id_generator = ULIDGenerator()
