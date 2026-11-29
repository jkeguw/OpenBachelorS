from random import Random

from .opening_roguelike_challenge import (
    PHANTOM_ENCOUNTERS,
    SAMI_GUARD,
    SAMI_MERCHANT,
    SAMI_TRAVELER,
    SARKAZ_CURSES,
    YAN_COPPERS,
    opening_challenge_variant,
)
from .opening_roguelike_map import available_stages, stage_choices
from .opening_roguelike_sami_merchant import sami_merchant_floor
from .opening_roguelike_sami_traveler import sami_traveler_floor


REST = 16
SACRIFICE = 1024
SAMI_GUARD_BOSS = "ro3_b_6"
SAMI_INVESTIGATION_ENDING = "ro3_ending_c"
SARKAZ_SACRIFICE_SCENE = "scene_ro4_sacrifice1_enter"
SCENES = {
    PHANTOM_ENCOUNTERS: {
        "scene_rest_enter": {"choice_rest_1": 5, "choice_rest_3": 3, "choice_leave": 0},
        "scene_rest_1": {"choice_leave": 0},
        "scene_rest_3": {"choice_leave": 0},
    },
    SAMI_GUARD: {
        "scene_ro3_rest1_enter": {"choice_ro3_rest1_1": 3, "choice_ro3_rest1_3": 3, "choice_leave": 0},
        "scene_ro3_rest1_1": {"choice_leave": 0},
        "scene_ro3_rest1_3": {"choice_leave": 0},
    },
    SAMI_MERCHANT: {"scene_ro3_rest1_enter": {"choice_leave": 0}},
    SAMI_TRAVELER: {"scene_ro3_rest1_enter": {"choice_leave": 0}},
    SARKAZ_CURSES: {SARKAZ_SACRIFICE_SCENE: {"choice_leave": 0}},
}


def investigation_scene_choices(game, scene, *, progress=None):
    return SCENES.get(opening_challenge_variant(game, progress), {}).get(scene)


def investigation_scene(theme, scene, option_counts):
    options = {}
    for choice, count in option_counts.items():
        rewards = []
        if count:
            item_id = theme["choices"][choice]["displayData"]["itemId"]
            rewards.append({"id": item_id, "type": theme["items"][item_id]["type"], "count": count})
        options[choice] = {"costs": [], "rewards": rewards}
    return {"index": "e_7", "type": "SCENE", "content": {"scene": {
        "id": scene, "choices": dict.fromkeys(options, 1), "choiceAdditional": options,
    }}}


def apply_investigation_floor(theme, game, zone, floor, seed, node_index, types, *, progress=None):
    preset = opening_challenge_variant(game, progress)
    if preset == PHANTOM_ENCOUNTERS and floor < 6:
        for node in zone["nodes"].values():
            if node["type"] in (types["battle"], types["elite"]):
                node.pop("stage")
                node.update(type=REST, realContent={"scene": "scene_rest_enter"})
    elif preset == SAMI_GUARD and floor <= 5:
        zone["nodes"] = sami_guard_floor(theme, floor, seed, node_index, types)
    elif preset == SAMI_MERCHANT and floor <= 5:
        zone["nodes"] = sami_merchant_floor(floor, node_index, types)
    elif preset == SAMI_TRAVELER and floor <= 5:
        zone["nodes"] = sami_traveler_floor(floor, seed, node_index, types)
    elif preset == SARKAZ_CURSES and floor in (2, 3, 4):
        node = zone["nodes"][node_index(2, 0)]
        node.update(type=SACRIFICE, realContent={"scene": SARKAZ_SACRIFICE_SCENE})
    elif preset == YAN_COPPERS:
        battles, _, _ = stage_choices(theme)
        used_stages = {node.get("stage") for node in zone["nodes"].values()}
        elite = [stage for stage in available_stages(battles, floor, "e") if stage not in used_stages]
        rng = Random(f"{seed}:yan-investigation-elite:{floor}")
        first = zone["nodes"][node_index(1, 0)]
        first.update(type=types["elite"], stage=rng.choice(elite))


def sami_guard_floor(theme, floor, seed, node_index, types):
    rest = "scene_ro3_rest1_enter"
    if floor in (1, 3):
        layout = ((REST, rest), (REST, rest), (types["shop"], None))
    elif floor in (2, 4):
        battles, _, _ = stage_choices(theme)
        rng = Random(f"{seed}:sami-investigation-guard:{floor}")
        layout = tuple((types["battle"], stage) for stage in rng.sample(battles[3, "e"], 3))
    else:
        layout = ((types["shop"], None), (REST, rest), (types["boss"], SAMI_GUARD_BOSS))

    nodes = {}
    for x, (kind, content) in enumerate(((types["shop"], None), *layout)):
        key = node_index(x, 0)
        node = {"index": key, "pos": {"x": x, "y": 0}, "type": kind, "next": []}
        if x < len(layout):
            node["next"] = [{"x": x + 1, "y": 0}]
        elif kind != types["boss"]:
            node["zone_end"] = True
        if kind == REST:
            node["realContent"] = {"scene": content}
        elif kind != types["shop"]:
            node["stage"] = content
        nodes[key] = node
    return nodes
