MOTH_HUNT_NODE = "n35C1"
MOTH_HUNT_STAGE = "sandbox_1_09"
MOTH_CAPTURE_ITEM = "sandbox_1_animal_8"
MOTH_CAGE_ITEM = "sandbox_1_tactical_20"
MOTH_PEN_NODE = "nB32E"
MOTH_PEN_ITEM = "sandbox_1_building_23"
MOTH_PEN_ENEMY = "enemy_7042_xbmothb"
MOTH_PEN_POSITION = (3, 5)
MOTH_PRODUCT_ITEM = "sandbox_1_poultry"


def base_moth_capture(node_id, stage_id, drops, *, won, retreat, cage_ready):
    if (
        node_id != MOTH_HUNT_NODE or stage_id != MOTH_HUNT_STAGE
        or not cage_ready or not (won or retreat) or not isinstance(drops, dict)
    ):
        return False
    amount = drops.get(MOTH_CAPTURE_ITEM)
    return type(amount) is int and amount == 1


def moth_pen_eligible(node_id, position, *, ordinary, pen_present, terrain_ok, occupied, animal_count):
    if (
        node_id != MOTH_PEN_NODE or not (ordinary and pen_present and terrain_ok)
        or occupied or not isinstance(position, dict)
    ):
        return False
    row, col = position.get("row"), position.get("col")
    return (
        type(row) is int and type(col) is int and (row, col) == MOTH_PEN_POSITION
        and type(animal_count) is int and animal_count > 0
    )


def moth_pen_product(*, ordinary, occupied, pen_health):
    return 1 if ordinary and occupied and type(pen_health) is int and pen_health > 0 else 0
