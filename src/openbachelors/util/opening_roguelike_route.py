from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .opening_roguelike import opening_roguelike_theme


THEME_ROUTE = "themeRoute"
STORY = 32768


def theme_module(theme, key):
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][theme][key]


def has_route_relic(current, item_id):
    return any(relic["id"] == item_id for _, relic in current["inventory"]["relic"])


def route_scene(theme_id, scene_id, choice_ids, rewards, blocked=None, costs=None):
    theme = opening_roguelike_theme(theme_id)

    def items(spec):
        return [
            {"id": item, "count": count, "type": theme["items"][item]["type"]}
            for item, count in spec
        ]

    return {
        "index": "e_7",
        "type": "SCENE",
        "content": {"scene": {
            "id": scene_id,
            "choices": {choice: int(choice != blocked) for choice in choice_ids},
            "choiceAdditional": {
                choice: {
                    "costs": items((costs or {}).get(choice, ())),
                    "rewards": items(rewards.get(choice, ())),
                }
                for choice in choice_ids
            },
        }},
    }


def put_scene(node, node_type, scene):
    node["type"] = node_type
    node["realContent"] = {"scene": scene}
    if "stage" in node:
        del node["stage"]


def put_route_finale(zone, node_index, boss_type, story, stage):
    nodes = zone["nodes"]
    terminal_column = 3
    boss_column = terminal_column + (story is not None)
    boss = {
        "index": node_index(boss_column, 0), "pos": {"x": boss_column, "y": 0}, "next": [],
        "type": boss_type, "stage": stage,
    }
    for index, node in list(nodes.items()):
        if node["pos"]["x"] == terminal_column:
            del nodes[index]
    nodes[boss["index"]] = boss

    pos = {"x": terminal_column, "y": 0}
    for node in nodes.values():
        if node["pos"]["x"] == terminal_column - 1:
            node["next"] = [pos]
    if story is not None:
        index = node_index(terminal_column, 0)
        nodes[index] = {"index": index, "pos": pos, "next": [boss["pos"]]}
        put_scene(nodes[index], STORY, story)
