from random import Random

from .opening_roguelike_challenge_map import REST
from .opening_roguelike_nodes import node_scene, normal_run, place_node


SAFE_CORNER = "safeCorner"
LEAVE = "choice_leave"
# Option reward counts come from the option descriptions in the topic table;
# the other themes' option lists are PRTS 事件一览 (安全的角落), version 1 of each scene.
PHANTOM_FIRST = {
    "choice_rest_1": ("rogue_1_hp", 5),
    "choice_rest_2": ("rogue_1_upgrade_ticket_all", 1),
    "choice_rest_3": ("rogue_1_population", 3),
    "choice_rest_4": ("rogue_1_squad_capacity", 1),
}
MIZUKI_FIRST = {
    "choice_ro2_rest_1": ("rogue_2_hpmax", 3),
    "choice_ro2_rest_2": ("rogue_2_upgrade_ticket_all", 1),
    "choice_ro2_rest_3": ("rogue_2_population", 3),
    "choice_ro2_rest_4": ("rogue_2_squad_capacity", 1),
    "choice_ro2_rest_5": ("rogue_2_dice", 2),
    "choice_ro2_rest_6": ("rogue_2_san", 15),
}
MIZUKI_SECOND = {f"choice_ro2_rest_{number}": f"choice_ro2_rest_{number + 8}" for number in range(1, 7)}
MIZUKI_REUSE = "choice_ro2_rest_7"
MIZUKI_REUSE_SCENE = "scene_ro2_rest_7"
# V079 has no blackboard key for the extra pick; only the item text mentions it.
MIZUKI_EXTRA_BANDS = frozenset({"rogue_2_band_20", "rogue_2_band_21", "rogue_2_band_22"})
# A pool token is resolved to one item when the scene is built (the route's resolve_node_pool).
SAMI_SIGIL_POOL = "pool_all_totem"
SAMI_FIRST = {
    "choice_ro3_rest1_1": ("rogue_3_hpmax", 3),
    "choice_ro3_rest1_2": ("rogue_3_upgrade_ticket_all", 1),
    "choice_ro3_rest1_3": ("rogue_3_population", 3),
    "choice_ro3_rest1_4": ("rogue_3_squad_capacity", 1),
    "choice_ro3_rest1_5": ("rogue_3_vision", 1),
    "choice_ro3_rest1_6": (SAMI_SIGIL_POOL, 1),
}
SARKAZ_FIRST = {
    "choice_ro4_rest1_1": ("rogue_4_hpmax", 3),
    "choice_ro4_rest1_2": ("rogue_4_upgrade_ticket_all", 1),
    "choice_ro4_rest1_3": ("rogue_4_population", 3),
    "choice_ro4_rest1_4": ("rogue_4_squad_capacity", 1),
    "choice_ro4_rest1_7": ("rogue_4_fragment_I_1", 2),
    "choice_ro4_rest1_9": ("rogue_4_max_weight", 2),
}
# Light-the-candle and the Tianshifu options need the Yan stash and route flows, which this node does not own.
YAN_FIRST = {
    "choice_ro5_rest1_1": ("rogue_5_hpmax", 3),
    "choice_ro5_rest1_3": ("rogue_5_squad_capacity", 1),
    "choice_ro5_rest1_5": ("rogue_5_population", 3),
    "choice_ro5_rest1_6": ("rogue_5_recruit_ticket_all", 1),
    "choice_ro5_rest1_7": ("rogue_5_hp", 5),
    "choice_ro5_rest1_11": ("rogue_5_feature_rest_levelcharlimit", 1),
}
CORNERS = {
    "rogue_1": {
        "enter": "scene_rest_enter",
        "count": 3,
        "first": PHANTOM_FIRST,
        "scenes": {"scene_rest_enter", *(f"scene_rest_{number}" for number in range(1, 5))},
    },
    "rogue_2": {
        "enter": "scene_ro2_rest_enter",
        "count": 4,
        "first": MIZUKI_FIRST,
        "second": MIZUKI_SECOND,
        "scenes": {"scene_ro2_rest_enter", *(f"scene_ro2_rest_{number}" for number in range(1, 14))},
        "first_results": {f"scene_ro2_rest_{number}" for number in range(1, 7)},
    },
    "rogue_3": {
        "enter": "scene_ro3_rest1_enter",
        "count": 3,
        "free": True,
        "first": SAMI_FIRST,
        "scenes": {"scene_ro3_rest1_enter", *(f"scene_ro3_rest1_{number}" for number in range(1, 7))},
    },
    "rogue_4": {
        "enter": "scene_ro4_rest1_enter",
        "count": 3,
        "free": True,
        "first": SARKAZ_FIRST,
        "scenes": {"scene_ro4_rest1_enter", *(f"scene_ro4_rest1_{number}" for number in (1, 2, 3, 4, 7, 9))},
    },
    "rogue_5": {
        "enter": "scene_ro5_rest1_enter",
        "count": 3,
        "free": True,
        "first": YAN_FIRST,
        "scenes": {"scene_ro5_rest1_enter", *(f"scene_ro5_rest1_{number}" for number in (1, 3, 5, 6, 7, 10))},
    },
}


def place_safe_corner(zone, floor, node_index, scene):
    """Add one safe corner beside the first battle lane of a standard floor."""
    nodes = zone["nodes"]
    column = [node for node in nodes.values() if node["pos"]["x"] == 1 and "stage" in node]
    entry = nodes[node_index(0, 0)] if node_index(0, 0) in nodes else None
    lane = max((node["pos"]["y"] for node in column), default=0)
    if zone["id"] != f"zone_{floor}" or entry is None or len(column) != 2 or lane == 0:
        return None
    return place_node(zone, node_index, 1, 3 - lane, REST, scene, entry, nodes[node_index(1, lane)])


def option_number(choice_id):
    return int(choice_id.rpartition("_")[2])


def safe_corner_offer(corner, seed, floor, node_id):
    first = list(corner["first"])
    rng = Random(f"{seed}:safe-corner:{floor}:{node_id}")
    if "free" in corner:
        return sorted(rng.sample(first, corner["count"]), key=option_number)
    return sorted([first[0], *rng.sample(first[1:], corner["count"] - 1)], key=option_number)


class SafeCornerNodes:
    """REST content for the node scene engine: a first pick, optionally a second one."""

    kind = "REST"
    bucket = SAFE_CORNER

    def content(self, route):
        corner = CORNERS.get(route.theme_id)
        if corner is None or not normal_run(route):
            return None
        if "second" in corner and "dice" not in route.player_data["rlv2"]["current"]["module"]:
            return None
        return corner

    def owns(self, route, scene_id):
        corner = self.content(route)
        return corner is not None and scene_id in corner["scenes"]

    def enter_scene(self, route, rng):
        corner = self.content(route)
        return corner["enter"] if corner is not None else None

    def place(self, route, zone, floor):
        corner = self.content(route)
        node = place_safe_corner(zone, floor, route.get_node_idx, corner["enter"]) if corner is not None else None
        return [node["index"]] if node is not None else []

    def choices(self, route, corner, scene_id, record):
        floor, node_id = route.node_record_key().split(":")
        if scene_id == corner["enter"]:
            return safe_corner_offer(corner, route.procedural_seed(), floor, node_id)
        if "second" not in corner:
            return [LEAVE]
        if scene_id == MIZUKI_REUSE_SCENE:
            offer = safe_corner_offer(corner, route.procedural_seed(), floor, node_id)
            return [corner["second"][choice] for choice in offer if choice != record["first"]]
        if scene_id in corner["first_results"] and not ("reused" in record and record["reused"]):
            owned = {item["id"] for _, item in route.player_data["rlv2"]["current"]["inventory"]["relic"]}
            if not MIZUKI_EXTRA_BANDS.isdisjoint(owned):
                return [MIZUKI_REUSE, LEAVE]
        return [LEAVE]

    def rewards(self, route, scene_id, choice_id, record):
        corner = self.content(route)
        first = choice_id if choice_id in corner["first"] else next(
            (name for name, second in corner.get("second", {}).items() if second == choice_id), None,
        )
        if first is None:
            return []
        floor, node_id = route.node_record_key().split(":")
        item_id, count = corner["first"][first]
        return [(route.resolve_node_pool(item_id, f"{route.procedural_seed()}:rest-pool:{floor}:{node_id}"), count)]

    def costs(self, route, scene_id, choice_id, record):
        return []

    def scene(self, route, scene_id, record):
        corner = self.content(route)
        choices = self.choices(route, corner, scene_id, record)
        return node_scene(
            route.theme_id, scene_id, choices,
            {choice: self.rewards(route, scene_id, choice, record) for choice in choices},
        )

    def chosen(self, route, record, scene_id, choice_id):
        if scene_id == self.content(route)["enter"]:
            record["first"] = choice_id
        if choice_id == MIZUKI_REUSE:
            record["reused"] = True


SAFE_CORNER_NODES = SafeCornerNodes()
