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

"""Live MeiliSearch smoke test.

End-to-end check against a *real* MeiliSearch instance: it indexes a thread and
a message, verifies they are searchable, then deletes them and verifies they
are gone. It uses a throwaway index prefix so it never touches production data.

Usage (from the ``kite/`` directory)::

    MEILISEARCH_URL=http://localhost:7700 \\
    MEILISEARCH_API_KEY=your-key \\
    python scripts/meili_smoke.py

Exit codes:
    0  success, or SKIP when MeiliSearch is unreachable (safe for CI)
    1  a check failed
"""

import asyncio
import sys
import time
import uuid
from pathlib import Path

# Allow running as a plain script: put the kite/ package dir on the path so the
# bare ``config`` / ``infra`` imports resolve.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import settings  # noqa: E402
from infra.search import meilisearch as meili  # noqa: E402


def _log(msg: str) -> None:
    print(f"[meili-smoke] {msg}", flush=True)


async def _poll(predicate, timeout: float = 15.0, interval: float = 0.5):
    """Poll ``predicate`` (async, returns truthy) until it succeeds or times out."""
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        last = await predicate()
        if last:
            return last
        await asyncio.sleep(interval)
    return last


def _client_reachable() -> bool:
    try:
        client = meili._new_client()
        client.health()
        return True
    except Exception as exc:  # noqa: BLE001
        _log(f"MeiliSearch not reachable ({exc}); skipping.")
        return False


async def main() -> int:
    # Force the MeiliSearch backend and an isolated index prefix for this run.
    settings.search_backend = "meilisearch"
    settings.meilisearch_index_prefix = f"kite_smoke_{uuid.uuid4().hex[:8]}"
    meili.reset_cache()

    _log(f"URL={settings.meilisearch_url} prefix={settings.meilisearch_index_prefix}")

    if not _client_reachable():
        return 0  # SKIP — treated as success so CI without MeiliSearch stays green.

    token = f"smoketoken{uuid.uuid4().hex[:10]}"
    thread_id = f"thd_smoke_{uuid.uuid4().hex[:8]}"
    message_id = f"m_smoke_{uuid.uuid4().hex[:8]}"

    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)

    _log("Indexing thread + message ...")
    await meili.index_thread(
        thread_id, f"{token} title", "smoke body", "spc_smoke",
        author_id="u_smoke", status="open", created_at=now,
    )
    await meili.index_message(
        message_id, thread_id, f"{token} in a message", author_id="u_smoke",
        status="public", created_at=now,
    )

    async def _thread_found():
        res = await meili.search(token, type="thread")
        return any(r["id"] == thread_id for r in res["results"])

    async def _message_found():
        res = await meili.search(token, type="message")
        return any(r["id"] == message_id for r in res["results"])

    if not await _poll(_thread_found):
        _log("FAIL: indexed thread was not found in search")
        return 1
    _log("OK: thread is searchable")

    if not await _poll(_message_found):
        _log("FAIL: indexed message was not found in search")
        return 1
    _log("OK: message is searchable")

    _log("Deleting thread (cascade removes its messages) ...")
    await meili.delete_thread(thread_id)

    async def _thread_gone():
        res = await meili.search(token, type="thread")
        return not any(r["id"] == thread_id for r in res["results"])

    async def _message_gone():
        res = await meili.search(token, type="message")
        return not any(r["id"] == message_id for r in res["results"])

    if not await _poll(_thread_gone):
        _log("FAIL: thread still present after delete")
        return 1
    if not await _poll(_message_gone):
        _log("FAIL: message still present after thread delete")
        return 1
    _log("OK: thread + messages removed from index")

    # Best-effort cleanup of the throwaway indexes.
    try:
        client = meili._new_client()
        client.delete_index(meili._threads_index_name())
        client.delete_index(meili._messages_index_name())
    except Exception:  # noqa: BLE001
        pass

    _log("PASS: MeiliSearch integration smoke test succeeded")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
