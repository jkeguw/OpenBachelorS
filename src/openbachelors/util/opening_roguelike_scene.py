from .opening_roguelike_theme_routes import CHOICE_REWARD_COUNTS, PHANTOM_SCENES, WATER_SCENES


PHANTOM_FINALE = "phantomFinale"
PHANTOM_DEFAULT_STAGE = "ro1_b_6"
PHANTOM_DOLL_STAGE = "ro1_b_7"
DOLL_SCENE = "scene_side1_enter"
INCIDENT = 32
REWARD_PREVIEW_TYPES = ("NONE", "ITEM", "MISSION")

# The topic table describes each option and its next scene, but not which scene shows it.
SCENE_CHOICES = {
    DOLL_SCENE: ("choice_side1_1", "choice_side1_2"),
    "scene_side1_1": ("choice_side1_3",),
    "scene_side1_2": ("choice_leave",),
    "scene_side1_3": ("choice_leave",),
    **PHANTOM_SCENES,
    **WATER_SCENES,
}
HOPE_COST_CHOICE = "choice_side1_1"
HOPE_GAIN_CHOICE = "choice_side1_2"
DOLL_CHOICE = "choice_side1_3"


def client_reward_preview(pending):
    """Give a scene's reward previews the client's reward type (ITEM); costs keep their item type."""
    for additional in pending["content"]["scene"]["choiceAdditional"].values():
        additional["rewards"] = [
            reward if reward["type"] in REWARD_PREVIEW_TYPES else {**reward, "type": "ITEM"}
            for reward in additional["rewards"]
        ]
    return pending


def build_opening_scene(theme, scene_id, hope, lamp=0):
    choices = {}
    additional = {}
    for choice_id in SCENE_CHOICES[scene_id]:
        choice = theme["choices"][choice_id]
        available = (
            (choice_id != HOPE_COST_CHOICE or hope >= 1)
            and (choice_id != "choice_ro2_bossb2_6" or lamp >= 20)
        )
        choices[choice_id] = int(available)
        costs, rewards = [], []
        if choice_id == HOPE_COST_CHOICE:
            costs = [{"id": "rogue_1_population", "count": 1, "type": "POPULATION"}]
        elif choice_id in (HOPE_GAIN_CHOICE, DOLL_CHOICE) or choice_id in CHOICE_REWARD_COUNTS:
            item_id = choice["displayData"]["itemId"]
            rewards = [{
                "id": item_id, "count": CHOICE_REWARD_COUNTS.get(choice_id, 1),
                "type": theme["items"][item_id]["type"],
            }]
        additional[choice_id] = {"costs": costs, "rewards": rewards}
    return {
        "index": "e_7",
        "type": "SCENE",
        "content": {"scene": {"id": scene_id, "choices": choices, "choiceAdditional": additional}},
    }
