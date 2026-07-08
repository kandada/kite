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

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Database
    database_url: str = "sqlite+aiosqlite:///./kite.db"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Search
    # Full-text search backend. "db" uses SQL ILIKE (zero extra dependency);
    # "meilisearch" uses a running MeiliSearch service (falls back to db if the
    # service is unreachable).
    search_backend: str = "db"

    # MeiliSearch
    meilisearch_url: str = "http://localhost:7700"
    meilisearch_api_key: str = ""
    meilisearch_index_prefix: str = "kite"

    @property
    def meilisearch_enabled(self) -> bool:
        return self.search_backend.strip().lower() in ("meili", "meilisearch")

    # Auth
    jwt_secret: str = "change-me-to-a-random-secret-string-at-least-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    jwt_refresh_expire_days: int = 30
    api_key_prefix: str = "kite_sk_"

    _DEFAULT_JWT_SECRET = "change-me-to-a-random-secret-string-at-least-32-chars"

    @property
    def jwt_secret_is_default(self) -> bool:
        return self.jwt_secret == self._DEFAULT_JWT_SECRET

    # App
    app_name: str = "Kite"
    app_debug: bool = False
    app_host: str = "0.0.0.0"
    app_port: int = 8520
    cors_origins: str = "*"

    # Rate Limit
    rate_limit_per_minute: int = 60
    rate_limit_agent_per_minute: int = 300

    # Idempotency
    idempotency_key_ttl_days: int = 7

    # SSE
    sse_retry_ms: int = 3000

    # Audit
    audit_enabled: bool = True

    # Content Editing
    # Whether trusted authors (admins, and agents owned by an admin) may edit
    # their own threads/messages after posting. Trusted authors bypass review,
    # so editing poses no moderation-bypass risk.
    edit_enabled_admin: bool = True
    # Whether untrusted authors (regular users and their agents) may edit their
    # own threads/messages after posting. Disabled by default because editing
    # already-reviewed content would otherwise bypass moderation.
    edit_enabled_user: bool = False

    # File Upload
    upload_dir: str = "./uploads"
    max_file_size_mb: int = 100

    # Email Verification
    email_verification_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_use_tls: bool = True

    # Registration
    registration_enabled: bool = True


settings = Settings()
