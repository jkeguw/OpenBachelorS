def warehouse_shop_effect(area, *, floor, zone_index, zone_id, node_id):
    location = {"floor": floor, "zoneIndex": zone_index, "zoneId": zone_id, "nodeId": node_id}
    if area is not None and all(key in area and area[key] == value for key, value in location.items()):
        return {"removedSlots": 1, "salePercent": 90}
    return None


def warehouse_shop_stock(goods, ordinary_relic_ids, ordinary_ticket_ids):
    stock = [good.copy() for good in goods]
    for removable_ids in (ordinary_relic_ids, ordinary_ticket_ids):
        for index in range(len(stock) - 1, -1, -1):
            good = stock[index]
            if good["itemId"] in removable_ids and good["count"] > 0 and not good.get("_sold"):
                del stock[index]
                return stock
    return stock


def warehouse_sale_quote(quote, sale_percent):
    items = [{**item, "gold": item["gold"] * sale_percent // 100} for item in quote["items"]]
    return {**quote, "items": items, "gold": sum(item["gold"] for item in items)}
