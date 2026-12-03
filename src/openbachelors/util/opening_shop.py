from datetime import UTC, datetime

from ..const.filepath import RES_EXCEL_DIRPATH
from .const_json_loader import const_json_loader
from .opening_mission import grant_mission_reward, record_opening_mission_progress
from .opening_side_story_reopen import reopened_battle_end


SHOP_MONTHS = "opening_shop_months"
SHOP_CLIENT_TABLE = RES_EXCEL_DIRPATH + "shop_client_table.json"
MONTHLY_RESET_OFFSET = 4 * 3600
SIDE_STORY_REOPEN_CAROUSELS = {
    ("FURNSHOP", "mfsRoom_2026"),
    ("GIFTPACKAGE", "GP_Once_524"),
    ("GIFTPACKAGE", "GP_Once_525"),
}


def shop_carousel_window(command, good_id, timestamp=None):
    for _, carousel in const_json_loader[SHOP_CLIENT_TABLE]["carousels"] or ():
        for _, item in carousel["items"] or ():
            if "cmd" not in item or "param1" not in item or item["cmd"] != command or item["param1"] != good_id:
                continue
            if "startTime" not in item or "endTime" not in item:
                continue
            start, end = item["startTime"], item["endTime"]
            if type(start) is not int or type(end) is not int or not 0 <= start <= end:
                continue
            if (command, good_id) in SIDE_STORY_REOPEN_CAROUSELS:
                end = reopened_battle_end(end)
            if timestamp is None or start <= timestamp <= end:
                return start, end
    return None


def opening_shop_month(timestamp):
    current = datetime.fromtimestamp(timestamp + MONTHLY_RESET_OFFSET, UTC)
    start = datetime(current.year, current.month, 1, tzinfo=UTC)
    return int(start.timestamp()) - MONTHLY_RESET_OFFSET


def opening_extra_goods(timestamp):
    start = opening_shop_month(timestamp) + MONTHLY_RESET_OFFSET
    end = opening_shop_month(start + 32 * 86400) - 1
    return [
        {
            "goodId": "ES_xShdShopPerm1_3",
            "displayName": "芯片助剂",
            "originPrice": 90,
            "price": 90,
            "discount": 0,
            "slotId": 100,
            "availCount": -1,
            "item": {"id": "32001", "count": 1, "type": "MATERIAL"},
            "newFlagTimeStamp": -1,
            "goodEndTime": -1,
            "shopType": 1,
        },
        {
            "goodId": "ES_storyReviewCoin",
            "displayName": "事相碎片",
            "originPrice": 20,
            "price": 20,
            "discount": 0,
            "slotId": 101,
            "availCount": -1,
            "item": {"id": "STORY_REVIEW_COIN", "count": 1, "type": "MATERIAL"},
            "newFlagTimeStamp": -1,
            "goodEndTime": -1,
            "shopType": 1,
        },
        {
            "goodId": "ES_xShdShopMonth62_1",
            "displayName": "模组数据块",
            "originPrice": 120,
            "price": 120,
            "discount": 0,
            "slotId": 62,
            "availCount": 4,
            "item": {"id": "mod_unlock_token", "count": 1, "type": "MATERIAL"},
            "newFlagTimeStamp": -1,
            "goodEndTime": end,
            "shopType": 2,
        },
    ]


def refresh_opening_shop(player_data, category, timestamp):
    shop = player_data["shop"]
    months = player_data.extra_save.save_obj.setdefault(SHOP_MONTHS, {})
    month = opening_shop_month(timestamp)
    if category not in shop:
        shop[category] = {"info": []}
    if months.get(category) != month:
        shop[category]["info"] = []
        months[category] = month
    return shop[category]


def opening_good_remaining(shop, good):
    limit = good["availCount"]
    if limit < 0:
        return limit
    bought = next(
        (entry["count"] for entry in shop["info"].copy() if entry["id"] == good["goodId"]),
        0,
    )
    return max(0, limit - bought)


def get_opening_low_groups(shop, catalog):
    counts = {entry["id"]: entry["count"] for entry in shop["info"].copy()}
    spent = sum(good["price"] * counts.get(good["goodId"], 0) for good in catalog["goodList"])
    return {
        group["groupId"] for group in catalog["groupsInfo"]
        if spent >= group["lggThreshold"]
    }


def buy_opening_good(player_data, category, goods, good_id, count, timestamp):
    shop = refresh_opening_shop(player_data, category, timestamp)
    good = next((row for row in goods if row["goodId"] == good_id), None)
    if good is None or count <= 0:
        return {"result": 1, "error": "Unknown shop good"}
    remaining = opening_good_remaining(shop, good)
    if remaining >= 0 and count > remaining:
        return {"result": 1, "error": "Good sold out"}
    if category == "ES":
        wallet, currency = player_data["inventory"], "4006"
    else:
        wallet, currency = player_data["status"], "lggShard"
    balance = wallet[currency] if currency in wallet else 0
    price = good["price"] * count
    if balance < price:
        return {"result": 1, "error": "Not enough currency"}
    wallet[currency] = balance - price
    items = []
    grant_mission_reward(player_data, good["item"], items, count)
    history = shop["info"].copy()
    entry = next((row for row in history if row["id"] == good_id), None)
    if entry is None:
        history.append({"id": good_id, "count": count})
    else:
        entry["count"] += count
    shop["info"] = history
    record_opening_mission_progress(player_data, "BuyShopItem", count)
    return {"result": 0, "items": items}
