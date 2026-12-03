from .opening_roguelike import opening_roguelike_theme


THEME = "rogue_5"


def yan_squad_buffs(current, kind):
    theme = opening_roguelike_theme(THEME)
    for _, item in current["inventory"]["relic"]:
        item_id = item["id"]
        if item_id not in theme["items"] or theme["items"][item_id]["type"] != "BAND":
            continue
        for _, buff in theme["relics"][item_id]["buffs"]:
            if buff["key"] == kind:
                yield {field["key"]: field for _, field in buff["blackboard"]}


def apply_yan_merchant_discount(current, goods):
    discounts = {
        (fields["id"]["valueStr"], fields["rarity"]["valueStr"]): fields["up"]["value"]
        for fields in yan_squad_buffs(current, "shop_discount_rarity")
    }
    if not discounts:
        return
    theme = opening_roguelike_theme(THEME)
    for good in goods:
        rarity = theme["items"][good["itemId"]]["rarity"]
        if (discount := discounts.get((good["priceId"], rarity))) is not None:
            good["priceCount"] = int(good["origCost"] * (1 + discount))
            good["displayPriceChg"] = good["priceCount"] != good["origCost"]
