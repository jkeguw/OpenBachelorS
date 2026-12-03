from ..const.filepath import BUILDING_DATA, CRISIS_V2_TABLE, SKIN_TABLE
from .const_json_loader import const_json_loader
from .opening_crisis import opening_crisis_catalog, refresh_opening_crisis
from .opening_crisis_missions import (
    grant_opening_crisis_reward,
    opening_crisis_claimed_goods,
    opening_crisis_wallet,
)
from .skin_reward import player_owns_skin


CRISIS_SHOP_DATA = "data/opening_crisis_shop.json"
PERMANENT_EXCHANGE = 1
NORMAL_GOOD = 1


def _display_name(item):
    item_id = item["id"]
    if item["type"] == "CHAR_SKIN":
        return const_json_loader[SKIN_TABLE]["charSkins"][item_id]["displaySkin"]["skinName"]
    custom = const_json_loader[BUILDING_DATA]["customData"]
    return custom["furnitures"][item_id]["name"]


def _permanent_goods(timestamp):
    seasons = const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]
    for ordinal, offer in const_json_loader[CRISIS_SHOP_DATA]["permanent"]:
        season_id = offer["seasonId"]
        catalog = opening_crisis_catalog(season_id)
        if catalog is None:
            continue
        supply_time = seasons[season_id]["endTs"] + 1
        if timestamp < supply_time:
            continue
        detail = catalog["mapDetailDataMap"][offer["mapId"]]
        reward = detail["rewardNodeDataMap"][offer["treasureId"]]
        good_id = offer["goodId"]
        if reward["goodId"] != good_id:
            raise ValueError(f"Invalid Crisis Contract shop mapping for {good_id}")
        item = reward["reward"].copy()
        yield {
            "goodId": good_id,
            "seasonId": season_id,
            "item": item,
            "displayName": _display_name(item),
            "itemSupplyTime": supply_time,
            "goodType": NORMAL_GOOD,
            "progressGoodId": None,
            "title": "SEASON",
            "slotId1": 1 if item["type"] == "CHAR_SKIN" else 2,
            "slotId2": ordinal + 1,
            "price": offer["price"],
            "availCount": offer["limit"],
        }


def _good_owned(player_data, offer, claimed):
    if offer["goodId"] in claimed:
        return True
    item = offer["item"]
    item_id = item["id"]
    if item["type"] == "CHAR_SKIN":
        return player_owns_skin(player_data, item_id)
    furniture = player_data["building"]["furniture"]
    return item_id in furniture and furniture[item_id]["count"] > 0


def list_opening_crisis_goods(player_data, timestamp):
    result = {"permanent": [], "season": [], "progressGoodList": {}}
    if refresh_opening_crisis(player_data) is None:
        return result
    claimed = opening_crisis_claimed_goods(player_data)
    for good in _permanent_goods(timestamp):
        if _good_owned(player_data, good, claimed):
            good["availCount"] = 0
        result["permanent"].append(good)
    return result


def buy_opening_crisis_good(player_data, request, timestamp):
    if not isinstance(request, dict):
        return {"result": 1, "error": "invalid_crisis_good_order"}
    good_id, count, perm = request.get("goodId"), request.get("count"), request.get("perm")
    if not isinstance(good_id, str) or type(count) is not int or count != 1:
        return {"result": 1, "error": "invalid_crisis_good_order"}
    if refresh_opening_crisis(player_data) is None:
        return {"result": 1, "error": "crisis_not_open"}
    if type(perm) is not int or perm != PERMANENT_EXCHANGE:
        return {"result": 1, "error": "unknown_crisis_good"}

    good = next((offer for offer in _permanent_goods(timestamp) if offer["goodId"] == good_id), None)
    if good is None:
        return {"result": 1, "error": "unknown_crisis_good"}
    if _good_owned(player_data, good, opening_crisis_claimed_goods(player_data)):
        return {"result": 1, "error": "crisis_good_owned"}
    wallet = opening_crisis_wallet(player_data)
    if wallet["coin"] < good["price"]:
        return {"result": 1, "error": "not_enough_crisis_coin"}
    wallet["coin"] -= good["price"]
    items = []
    grant_opening_crisis_reward(player_data, good["item"], items, good_id=good_id)
    return {"items": items}
