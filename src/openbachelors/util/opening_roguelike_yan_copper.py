from random import Random

from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_roguelike import opening_roguelike_theme
from .opening_roguelike_items import apply_run_resource


THEME = "rogue_5"
BASE_COPPER = "rogue_5_copper_B_01_a"
BASE_BAG = (BASE_COPPER,) * 3 + tuple(
    f"rogue_5_copper_B_{number:02}_a" for number in range(6, 10)
)
INVESTIGATION_BAG = tuple(
    f"rogue_5_copper_F_{number:02}_a" for number in (12, 15, 16, 17, 18, 19, 20, 22, 24, 27)
)
DRAW_SIZE = 3
DRAW_DIVINATIONS = {
    "HIGH": "rogue_5_levelEVE_1", "MID": "rogue_5_levelEVE_2", "LOW": "rogue_5_levelEVE_3",
}


def copper_data():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["copperData"]


def initialize_yan_copper_bag(current, coin_ids):
    data = copper_data()
    now = int(faketime())
    bag = {
        f"c_{number}": {"id": data[coin_id]["id"], "isDrawn": False, "layer": 0, "countDown": 0, "ts": now}
        for number, coin_id in enumerate(coin_ids, 1)
    }
    current["module"]["copper"] = {
        "bag": bag, "redrawCost": 0, "redrawFreeze": False, "redrawFreezeCnt": 0,
    }
    return bag


def start_yan_sky_draw(current, seed):
    bag = initialize_yan_copper_bag(current, BASE_BAG)
    data = copper_data()
    keys = Random(f"{seed}:yan-sky").sample(list(bag), DRAW_SIZE)
    levels = {data[bag[key]["id"]]["luckyLevel"] for key in keys}
    divine = DRAW_DIVINATIONS[next(iter(levels))] if len(levels) == 1 else DRAW_DIVINATIONS["MID"]
    current["player"]["pending"] = [{
        "index": "e_7", "type": "DRAW_COPPER",
        "content": {"drawCopper": {"copper": keys, "divineEventId": divine}},
    }]


def copper_effects(coin_id, key, trigger):
    theme = opening_roguelike_theme(THEME)
    for _, item_id in copper_data()[coin_id]["buffItemIdList"]:
        for _, buff in theme["relics"][item_id]["buffs"]:
            if buff["key"] != key:
                continue
            fields = {field["key"]: field for _, field in buff["blackboard"]}
            if fields["trig_type"]["valueStr"] == trigger:
                yield fields


def confirm_yan_sky_draw(current, pending):
    bag = current["module"]["copper"]["bag"]
    prop = current["player"]["property"]
    theme = opening_roguelike_theme(THEME)
    gained = []
    for _, key in pending["content"]["drawCopper"]["copper"]:
        coin = bag[key]
        coin["isDrawn"] = True
        coin["layer"] += 1
        for fields in copper_effects(coin["id"], "immediate_reward", "TAKE_OUT"):
            item_id = fields["id"]["valueStr"]
            count = int(fields["count"]["value"])
            kind = theme["items"][item_id]["type"]
            apply_run_resource(prop, kind, count)
            gained.append({"id": item_id, "count": count, "type": kind})
    return gained


def put_back_yan_sky_copper(current):
    bag = current["module"]["copper"]["bag"]
    for _, coin in bag:
        if not coin["isDrawn"]:
            continue
        coin["isDrawn"] = False
        for fields in copper_effects(coin["id"], "copper_exchange", "PUT_BACK"):
            coin["id"] = fields["id"]["valueStr"]
            coin["layer"] = 0
