import random

from .opening_roguelike_blackflow_scrap import scrap_catalogue


BLACKFLOW_WEATHER = "blackflowWeather"
WEATHER_MIN_GRADE = 2
WEATHER_STORAGE = "rogue_6_weather_5"
WEATHER_CHANCES = (
    (12, {1: 10, 2: 20, 3: 40, 4: 40, 5: 40, 6: 30}),
    (6, {1: 10, 2: 20, 3: 30, 4: 30, 5: 30, 6: 30}),
    (WEATHER_MIN_GRADE, {1: 0, 2: 10, 3: 15, 4: 20, 5: 20, 6: 0}),
)
WEATHER_RANGE_GRADE = 12
# Storage tier: (removed shop slots, sale percent).
WEATHER_STORAGE_TIERS = {"a": (1, 90), "b": (2, 70), "c": (3, 50)}
WEATHER_CLEAR_RELICS = {"rogue_6_band_15": 1, "rogue_6_band_16": 2, "rogue_6_band_25": 4}
WEATHER_CLEAR_STEPS = 2


def blackflow_weather_chance(grade, floor):
    for minimum, chances in WEATHER_CHANCES:
        if grade >= minimum:
            return chances.get(floor, 0)
    return 0


def blackflow_weather_tier(grade):
    return "a" if grade < 6 else "b" if grade < 12 else "c"


def blackflow_weather_area(nodes, eye_id, grade):
    range_id = "r-5" if grade >= WEATHER_RANGE_GRADE else "r-3"
    centre = nodes[eye_id]["pos"]
    offsets = {
        (offset["col"], offset["row"])
        for _, offset in scrap_catalogue()["moveScrapRangeData"][range_id]["grids"]
    }
    return sorted(
        node_id for node_id, node in nodes.items()
        if (node["pos"]["x"] - centre["x"], node["pos"]["y"] - centre["y"]) in offsets
    )


def blackflow_weather_roll(map_seed, floor, grade):
    return random.Random(f"{map_seed}:{floor}:weather").random() * 100 < blackflow_weather_chance(grade, floor)


def blackflow_weather_plan(zone, *, grade, floor, map_seed, elite_type):
    """Roll the floor's weather once; the eye is its only non-exit elite node."""
    if not blackflow_weather_roll(map_seed, floor, grade):
        return None
    nodes = zone["nodes"]
    eyes = [
        node_id for node_id, node in nodes.items()
        if node["type"] == elite_type and "zone_end" not in node
    ]
    if len(eyes) != 1:
        return None
    return {
        "zoneIndex": zone["index"], "zoneId": zone["id"],
        "mainId": f"{WEATHER_STORAGE}_{blackflow_weather_tier(grade)}", "subId": "",
        "eye": eyes[0], "area": blackflow_weather_area(nodes, eyes[0], grade), "state": "active",
    }


def blackflow_weather_module(state, step=0):
    active = state is not None and state["state"] == "active"
    return {
        "currentMain": state["mainId"] if active else "", "currentSub": state["subId"] if active else "",
        "eye": state["eye"] if active else "",
        "effectArea": dict.fromkeys(state["area"], 1) if active else {},
        "weatherStep": step,
    }


def blackflow_weather_effect(state, *, zone_index, node_id, zone_end):
    if (
        state is None or state["state"] != "active" or state["zoneIndex"] != zone_index
        or zone_end or node_id not in state["area"]
    ):
        return None
    removed_slots, sale_percent = WEATHER_STORAGE_TIERS[state["mainId"][-1]]
    return {"removedSlots": removed_slots, "salePercent": sale_percent}


def blackflow_weather_sale_site(state, *, zone_index, node_id, zone_end):
    """Whether the shop sits in this floor's weather area, active or already cleared."""
    return (
        state is not None and state["state"] in ("active", "cleared") and state["zoneIndex"] == zone_index
        and not zone_end and node_id in state["area"]
    )


def blackflow_weather_clear(state, *, zone_index, node_id, won):
    return (
        won and state is not None and state["state"] == "active"
        and state["zoneIndex"] == zone_index and state["eye"] == node_id
    )


def blackflow_weather_relics(candidate_ids, count, map_seed, zone_index):
    rng = random.Random(f"{map_seed}:{zone_index}:treasure")
    pool = sorted(candidate_ids)
    return rng.sample(pool, min(count, len(pool)))


def warehouse_shop_effect(area, *, floor, zone_index, zone_id, node_id):
    location = {"floor": floor, "zoneIndex": zone_index, "zoneId": zone_id, "nodeId": node_id}
    if area is not None and all(key in area and area[key] == value for key, value in location.items()):
        return {"removedSlots": 1, "salePercent": 90}
    return None


def warehouse_shop_stock(goods, ordinary_relic_ids, ordinary_ticket_ids, removed=1):
    stock = [good.copy() for good in goods]
    for _ in range(removed):
        for removable_ids in (ordinary_relic_ids, ordinary_ticket_ids):
            for index in range(len(stock) - 1, -1, -1):
                good = stock[index]
                if good["itemId"] in removable_ids and good["count"] > 0 and not good.get("_sold"):
                    del stock[index]
                    break
            else:
                continue
            break
    return stock


def warehouse_sale_quote(quote, sale_percent):
    items = [{**item, "gold": item["gold"] * sale_percent // 100} for item in quote["items"]]
    return {**quote, "items": items, "gold": sum(item["gold"] for item in items)}
