HUNT_RIFT_ID = "hunt_dungeon_1"
HUNT_RIFT_MAP_ID = "sandbox_1_hunt_normal_1"
HUNT_RIFT_TARGET_STAGE = "sandbox_1_104"
HUNT_RIFT_TARGET_TYPE = 6
HUNT_RIFT_TARGET_GROUP = "xbcas_prey"
HUNT_RIFT_TARGET_ENEMY = "enemy_7051_xbcas"
HUNT_RIFT_TARGET_UID = 1
MAX_DAYS = 5

HUNT_RIFT_FIRST_GIFT = (
    ("sandbox_1_food_52", 1),
    ("sandbox_1_tactical_43", 3),
    ("sandbox_1_tactical_35", 5),
    ("sandbox_1_tactical_36", 5),
    ("sandbox_1_stamina", 8),
)

_LOW_PRESSURE_RUNES = ("sandbox_1_hunt_difficulty_0", "sandbox_1_hunt_difficulty_0a")
_LEVEL_AWARDS = {0: (10, 25, 960), 1: (16, 40, 1200)}


def hunt_rift_reservation():
    return {
        "rift": HUNT_RIFT_ID, "map": HUNT_RIFT_MAP_ID,
        "mainTarget": "prey_hunt_1", "subTarget": "",
        "climate": "sandbox_1_climate_02", "terrain": "sandbox_1_landscape_01",
        "enemy": "sandbox_1_enemy_none", "effect": "", "difficulty": "hunt_difficulty_0", "team": "",
    }


def hunt_rift_target_result(rows, expected_uid, *, won):
    if not won or rows is None or rows == []:
        return False
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        return None
    row = rows[0]
    uid = row.get("uid")
    if type(uid) is not int or uid != expected_uid or row.get("enemyId") != HUNT_RIFT_TARGET_ENEMY:
        return None
    outcome = row.get("outcome")
    if outcome not in ("defeated", "alive"):
        return None
    return outcome == "defeated"


def hunt_rift_runes(level):
    if level not in _LEVEL_AWARDS:
        return None
    return _LOW_PRESSURE_RUNES


def hunt_rift_award(level, *, core_complete):
    award = _LEVEL_AWARDS.get(level)
    if award is None:
        return None
    wood, compensation, score = award
    if not core_complete:
        return [{"id": "sandbox_1_gold", "count": compensation}], 0
    return [
        {"id": "sandbox_1_preserve", "count": 1},
        {"id": "sandbox_1_wood", "count": wood},
    ], score
