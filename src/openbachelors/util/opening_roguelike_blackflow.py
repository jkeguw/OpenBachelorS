from .opening_roguelike_blackflow_expedition import EXPEDITION_CHOICE


BLACKFLOW_RULES = "blackflowRules"
BLACKFLOW_EXPEDITION = "blackflowExpedition"
BLACKFLOW_SCOUT = "scene_ro6_scout_enter"
BLACKFLOW_SCOUT_REST = "choice_ro6_scout_2"
BLACKFLOW_SCOUT_CLOSE = "choice_ro6_scout_4"
BLACKFLOW_SCOUT_CHOICES = {
    BLACKFLOW_SCOUT: (BLACKFLOW_SCOUT_REST, EXPEDITION_CHOICE, "choice_leave"),
    "scene_ro6_scout_1": ("choice_leave",),
    "scene_ro6_scout_3": (BLACKFLOW_SCOUT_CLOSE,),
}
BLACKFLOW_STEPS = {1: 5, 2: 6, 3: 7, 4: 8, 5: 8}
BLACKFLOW_STORY = 32768
BLACKFLOW_BETA = "rogue_6_relic_final_2"
BLACKFLOW_DEFAULT_ENDING = "ro6_ending_1"
BLACKFLOW_ALT_ENDING = "ro6_ending_2"
BLACKFLOW_DEFAULT_STAGE = "ro6_b_4"
BLACKFLOW_ALT_STAGE = "ro6_b_5"
BLACKFLOW_SCENE = "scene_ro6_end2_enter"
BLACKFLOW_ALT_CHOICE = "choice_ro6_end2_3"

SUN_FINAL_SCENES = {
    "scene_ro6_final1_enter", "scene_ro6_final1_1", "scene_ro6_final1_4", "scene_ro6_final1_6",
}
SUN_BUTTON_SCENES = {"scene_ro6_end4_enter", "scene_ro6_end4_1", "scene_ro6_end4_2"}
SUN_PRAYER_CHOICES = {"choice_ro6_final1_8", "choice_ro6_final1_10"}

BLACKFLOW_SCENES = {
    BLACKFLOW_SCENE: ("choice_ro6_end2_1", "choice_ro6_end2_2"),
    "scene_ro6_end2_1": ("choice_leave",),
    "scene_ro6_end2_2": (BLACKFLOW_ALT_CHOICE,),
    **BLACKFLOW_SCOUT_CHOICES,
}
BLACKFLOW_CHOICES = {choice for choices in BLACKFLOW_SCENES.values() for choice in choices}


def blackflow_route_unlocked(record):
    return record.get("endingCnt", {}).get("NORMAL", {}).get(BLACKFLOW_DEFAULT_ENDING, 0) > 0


def has_blackflow_beta(inventory):
    return any(item["id"] == BLACKFLOW_BETA for _, item in inventory["relic"])


def prepare_blackflow_floor(zone, floor, has_beta, node_index):
    if floor != 5:
        return
    nodes = zone["nodes"]
    passage = nodes[node_index(3, 0)]
    boss = next(node for node in nodes.values() if node.get("stage") == BLACKFLOW_DEFAULT_STAGE)
    for position in passage["next"]:
        index = node_index(position["x"], position["y"])
        if index != boss["index"]:
            del nodes[index]
    passage["next"] = [boss["pos"]]
    if not has_beta:
        return

    position = {"x": 4, "y": 1}
    index = node_index(position["x"], position["y"])
    nodes[index] = {
        "index": index, "pos": position, "next": [boss["pos"]], "type": BLACKFLOW_STORY,
        "realContent": {"scene": BLACKFLOW_SCENE},
    }
    passage["next"].append(position)


def add_blackflow_sun_exit(zone):
    exit_node = next(node for node in zone["nodes"].values() if node.get("zone_end"))
    exit_node["type"] = BLACKFLOW_STORY
    exit_node["realContent"] = {"scene": "scene_ro6_final1_enter"}


def add_blackflow_sun_island(zone, plan, node_index, battle_type):
    nodes = zone["nodes"]
    battle, button = plan["islandBattle"], plan["button"]
    battle_pos, button_pos = battle["pos"], button["pos"]
    battle_id = node_index(battle_pos["x"], battle_pos["y"])
    button_id = node_index(button_pos["x"], button_pos["y"])
    nodes[battle_id] = {
        "index": battle_id, "pos": battle_pos, "next": battle["next"],
        "type": battle_type, "stage": battle["stageId"],
    }
    nodes[button_id] = {
        "index": button_id, "pos": button_pos, "next": [],
        "type": BLACKFLOW_STORY, "realContent": {"scene": button["sceneId"]},
    }
    if plan["bossStageId"] is not None:
        nodes[node_index(4, 0)]["stage"] = plan["bossStageId"]


def add_blackflow_scout(zone, node_index):
    nodes = zone["nodes"]
    origin = nodes[node_index(0, 0)]
    position = {"x": 0, "y": 1}
    index = node_index(position["x"], position["y"])
    nodes[index] = {
        "index": index, "pos": position, "next": origin["next"].copy(), "type": BLACKFLOW_STORY,
        "realContent": {"scene": BLACKFLOW_SCOUT},
    }
    origin["next"].append(position)


def client_choice_preview(pending):
    """Stored reward previews use the client's reward type ITEM, which its parser needs; costs keep the item-table type."""
    for additional in pending["content"]["scene"]["choiceAdditional"].values():
        additional["rewards"] = [{**row, "type": "ITEM"} for row in additional["rewards"]]
    return pending


def blackflow_choice_pending(scene_id):
    choices = BLACKFLOW_SCENES[scene_id]
    additional = {choice: {"costs": [], "rewards": []} for choice in choices}
    if BLACKFLOW_SCOUT_REST in additional:
        additional[BLACKFLOW_SCOUT_REST]["rewards"] = [{"id": "rogue_6_population", "count": 2}]
    return client_choice_preview({
        "index": "e_7",
        "type": "SCENE",
        "content": {"scene": {
            "id": scene_id,
            "choices": dict.fromkeys(choices, 1),
            "choiceAdditional": additional,
        }},
    })
