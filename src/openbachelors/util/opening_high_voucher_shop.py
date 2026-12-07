import logging
from datetime import datetime

from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE, SKIN_TABLE
from .const_json_loader import const_json_loader
from .opening_mission import grant_mission_reward, record_opening_mission_progress
from .opening_shop import opening_good_remaining, opening_shop_month
from .opening_voucher_shop import CN_TIME, voucher_item, voucher_pool_window, voucher_shop, voucher_skins
from .operator_reward import award_opening_operator
from .skin_reward import player_owns_skin


SHOP = "HS"
logger = logging.getLogger(__name__)
STANDARD_CONTRACTS = {
    "DOUBLE_79_0_2": ("char_4098_vvana", "char_4109_baslin"),
    "DOUBLE_79_0_5": ("char_4138_narant", "char_4155_talr"),
    "DOUBLE_80_0_2": ("char_4082_qiubai", "char_4081_warmy"),
}
KERNEL_CONTRACTS = {
    "CLASSIC_DOUBLE_79_0_2": ("char_264_f12yin", "char_214_kafka"),
}
KERNEL_SELECTION = "FESCLASSIC_79_0_1"

MONTHLY_LADDERS = (
    ("headhunting", 5, (
        ("7003", 1, 10), ("7003", 2, 18), ("7003", 5, 40), ("7004", 1, 70), ("7004", 2, 120),
    )),
    ("kernel", 6, (
        ("classic_gacha", 1, 7), ("classic_gacha", 2, 14), ("classic_gacha", 5, 35),
        ("classic_gacha_10", 1, 60), ("classic_gacha_10", 2, 100),
    )),
    ("expedited", 7, (
        ("7002", 1, 5), ("7002", 2, 9), ("7002", 6, 24), ("7002", 12, 40), ("7002", 20, 60),
    )),
)

# The supported standard windows are known. These item selections are local.
ROTATING_MATERIAL_POOLS = {"DOUBLE_79_0_2", "DOUBLE_79_0_5"}
ROTATING_MATERIALS = (
    ("tier5_pioneer", 35, 4), ("tier5_supporter", 35, 4),
    ("tier6_guard", 135, 4), ("tier6_medic", 135, 4),
    ("30014", 10, -1), ("30024", 10, -1), ("30034", 10, -1),
    ("30044", 15, -1), ("30054", 15, -1), ("30064", 20, -1),
)

METEOR_SKIN = "char_126_shotst@epoque#10"
METEOR_SKIN_START = int(datetime(2026, 11, 1, 12, tzinfo=CN_TIME).timestamp())


def _good(key, item, display_name, price, slot, limit, start, end, *, progress_id=None):
    return {
        "goodId": f"HS_opening_{key}", "displayName": display_name,
        "goodType": "PROGRESS" if progress_id is not None else "NORMAL", "progressGoodId": progress_id,
        "originPrice": price, "price": price, "discount": 0, "slotId": slot, "availCount": limit,
        "item": item, "priority": 0, "number": slot, "goodStartTime": start, "goodEndTime": end,
        "disableMax": progress_id is not None,
    }


def _direct_good(key, item_id, price, slot, limit, start, end):
    name, item = voucher_item(item_id, 1)
    return _good(key, item, name, price, slot, limit, start, end)


def _rotating_goods(timestamp):
    for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        pool_id = pool["gachaPoolId"]
        if pool_id not in STANDARD_CONTRACTS and pool_id not in KERNEL_CONTRACTS and pool_id != KERNEL_SELECTION:
            continue
        window = voucher_pool_window(pool)
        if window is None:
            logger.warning("Skipping voucher pool %s: invalid current headhunting pool window", pool_id)
            continue
        start, end = window
        if not start <= timestamp <= end:
            continue
        if pool_id == KERNEL_SELECTION:
            yield _direct_good(f"{pool_id}_extra", "classic_gacha_10", 60, 9, 1, start, end)
            continue
        standard = pool_id in STANDARD_CONTRACTS
        contracts = STANDARD_CONTRACTS[pool_id] if standard else KERNEL_CONTRACTS[pool_id]
        characters = const_json_loader[CHARACTER_TABLE]
        for slot, (char_id, price) in enumerate(zip(contracts, (180, 45)), 1 if standard else 3):
            if char_id not in characters:
                logger.warning("Skipping voucher contract %s/%s: current character definition is missing", pool_id, char_id)
                continue
            yield _direct_good(f"{pool_id}_{char_id}", char_id, price, slot, 1, start, end)
        if pool_id in ROTATING_MATERIAL_POOLS:
            for slot, (item_id, price, limit) in enumerate(ROTATING_MATERIALS, 10):
                yield _direct_good(f"{pool_id}_{item_id}", item_id, price, slot, limit, start, end)


def _catalog(timestamp):
    month = opening_shop_month(timestamp)
    month_end = opening_shop_month(month + 32 * 86400) - 1
    goods = list(_rotating_goods(timestamp))
    goods.append(_direct_good(f"module_{month}", "mod_unlock_token", 20, 8, 4, month, month_end))
    if timestamp >= METEOR_SKIN_START:
        skin = const_json_loader[SKIN_TABLE]["charSkins"][METEOR_SKIN]
        item = {"id": METEOR_SKIN, "type": "CHAR_SKIN", "count": 1}
        goods.append(_good("meteor_epoque10", item, skin["displaySkin"]["skinName"], 40, 30, 1, METEOR_SKIN_START, -1))
    for slot, (release, name, item) in enumerate(voucher_skins(timestamp), 31):
        goods.append(_good(f"skin_{item['id']}", item, name, 40, slot, 1, release, -1))
    ladders = {}
    for key, slot, definitions in MONTHLY_LADDERS:
        progress_id = f"opening_high_{key}_{month}"
        tiers = []
        for order, (item_id, count, price) in enumerate(definitions, 1):
            name, item = voucher_item(item_id, count)
            tiers.append({"order": order, "price": price, "displayName": name, "item": item})
        goods.append(_good(progress_id, None, tiers[0]["displayName"], 0, slot, 1, month, month_end,
                           progress_id=progress_id))
        ladders[progress_id] = tiers
    return sorted(goods, key=lambda good: good["slotId"]), ladders


def _progress(shop, progress_id):
    if "progressInfo" not in shop:
        shop["progressInfo"] = {}
    progress = shop["progressInfo"]
    if progress_id not in progress:
        progress[progress_id] = {"order": 1, "count": 0}
    return progress[progress_id]


def _order(shop, progress_id):
    if "progressInfo" in shop and progress_id in shop["progressInfo"]:
        return shop["progressInfo"][progress_id]["order"]
    return 1


def _remaining(player_data, shop, good, ladders):
    progress_id = good["progressGoodId"]
    if progress_id is not None:
        return int(_order(shop, progress_id) <= len(ladders[progress_id]))
    item = good["item"]
    if item["type"] == "CHAR_SKIN" and player_owns_skin(player_data, item["id"]):
        return 0
    return opening_good_remaining(shop, good) if "info" in shop else good["availCount"]


def opening_high_catalog(player_data, timestamp):
    goods, ladders = _catalog(timestamp)
    shop = voucher_shop(player_data, SHOP)
    for progress_id in ladders:
        _progress(shop, progress_id)
    for good in goods:
        good["availCount"] = _remaining(player_data, shop, good, ladders)
        # The good of a ladder shows the stage that is on sale, the same stage
        # the client picks out of the ladder with the order of the player.
        progress_id = good["progressGoodId"]
        if progress_id is None:
            continue
        order = _order(shop, progress_id)
        if order > len(ladders[progress_id]):
            continue
        tier = ladders[progress_id][order - 1]
        good["displayName"] = tier["displayName"]
        good["item"] = tier["item"]
        good["price"] = tier["price"]
        good["originPrice"] = tier["price"]
    return {"goodList": goods, "progressGoodList": ladders, "newFlag": []}


def _record_purchase(shop, good_id, count):
    history = shop["info"].copy()
    entry = next((row for row in history if row["id"] == good_id), None)
    if entry is None:
        history.append({"id": good_id, "count": count})
    else:
        entry["count"] += count
    shop["info"] = history


def opening_buy_high(player_data, good_id, count, timestamp):
    goods, ladders = _catalog(timestamp)
    good = next((row for row in goods if row["goodId"] == good_id), None)
    if good is None or type(count) is not int or count <= 0:
        return {"result": 1, "error": "Unknown shop good"}
    progress_id = good["progressGoodId"]
    if progress_id is not None and count != 1:
        return {"result": 1, "error": "Buy one tier at a time"}
    shops = player_data["shop"]
    shop = shops[SHOP] if SHOP in shops else {}
    remaining = _remaining(player_data, shop, good, ladders)
    if remaining >= 0 and count > remaining:
        return {"result": 1, "error": "Good sold out"}
    offer = ladders[progress_id][_order(shop, progress_id) - 1] if progress_id is not None else good
    status = player_data["status"]
    balance = status["hggShard"] if "hggShard" in status else 0
    price = offer["price"] * count
    if balance < price:
        return {"result": 1, "error": "Not enough currency"}

    status["hggShard"] = balance - price
    item = offer["item"]
    items = []
    if item["type"] == "CHAR":
        awarded = award_opening_operator(player_data, item["id"], timestamp)
        items.append({**item, "charGet": awarded})
    else:
        grant_mission_reward(player_data, item, items, count)
    if progress_id is not None:
        state = _progress(voucher_shop(player_data, SHOP), progress_id)
        state["order"] += 1
        state["count"] += 1
    elif good["availCount"] >= 0:
        _record_purchase(voucher_shop(player_data, SHOP), good_id, count)
    record_opening_mission_progress(player_data, "BuyShopItem", count)
    return {"result": 0, "items": items}
