import asyncio
import json
import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from time import monotonic

import httpx

from .gacha_schedule import write_atomic
from .helper import get_httpx_client


BRANCH = "release/runtime"
GITHUB_URL = "https://api.github.com/repos/nyaoouo/OpenBachelorS/commits/heads%2Frelease%2Fruntime"
CACHE_PATH = Path("admin_data/runtime-announcement.json")
CACHE_TTL = 900
RETRY_DELAY = 60
REQUEST_TIMEOUT = 5
CHINA_TIME = timezone(timedelta(hours=8))
logger = logging.getLogger(__name__)


def parse_time(value):
    if not isinstance(value, str):
        raise ValueError("Missing announcement timestamp")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Announcement timestamp has no timezone")
    return parsed.astimezone(UTC)


@dataclass(frozen=True)
class RuntimeCommit:
    sha: str
    committed_at: datetime
    checked_at: datetime

    @classmethod
    def parse(cls, sha, committed_at, checked_at):
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError("Invalid runtime commit hash")
        return cls(sha, parse_time(committed_at), checked_at)

    def snapshot(self):
        return {
            "sha": self.sha,
            "committedAt": self.committed_at.isoformat(),
            "checkedAt": self.checked_at.isoformat(),
        }


def load_cache():
    try:
        record = json.loads(CACHE_PATH.read_bytes())
        return RuntimeCommit.parse(
            record["sha"], record["committedAt"], parse_time(record["checkedAt"]),
        )
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logger.warning("Could not read the runtime announcement cache: %s", exc)
        return None


class RuntimeAnnouncement:
    def __init__(self):
        self.commit = load_cache()
        self.task = None
        self.next_attempt = monotonic()

    def read(self):
        if self.task is None and monotonic() >= self.next_attempt:
            self.task = asyncio.create_task(self.refresh())
        return self.commit

    async def refresh(self):
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                response = await get_httpx_client().get(
                    GITHUB_URL,
                    headers={"Accept": "application/vnd.github+json", "User-Agent": "OpenBachelorS"},
                    timeout=REQUEST_TIMEOUT,
                )
                response.raise_for_status()
                record = response.json()
                commit = RuntimeCommit.parse(
                    record["sha"], record["commit"]["committer"]["date"], datetime.now(UTC),
                )
        except (httpx.HTTPError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            self.next_attempt = monotonic() + RETRY_DELAY
            logger.warning("Could not check the runtime announcement: %s", exc)
        else:
            self.commit = commit
            self.next_attempt = monotonic() + CACHE_TTL
            try:
                write_atomic(CACHE_PATH, json.dumps(commit.snapshot()).encode())
            except OSError as exc:
                logger.warning("Could not save the runtime announcement cache: %s", exc)
        finally:
            self.task = None

    async def close(self):
        if (task := self.task) is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


def read_runtime_announcement(app):
    notice = getattr(app.state, "runtime_announcement", None)
    if notice is None:
        notice = app.state.runtime_announcement = RuntimeAnnouncement()
    return notice.read()


async def close_runtime_announcement(app):
    notice = getattr(app.state, "runtime_announcement", None)
    if notice is not None:
        await notice.close()
        del app.state.runtime_announcement


def format_china_time(when):
    return when.astimezone(CHINA_TIME).strftime("%Y-%m-%d %H:%M:%S") + "（UTC+8）"
