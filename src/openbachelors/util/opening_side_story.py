from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE, STORY_REVIEW_TABLE, ZONE_TABLE
from .const_json_loader import const_json_loader
from .opening_guide import STAGE_STATES
from .opening_side_story_reopen import (
    ACTIVITY_ID,
    ACTIVITY_TYPE,
    reopened_battle_end,
    reopened_reward_end,
    side_story_basic,
)
from .stock_base import log_off


ENTRY_REQUIREMENT = "main_01-10"
REWARDS_CONFIG = "data/opening_side_story_rewards.json"


def is_side_story_stage(stage_id):
    return stage_id.startswith(f"{ACTIVITY_ID}_")


def side_story_can_enter(player_data):
    stages = player_data["dungeon"]["stages"]
    return (
        ENTRY_REQUIREMENT in stages
        and stages[ENTRY_REQUIREMENT]["state"] >= STAGE_STATES["PASS"]
    )


def _within(timestamp, start, end):
    return (start < 0 or start <= timestamp) and (end < 0 or timestamp <= end)


def side_story_reward_window():
    basic = side_story_basic()
    if basic is not None:
        return basic["startTime"], reopened_reward_end(basic["rewardEndTime"])


def side_story_rewards_open(timestamp):
    window = side_story_reward_window()
    return window is not None and _within(timestamp, *window)


def side_story_shop_id():
    basic = side_story_basic()
    return basic["templateShopId"] if basic is not None else None


def side_story_token_id():
    by_type = const_json_loader[ACTIVITY_TABLE]["activity"]
    if ACTIVITY_TYPE in by_type and ACTIVITY_ID in by_type[ACTIVITY_TYPE]:
        return by_type[ACTIVITY_TYPE][ACTIVITY_ID]["tokenItemId"]


def side_story_local_rewards():
    if REWARDS_CONFIG in const_json_loader:
        config = const_json_loader[REWARDS_CONFIG]
        if ACTIVITY_ID in config:
            return config[ACTIVITY_ID]


def is_side_story_token(stage, item):
    return (
        item["type"] == "ACTIVITY_ITEM"
        and is_side_story_stage(stage["stageId"])
        and item["id"] == side_story_token_id()
    )


def side_story_battle_token(stage, drop_type):
    if not is_side_story_stage(stage["stageId"]) or not stage["stageDropInfo"] or stage["apCost"] <= 0:
        return None
    for _, drop in stage["stageDropInfo"]["displayDetailRewards"] or ():
        if drop["dropType"] == drop_type and is_side_story_token(stage, drop):
            return {"type": drop["type"], "id": drop["id"], "count": stage["apCost"]}


def side_story_wallet(player_data, shop_id):
    if "tshop" not in player_data or player_data["tshop"] is None:
        player_data["tshop"] = {}
    shops = player_data["tshop"]
    if shop_id not in shops or shops[shop_id] is None:
        shops[shop_id] = {"coin": 0, "info": [], "progressInfo": {}, "coinUsed": 0, "mainRewardRecv": []}
    return shops[shop_id]


def sync_side_story_coin(player_data, coin):
    # The activity and mission screens read this field. The shop wallet owns the balance.
    activities = player_data["activity"]
    if ACTIVITY_TYPE not in activities:
        activities[ACTIVITY_TYPE] = {}
    side_stories = activities[ACTIVITY_TYPE]
    if ACTIVITY_ID not in side_stories:
        side_stories[ACTIVITY_ID] = {"coin": coin, "favorList": [], "news": {}, "campaignCnt": 0}
        return
    state = side_stories[ACTIVITY_ID]
    if "coin" not in state or state["coin"] != coin:
        state["coin"] = coin


def grant_side_story_token(player_data, item_id, count):
    shop_id = side_story_shop_id()
    if not shop_id or item_id != side_story_token_id() or count <= 0:
        return False
    wallet = side_story_wallet(player_data, shop_id)
    wallet["coin"] += count
    sync_side_story_coin(player_data, wallet["coin"])
    return True


def _stage_windows(stage):
    stage_table = const_json_loader[STAGE_TABLE]
    zone_table = const_json_loader[ZONE_TABLE]
    activity_table = const_json_loader[ACTIVITY_TABLE]
    if (
        stage["stageType"] != "ACTIVITY"
        or "stageValidInfo" not in stage_table
        or "zoneValidInfo" not in zone_table
        or "zoneToActivity" not in activity_table
    ):
        return None
    stages = stage_table["stageValidInfo"]
    zones = zone_table["zoneValidInfo"]
    locations = activity_table["zoneToActivity"]
    stage_id, zone_id = stage["stageId"], stage["zoneId"]
    if (
        stage_id in stages and zone_id in zones
        and zone_id in locations and locations[zone_id] == ACTIVITY_ID
    ):
        windows = stages[stage_id], zones[zone_id]
        if all(window is not None and "startTs" in window and "endTs" in window for window in windows):
            return windows


def current_side_story_battle_end():
    basic = side_story_basic()
    if basic is not None:
        return reopened_battle_end(basic["endTime"])


def side_story_stage_is_open(stage, timestamp, *, battle_end=None):
    basic = side_story_basic()
    if basic is None:
        return False
    original_end = basic["endTime"]
    end = reopened_battle_end(original_end) if battle_end is None else battle_end
    if not _within(timestamp, basic["startTime"], end):
        return False
    windows = _stage_windows(stage)
    return windows is not None and all(
        _within(timestamp, window["startTs"], end if window["endTs"] == original_end else window["endTs"])
        for window in windows
    )


def refresh_side_story_entry(player_data, timestamp):
    if not side_story_can_enter(player_data):
        return
    _refresh_side_story_archive(player_data, timestamp)
    if not side_story_rewards_open(timestamp):
        return
    shop_id = side_story_shop_id()
    coin = side_story_wallet(player_data, shop_id)["coin"] if shop_id else 0
    sync_side_story_coin(player_data, coin)


def _refresh_side_story_archive(player_data, timestamp):
    review = const_json_loader[STORY_REVIEW_TABLE]
    if ACTIVITY_ID not in review:
        return
    group = review[ACTIVITY_ID]
    starts = group["startShowTime"]
    if not _within(timestamp, starts, group["endShowTime"]):
        return
    groups = player_data["storyreview"]["groups"]
    if ACTIVITY_ID not in groups:
        groups[ACTIVITY_ID] = {"rts": -1, "stories": [], "trailRewards": []}
    player_group = groups[ACTIVITY_ID]
    stories = player_group["stories"].copy()
    by_id = {story["id"]: story for story in stories}
    flags = player_data["status"]["flags"]
    changed = False
    for _, story in group["infoUnlockDatas"]:
        if story["unLockType"] != "BY_START_TIME" or not story["storyCanShow"]:
            continue
        story_id = story["storyId"]
        stored = by_id.get(story_id)
        if stored is None:
            story_text = story["storyTxt"]
            read_count = int(story_text in flags and bool(flags[story_text]))
            stories.append({"id": story_id, "uts": starts, "rc": read_count})
            changed = True
        elif stored["uts"] <= 0:
            stored["uts"] = starts
            changed = True
    if changed:
        player_group["stories"] = stories


def side_story_missing_stages():
    if side_story_basic() is None:
        return []
    activities = const_json_loader[ACTIVITY_TABLE]
    stages = const_json_loader[STAGE_TABLE]["stages"]
    stage_ids = {stage_id for stage_id, _ in stages if is_side_story_stage(stage_id)}
    stage_ids.update(
        stage_id
        for _, mission in activities["missionData"]
        if mission["missionGroup"] == ACTIVITY_ID and mission["template"] in {"CompleteAnyStage", "CompleteStageAct"}
        for stage_id in mission["param"][1].split("^")
    )
    items = []
    for stage_id in sorted(stage_ids):
        if stage_id not in stages:
            reason = "当前 stage_table 没有此活动关卡。"
        elif _stage_windows(stages[stage_id]) is None:
            reason = "当前活动关卡缺少所属区域或开放时间。"
        else:
            continue
        item_id = f"activity-stage:{stage_id}"
        log_off(item_id, reason)
        items.append({"id": item_id, "state": "off", "reason": reason})
    return items
