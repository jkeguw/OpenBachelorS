from math import cos, radians, sin


VARIANT_TARGET_NODE = "nF98B"
VARIANT_TARGET_RAID_ID = "er_1"

_CENTER_NODE = "nBCF5"
_ZONE = "z_rift"
_NODES = (
    (_CENTER_NODE, 32, 14, 0, 0),
    ("nC336", 9, 6, -15, 1),
    (VARIANT_TARGET_NODE, None, None, 8, 2),
    ("nF177", 12, 6, 20, 3),
    ("n6F44", 38, 5, 28, 4),
    ("nCCAF", 9, 6, 33, 5),
    ("nFB7A", 56, 6, 40, 6),
    ("n1EE5", 12, 6, -33, 2),
    ("n6723", 56, 6, 120, 1),
    ("nAEDF", 38, 5, 130, 2),
    ("n03A8", 9, 6, 138, 3),
    ("n4A53", 38, 5, 151, 4),
    ("nC832", 12, 6, -125, 1),
    ("nA470", 56, 6, -135, 2),
    ("nFA52", 12, 6, -150, 3),
    ("n5E59", 9, 6, -116, 3),
    ("n3779", 38, 5, -128, 4),
)
_EDGES = (
    (_CENTER_NODE, "nC336"),
    (_CENTER_NODE, "n6723"),
    (_CENTER_NODE, "nC832"),
    ("nC336", VARIANT_TARGET_NODE),
    (VARIANT_TARGET_NODE, "nF177"),
    ("nF177", "n6F44"),
    ("n6F44", "nCCAF"),
    ("nCCAF", "nFB7A"),
    ("n6723", "nAEDF"),
    ("nAEDF", "n03A8"),
    ("n03A8", "n4A53"),
    ("nC832", "nA470"),
    ("nA470", "nFA52"),
    ("nC336", "n1EE5"),
    ("nA470", "n5E59"),
    ("n5E59", "n3779"),
)


def build_variant_rift_dungeon(
    min_distances, *, map_id, rift_id, target_stage_id, target_node_type, max_days,
    raid_group_key, raid_counts,
):
    adjacency = {node_id: [] for node_id, *_ in _NODES}
    for source, target in _EDGES:
        adjacency[source].append(target)
        adjacency[target].append(source)

    nodes = {}
    stages = {}
    for node_id, stage_number, kind, angle, depth in _NODES:
        if node_id == VARIANT_TARGET_NODE:
            stage_id = target_stage_id
            kind = target_node_type
        else:
            stage_id = f"sandbox_1_{stage_number:02d}"
        # Scale the displayed radii to fit the V079 camera bounds.
        radius = min_distances[node_id] * 0.9
        bearing = radians(angle)
        position = [round(radius * cos(bearing), 3), round(radius * sin(bearing), 3)]
        nodes[node_id] = {
            "zone": _ZONE,
            "type": kind,
            "state": 2 if depth <= 1 else 1,
            "relate": {"pos": position, "adj": adjacency[node_id], "depth": depth},
            "stageId": stage_id,
            "weatherLv": 0,
        }
        stages[node_id] = {
            "id": stage_id, "state": 0, "view": "", "building": [], "action": [],
        }

    stages[_CENTER_NODE]["port"] = [
        {"key": "trap_447_xbmcv", "pos": [7, 11], "hpRatio": 10000, "isDead": 0},
    ]
    raid = {
        "enemyRushType": 0, "groupKey": raid_group_key, "state": 0, "day": 1,
        "path": [VARIANT_TARGET_NODE], "enemy": [[count, count] for count in raid_counts],
        "badge": 0, "src": {"type": 0, "id": rift_id},
    }
    return {
        "game": {"mapId": map_id, "day": 1, "maxDay": 0, "ap": 2, "maxAp": 2},
        "map": {
            "season": {"type": 0, "remain": max_days, "total": max_days},
            "zone": {_ZONE: {"state": 1, "weather": 0}},
            "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {"enemyRush": {VARIANT_TARGET_RAID_ID: raid}, "rareAnimal": {}},
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }
