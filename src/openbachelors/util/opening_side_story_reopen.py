import json
import logging
from dataclasses import dataclass
from pathlib import Path
from threading import RLock

from ..const.filepath import ACTIVITY_TABLE
from .const_json_loader import const_json_loader
from .gacha_schedule import base_version, write_atomic


ACTIVITY_ID = "act56side"
ACTIVITY_TYPE = "TYPE_ACT9D0"
SETTINGS_PATH = Path("admin_data/side_story_reopen.json")
_lock = RLock()
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReopenWindow:
    battle_end: int
    reward_end: int


def side_story_basic():
    activities = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    if ACTIVITY_ID in activities:
        activity = activities[ACTIVITY_ID]
        if activity["type"] == ACTIVITY_TYPE and activity["hasStage"]:
            return activity


def build_reopen_window(battle_end):
    basic = side_story_basic()
    if basic is None:
        raise ValueError("当前数据缺少星星不愿入睡的活动窗口。")
    start, end, reward_end = basic["startTime"], basic["endTime"], basic["rewardEndTime"]
    if not all(type(value) is int for value in (start, end, reward_end)) or not 0 <= start <= end <= reward_end:
        raise ValueError("当前数据的活动窗口无效。")
    tail = reward_end - end
    if type(battle_end) is not int or not end < battle_end <= (1 << 63) - 1 - tail:
        raise ValueError("重开结束时间须晚于活动原结束时间。")
    return ReopenWindow(battle_end, battle_end + tail)


def _read_settings():
    try:
        data = json.loads(SETTINGS_PATH.read_bytes())
    except FileNotFoundError:
        return {}
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        logger.warning("Could not read the side-story reopening setting: %s", error)
        return {}
    return data if isinstance(data, dict) else {}


def _configured_window(data):
    battle_end = data.get("battleEndTime")
    if battle_end is None:
        return None
    try:
        return build_reopen_window(battle_end)
    except ValueError:
        return None


def configured_reopen():
    return _configured_window(_read_settings())


def _published_version(data, window):
    published = data.get("published")
    if window is None or not isinstance(published, dict):
        return None
    if (
        published.get("battleEndTime") == window.battle_end
        and published.get("rewardEndTime") == window.reward_end
        and published.get("baseResVersion") == base_version()
    ):
        version = published.get("resVersion")
        if isinstance(version, str) and version:
            from .opening_side_story_assets import reopen_publication_ready

            if reopen_publication_ready(version, window):
                return version


def active_reopen():
    settings = _read_settings()
    window = _configured_window(settings)
    return window if _published_version(settings, window) is not None else None


def reopen_settings():
    settings = _read_settings()
    window = _configured_window(settings)
    version = _published_version(settings, window)
    reason = None
    if settings.get("battleEndTime") is not None and version is None:
        if window is None:
            reason = "当前活动数据无法使用保存的重开时间。"
        else:
            from .opening_side_story_assets import reopen_publication_problem

            reason = reopen_publication_problem(window) or "当前资源版本没有经验证的重开发布。"
    return {
        "configuredBattleEndTime": settings.get("battleEndTime"),
        "battleEndTime": window.battle_end if version else None,
        "rewardEndTime": window.reward_end if version else None,
        "resVersion": version,
        "unavailableReason": reason,
    }


def _save_publication(window, res_version):
    state = {"battleEndTime": window.battle_end if window else None}
    if window is not None:
        state["published"] = {
            "battleEndTime": window.battle_end, "rewardEndTime": window.reward_end,
            "baseResVersion": base_version(), "resVersion": res_version,
        }
    write_atomic(SETTINGS_PATH, json.dumps(state).encode())


def apply_reopen_setting(window, res_version):
    with _lock:
        _save_publication(window, res_version)


def record_reopen_publication(window, res_version):
    with _lock:
        settings = _read_settings()
        if window is not None and _configured_window(settings) == window:
            if _published_version(settings, window) != res_version:
                _save_publication(window, res_version)


def reopened_battle_end(original_end):
    basic = side_story_basic()
    if basic is not None and original_end == basic["endTime"] and (window := active_reopen()) is not None:
        return window.battle_end
    return original_end


def reopened_reward_end(original_end):
    basic = side_story_basic()
    if basic is not None and original_end == basic["rewardEndTime"] and (window := active_reopen()) is not None:
        return window.reward_end
    return original_end
