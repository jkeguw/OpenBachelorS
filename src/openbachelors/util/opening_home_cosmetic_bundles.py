from functools import cache

from .const_json_loader import const_json_loader
from .opening_profile_cosmetics import opening_cosmetic_catalog, player_owns_opening_cosmetic
from .opening_shop import SHOP_CLIENT_TABLE
from .stock_base import log_off


HOME_BUNDLE_TABLE = "data/opening_home_cosmetic_bundles.json"
HOME_BUNDLE_PREFIX = "GP_LocalHome_"
HOME_BUNDLE_TABS = ("Tab_permPackage",)


@cache
def home_bundle_definitions():
    return tuple(row for row in const_json_loader[HOME_BUNDLE_TABLE].copy())


def _items(definition):
    return [
        {"id": item_id, "type": kind, "count": 1}
        for field, kind in (("backgrounds", "HOME_BACKGROUND"), ("themes", "HOME_THEME"))
        for item_id in definition[field]
    ]


@cache
def home_bundle_tabs():
    tabs = const_json_loader[SHOP_CLIENT_TABLE]["tabDisplayData"]
    return {
        key: tab["tabStartTime"] for key, tab in tabs
        if any(key == prefix or key.startswith(f"{prefix}_") for prefix in HOME_BUNDLE_TABS)
    }


def current_permanent_bundle_tab(timestamp):
    tabs = home_bundle_tabs()
    active = (key for key, start in tabs.items() if start <= timestamp)
    return max(active, key=tabs.__getitem__, default=None)


@cache
def _home_bundle_goods():
    goods = {}
    catalogs = {kind: opening_cosmetic_catalog(kind) for kind in ("HOME_BACKGROUND", "HOME_THEME")}
    tabs = home_bundle_tabs()
    for priority, definition in enumerate(home_bundle_definitions(), 201):
        good_id = HOME_BUNDLE_PREFIX + definition["id"]
        items = _items(definition)
        issue = None
        if not items or any(item["id"] not in catalogs[item["type"]] for item in items):
            issue = "装扮在当前客户端目录中缺失。"
        elif not tabs:
            issue = "当前客户端没有常驻组合包页签。"
        if issue:
            log_off(f"home-cosmetic-bundle:{good_id}", issue)
            continue
        goods[good_id] = {
            "goodId": good_id,
            "giftPackageId": definition.get("art", "LocalHome_" + definition["id"]),
            "priority": priority, "displayName": definition["name"],
            "currencyUnit": "DIAMOND", "availCount": 1, "buyCount": 0,
            "price": 0, "originPrice": 0, "discount": 0,
            "items": items, "specialItemInfos": {}, "startDateTime": -1, "endDateTime": -1,
            "tab": list(tabs), "gpTicketIdList": [], "imgDisplayDataList": [],
        }
    return goods


def home_bundle_goods():
    from .opening_home_cosmetic_assets import home_cosmetic_covers

    goods = _home_bundle_goods()
    return {
        good_id: {**goods[good_id], "giftPackageId": art}
        for good_id, art in home_cosmetic_covers().items()
        if good_id in goods
    }


def missing_home_bundle_items(player_data, good):
    return [
        item for item in good["items"]
        if not player_owns_opening_cosmetic(player_data, item["type"], item["id"])
    ]
