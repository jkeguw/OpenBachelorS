from collections import Counter

from .opening_mission import copy_mission_state
from .opening_reclamation_v2_base_animal import (
    MOTH_CAPTURE_ITEM, MOTH_PEN_ENEMY, MOTH_PEN_ITEM, MOTH_PEN_NODE, MOTH_PEN_POSITION,
    MOTH_PRODUCT_ITEM, moth_pen_eligible, moth_pen_product,
)
from .opening_reclamation_v2_economy import add_balance, can_afford, debit, economy_error


PLACE = 1
UPGRADE = 2
WITHDRAW = 3
REPAIR = 4
REPAIR_ALL = 5
PLACE_ANIMAL = 6
HOME_TYPES = (1, 2, 14)
PLANTER = "sandbox_1_building_1"
WHEAT = "sandbox_1_wheat"
DRY = 1
MOTH_PEN_KEY = "baseMothPen"
_MOTH_PEN_STAGE = "sandbox_1_27"


def _moth_pen(buildings):
    return next((
        row for row in buildings
        if row["key"] == MOTH_PEN_ITEM and row["pos"] == list(MOTH_PEN_POSITION)
    ), None)


def _moth_room():
    return {"room": 0, "enemy": [{"id": MOTH_PEN_ENEMY, "count": 1}]}


def _without_moth(animals):
    moth_room = _moth_room()
    return [room for room in animals if room != moth_room]


def clear_destroyed_moth_pen(world, stage):
    if not world.extra.get(MOTH_PEN_KEY) or world.theme["status"]["isChallenge"]:
        return
    if _moth_pen(stage["building"].copy()) is None:
        # Battle destruction does not use the voluntary withdrawal refund.
        stage["animal"] = _without_moth(stage["animal"].copy())
        world.extra.pop(MOTH_PEN_KEY)


def _base_buildings(world):
    main = world.theme["main"]
    home = world.detail["mapData"][world._game()["mapId"]]["centerNodeId"]
    if "stage" not in main:
        return ()
    return main["stage"]["node"][home]["building"]


def _upgrade_ready(world, conditions):
    for _, condition in conditions:
        args = condition["param"]
        if condition["limitCond"] == "DayCross":
            if world._game()["day"] <= int(args[0]):
                return False
        elif condition["limitCond"] == "HomeBuildingHas":
            count = sum(
                row["key"] == args[1] and row["hpRatio"] > 0
                for _, row in _base_buildings(world)
            )
            if count < int(args[0]):
                return False
        else:
            return False
    return True


def _shop_slots(detail, *, racing=False):
    items = ("sandbox_1_wood", "sandbox_1_water", "sandbox_1_stone",
             "sandbox_1_crab", "sandbox_1_wheat")
    if racing:
        items += (detail["racingData"]["constData"]["slugItemId"],)
    choices = {}
    for _, row in detail["shopGoodData"]:
        item = row["itemId"]
        if item in items and row["itemPoolId"].startswith("gold_common"):
            if item not in choices or (row["value"], row["goodId"]) < (
                choices[item]["value"], choices[item]["goodId"],
            ):
                choices[item] = row
    return [
        {"goodId": row["goodId"], "stock": row["stock"], "sortId": index,
         "oriPrice": row["value"], "nowPrice": row["value"]}
        for index, item in enumerate(items) if (row := choices.get(item)) is not None
    ]


def advance_v2_base(world, detail, day, interval):
    shop = world.get("shop")
    if shop and shop["unlock"] and (day - 1) % interval == 0:
        shop["day"] = day
        racing = world.get("racing", {})
        shop["slots"] = _shop_slots(detail, racing=racing.get("unlock", False))
    troop = world["troop"]
    foods = troop.get("food", {})
    expires = [char for char, row in foods.items() if 0 <= row["day"] <= day]
    for char in expires:
        del foods[char]
        if world.get("buff"):
            world["buff"]["rune"]["char"].pop(char, None)
    main = world["main"]
    stages = main.get("stage", {}).get("node", {})
    home = detail["mapData"][main["game"]["mapId"]]["centerNodeId"]
    if home not in stages:
        return
    stage = stages[home]
    products = []
    if main["map"]["season"]["type"] != DRY:
        wheat = 2 * sum(row["key"] == PLANTER and row["hpRatio"] > 0 for row in stage["building"])
        if wheat:
            products.append({"itemId": WHEAT, "count": wheat})
    if home == MOTH_PEN_NODE and world.get(MOTH_PEN_KEY):
        pen = _moth_pen(stage["building"])
        poultry = moth_pen_product(
            ordinary=True, occupied=_moth_room() in stage.get("animal", []),
            pen_health=pen["hpRatio"] if pen else 0,
        )
        if poultry:
            products.append({"itemId": MOTH_PRODUCT_ITEM, "count": poultry})
    for product in products:
        add_balance(world["bag"]["material"], product["itemId"], product["count"])
    if products:
        main["report"]["daily"]["baseProduct"] = products


def upgrade_base(world, _request):
    theme = world.theme
    base = theme["base"]
    level = base["baseLv"]
    upgrades = world.detail["baseUpdate"]
    if level >= len(upgrades):
        return economy_error("Reclamation base is already at maximum level")
    row = upgrades[level]
    if not _upgrade_ready(world, row["conditions"]):
        return economy_error("Reclamation base upgrade prerequisite is incomplete")
    bag = theme["bag"]["material"]
    costs = row["items"].copy()
    if not can_afford(bag, costs):
        return economy_error("Not enough Reclamation materials")
    debit(bag, costs)
    base["baseLv"] = row["baseLevel"]
    if level == 1:
        base["portableUnlock"] = base["outpostUnlock"] = True
        theme["shop"] = {"unlock": True, "day": world._game()["day"],
                         "slots": _shop_slots(world.detail, racing=theme["racing"]["unlock"])}
        graph = world.detail["mapData"][world._game()["mapId"]]
        nodes = theme["main"]["map"]["node"]
        portable = graph["monthModeNodeId"]
        if portable in nodes and nodes[portable]["state"] < 2:
            nodes[portable]["state"] = 2
    return {}


def _position(operation):
    pos = operation.get("pos")
    if not isinstance(pos, dict) or type(pos.get("row")) is not int or type(pos.get("col")) is not int:
        return
    return [pos["row"], pos["col"]]


def _repair(rows, detail, coins, currency):
    damaged = [row for row in rows if row["hpRatio"] < 10000]
    recipes = detail["craftItemData"]
    if any(row["key"] not in recipes for row in damaged):
        return False
    cost = sum(recipes[row["key"]]["repairCost"] for row in damaged)
    if coins[currency] < cost:
        return False
    coins[currency] -= cost
    for row in damaged:
        row["hpRatio"] = 10000
    return True


def _apply_operation(operation, buildings, inventory, materials, coins, detail, home):
    kind = operation.get("type")
    currency = detail["basicConst"]["goldItemId"]
    if kind == REPAIR_ALL:
        return _repair(buildings, detail, coins, currency)
    point = _position(operation)
    if point is None:
        return False
    current = next((row for row in buildings if row["pos"] == point), None)
    requested = operation.get("buildingId")
    recipes = detail["craftItemData"]
    if kind == PLACE:
        if (
            current is not None or requested not in detail["buildingItemData"]
            or inventory.get(requested, 0) <= 0
            or (not home and recipes[requested]["type"] == "BASE_BUILDING")
        ):
            return False
        inventory[requested] -= 1
        direction = operation.get("dir")
        buildings.append({"key": requested, "pos": point, "hpRatio": 10000, "dir": direction})
        return True
    if current is None or (requested is not None and requested != current["key"]):
        return False
    item = current["key"]
    if item not in recipes:
        return False
    recipe = recipes[item]
    if kind == WITHDRAW:
        if recipe["materialItems"] is not None:
            for material, amount in recipe["materialItems"]:
                refund = amount * recipe["withdrawRatio"] * current["hpRatio"] // 1_000_000
                if refund:
                    add_balance(materials, material, refund)
        buildings.remove(current)
        return True
    if kind == REPAIR:
        return _repair([current], detail, coins, currency)
    if kind == UPGRADE:
        target = detail["itemTrapData"][item]["updatedItemId"]
        upgrade = recipe["upgradeItems"]
        if not target or upgrade is None or not can_afford(materials, upgrade.copy()):
            return False
        if not _repair([current], detail, coins, currency):
            return False
        debit(materials, upgrade.copy())
        current["key"] = target
        return True
    return False


def _building_runes(buildings, detail):
    traps = detail["itemTrapData"]
    return Counter(
        traps[item["key"]]["buffId"] for item in buildings
        if item["key"] in traps and traps[item["key"]]["buffId"]
    )


def save_home_buildings(world, request):
    theme = world.theme
    main = theme["main"]
    nodes = main["map"]["node"]
    node_id = request.get("nodeId")
    if not isinstance(node_id, str) or node_id not in nodes:
        return economy_error("Unknown Reclamation building node")
    node_type = nodes[node_id]["type"]
    if node_type not in HOME_TYPES or (
        node_type != 1 and theme["base"]["baseLv"] < world.game_const["outpostConstructUnlockLevel"]
    ):
        return economy_error("This Reclamation building location is locked")
    if request.get("catchedAnimals"):
        return economy_error("Reclamation animal placement is not supported here")
    operations = request.get("operation")
    if not isinstance(operations, list):
        return economy_error("Invalid Reclamation building operations")
    stage = main["stage"]["node"][node_id]
    buildings = stage["building"].copy()
    previous = _building_runes(buildings, world.detail)
    inventory = copy_mission_state(theme["build"]["building"])
    materials = copy_mission_state(theme["bag"]["material"])
    coins = copy_mission_state(theme["bank"]["coin"])
    ordinary_pen = (
        not theme["status"]["isChallenge"] and node_id == MOTH_PEN_NODE
        and nodes[node_id]["stageId"] == _MOTH_PEN_STAGE
    )
    had_moth = housed = ordinary_pen and world.extra.get(MOTH_PEN_KEY, False)
    animal_stock = copy_mission_state(theme["build"]["animal"]) if ordinary_pen and "animal" in theme["build"] else {}
    animals = stage["animal"].copy() if ordinary_pen and "animal" in stage else []
    moth_room = _moth_room()
    unavailable = "Reclamation building operation is not available"
    for operation in operations:
        if not isinstance(operation, dict):
            return economy_error(unavailable)
        kind = operation.get("type")
        if kind == PLACE_ANIMAL:
            if not ordinary_pen or operation.get("buildingId") != MOTH_CAPTURE_ITEM:
                return economy_error(unavailable)
            pen_position = _position(operation) == list(MOTH_PEN_POSITION)
            pen = _moth_pen(buildings)
            if housed and pen_position and pen is not None and moth_room in animals:
                continue
            if not moth_pen_eligible(
                node_id, operation.get("pos"), ordinary=ordinary_pen,
                pen_present=pen is not None and pen["hpRatio"] > 0, terrain_ok=pen_position,
                occupied=housed or any(room["enemy"] for room in animals),
                animal_count=animal_stock.get(MOTH_CAPTURE_ITEM, 0),
            ):
                return economy_error(unavailable)
            add_balance(animal_stock, MOTH_CAPTURE_ITEM, -1)
            animals = [room for room in animals if room["room"] != moth_room["room"]] + [moth_room]
            housed = True
            continue
        if not _apply_operation(operation, buildings, inventory, materials, coins, world.detail, node_type == 1):
            return economy_error(unavailable)
        if housed and kind == WITHDRAW and _position(operation) == list(MOTH_PEN_POSITION):
            add_balance(animal_stock, MOTH_CAPTURE_ITEM, 1)
            animals = _without_moth(animals)
            housed = False
    runes = theme["buff"]["rune"]["global"].copy()
    current = _building_runes(buildings, world.detail)
    for rune in previous - current:
        for _ in range(previous[rune] - current[rune]):
            if rune in runes:
                runes.remove(rune)
    runes.extend((current - previous).elements())
    theme["buff"]["rune"]["global"] = runes
    theme["build"]["building"] = inventory
    theme["bag"]["material"] = materials
    theme["bank"]["coin"] = coins
    stage["building"] = buildings
    if housed != had_moth:
        theme["build"]["animal"] = animal_stock
        stage["animal"] = animals
        if housed:
            world.extra[MOTH_PEN_KEY] = True
        else:
            world.extra.pop(MOTH_PEN_KEY)
    return {}
