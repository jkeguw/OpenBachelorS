from fastapi.responses import JSONResponse

from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_roguelike import RUN_PROGRESS


BLACKFLOW_SCRAP = "blackflowScrap"
BLACKFLOW_WHEEL = "rogue_6_scrap_M_01"
BLACKFLOW_WHEEL_PRICE = 2


def scrap_catalogue():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["scrap"]


def new_blackflow_scrap(player_data):
    player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_SCRAP] = {
        "nextNumber": 1, "discarded": [],
    }
    return {"activeVehicle": {"isWalk": True}, "inventory": {}, "limit": 10}


def blackflow_scrap_progress(player_data):
    return player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_SCRAP)


def add_blackflow_wheel(scrap, progress):
    inventory = scrap["inventory"]
    number = progress["nextNumber"]
    while f"s_{number}" in inventory:
        number += 1
    inst_id = f"s_{number}"
    progress["nextNumber"] = number + 1
    definition = scrap_catalogue()["moveScrapData"][BLACKFLOW_WHEEL]
    inventory[inst_id] = {
        "instId": inst_id, "id": BLACKFLOW_WHEEL, "value": definition["sellPrice"],
        "useCnt": 0, "ts": int(faketime()),
    }


def wheel_step_cost(item, origin, destination, target_type):
    if item["id"] != BLACKFLOW_WHEEL or not target_type or origin == destination:
        return None
    catalogue = scrap_catalogue()
    wheel = catalogue["moveScrapData"][BLACKFLOW_WHEEL]
    if item["useCnt"] >= wheel["count"]:
        return None
    kinds = wheel["node"].copy()
    if "ALL" not in kinds and target_type not in kinds:
        return None
    column = destination["x"] - origin["x"]
    row = destination["y"] - origin["y"]
    for _, offset in catalogue["moveScrapRangeData"][wheel["range"]]["grids"]:
        if offset["col"] == column and offset["row"] == row:
            return wheel["step"]


def current_blackflow_scrap(player_data):
    if not player_data.is_opening or blackflow_scrap_progress(player_data) is None:
        return None
    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"]:
        return None
    current = rogue["current"]
    if current["game"]["theme"] == "rogue_6" and "scrap" in current["module"]:
        return current["module"]["scrap"]


def scrap_replay(vehicle, discarded=None):
    active = vehicle.copy()
    removed = {}
    if "instId" not in active:
        removed["activeVehicle"] = ["instId"]
    if discarded is not None:
        removed["inventory"] = [discarded]
    return JSONResponse({"playerDataDelta": {
        "modified": {"rlv2": {"current": {"module": {"scrap": {"activeVehicle": active}}}}},
        "deleted": {"rlv2": {"current": {"module": {"scrap": removed}}}} if removed else {},
    }})


def walk_blackflow_vehicle(vehicle):
    vehicle["isWalk"] = True
    if "instId" in vehicle:
        del vehicle["instId"]


def change_blackflow_vehicle(player_data, payload):
    scrap = current_blackflow_scrap(player_data)
    walk = payload.get("toWalk")
    if scrap is None or walk not in (0, 1):
        return {"result": 1, "error": "Unavailable Blackflow vehicle change"}
    vehicle = scrap["activeVehicle"]
    if walk:
        if vehicle["isWalk"] and "instId" not in vehicle:
            return scrap_replay(vehicle)
        walk_blackflow_vehicle(vehicle)
        return {}

    inventory = scrap["inventory"]
    inst_id = payload.get("scrapInstId")
    if not isinstance(inst_id, str) or inst_id not in inventory:
        return {"result": 1, "error": "Unavailable Blackflow vehicle"}
    item = inventory[inst_id]
    moves = scrap_catalogue()["moveScrapData"]
    item_id = item["id"]
    if item_id not in moves or item["useCnt"] >= moves[item_id]["count"]:
        return {"result": 1, "error": "Unavailable Blackflow vehicle"}
    if not vehicle["isWalk"] and "instId" in vehicle and vehicle["instId"] == inst_id:
        return scrap_replay(vehicle)
    vehicle["isWalk"] = False
    vehicle["instId"] = inst_id
    return {}


def discard_blackflow_scrap(player_data, payload):
    scrap = current_blackflow_scrap(player_data)
    inst_id = payload.get("instId")
    if scrap is None or not isinstance(inst_id, str):
        return {"result": 1, "error": "Unavailable Blackflow scrap"}
    progress = blackflow_scrap_progress(player_data)
    inventory = scrap["inventory"]
    vehicle = scrap["activeVehicle"]
    if inst_id not in inventory:
        if inst_id in progress["discarded"]:
            return scrap_replay(vehicle, inst_id)
        return {"result": 1, "error": "Unavailable Blackflow scrap"}
    del inventory[inst_id]
    progress["discarded"].append(inst_id)
    if "instId" in vehicle and vehicle["instId"] == inst_id:
        walk_blackflow_vehicle(vehicle)
    return {}
