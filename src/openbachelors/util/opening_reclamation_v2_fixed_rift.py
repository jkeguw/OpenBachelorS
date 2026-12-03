from math import cos, radians, sin


FIXED_RIFT_ID = "fixed_dungeon_1"
FIXED_RIFT_MAP_ID = "sandbox_1_rift_fixed_1"
FIXED_RIFT_ORDER_NODE = "n4121"
FIXED_RIFT_TARGET_NODE = "n6863"
FIXED_RIFT_TARGET_STAGE = "sandbox_1_23"
FIXED_RIFT_RAID_ID = "er_1"
FIXED_RIFT_RAID_GROUP = "turtle_god"
MAX_DAYS = 3

_ZONE = "z_rift"
_NODES = (
    ("n4542", 32, 14, 0, 0),
    ("n6863", 23, 7, 90, 1),
    ("n6466", 79, 3, 160, 2),
    ("n2302", 74, 3, 50, 1),
    ("n87D2", 75, 3, 0, 2),
    ("n239C", 73, 3, -32, 1),
    ("n2491", 67, 7, 170, 3),
    ("n70E8", 12, 6, -17, 3),
)
_EDGES = (
    ("n4542", "n6863"),
    ("n4542", "n239C"),
    ("n4542", "n2302"),
    ("n6863", "n6466"),
    ("n6863", "n87D2"),
    ("n6863", "n2302"),
    ("n6466", "n2491"),
    ("n87D2", "n70E8"),
)


def build_fixed_rift_dungeon(min_distances):
    adjacency = {node_id: [] for node_id, *_ in _NODES}
    for source, target in _EDGES:
        adjacency[source].append(target)
        adjacency[target].append(source)

    nodes = {}
    stages = {}
    for node_id, stage_number, kind, angle, depth in _NODES:
        stage_id = f"sandbox_1_{stage_number:02d}"
        radius = min_distances[node_id]
        bearing = radians(angle)
        # The fixed angles project the shipped minimum distances onto the local map.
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

    return {
        "game": {"mapId": FIXED_RIFT_MAP_ID, "day": 1, "maxDay": 0, "ap": 2, "maxAp": 2},
        "map": {
            "season": {"type": 0, "remain": MAX_DAYS, "total": MAX_DAYS},
            "zone": {_ZONE: {"state": 1, "weather": 0}},
            "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {
            "enemyRush": {
                FIXED_RIFT_RAID_ID: {
                    "enemyRushType": 0, "groupKey": FIXED_RIFT_RAID_GROUP, "state": 0, "day": 1,
                    "path": [FIXED_RIFT_TARGET_NODE], "enemy": [[1, 1]], "badge": 0,
                    "src": {"type": 0, "id": FIXED_RIFT_ID},
                },
            },
            "rareAnimal": {},
        },
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }


def fixed_rift_has_target_witness(drop_counts, *, won, retreat):
    amount = drop_counts.get("sandbox_1_ttlmeat")
    return (won or retreat) and type(amount) is int and amount == 2


def fixed_rift_award(*, core_complete):
    if not core_complete:
        return [], 0
    return [
        {"id": "sandbox_1_dimensioncoin", "count": 10},
        {"id": "sandbox_1_condiment", "count": 1},
        {"id": "sandbox_1_gold", "count": 100},
    ], 1000
