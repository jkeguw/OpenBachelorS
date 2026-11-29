from .opening_roguelike_route import (
    STORY,
    has_route_relic,
    put_route_finale,
    put_scene,
    route_scene,
    theme_module,
)


THEME = "rogue_4"
DEFAULT_ENDING = "ro4_ending_1"
ALTERNATE_ENDING = "ro4_ending_2"
DEFAULT_STAGE = "ro4_b_4"
ALTERNATE_STAGE = "ro4_b_5"

ALCHEMY = 131072
CROWNING = "scene_ro4_fin1_enter"
CROWN_CHOICE = "choice_ro4_fin1_1"
EPILOGUE = "scene_ro4_end1_enter"
ALT_CHOICE = "choice_ro4_end1_1"
ANGEL_TALENT = "rogue_4_outbuff_9"
ANGEL_FINAL_KEY = "rogue_4_relic_final_11"
ANGEL_INPUT_SCENES = ("scene_ro4_res5_enter", "scene_ro4_sacrifice1_enter")
SACRIFICE_COMMIT = "sarkazSacrifice"
LOTUS_DUEL_SCENE = "scene_ro4_sala1_enter"
IMPECCABLE_OMEN = "scene_ro4_fin3_enter"
IMPECCABLE_FORGE = "scene_ro4_fin4_enter"
IMPECCABLE_SCENES = {
    IMPECCABLE_OMEN, "scene_ro4_fin3_1", "scene_ro4_fin3_2",
    IMPECCABLE_FORGE, "scene_ro4_fin4_1", "scene_ro4_fin4_2",
}
IMPECCABLE_DONORS = {
    4: ("ro4_n_4_10", {"x": 3, "y": 1}, "battle"),
    5: ("ro4_e_5_9", {"x": 3, "y": 2}, "elite"),
}
SHADOW_ESCAPE_RELIC = "rogue_4_relic_legacy_75"
LOTUS_SCENES = {
    "scene_ro4_sacrifice1_14": ("choice_ro4_sacrifice1_12", "choice_leave"),
    "scene_ro4_sacrifice1_15": ("choice_leave",),
    "scene_ro4_sala1_3": ("choice_ro4_sala1_5", "choice_leave"),
    "scene_ro4_end1_5": ("choice_leave",),
    "scene_ro4_end1_6": ("choice_leave",),
}
LOTUS_CHOICE_FOLLOWUP = {
    "choice_ro4_sacrifice1_11": "scene_ro4_sacrifice1_14",
    "choice_ro4_sacrifice1_12": "scene_ro4_sacrifice1_15",
    "choice_ro4_sala1_4": "scene_ro4_sala1_3",
    "choice_ro4_end1_5": "scene_ro4_end1_5",
    "choice_ro4_end1_6": "scene_ro4_end1_6",
}

SCENES = {
    CROWNING: (CROWN_CHOICE, "choice_ro4_fin1_2"),
    "scene_ro4_fin1_1": ("choice_leave",),
    "scene_ro4_fin1_2": ("choice_leave",),
    EPILOGUE: (ALT_CHOICE, "choice_ro4_end1_2"),
    "scene_ro4_end1_1": ("choice_leave",),
    "scene_ro4_end1_2": ("choice_leave",),
}


def formula():
    return theme_module(THEME, "fragment")["alchemyFormulaData"]["alchemyfomula1"]


def shape_floor(zone, floor, node_index, boss_type, available):
    if floor == 2 and available:
        put_scene(zone["nodes"][node_index(2, 0)], STORY, CROWNING)
    elif floor == 4 and available:
        zone["nodes"][node_index(2, 0)]["type"] = ALCHEMY
    elif floor == 5:
        put_route_finale(zone, node_index, boss_type, EPILOGUE if available else None, DEFAULT_STAGE)


def add_angel_sources(zone, node_index):
    nodes = zone["nodes"]
    source = nodes[node_index(2, 0)]
    successors = source["next"].copy()
    resource_pos, sacrifice_pos = {"x": 3, "y": 1}, {"x": 3, "y": 2}
    for scene, pos, following in zip(
        ANGEL_INPUT_SCENES, (resource_pos, sacrifice_pos), ([sacrifice_pos], successors),
    ):
        index = node_index(pos["x"], pos["y"])
        node = {"index": index, "pos": pos, "next": following}
        put_scene(node, STORY, scene)
        nodes[index] = node
    source["next"].append(resource_pos)


def add_lotus_duel(zone, node_index):
    nodes = zone["nodes"]
    source = nodes[node_index(2, 0)]
    position = {"x": 3, "y": 1}
    index = node_index(3, 1)
    duel = {"index": index, "pos": position, "next": source["next"].copy()}
    put_scene(duel, STORY, LOTUS_DUEL_SCENE)
    nodes[index] = duel
    source["next"].append(position)


def add_impeccable_omen(zone, node_index):
    nodes = zone["nodes"]
    source = nodes[node_index(2, 0)]
    position = {"x": 3, "y": 3}
    index = node_index(3, 3)
    omen = {"index": index, "pos": position, "next": source["next"].copy()}
    put_scene(omen, STORY, IMPECCABLE_OMEN)
    nodes[index] = omen
    source["next"].append(position)


def add_impeccable_donor(zone, floor, node_index, types, stages):
    stage_id, position, kind = IMPECCABLE_DONORS[floor]
    nodes = zone["nodes"]
    occupied = {node["stage"] for node in nodes.values() if "stage" in node}
    prefix = stage_id.rsplit("_", 1)[0] + "_"
    # Reserve the donor for the downstream branch even if the ordinary map rolled it.
    for node in nodes.values():
        if node.get("stage") == stage_id:
            replacement = next(name for name, _ in stages if name.startswith(prefix) and name not in occupied)
            node["stage"] = replacement
            occupied.add(replacement)
    for node in nodes.values():
        if node["pos"]["x"] == 2:
            node["next"].append(position)
    index = node_index(position["x"], position["y"])
    nodes[index] = {
        "index": index, "pos": position, "type": types[kind], "stage": stage_id,
        "next": [nodes[node_index(3, 0)]["pos"]],
    }


def add_impeccable_forge(zone, node_index):
    nodes = zone["nodes"]
    position = {"x": 3, "y": 3}
    for node in nodes.values():
        scene = node.get("realContent", {}).get("scene")
        if node["pos"]["x"] == 2 or scene == LOTUS_DUEL_SCENE:
            node["next"].append(position)
    donor = nodes.get(node_index(3, 2))
    if donor is not None:
        donor["next"].append(position)
        duel = nodes.get(node_index(3, 1))
        if duel is not None:
            donor["next"].append(duel["pos"])
    index = node_index(3, 3)
    forge = {"index": index, "pos": position, "next": [nodes[node_index(3, 0)]["pos"]]}
    put_scene(forge, STORY, IMPECCABLE_FORGE)
    nodes[index] = forge


def scene(current, scene_id):
    recipe = formula()
    blocked = ALT_CHOICE if not has_route_relic(current, recipe["rewardId"]) else None
    rewards = {
        CROWN_CHOICE: tuple((item, 1) for item in recipe["fragmentIds"].copy()),
        ALT_CHOICE: (("rogue_4_feature_ending_2", 1),),
    }
    return route_scene(THEME, scene_id, SCENES[scene_id], rewards, blocked)


def initialize(current):
    config = theme_module(THEME, "fragment")["moduleConsts"]
    limit = config["limitWeightThresholdValue"]
    current["module"]["fragment"] = {
        "totalWeight": 0, "limitWeight": limit, "overWeight": limit + config["overWeightThresholdValue"],
        "fragments": {}, "troopWeights": {}, "troopCarry": [], "sellCount": 0, "currInspiration": None,
    }


def add_fragment(current, item, timestamp):
    data = theme_module(THEME, "fragment")["fragmentData"][item]
    fragment = current["module"]["fragment"]
    fragments = fragment["fragments"]
    inst = f"f_{len(fragments) + 1}"
    fragments[inst] = {
        "index": inst, "id": item, "value": data["value"], "weight": data["weight"],
        "price": 0, "used": False, "ts": timestamp,
    }
    fragment["totalWeight"] += data["weight"]
    return inst


def ingredients(current, indices):
    if len(indices) != 2 or indices[0] == indices[1]:
        return None
    fragments = current["module"]["fragment"]["fragments"]
    if any(index not in fragments or fragments[index]["used"] for index in indices):
        return None
    selected = [fragments[index] for index in indices]
    if sorted(piece["id"] for piece in selected) != sorted(formula()["fragmentIds"].copy()):
        return None
    return selected


def alchemy_pending(current):
    fragments = current["module"]["fragment"]["fragments"]
    available = {piece["id"] for _, piece in fragments if not piece["used"]}
    return {
        "index": "e_24", "type": "ALCHEMY",
        "content": {"alchemy": {"canAlchemy": set(formula()["fragmentIds"].copy()) <= available}},
    }


def alchemy_reward():
    recipe = formula()
    return {
        "index": "e_25", "type": "ALCHEMY_REWARD",
        "content": {"alchemyReward": {
            "items": [{"id": recipe["rewardId"], "count": recipe["rewardCount"]}],
            "isSSR": True, "isFail": False,
        }},
    }
