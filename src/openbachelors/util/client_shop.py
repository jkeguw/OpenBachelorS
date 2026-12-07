"""The shop state of the player in the shape the client reads it.

The client keeps the purchases of every shop in the player data. A shop whose
goods are sold in stages keeps the stage of every ladder in ``progressInfo``:
the good of the ladder whose ``order`` equals the order of the player is the
one that is on sale. The server keeps its own names for the shops, so the
categories are renamed and completed here before the player data is sent.
"""

from copy import deepcopy


# The name the client uses for every shop the server keeps.
SHOP_NAMES = {
    "LS": "lowQCShop",
    "HS": "highQCShop",
    "CLASSIC": "classicQCShop",
    "ES": "extraQCShop",
    "REP": "repQCShop",
    "CASH": "cashShop",
    "GP": "giftShop",
    "SOCIAL": "socialShop",
    "FURNI": "furnitureShop",
}
# The shops whose goods are sold in stages.
STAGE_SHOPS = ("highQCShop", "classicQCShop", "extraQCShop", "repQCShop")
# The groups of the gift shop.
GIFT_GROUPS = ("oneTime", "level", "weekly", "monthly", "choose", "conditionChoose")


def _copy(value):
    return deepcopy(value) if isinstance(value, (dict, list)) else value


def _stage_shop():
    return {"info": [], "progressInfo": {}}


def client_shop(shop):
    """The shop state of the player in the shape the client reads."""
    if not isinstance(shop, dict):
        shop = {}
    result = {
        "lowQCShop": {"curGroupId": "", "curShopId": "", "lggCostTotal": 0, "info": []},
        "highQCShop": _stage_shop(),
        "classicQCShop": _stage_shop(),
        "extraQCShop": _stage_shop(),
        "lmtgsQCShop": {"info": []},
        "epgsQCShop": {"info": []},
        "repQCShop": _stage_shop(),
        "cashShop": {"info": []},
        "giftShop": {group: {"info": []} for group in GIFT_GROUPS},
        "socialShop": {"info": [], "curShopId": "", "costSocialPoint": 0, "charPurchase": []},
        "furnitureShop": {"info": [], "groupInfo": {}},
        "skinShop": {"info": []},
    }
    for category, name in SHOP_NAMES.items():
        source = shop.get(category)
        if not isinstance(source, dict):
            continue
        target = result[name]
        for key, value in source.items():
            target[key] = _copy(value)
        if name in STAGE_SHOPS:
            target.setdefault("info", [])
            target.setdefault("progressInfo", {})
    gift = result["giftShop"]
    for group in GIFT_GROUPS:
        entry = gift[group]
        if not isinstance(entry, dict):
            gift[group] = {"info": []}
            continue
        entry.setdefault("info", [])
    return result
