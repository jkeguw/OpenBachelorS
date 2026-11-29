from ..const.filepath import RETRO_TABLE
from .const_json_loader import const_json_loader
from .opening_guide import STAGE_STATES


RETRO_UNLOCK_STAGE = "main_01-10"
RETRO_COIN_WEEK = "opening_retro_coin_week"
GRANI_RETRO_ID = "permanent_sidestory_1_Grani_And_The_Treasure_Of_Knights"
GRANI_TRAIL_REWARDS = {
    "trailReward_sidestory_1_1": ("CHAR", "char_220_grani"),
    "trailReward_sidestory_1_2": ("VOUCHER_FULL_POTENTIAL", "voucher_full_grani"),
}


def opening_retro_trail(retro_id):
    trails = const_json_loader[RETRO_TABLE]["retroTrailList"]
    if retro_id in trails:
        trail = trails[retro_id]
        if retro_id == GRANI_RETRO_ID or any(
            row["rewardItem"]["type"] == "CHAR_SKIN" for _, row in trail["trailRewardList"]
        ):
            return trail


def opening_retro_reward_supported(retro_id, reward):
    item = reward["rewardItem"]
    return item["type"] in ("CHAR_SKIN", "PLAYER_AVATAR") or (
        retro_id == GRANI_RETRO_ID
        and GRANI_TRAIL_REWARDS.get(reward["trailRewardId"]) == (item["type"], item["id"])
    )


def opening_retro_available(player_data):
    stages = player_data["dungeon"]["stages"]
    return RETRO_UNLOCK_STAGE in stages and stages[RETRO_UNLOCK_STAGE]["state"] >= STAGE_STATES["PASS"]


def opening_retro_opened(player_data, retro_id):
    blocks = player_data["retro"]["block"]
    return retro_id in blocks and blocks[retro_id]["open"]


def refresh_opening_retro_coins(player_data, timestamp):
    if not opening_retro_available(player_data):
        return
    from .opening_mission import opening_mission_day

    data = const_json_loader[RETRO_TABLE]
    level = player_data["status"]["level"]
    limit = max(count for min_level, count in data["retroCoinMaxOfLevels"] if level >= int(min_level))
    day = opening_mission_day(timestamp)
    week = day - (day + 3) % 7
    extra = player_data.extra_save.save_obj
    retro = player_data["retro"]
    if retro["coin"] < limit and extra.get(RETRO_COIN_WEEK, -1) < week:
        retro["coin"] = min(limit, retro["coin"] + data["retroCoinPerWeek"])
        extra[RETRO_COIN_WEEK] = week


def unlock_opening_retro(player_data, retro_id, timestamp):
    if not opening_retro_available(player_data) or opening_retro_trail(retro_id) is None:
        return False
    if opening_retro_opened(player_data, retro_id):
        return True
    table = const_json_loader[RETRO_TABLE]
    retro = player_data["retro"]
    cost = table["retroUnlockCost"]
    if timestamp < table["retroActList"][retro_id]["startTime"] or retro["coin"] < cost:
        return False
    retro["coin"] -= cost
    retro["block"][retro_id] = {"locked": 0, "open": 1}
    return True


def opened_retro_stages(player_data):
    blocks = player_data["retro"]["block"]
    opened = {retro_id for retro_id, block in blocks if block["open"] and opening_retro_trail(retro_id)}
    if not opened:
        return {}
    table = const_json_loader[RETRO_TABLE]
    retro_zones = {zone_id for zone_id, retro_id in table["zoneToRetro"] if retro_id in opened}
    return {
        stage_id: stage
        for stage_id, stage in table["stageList"]
        if stage["zoneId"] in retro_zones
    }


def opened_retro_stage(player_data, stage_id):
    table = const_json_loader[RETRO_TABLE]
    stages = table["stageList"]
    if stage_id in stages:
        stage = stages[stage_id]
        retro_id = table["zoneToRetro"][stage["zoneId"]]
        if opening_retro_opened(player_data, retro_id) and opening_retro_trail(retro_id):
            return stage


def opening_retro_stars(player_data, trail):
    records = player_data["dungeon"]["stages"]
    stages = const_json_loader[RETRO_TABLE]["stageList"]
    stars = 0
    for _, stage_id in trail["stageList"]:
        if stage_id not in records:
            continue
        state = records[stage_id]["state"]
        if state < STAGE_STATES["PASS"]:
            continue
        # The separate challenge record adds one badge to the normal stage's stars.
        stars += 1 if stages[stage_id]["difficulty"] == "FOUR_STAR" else state
    return stars
