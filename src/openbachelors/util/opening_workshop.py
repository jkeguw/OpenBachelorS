import random
from collections import Counter

from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_base_decor import opening_furniture_use
from .opening_building import building_error, opening_building_available
from .opening_drops import grant_battle_item
from .opening_production import active_production_skills


DIRECT_BYPRODUCT_SKILLS = {
    "workshop_proc_probability", "workshop_proc_probability&ext", "workshop_formula_probability",
}


def roll_opening_workshop_byproducts(player_data, worker_id, formula, times):
    config = const_json_loader[BUILDING_DATA]
    troop = player_data["troop"]["chars"]
    if (
        worker_id is None or worker_id not in troop
        or player_data["building"]["chars"][worker_id]["ap"] <= config["tiredApThreshold"]
        or not formula["extraOutcomeRate"]
    ):
        return []
    group = formula["extraOutcomeGroup"].copy()
    if not group:
        return []
    bonus = 0
    for skill_id, _ in active_production_skills(config, troop[worker_id], "WORKSHOP"):
        buff = config["buffs"][skill_id]
        if (
            skill_id.split("[", 1)[0] in DIRECT_BYPRODUCT_SKILLS
            and formula["formulaType"] in buff["targets"].copy()
        ):
            bonus += buff["efficiency"]
    chance = min(1, formula["extraOutcomeRate"] * (1 + bonus / 100))
    weights = [entry["weight"] for entry in group]
    counts = Counter()
    for _ in range(times):
        if random.random() < chance:
            entry, = random.choices(group, weights)
            counts[entry["itemId"]] += entry["itemCount"]
    additional = [
        {"type": "MATERIAL", "id": item_id, "count": count} for item_id, count in counts.items()
    ]
    for item in additional:
        grant_battle_item(player_data, item)
    return additional


def decompose_opening_furniture(player_data, item_id, times):
    building = player_data["building"]
    if not opening_building_available(player_data) or not any(
        slot["roomId"] == "WORKSHOP" and slot["state"] == 2
        for _, slot in building["roomSlots"]
    ):
        return building_error("Workshop is unavailable", "building_workshop_unavailable")
    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    if times <= 0 or item_id not in furniture or not furniture[item_id]["canBeDestroy"]:
        return building_error("Furniture cannot be dismantled", "building_furniture_not_decomposable")
    definition = furniture[item_id]
    product_id, count = definition["processedProductId"], definition["processedProductCount"]
    if not product_id or count <= 0:
        return building_error("Furniture cannot be dismantled", "building_furniture_not_decomposable")
    owned = building["furniture"]
    placed = opening_furniture_use(building)[item_id]
    if item_id not in owned or owned[item_id]["count"] - placed < times:
        return building_error("Not enough idle furniture", "building_furniture_insufficient")
    owned[item_id]["count"] -= times
    owned[item_id]["inUse"] = placed
    product = {"type": "MATERIAL", "id": product_id, "count": count * times}
    grant_battle_item(player_data, product)
    return {"results": product}
