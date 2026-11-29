from .opening_reclamation_v2_fixed_rift import fixed_rift_has_target_witness


RANDOM_RIFT_ID = "random_dungeon_1"
RANDOM_RIFT_MAP_ID = "sandbox_1_rift_normal_1"
RANDOM_RIFT_TARGET_STAGE = "sandbox_1_23"
RANDOM_RIFT_TARGET_TYPE = 7
RANDOM_RIFT_MAX_DAYS = 3
RANDOM_RIFT_RAID_GROUP = "turtle_god"


def random_rift_reservation():
    return {
        "rift": RANDOM_RIFT_ID, "map": RANDOM_RIFT_MAP_ID,
        "mainTarget": "wild_hunt_2", "subTarget": "",
        "climate": "sandbox_1_climate_01", "terrain": "sandbox_1_landscape_01",
        "enemy": "sandbox_1_enemy_none", "effect": "",
        "difficulty": "difficulty_0", "team": "",
    }


def random_rift_target_cleared(drop_counts, *, won, retreat):
    return fixed_rift_has_target_witness(drop_counts, won=won, retreat=retreat)


def random_rift_runes(level):
    if type(level) is not int:
        return None
    if level == 0:
        return ()
    if level == 1:
        return ("sandbox_1_dungeon_difficulty_1",)
    return None


def random_rift_award(level, *, core_complete):
    if type(level) is not int or level not in (0, 1):
        return None
    if not core_complete:
        return [{"id": "sandbox_1_gold", "count": (40, 50)[level]}], 0

    items = [
        {"id": "sandbox_1_dimensioncoin", "count": (16, 20)[level]},
        {"id": "sandbox_1_diamond", "count": level + 1},
        {"id": "sandbox_1_condiment", "count": level + 1},
    ]
    if level == 1:
        items.append({"id": "sandbox_1_wood", "count": 10})
    return items, (960, 1200)[level]
