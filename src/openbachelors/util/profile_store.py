import asyncio
import base64
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from weakref import WeakValueDictionary

from .windows_sharing import retry_windows_sharing


OPENING_TEMPLATE_VERSION = 1
OPENING_PROFILE_DIR_PREFIX = "+"
BASE32_LOWER = frozenset("abcdefghijklmnopqrstuvwxyz234567")
opening_profile_locks = WeakValueDictionary()
# The text of every save that was read or written, so that a save that did not
# change is not written again.
_known_text: dict[str, str] = {}


def encode_opening_profile_dir(player_id):
    if not isinstance(player_id, str):
        raise TypeError("player_id must be a str")
    encoded = base64.b32encode(player_id.encode("utf-8")).decode("ascii")
    return OPENING_PROFILE_DIR_PREFIX + encoded.rstrip("=").lower()


def decode_opening_profile_dir(name):
    if not isinstance(name, str):
        raise TypeError("name must be a str")
    body = name[len(OPENING_PROFILE_DIR_PREFIX):]
    if not name.startswith(OPENING_PROFILE_DIR_PREFIX) or not BASE32_LOWER.issuperset(body):
        return None
    padding = {0: 0, 2: 6, 4: 4, 5: 3, 7: 1}.get(len(body) % 8)
    if padding is None:
        return None
    try:
        player_id = base64.b32decode(body.upper() + "=" * padding).decode("utf-8")
    except ValueError:
        return None
    return player_id if encode_opening_profile_dir(player_id) == name else None


def get_opening_profile_path(save_dir, username):
    return Path(save_dir) / encode_opening_profile_dir(username) / "profile.json"


def profile_id(path):
    name = path.parent.name
    player_id = decode_opening_profile_dir(name)
    return name if player_id is None else player_id


def iter_opening_profiles(save_dir):
    paths = sorted(Path(save_dir).glob("*/profile.json"), key=lambda path: path.parent.name)
    decoded = ((decode_opening_profile_dir(path.parent.name), path) for path in paths)
    return [(player_id, path) for player_id, path in decoded if player_id is not None]


def get_opening_profile_lock(path):
    lock = opening_profile_locks.get(path)
    if lock is None:
        lock = asyncio.Lock()
        opening_profile_locks[path] = lock
    return lock


async def load_opening_profile(path):
    """The save of a profile; the file is read in a thread, it is a big one."""
    return await asyncio.to_thread(read_opening_profile, path)


def read_opening_profile(path):
    """The save of a profile, and the text it was read from."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    _known_text[str(path)] = raw
    return decode_opening_profile(raw)


def decode_opening_profile(content):
    profile = json.loads(content)
    if profile["mode"] != "opening":
        raise ValueError(f"Unexpected save mode: {profile['mode']!r}")
    if profile["template_version"] != OPENING_TEMPLATE_VERSION:
        raise ValueError(
            f"Unsupported opening template version: {profile['template_version']!r}"
        )
    return profile


def save_opening_profile(path, template, delta, pending_delta, extra):
    profile = {
        "mode": "opening",
        "template_version": OPENING_TEMPLATE_VERSION,
        "template": template,
        "delta": {"modified": delta.modified_dict, "deleted": delta.deleted_dict},
        "pending_delta": {
            "modified": pending_delta.modified_dict,
            "deleted": pending_delta.deleted_dict,
        },
        "extra": extra,
    }
    write_opening_profile(path, profile)


def backup_opening_profile(path, operation):
    snapshot = path.read_bytes()
    directory = path.parent / "backups"
    directory.mkdir(exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="wb", prefix=f".before-{operation}-", dir=directory, delete=False
        ) as file:
            temporary = Path(file.name)
            file.write(snapshot)
            file.flush()
            os.fsync(file.fileno())
        backup = directory / f"{temporary.name[1:]}.json"
        retry_windows_sharing(os.replace, temporary, backup)
        return backup
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_opening_profile(path, profile):
    """Write a save, unless the file already holds it.

    The text of the save of an account is megabytes, and most requests change
    nothing, so writing it again would cost more than the request itself.
    """
    key = str(path)
    text = json.dumps(profile, ensure_ascii=False, separators=(",", ":"))
    if _known_text.get(key) == text:
        return False

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            prefix=".profile-",
            dir=path.parent,
            delete=False,
        ) as f:
            tmp_path = Path(f.name)
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        retry_windows_sharing(os.replace, tmp_path, path)
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    _known_text[key] = text
    return True
