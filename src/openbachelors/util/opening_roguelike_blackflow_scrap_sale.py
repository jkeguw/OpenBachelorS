from .opening_roguelike_blackflow_scrap import BLACKFLOW_WHEEL, scrap_catalogue


def quote_blackflow_scrap_sale(scrap, recycle):
    if not isinstance(recycle, list) or not recycle:
        return None
    if any(not isinstance(inst_id, str) or not inst_id for inst_id in recycle):
        return None
    selected = set(recycle)
    if len(selected) != len(recycle) or scrap is None or "inventory" not in scrap:
        return None

    inventory = scrap["inventory"]
    wheel = scrap_catalogue()["moveScrapData"][BLACKFLOW_WHEEL]
    price = wheel["sellPrice"]
    items = []
    for inst_id in recycle:
        if inst_id not in inventory:
            return None
        item = inventory[inst_id]
        if (
            "instId" not in item or item["instId"] != inst_id
            or item["id"] != BLACKFLOW_WHEEL or item["useCnt"] >= wheel["count"]
        ):
            return None
        items.append({"instId": inst_id, "itemId": BLACKFLOW_WHEEL, "gold": price})

    active = scrap["activeVehicle"] if "activeVehicle" in scrap else {}
    clears_active = (
        "instId" in active and not active["isWalk"] and active["instId"] in selected
    )
    return {"items": items, "gold": price * len(items), "clearsActiveVehicle": clears_active}
