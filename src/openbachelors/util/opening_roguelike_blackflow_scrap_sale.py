from .opening_roguelike_blackflow_scrap import (
    BLACKFLOW_MOSS,
    BLACKFLOW_MOSS_BALL,
    BLACKFLOW_TRAVEL_FLUFF,
    BLACKFLOW_WHEEL,
    remaining_scrap_uses,
    scrap_catalogue,
)


def blackflow_scrap_sale_price(item):
    item_id = item["id"]
    if item_id in (BLACKFLOW_MOSS, BLACKFLOW_MOSS_BALL, BLACKFLOW_TRAVEL_FLUFF):
        return item["value"]
    if item_id == BLACKFLOW_WHEEL:
        wheel = scrap_catalogue()["moveScrapData"][BLACKFLOW_WHEEL]
        if remaining_scrap_uses(item) > 0:
            return wheel["sellPrice"]


def blackflow_trade_bonus(receipts, zone, node_id, sold):
    before = sum(len(receipt["instIds"]) for receipt in receipts
                 if receipt["zone"] == zone and receipt["nodeId"] == node_id)
    return 8 if before < 3 <= before + sold else 0


def quote_blackflow_scrap_sale(scrap, recycle):
    if not isinstance(recycle, list) or not recycle:
        return None
    if any(not isinstance(inst_id, str) or not inst_id for inst_id in recycle):
        return None
    selected = set(recycle)
    if len(selected) != len(recycle) or scrap is None or "inventory" not in scrap:
        return None

    inventory = scrap["inventory"]
    items = []
    for inst_id in recycle:
        if inst_id not in inventory:
            return None
        item = inventory[inst_id]
        price = blackflow_scrap_sale_price(item)
        if "instId" not in item or item["instId"] != inst_id or price is None:
            return None
        items.append({"instId": inst_id, "itemId": item["id"], "gold": price})

    active = scrap["activeVehicle"] if "activeVehicle" in scrap else {}
    clears_active = (
        "instId" in active and not active["isWalk"] and active["instId"] in selected
    )
    return {"items": items, "gold": sum(item["gold"] for item in items), "clearsActiveVehicle": clears_active}
