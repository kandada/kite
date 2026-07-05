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

class KiteError(Exception):
    def __init__(self, message: str, code: int = 50000):
        self.message = message
        self.code = code
        super().__init__(message)


class NotFoundError(KiteError):
    def __init__(self, resource: str, identifier: str):
        super().__init__(f"{resource} not found: {identifier}", 40400)


class ValidationError(KiteError):
    def __init__(self, message: str):
        super().__init__(message, 40001)


class AuthError(KiteError):
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, 40100)


class ForbiddenError(KiteError):
    def __init__(self, message: str = "Permission denied"):
        super().__init__(message, 40300)


class ConflictError(KiteError):
    def __init__(self, message: str):
        super().__init__(message, 40900)


class RateLimitError(KiteError):
    def __init__(self):
        super().__init__("Rate limit exceeded", 42900)


class DuplicateIdempotencyError(ConflictError):
    pass
