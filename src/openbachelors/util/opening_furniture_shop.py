from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_drops import grant_battle_item
from .opening_mission import record_opening_mission_progress


# Sale metadata from LocalArknights 5cd68ae, checked against the 2.7.91 client table.
FURNITURE_SHOP = "data/opening_furniture_shop.json"
CURRENCY_FIELDS = {
    "COIN_FURN": ("inventory", ("3401",), "priceCoin"),
    "DIAMOND": ("status", ("androidDiamond", "iosDiamond"), "priceDia"),
}


def opening_furniture_sales(timestamp):
    data = const_json_loader[FURNITURE_SHOP]
    custom = const_json_loader[BUILDING_DATA]["customData"]
    furniture = custom["furnitures"]
    goods = {
        good_id: good
        for good_id, good in data["goods"]
        if good["furniId"] in furniture and (good["end"] < 0 or timestamp <= good["end"])
    }
    groups = {}
    unavailable_goods = set()
    for group_id, group in data["groups"]:
        if (
            group["saleBegin"] <= timestamp
            and (group["saleEnd"] < 0 or timestamp <= group["saleEnd"])
            and group["themeId"] in custom["themes"]
            and all(item["goodId"] in goods for _, item in group["goodList"])
            and all(item["furniId"] in furniture for _, item in group["eventGoodList"])
        ):
            groups[group_id] = group
        else:
            unavailable_goods.update(item["goodId"] for _, item in group["goodList"])
    for good_id in unavailable_goods:
        goods.pop(good_id, None)
    return goods, groups


def opening_furniture_list(timestamp):
    goods, groups = opening_furniture_sales(timestamp)
    custom = const_json_loader[BUILDING_DATA]["customData"]
    furniture = custom["furnitures"]
    themes = custom["themes"]
    sets = custom["groups"]

    def set_name(furniture_id):
        group_id = furniture[furniture_id]["groupId"]
        return sets[group_id]["name"] if group_id in sets else ""

    good_list = [
        {
            **good.copy(),
            "goodId": good_id,
            "displayName": furniture[good["furniId"]]["name"],
            "originPriceCoin": good["priceCoin"],
            "originPriceDia": good["priceDia"],
            "discount": 0,
        }
        for good_id, good in goods.items()
    ]
    group_list = []
    for group_id, group in groups.items():
        row = group.copy()
        theme = themes[row.pop("themeId")]
        row.update(packageId=group_id, name=theme["name"], description=theme["desc"])
        for item in row["goodList"]:
            item["set"] = set_name(goods[item["goodId"]]["furniId"])
        for item in row["eventGoodList"]:
            furniture_id = item["furniId"]
            item.update(name=furniture[furniture_id]["name"], set=set_name(furniture_id))
        group_list.append(row)
    return {"goods": good_list, "groups": group_list}


def furniture_purchase_error(message):
    return {"result": 1, "error": message, "items": []}


def buy_opening_furniture(player_data, order, cost_type, timestamp, group_id=None):
    if not order or cost_type not in CURRENCY_FIELDS:
        return furniture_purchase_error("Unknown furniture order or currency")
    goods, groups = opening_furniture_sales(timestamp)
    if group_id is not None:
        if group_id not in groups:
            return furniture_purchase_error("Furniture group is not on sale")
        group_counts = {item["goodId"]: item["count"] for _, item in groups[group_id]["goodList"]}
    else:
        group_counts = None

    requested = {}
    for good_id, count in order:
        if good_id not in goods or not isinstance(count, int) or count <= 0:
            return furniture_purchase_error("Unknown furniture good or quantity")
        requested[good_id] = requested.get(good_id, 0) + count
    if group_counts is not None and any(
        count > group_counts.get(good_id, 0) for good_id, count in requested.items()
    ):
        return furniture_purchase_error("Furniture order does not match the group")

    shop = player_data["shop"]
    history = shop["FURNI"]["info"].copy() if "FURNI" in shop else []
    purchased = {entry["id"]: entry for entry in history}
    wallet_key, currencies, price_key = CURRENCY_FIELDS[cost_type]
    total = 0
    items = []
    for good_id, count in requested.items():
        good = goods[good_id]
        bought = purchased[good_id]["count"] if good_id in purchased else 0
        if good["count"] >= 0 and count > good["count"] - bought:
            return furniture_purchase_error("Furniture good sold out")
        price = good[price_key]
        if not price:
            return furniture_purchase_error("Furniture is not sold in that currency")
        total += price * count
        items.append({"id": good["furniId"], "type": "FURN", "count": count})
    wallet = player_data[wallet_key]
    if any(currency not in wallet or wallet[currency] < total for currency in currencies):
        return furniture_purchase_error("Not enough furniture currency")

    for currency in currencies:
        wallet[currency] -= total
    furniture_timestamps = player_data["building"]["solution"]["furnitureTs"]
    for item in items:
        grant_battle_item(player_data, item)
        furniture_timestamps[item["id"]] = timestamp
    if "FURNI" not in shop:
        shop["FURNI"] = {"info": [], "groupInfo": {}}
    for good_id, count in requested.items():
        if good_id in purchased:
            purchased[good_id]["count"] += count
        else:
            history.append({"id": good_id, "count": count})
    shop["FURNI"]["info"] = history

    carousel = player_data["carousel"]
    if "furnitureShop" not in carousel:
        carousel["furnitureShop"] = {"goods": {}, "groups": {}}
    marks = carousel["furnitureShop"]
    if "goods" not in marks:
        marks["goods"] = {}
    for good_id in requested:
        marks["goods"][good_id] = 1
    if group_id is not None:
        if "groups" not in marks:
            marks["groups"] = {}
        marks["groups"][group_id] = 1
    record_opening_mission_progress(player_data, "BuyShopItem", sum(requested.values()))
    return {"result": 0, "items": items}
