from random import getrandbits, sample

from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE, STORY_REVIEW_TABLE, ZONE_TABLE
from .const_json_loader import const_json_loader
from .opening_guide import STAGE_STATES
from .opening_side_story_reopen import (
    ACTIVITY_ID,
    ACTIVITY_TYPE,
    ACTIVITY_TYPES,
    active_reopen,
    side_story_basic,
)
from .stock_base import log_off


ENTRY_REQUIREMENT = "main_01-10"
REWARDS_CONFIG = "data/opening_side_story_rewards.json"
MOON_ACTIVITY_ID = "act54side"
MOON_NORMAL_ZONE = "act54side_zone1"
MOON_CARD_LOCKED, MOON_CARD_AVAILABLE, MOON_CARD_COLLECTED = range(3)
MOON_SPREAD_LOCKED, MOON_SPREAD_AVAILABLE, MOON_SPREAD_COMPLETE = 0, 2, 3
MOON_REWARD_LOCKED, MOON_REWARD_AVAILABLE, MOON_REWARD_CLAIMED = range(3)


def side_story_stage_activity(stage_id):
    activity_id, separator, _ = stage_id.partition("_")
    return activity_id if separator and activity_id in ACTIVITY_TYPES else None


def is_side_story_stage(stage_id):
    return side_story_stage_activity(stage_id) is not None


def active_side_story_id():
    window = active_reopen()
    return window.activity_id if window else ACTIVITY_ID


def side_story_can_enter(player_data):
    stages = player_data["dungeon"]["stages"]
    return (
        ENTRY_REQUIREMENT in stages
        and stages[ENTRY_REQUIREMENT]["state"] >= STAGE_STATES["PASS"]
    )


def _within(timestamp, start, end):
    return (start < 0 or start <= timestamp) and (end < 0 or timestamp <= end)


def side_story_reward_window(activity_id=ACTIVITY_ID):
    basic = side_story_basic(activity_id)
    window = active_reopen()
    if basic is not None and activity_id == (window.activity_id if window else ACTIVITY_ID):
        return basic["startTime"], window.reward_end if window else basic["rewardEndTime"]


def side_story_rewards_open(timestamp, activity_id=ACTIVITY_ID):
    window = side_story_reward_window(activity_id)
    return window is not None and _within(timestamp, *window)


def side_story_shop_id(activity_id=ACTIVITY_ID):
    basic = side_story_basic(activity_id)
    return basic["templateShopId"] if basic is not None else None


def side_story_token_id(activity_id=ACTIVITY_ID):
    activity = const_json_loader[ACTIVITY_TABLE]
    if ACTIVITY_TYPES[activity_id] == ACTIVITY_TYPE:
        by_type = activity["activity"]
        if ACTIVITY_TYPE in by_type and activity_id in by_type[ACTIVITY_TYPE]:
            return by_type[ACTIVITY_TYPE][activity_id]["tokenItemId"]
        return None
    return next((
        theme["itemId"]
        for _, theme in activity["actThemes"]
        if theme["type"] == "ACTIVITY" and theme["funcId"] == activity_id
    ), None)


def side_story_local_rewards(activity_id=ACTIVITY_ID):
    if REWARDS_CONFIG in const_json_loader:
        config = const_json_loader[REWARDS_CONFIG]
        if activity_id in config:
            return config[activity_id]


def is_side_story_token(stage, item):
    activity_id = side_story_stage_activity(stage["stageId"])
    return (
        item["type"] == "ACTIVITY_ITEM"
        and activity_id is not None
        and item["id"] == side_story_token_id(activity_id)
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


def sync_side_story_coin(player_data, coin, activity_id=ACTIVITY_ID):
    # The activity and mission screens read this field. The shop wallet owns the balance.
    activities = player_data["activity"]
    activity_type = ACTIVITY_TYPES[activity_id]
    if activity_type not in activities:
        activities[activity_type] = {}
    side_stories = activities[activity_type]
    if activity_id not in side_stories:
        side_stories[activity_id] = {"favorList": [], "news": {}, "campaignCnt": 0} if activity_type == ACTIVITY_TYPE else {}
    state = side_stories[activity_id]
    if "coin" not in state or state["coin"] != coin:
        state["coin"] = coin
    return state


def _refresh_act45side_state(player_data, state, timestamp):
    data = const_json_loader[ACTIVITY_TABLE]["activity"]["TYPE_ACT45SIDE"]["act45side"]
    stages = player_data["dungeon"]["stages"]

    def passed(stage_id):
        return stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]

    if "favorList" not in state:
        state["favorList"] = []
    platform_unlocked = passed(data["constData"]["entryStageId"])
    if "platformUnlock" not in state or (platform_unlocked and not state["platformUnlock"]):
        state["platformUnlock"] = platform_unlocked
    for field, rows, key, unlocked in (
        ("charState", data["charData"], "charId", lambda row: passed(row["unlockStageId"])),
        ("mailState", data["mailData"], "mailId", lambda row: row["sendTime"] <= timestamp),
    ):
        if field not in state:
            state[field] = {}
        for _, row in rows:
            item = row[key]
            if item not in state[field] or (state[field][item] == 0 and unlocked(row)):
                state[field][item] = int(unlocked(row))


def moon_activity_data():
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPES[MOON_ACTIVITY_ID]][MOON_ACTIVITY_ID]


def moon_spread_cards(state, count):
    card_map = state["cardMap"]
    collected = [card_id for card_id, _ in moon_activity_data()["cards"] if card_map[card_id] == MOON_CARD_COLLECTED]
    if len(collected) < count:
        return []
    return [{"id": card_id, "upright": bool(getrandbits(1))} for card_id in sample(collected, count)]


def refresh_moon_activity(player_data, state):
    config = moon_activity_data()
    stages = player_data["dungeon"]["stages"]

    def passed(stage_id):
        return stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]

    for field, default in (("favorList", []), ("cardMap", {}), ("spreads", {}), ("rewardState", MOON_REWARD_LOCKED)):
        if field not in state:
            state[field] = default
    outer_open = passed(config["constData"]["divinationUnlockStageId"])
    if "outerOpen" not in state or (outer_open and not state["outerOpen"]):
        state["outerOpen"] = outer_open

    cards = state["cardMap"]
    for card_id, card in config["cards"]:
        if card_id not in cards:
            cards[card_id] = MOON_CARD_LOCKED
        if cards[card_id] == MOON_CARD_LOCKED and passed(card["unlockStageId"]):
            cards[card_id] = MOON_CARD_AVAILABLE

    spreads = state["spreads"]
    for spread_id, _ in config["spreads"]:
        if spread_id not in spreads:
            spreads[spread_id] = {"state": MOON_SPREAD_LOCKED, "cards": []}
    for spread_id, spread in config["spreads"]:
        record = spreads[spread_id]
        prerequisite = spread["unlockSpreadId"]
        if (
            record["state"] < MOON_SPREAD_AVAILABLE and state["outerOpen"]
            and (not spread["unlockStageId"] or passed(spread["unlockStageId"]))
            and (not prerequisite or spreads[prerequisite]["state"] == MOON_SPREAD_COMPLETE)
        ):
            record["state"] = MOON_SPREAD_AVAILABLE
        count = len(spread["spreadInfoList"])
        if record["state"] == MOON_SPREAD_AVAILABLE and len(record["cards"]) != count:
            if layout := moon_spread_cards(state, count):
                # The native reveal button requires every slot to have a card model.
                record["cards"] = layout
    if state["rewardState"] == MOON_REWARD_LOCKED and all(
        spreads[spread_id]["state"] == MOON_SPREAD_COMPLETE
        for spread_id, spread in config["spreads"] if spread["availTimesDivination"] != -1
    ):
        state["rewardState"] = MOON_REWARD_AVAILABLE


def collect_moon_cards(player_data, battle_times):
    wallet = side_story_wallet(player_data, side_story_shop_id(MOON_ACTIVITY_ID))
    state = sync_side_story_coin(player_data, wallet["coin"], MOON_ACTIVITY_ID)
    refresh_moon_activity(player_data, state)
    cards = state["cardMap"]
    available = [card_id for card_id, status in cards if status == MOON_CARD_AVAILABLE]
    for card_id in sample(available, min(battle_times, len(available))):
        cards[card_id] = MOON_CARD_COLLECTED


def grant_side_story_token(player_data, item_id, count):
    if count <= 0:
        return False
    for activity_id in ACTIVITY_TYPES:
        if item_id == side_story_token_id(activity_id) and (shop_id := side_story_shop_id(activity_id)):
            wallet = side_story_wallet(player_data, shop_id)
            wallet["coin"] += count
            sync_side_story_coin(player_data, wallet["coin"], activity_id)
            return True
    return False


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
        and zone_id in locations and locations[zone_id] == side_story_stage_activity(stage_id)
    ):
        windows = stages[stage_id], zones[zone_id]
        if all(window is not None and "startTs" in window and "endTs" in window for window in windows):
            return windows


def current_side_story_battle_end(activity_id=ACTIVITY_ID):
    basic = side_story_basic(activity_id)
    window = active_reopen()
    if basic is not None and activity_id == (window.activity_id if window else ACTIVITY_ID):
        return window.battle_end if window else basic["endTime"]


def side_story_stage_is_open(stage, timestamp, *, battle_end=None):
    activity_id = side_story_stage_activity(stage["stageId"])
    basic = side_story_basic(activity_id)
    if basic is None:
        return False
    original_end = basic["endTime"]
    end = current_side_story_battle_end(activity_id) if battle_end is None else battle_end
    if end is None or not _within(timestamp, basic["startTime"], end):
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
    activity_id = active_side_story_id()
    if not side_story_rewards_open(timestamp, activity_id):
        return
    shop_id = side_story_shop_id(activity_id)
    coin = side_story_wallet(player_data, shop_id)["coin"] if shop_id else 0
    state = sync_side_story_coin(player_data, coin, activity_id)
    if activity_id == "act45side":
        _refresh_act45side_state(player_data, state, timestamp)
    elif activity_id == MOON_ACTIVITY_ID:
        refresh_moon_activity(player_data, state)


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
    stage_ids = {stage_id for stage_id, _ in stages if side_story_stage_activity(stage_id) == ACTIVITY_ID}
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
