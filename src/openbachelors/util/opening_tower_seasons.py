from ..const.filepath import CLIMB_TOWER_TABLE, VERSION_JSON
from .const_json_loader import const_json_loader
from .opening_tower import refresh_opening_tower_period


TOWER_LAYER_REWARDS = "opening_tower_layer_rewards"


def opening_tower_season(timestamp):
    seasons = const_json_loader[CLIMB_TOWER_TABLE]["seasonInfos"]
    configured = const_json_loader[VERSION_JSON]["tower_season"]
    if configured in seasons:
        return seasons[configured]

    for _, season in seasons:
        if season["startTs"] <= timestamp <= season["endTs"]:
            return season
    return max((season for _, season in seasons), key=lambda season: season["startTs"])


def tower_mission_target(mission):
    if mission["template"] == "TowerSettleLayer":
        return int(mission["param"][3])
    if mission["template"] == "TowerRecruit":
        return int(mission["param"][1])
    return 1


def opening_tower_layer_ledger(player_data, table):
    extra = player_data.extra_save.save_obj
    if TOWER_LAYER_REWARDS in extra:
        return extra[TOWER_LAYER_REWARDS]

    tower = player_data["tower"]
    prior_id = tower["season"]["id"]
    seasons = table["seasonInfos"]
    prior_maps = seasons[prior_id]["towers"].copy() if prior_id in seasons else []
    ledger = {"dispatches": {}, "unassignedClaims": {}}
    for tower_id, record in tower["outer"]["towers"]:
        claimed = record["reward"].copy()
        if not claimed:
            continue
        if tower_id in prior_maps:
            ledger["dispatches"].setdefault(prior_id, {})[tower_id] = {"claimed": claimed}
        else:
            ledger["unassignedClaims"][tower_id] = claimed
    extra[TOWER_LAYER_REWARDS] = ledger
    return ledger


def restore_opening_tower_layer_rewards(player_data, ledger, info):
    records = player_data["tower"]["outer"]["towers"]
    dispatches = ledger["dispatches"]
    dispatch_id = info["id"]
    for _, tower_id in info["towers"]:
        if tower_id in ledger["unassignedClaims"]:
            record = dispatches.setdefault(dispatch_id, {}).setdefault(tower_id, {})
            record["claimed"] = ledger["unassignedClaims"].pop(tower_id)
        if tower_id in records:
            claimed = dispatches.get(dispatch_id, {}).get(tower_id, {}).get("claimed", [])
            if records[tower_id]["reward"].copy() != claimed:
                records[tower_id]["reward"] = claimed


def refresh_opening_tower_season(player_data, timestamp):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = opening_tower_season(timestamp)
    ledger = opening_tower_layer_ledger(player_data, table)
    season = player_data["tower"]["season"]
    if season["id"] != info["id"]:
        season["id"] = info["id"]
    if season["finishTs"] != info["endTs"]:
        season["finishTs"] = info["endTs"]

    missions = season["missions"]
    for _, mission_id in table["missionGroup"][info["id"]]["missionIds"]:
        if mission_id not in missions:
            missions[mission_id] = {
                "value": 0,
                "target": tower_mission_target(table["missionData"][mission_id]),
                "hasRecv": False,
            }
    restore_opening_tower_layer_rewards(player_data, ledger, info)
    refresh_opening_tower_period(player_data, timestamp)
    return info
