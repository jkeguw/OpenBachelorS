from .opening_roguelike_blackflow import BLACKFLOW_ALT_STAGE, BLACKFLOW_DEFAULT_STAGE


BLACKFLOW_ENDINGS = "blackflowEndings"
BLACKFLOW_ENDING_FLOOR = 6
BLACKFLOW_ENDING_STEPS = 5
BLACKFLOW_ENDING_PRIORITY_UNVERIFIED = "unverified"
BLACKFLOW_ENDING_DESTINATIONS = {
    "rogue_6_relic_final_3": {
        "zoneId": "zone_6", "stageId": "ro6_b_6", "endingId": "ro6_ending_3",
    },
    "rogue_6_relic_final_8": {
        "zoneId": "zone_7", "stageId": "ro6_b_7", "endingId": "ro6_ending_4",
    },
}


def select_blackflow_ending_marker(floor, stage_id, relic_ids):
    if floor != 5 or stage_id not in (BLACKFLOW_DEFAULT_STAGE, BLACKFLOW_ALT_STAGE):
        return None
    markers = BLACKFLOW_ENDING_DESTINATIONS.keys() & set(relic_ids)
    if len(markers) > 1:
        return BLACKFLOW_ENDING_PRIORITY_UNVERIFIED
    return next(iter(markers), None)


def blackflow_ending_destination(progress):
    return BLACKFLOW_ENDING_DESTINATIONS.get(progress.get(BLACKFLOW_ENDINGS))


def blackflow_ending_floor(index, destination, node_index, *, empty_type, boss_type):
    origin_id = node_index(0, 0)
    boss_id = node_index(1, 0)
    boss_pos = {"x": 1, "y": 0}
    return {
        "id": destination["zoneId"], "index": index, "variation": [],
        "nodes": {
            origin_id: {
                "index": origin_id, "pos": {"x": 0, "y": 0},
                "type": empty_type, "next": [boss_pos],
            },
            boss_id: {
                "index": boss_id, "pos": boss_pos, "type": boss_type,
                "stage": destination["stageId"], "next": [],
            },
        },
    }
