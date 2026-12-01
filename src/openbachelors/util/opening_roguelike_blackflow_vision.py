import random

from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader


BLACKFLOW_FOG = "blackflowFog"
FOG_BAND = "rogue_6_band_24"
FOG_RELIC = "rogue_6_relic_cargo_20"
FOG_REVEAL_COUNT = 3
VISIBLE, HIDDEN_EVENT, HIDDEN_BATTLE = 0, 1, 2


def blackflow_fog_visibility(node, empty_type):
    if node["type"] == empty_type or "zone_end" in node:
        return VISIBLE
    return HIDDEN_BATTLE if "stage" in node else HIDDEN_EVENT


def hide_blackflow_floor(zone, empty_type):
    for node in zone["nodes"].values():
        node["visibility"] = blackflow_fog_visibility(node, empty_type)
    return zone


def blackflow_natural_reveal(view, start_id):
    """Nodes a walk from `start_id` can see; only finished or empty nodes let the view pass."""
    seen, queue, revealed = {start_id}, [start_id], []
    while queue:
        node_id = queue.pop(0)
        node = view[node_id]
        if node["visibility"]:
            revealed.append(node_id)
        if node_id != start_id and not node["open"]:
            continue
        for following in node["next"]:
            if following in view and following not in seen:
                seen.add(following)
                queue.append(following)
    return revealed


def blackflow_random_reveal(view, seed, count=FOG_REVEAL_COUNT):
    hidden = sorted(node_id for node_id, node in view.items() if node["visibility"])
    return random.Random(seed).sample(hidden, min(count, len(hidden)))


def blackflow_fog_reward(zone_id, view, rewards, *, entering=False):
    """Gold of the Footfall relic: zone clearance for I-V, entry for VI-VII; each zone once."""
    if zone_id in rewards or (not entering and any(node["visibility"] for node in view.values())):
        return 0
    effects = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]["rogue_6"]["relics"][FOG_RELIC]["buffs"]
    key = "zone_into_reward" if entering else "zone_clear_reward"
    for _, buff in effects:
        fields = {item["key"]: item for _, item in buff["blackboard"]}
        if buff["key"] == key and fields["zone" if entering else "zone_id"]["valueStr"] == zone_id:
            return int(fields["count"]["value"])
    return 0
