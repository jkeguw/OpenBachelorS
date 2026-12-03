from ..const.filepath import ACTIVITY_TABLE, BUILDING_DATA, CHARACTER_TABLE, SKIN_TABLE
from .const_json_loader import const_json_loader
from .opening_activity_medals import record_opening_side_story_medal_spend
from .opening_mission import ITEM_TABLE, grant_mission_reward, refresh_opening_mission_medals
from .opening_shop import opening_good_remaining
from .opening_side_story import (
    ACTIVITY_ID,
    side_story_can_enter,
    side_story_local_rewards,
    side_story_reward_window,
    side_story_rewards_open,
    side_story_shop_id,
    side_story_token_id,
    side_story_wallet,
    sync_side_story_coin,
)
from .skin_reward import player_owns_skin
from .stock_base import log_off


def _market_open(player_data, timestamp, activity_id=ACTIVITY_ID):
    return (
        side_story_can_enter(player_data)
        and side_story_rewards_open(timestamp, activity_id)
        and bool(side_story_token_id(activity_id))
    )


def _side_story_goods():
    config = side_story_local_rewards()
    shop_id = side_story_shop_id()
    if config is None or not shop_id:
        return
    item_table = const_json_loader[ITEM_TABLE]["items"]
    values = []
    operator_id = config["potentialOperator"]
    characters = const_json_loader[CHARACTER_TABLE]
    if operator_id in characters:
        character = characters[operator_id]
        potential_id = character["potentialItemId"]
        if potential_id in item_table:
            name = item_table[potential_id]["name"]
            values.extend(
                (f"potential_{index + 1}", name, potential_id, "MATERIAL", price, 1, 1)
                for index, price in config["potentialPrices"]
                if index < character["maxPotentialLevel"]
            )
        else:
            log_off(f"activity-shop:{operator_id}", "当前物品表缺少活动干员信物。")
    else:
        log_off(f"activity-shop:{operator_id}", "当前干员表缺少活动干员。")

    skin = config["skin"]
    skins = const_json_loader[SKIN_TABLE]["charSkins"]
    skin_id = skin["id"]
    if skin_id in skins:
        name = skins[skin_id]["displaySkin"]["skinName"]
        values.append((skin_id, name, skin_id, "CHAR_SKIN", skin["price"], 1, 1))
    else:
        log_off(f"activity-shop:{skin['id']}", "当前时装表缺少活动兑换时装。")

    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    mission_furniture = {
        reward["id"]
        for _, mission in const_json_loader[ACTIVITY_TABLE]["missionData"]
        if mission["missionGroup"] == ACTIVITY_ID
        for _, reward in mission["rewards"]
        if reward["type"] == "FURN"
    }
    values.extend(
        (item_id, row["name"], item_id, "FURN", config["furniturePrice"], 1, 1)
        for item_id, row in furniture
        if row["themeId"] == config["furnitureTheme"] and row["obtainApproach"] == "活动获得"
        and item_id not in mission_furniture
    )

    for _, good in config["goods"]:
        item_id = good["id"]
        if item_id not in item_table:
            log_off(f"activity-shop:{item_id}", "当前物品表缺少活动兑换物品。")
            continue
        item = item_table[item_id]
        values.append((item_id, item["name"], item_id, item["itemType"], good["price"], good["limit"], good["count"]))

    for sort_id, (key, name, item_id, kind, price, limit, item_count) in enumerate(values, start=1):
        yield {
            "goodId": f"{shop_id}_{key}", "displayName": name, "sortId": sort_id,
            "price": price, "availCount": limit,
            "item": {"id": item_id, "type": kind, "count": item_count},
            "goodType": "NORMAL", "progressGoodId": None,
        }


def _owns_exclusive_item(player_data, item):
    if item["type"] == "CHAR_SKIN":
        return player_owns_skin(player_data, item["id"])
    if item["type"] == "FURN":
        furniture = player_data["building"]["furniture"]
        return item["id"] in furniture and furniture[item["id"]]["count"] > 0
    return False


def side_story_market_listing(player_data, timestamp, activity_id=ACTIVITY_ID):
    if not _market_open(player_data, timestamp, activity_id):
        return {"result": 1, "error": "Activity rewards are unavailable"}
    shop_id = side_story_shop_id(activity_id)
    shop = side_story_wallet(player_data, shop_id)
    goods = {}
    for good in (_side_story_goods() if activity_id == ACTIVITY_ID else ()):
        # The client subtracts purchases from the listed total. Items owned from another source have no receipt.
        if _owns_exclusive_item(player_data, good["item"]) and opening_good_remaining(shop, good) == good["availCount"]:
            good = {**good, "availCount": 0}
        goods[good["goodId"]] = good
    group_id = f"{shop_id}_stage_1"
    start, end = side_story_reward_window(activity_id)
    shop_names = {ACTIVITY_ID: "星光集市", "act45side": "卡尔顿美术馆"}
    return {
        "data": {
            "shopId": shop_id, "shopName": shop_names.get(activity_id, ""), "type": "SHOP_RARITY_GROUP",
            "price": {"id": side_story_token_id(activity_id), "type": "ACTIVITY_ITEM", "count": 1},
            "shopGroup": {group_id: {
                "shopGroupId": group_id, "sortId": 1, "preGroup": None,
                "bkgIconId": None, "lockDesc": None, "shopGood": goods, "progressGoods": {},
            }},
            "iconColorCodes": None, "buttonColorCodes": None,
            "startTime": start, "endTime": end, "groupExtraData": None, "accumulativePrizeGoods": {},
        },
        "nextSyncTime": -1,
    }


def buy_side_story_good(player_data, good_id, count, timestamp):
    if not _market_open(player_data, timestamp):
        return {"result": 1, "error": "Activity rewards are unavailable"}
    if type(count) is not int or count <= 0:
        return {"result": 1, "error": "Invalid count"}
    good = next((row for row in _side_story_goods() if row["goodId"] == good_id), None)
    if good is None:
        return {"result": 1, "error": "Unknown good"}
    shop_id = side_story_shop_id()
    shop = side_story_wallet(player_data, shop_id)
    if _owns_exclusive_item(player_data, good["item"]) or count > opening_good_remaining(shop, good):
        return {"result": 1, "error": "Good sold out"}
    price = good["price"] * count
    if shop["coin"] < price:
        return {"result": 1, "error": "Not enough currency"}

    items = []
    grant_mission_reward(player_data, good["item"], items, count)
    if not items:
        return {"result": 1, "error": "Item unavailable"}
    shop["coin"] -= price
    shop["coinUsed"] = (shop["coinUsed"] or 0) + price
    history = shop["info"].copy()
    for row in history:
        if row["id"] == good_id:
            row["count"] += count
            break
    else:
        history.append({"id": good_id, "count": count, "ts": timestamp})
    shop["info"] = history
    sync_side_story_coin(player_data, shop["coin"])
    record_opening_side_story_medal_spend(player_data, price, timestamp)
    refresh_opening_mission_medals(player_data, timestamp)
    return {"shopId": shop_id, "itemList": items}
