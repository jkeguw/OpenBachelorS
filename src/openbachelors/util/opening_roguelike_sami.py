from .opening_roguelike_route import (
    STORY,
    has_route_relic,
    put_route_finale,
    put_scene,
    route_scene,
    theme_module,
)


THEME = "rogue_3"
DEFAULT_ENDING = "ro3_ending_1"
ALTERNATE_ENDING = "ro3_ending_2"
DEFAULT_STAGE = "ro3_b_4"
ALTERNATE_STAGE = "ro3_b_5"
TALENT = "rogue_3_outbuff_5"

SACRIFICE = 1024
MARKET = "scene_ro3_sacrifice1_enter"
MARKET_CHOICE = "choice_ro3_sacrifice1_14"
PREMONITION = "scene_ro3_story2_enter"
SEARCH = "choice_ro3_story2_1"
HELMET = "rogue_3_relic_boss_1"
WINTER = "scene_ro3_story1_enter"
ALT_CHOICE = "choice_ro3_story1_2"
SIGILS = ("rogue_3_totem_boss2_a", "rogue_3_totem_boss2_b")
COLLAPSE = "rogue_3_chaos"
ABYSS_TALENT = "rogue_3_outbuff_7"
ABYSS_ROADNET = "rogue_3_relic_boss_2b"
ABYSS_FLOWER = "rogue_3_relic_boss_2"
ABYSS_CAPTIVE = "scene_ro3_story3_enter"
ETERNITY_SCENES = {
    "scene_ro3_ex1_enter", "scene_ro3_ex1_1", "scene_ro3_ex1_2",
    "scene_ro3_ex2_enter", "scene_ro3_ex2_1", "scene_ro3_ex2_2", "scene_ro3_ex2_3",
}

SCENES = {
    MARKET: (MARKET_CHOICE, "choice_ro3_sacrifice1_5"),
    "scene_ro3_sacrifice1_5": ("choice_leave",),
    "scene_ro3_sacrifice1_6": ("choice_leave",),
    PREMONITION: (SEARCH, "choice_leave"),
    "scene_ro3_story2_1": ("choice_leave",),
    WINTER: ("choice_ro3_story1_1", ALT_CHOICE),
    "scene_ro3_story1_1": ("choice_leave",),
    "scene_ro3_story1_2": ("choice_leave",),
}
REWARDS = {
    MARKET_CHOICE: tuple((item, 1) for item in SIGILS),
    SEARCH: ((HELMET, 1),),
    ALT_CHOICE: (("rogue_3_feature_ending_2", 1),),
}


def shape_floor(zone, floor, node_index, boss_type, available):
    if floor == 2 and available:
        put_scene(zone["nodes"][node_index(2, 0)], SACRIFICE, MARKET)
    elif floor == 5:
        put_route_finale(zone, node_index, boss_type, WINTER, DEFAULT_STAGE)


def add_abyss_scout(zone, node_index, scene_id):
    nodes = zone["nodes"]
    source = nodes[node_index(2, 0)]
    position = {"x": 3, "y": 1}
    index = node_index(3, 1)
    scout = {"index": index, "pos": position, "next": source["next"].copy()}
    put_scene(scout, STORY, scene_id)
    nodes[index] = scout
    source["next"].append(position)


def add_eternity_change(zone, node_index, plan):
    nodes = zone["nodes"]
    source = nodes[node_index(2, 0)]
    position = plan["pos"]
    index = node_index(position["x"], position["y"])
    node = {"index": index, "pos": position, "next": plan["next"]}
    put_scene(node, STORY, plan["scene"])
    nodes[index] = node
    source["next"].append(position)


def abyss_scene(scene_id, choices):
    rewards = {
        "choice_ro3_scout_3": ((ABYSS_ROADNET, 1),),
        "choice_ro3_story3_1": ((ABYSS_FLOWER, 1),),
    }
    return route_scene(
        THEME, scene_id, choices, rewards,
        blocked=next((choice for choice, allowed in choices.items() if not allowed), None),
        costs={"choice_ro3_story3_1": ((COLLAPSE, 3),)},
    )


def scene(current, scene_id):
    blocked = ALT_CHOICE if not has_route_relic(current, HELMET) else None
    return route_scene(
        THEME, scene_id, SCENES[scene_id], REWARDS, blocked,
        costs={MARKET_CHOICE: ((COLLAPSE, 4),)},
    )


def initialize(current):
    current["module"]["totem"] = {"totemPiece": [], "predictTotemId": None}
    current["module"]["chaos"] = {
        "value": 0, "level": 0, "curMaxValue": band_size(0),
        "chaosList": [], "predict": None, "deltaChaos": None, "lastBattleGain": 0,
    }


def band_size(level):
    band = theme_module(THEME, "chaos")["levelInfoDict"]["rule_1"][str(level)]
    return band["chaosLevelEndNum"] - band["chaosLevelBeginNum"]


def add_collapse(current, count):
    chaos = current["module"]["chaos"]
    before = level = chaos["level"]
    value = chaos["value"] + count
    cap = chaos["curMaxValue"]
    maximum = theme_module(THEME, "chaos")["moduleConsts"]["maxChaosLevel"]
    while level < maximum and value >= cap:
        value -= cap
        level += 1
        cap = band_size(level)
    chaos["value"] = value
    chaos["level"] = level
    chaos["curMaxValue"] = cap
    # Threshold bookkeeping is independent of the as-yet unsupported paradigm draw.
    chaos["deltaChaos"] = {"dValue": count, "preLevel": before, "afterLevel": level, "dChaos": []}


def add_sigil(current, item, timestamp):
    module = current["module"]["totem"]
    pieces = module["totemPiece"].copy()
    inst = f"totem_{len(pieces) + 1}"
    pieces.append({"id": item, "instId": inst, "used": False, "affix": None, "ts": timestamp})
    module["totemPiece"] = pieces
    return inst


def pair(current, indices):
    if len(indices) != 2:
        return None
    pieces = current["module"]["totem"]["totemPiece"].copy()
    selected = [piece for piece in pieces if piece["instId"] in indices and not piece["used"]]
    if {piece["id"] for piece in selected} != set(SIGILS):
        return None
    return pieces, selected


def valid_target(source, target, node_type):
    location = theme_module(THEME, "totemBuff")["totemBuffDatas"][SIGILS[0]]
    distance = target["pos"]["x"] - source["pos"]["x"]
    return (
        target["pos"].copy() in source["next"].copy()
        and location["distanceMin"] <= distance <= location["distanceMax"]
        and node_type in location["linkedNodeTypeData"]["effectiveNodeTypes"].copy()
    )
