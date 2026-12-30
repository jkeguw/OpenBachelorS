import re

from ..const.filepath import STAGE_TABLE, ZONE_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..mission.missions import grant_mission_reward
from .stage import has_cleared_opening_stage


# The Chapter 12 release notice opens permit acquisition at 16:00 UTC+8.
LOGISTICS_PERMIT_AWARD_START = 1_680_768_000
# The official mission text names the enemy whose event has to happen.
RECORD_MISSION_ENEMY_PATTERN = re.compile(r"事件的([A-Za-z0-9_]+)事件id组")
RECORD_MISSION_TARGET = 1


def record_mission_stages():
    """The chapter records that need more than a cleared stage."""
    table = const_json_loader[ZONE_TABLE]
    return table["zoneMetaData"]["ZoneRecordMissionData"].copy()


def record_mission_enemy_id(mission):
    desc = mission["templateDesc"] if "templateDesc" in mission else ""
    match = RECORD_MISSION_ENEMY_PATTERN.search(desc)
    return match.group(1) if match else None


def _summary_enemy_counts(summary):
    from .opening_equipment import opening_battle_stats

    statistics = opening_battle_stats(summary).get("enemyStats")
    counts = {}
    if not isinstance(statistics, list):
        return counts
    for row in statistics:
        if not isinstance(row, dict) or not isinstance(row.get("Key"), dict):
            continue
        key, value = row["Key"], row.get("Value")
        if key.get("counterType") not in ("ENCOUNTER", 3) or type(value) is not int or value <= 0:
            continue
        enemy_id = key.get("enemyId")
        if isinstance(enemy_id, str):
            counts[enemy_id] = counts.get(enemy_id, 0) + value
    return counts


def record_mission_progress(player_data, stage_id, *, cleared, enemy_counts=None):
    """Track the extra chapter record missions such as the Chapter 12 scout.

    The official records of Chapter 12 ask for a three star clear of a tough
    stage and for the scout event of that stage to happen at least once.
    """
    missions = record_mission_stages()
    mission = missions.get(stage_id)
    if mission is None or not cleared:
        return False
    enemy_id = record_mission_enemy_id(mission)
    if enemy_id is None:
        return False
    counts = enemy_counts or {}
    if counts.get(enemy_id, 0) < RECORD_MISSION_TARGET:
        return False

    mainline = player_data["mainline"]
    if "additionalMission" not in mainline:
        mainline["additionalMission"] = {}
    progress = mainline["additionalMission"]
    if stage_id in progress:
        entry = progress[stage_id]
        if "state" in entry and entry["state"] > 0:
            return False
    progress[stage_id] = {
        "state": 1,
        "process": {"target": RECORD_MISSION_TARGET, "value": RECORD_MISSION_TARGET},
    }
    return True


def sync_opening_record_missions(player_data, stage_id, complete_state, summary):
    """Update the record missions after a battle of the mission stage."""
    from .opening_quest import COMPLETE

    if complete_state < COMPLETE:
        return False
    return record_mission_progress(
        player_data,
        stage_id,
        cleared=True,
        enemy_counts=_summary_enemy_counts(summary),
    )


def backfill_opening_record_missions(player_data):
    """Recover the record missions from the clears that are already recorded."""
    stages = player_data["dungeon"]["stages"]
    archive = player_data["dexNav"]["enemy"]["stage"]
    for stage_id, mission in record_mission_stages().items():
        if stage_id not in stages or stages[stage_id]["state"] < 3:
            continue
        enemy_id = record_mission_enemy_id(mission)
        encountered = archive[stage_id] if stage_id in archive else []
        if isinstance(encountered, dict):
            enemy_ids = list(encountered)
        else:
            enemy_ids = [value for _, value in encountered]
        counts = {enemy_id: 1} if enemy_id is not None and enemy_id in enemy_ids else {}
        record_mission_progress(player_data, stage_id, cleared=True, enemy_counts=counts)


def _reward_available(player_data, mainline, stage_id, missions):
    if stage_id not in missions:
        return has_cleared_opening_stage(player_data, stage_id)
    if "additionalMission" not in mainline:
        return False
    progress = mainline["additionalMission"]
    return stage_id in progress and progress[stage_id]["state"] > 0


def _grant_record_reward(player_data, reward, items, timestamp):
    item_id, kind = reward["id"], reward["type"]
    if kind == "LIMITED_BUFF":
        event = const_json_loader[STAGE_TABLE]["overrideDropInfo"][item_id]
        start_ts = event["startTs"]
        if item_id == "Logistics_Special_Permit":
            start_ts = max(start_ts, LOGISTICS_PERMIT_AWARD_START)
        if start_ts <= timestamp <= event["endTs"]:
            stock = player_data["limitedBuff"]["inventory"]
            if item_id not in stock:
                stock[item_id] = {"ts": event["endTs"], "count": 0}
            stock[item_id]["count"] += reward["count"]
            items.append(reward.copy())
    else:
        grant_mission_reward(player_data, reward, items)


def claimable_chapter_records(player_data, stage_ids=None):
    """{stage id: reward rows} of the reached and unclaimed chapter records, of the listed stages or of all."""
    table = const_json_loader[ZONE_TABLE]
    missions = table["zoneMetaData"]["ZoneRecordMissionData"]
    mainline = player_data["mainline"]
    claimed = mainline["record"]
    stage_rewards = {}
    wanted = None if stage_ids is None else set(stage_ids)
    for zone_id, registered_ids in table["zoneRecordRewardData"]:
        registered = {stage_id for _, stage_id in registered_ids}
        if wanted is not None:
            registered &= wanted
        if not registered:
            continue
        for _, record in table["zoneRecordGroupedData"][zone_id]["records"]:
            for _, row in record["rewards"]:
                stage_id = row["bindStageId"]
                if stage_id in registered and row["recordReward"]:
                    stage_rewards[stage_id] = row["recordReward"]

    return {
        stage_id: stage_rewards[stage_id]
        for stage_id in dict.fromkeys(stage_rewards if stage_ids is None else stage_ids)
        if stage_id in stage_rewards and stage_id not in claimed
        and _reward_available(player_data, mainline, stage_id, missions)
    }


def claim_opening_chapter_records(player_data, stage_ids):
    eligible = claimable_chapter_records(player_data, stage_ids)
    if not eligible:
        return None

    claimed = player_data["mainline"]["record"]
    timestamp = int(faketime())
    items = []
    for stage_id, rewards in eligible.items():
        for _, reward in rewards:
            _grant_record_reward(player_data, reward, items, timestamp)
        claimed[stage_id] = 1
    return items
