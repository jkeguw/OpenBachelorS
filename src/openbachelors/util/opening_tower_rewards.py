from ..const.filepath import CLIMB_TOWER_TABLE
from .const_json_loader import const_json_loader
from .opening_mission import grant_mission_reward
from .opening_tower_records import tower_record
from .opening_tower_seasons import (
    opening_tower_layer_ledger,
    opening_tower_season,
    refresh_opening_tower_season,
    tower_mission_target,
)


def record_opening_tower_dispatch_progress(
    player_data, timestamp, *, season_id, tower_id, is_hard,
    cleared_layers, counted_missions, source, previously_cleared=0,
):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = opening_tower_season(timestamp)
    if (
        not cleared_layers or season_id != info["id"]
        or tower_id not in info["towers"].copy()
    ):
        return
    if source == "sweep" and info["startTs"] < table["detailConst"]["recordNoResetStartTime"]:
        return

    ledger = opening_tower_layer_ledger(player_data, table)
    dispatch = ledger["dispatches"].setdefault(season_id, {})
    recorded_map = dispatch.setdefault(tower_id, {})
    if cleared_layers > recorded_map.get("cleared", 0):
        recorded_map["cleared"] = cleared_layers

    stages = table["towers"][tower_id]["hardLevels" if is_hard else "levels"]
    full_clear = bool(stages) and cleared_layers == len(stages)
    difficulty = "HARD" if is_hard else "NORMAL"
    missions = player_data["tower"]["season"]["missions"]
    for _, mission_id in table["missionGroup"][season_id]["missionIds"]:
        if mission_id in counted_missions:
            continue
        rule = table["missionData"][mission_id]
        template = rule["template"]
        if source == "settlement":
            matches = template == "TowerSettlePass" and full_clear and rule["bindTowerId"] == tower_id
        else:
            matches = template == "TowerSettleLayer" and (
                difficulty in rule["param"][1].split(",")
                and previously_cleared < int(rule["param"][2]) <= cleared_layers
            )
        if not matches:
            continue

        target = tower_mission_target(rule)
        if mission_id not in missions:
            missions[mission_id] = {"value": 0, "target": target, "hasRecv": False}
        state = missions[mission_id]
        if not state["hasRecv"] and state["value"] < target:
            state["value"] += 1
            state["target"] = target
        counted_missions.append(mission_id)


def claim_opening_tower_layers(player_data, timestamp, tower_id, layer_numbers):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = refresh_opening_tower_season(player_data, timestamp)
    if tower_id not in info["towers"].copy():
        return []

    ledger = opening_tower_layer_ledger(player_data, table)
    dispatch_id = info["id"]
    history = ledger["dispatches"].get(dispatch_id, {}).get(tower_id, {})
    cleared = history.get("cleared", 0)
    records = player_data["tower"]["outer"]["towers"]
    if (
        info["startTs"] >= table["detailConst"]["recordNoResetStartTime"]
        and tower_id in info["replicatedTowers"].copy() and tower_id in records
    ):
        record = records[tower_id]
        cleared = max(cleared, record["best"], record["hardBest"])
    prior_claims = history.get("claimed", [])
    claimed = prior_claims.copy()
    items = []
    for _, row in table["towers"][tower_id]["taskInfo"]:
        level = row["levelNum"]
        if level > cleared or level not in layer_numbers or level in claimed:
            continue
        for _, reward in row["rewards"]:
            grant_mission_reward(player_data, reward, items)
        claimed.append(level)
    if claimed != prior_claims:
        claimed.sort()
        record = ledger["dispatches"].setdefault(dispatch_id, {}).setdefault(tower_id, {})
        record["claimed"] = claimed
        tower_record(player_data, tower_id)["reward"] = claimed
    return items


def claim_opening_tower_missions(player_data, timestamp, mission_ids):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = refresh_opening_tower_season(player_data, timestamp)
    group = table["missionGroup"][info["id"]]
    missions = player_data["tower"]["season"]["missions"]
    items = []
    for _, mission_id in group["missionIds"]:
        if mission_id not in mission_ids:
            continue
        rule = table["missionData"][mission_id]
        entry = missions[mission_id]
        if entry["hasRecv"] or entry["value"] < tower_mission_target(rule):
            continue
        for _, reward in rule["rewards"]:
            grant_mission_reward(player_data, reward, items)
        entry["hasRecv"] = True
    return items
