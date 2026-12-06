"""The sealed archive (尘封密室) of Episode 14.

The client keeps the state of the archive inside the player data under
`mainline.charVoiceRecord`. Every node of the archive is unlocked by a
condition of the mainline and pays out the token of the Episode 14 operator.
The first visit of the archive pays out the operator itself.

The key names are the ones the client reads, not the names of the properties
of the class it parses them into: the client looks for `charVoiceRecord`,
`isOpen` and `confirmEnterReward`.

The official table describes the condition of every node in a text, so the
conditions are read from that text instead of being written down again.
"""

import re

from ..const.filepath import ACTIVITY_TABLE
from ..const.filepath import STAGE_TABLE
from .const_json_loader import const_json_loader
from .opening_mission import grant_mission_reward
from .opening_quest import has_cleared_opening_stage


MISSION_ARCHIVE_TOPIC = "mission_archive_main_14"
# The key of the player data the client reads the archive from.
ARCHIVE_STATE_KEY = "charVoiceRecord"
# The keys of one archive inside it.
ARCHIVE_OPEN_KEY = "isOpen"
ARCHIVE_ENTRY_REWARD_KEY = "confirmEnterReward"
ARCHIVE_NODES_KEY = "nodes"
# The operator behind the Episode 14 theme and the token of her promise.
ARCHIVE_ENTRY_REWARD = {"id": "char_4134_cetsyr", "count": 1, "type": "CHAR"}
ARCHIVE_NODE_REWARD = {"id": "p_char_4134_cetsyr", "count": 1, "type": "MATERIAL"}
NODE_LOCKED = 0
NODE_UNLOCKED = 1
NODE_CLAIMED = 2
# The state of a stage that has been watched but not rated.
STAGE_WATCHED = 2
_STAGE_CODE_CACHE = {}


def mission_archive_table(topic_id=MISSION_ARCHIVE_TOPIC):
    """The official description of one sealed archive."""
    archives = const_json_loader[ACTIVITY_TABLE]["missionArchives"].copy()
    return archives.get(topic_id)


def stage_id_by_code(code):
    """The identifier of the stage that carries the given display code."""
    if not _STAGE_CODE_CACHE:
        stages = const_json_loader[STAGE_TABLE]["stages"]
        for stage_id, stage in stages:
            if "code" not in stage:
                continue
            stage_code = stage["code"]
            if stage_code and stage_code not in _STAGE_CODE_CACHE:
                _STAGE_CODE_CACHE[stage_code] = stage_id
    return _STAGE_CODE_CACHE.get(code)


def archive_node_condition(node):
    """The condition of a node, read from the text of the official table."""
    desc = node.get("unlockDesc") or ""
    match = re.search(r"以(\d)星评价完成([A-Za-z0-9-]+)", desc)
    if match:
        return "STAGE", stage_id_by_code(match.group(2)), int(match.group(1))
    match = re.search(r"完成(\d+)个战线任务", desc)
    if match:
        return "MISSIONS", int(match.group(1)), 0
    match = re.search(r"观看([A-Za-z0-9-]+)", desc)
    if match:
        return "STAGE", stage_id_by_code(match.group(1)), STAGE_WATCHED
    return None


def archive_entry_stage(table):
    """The stage that opens the archive, read from the text of the table."""
    desc = table.get("unlockDesc") or ""
    match = re.search(r"通关[^0-9]*([0-9]+-[0-9]+)", desc)
    if match:
        return stage_id_by_code(match.group(1))
    return None


def archive_topic(player_data, topic_id=MISSION_ARCHIVE_TOPIC):
    """The archive state of the player, created when the save misses it."""
    mainline = player_data["mainline"]
    if ARCHIVE_STATE_KEY not in mainline:
        mainline[ARCHIVE_STATE_KEY] = {}
    archive = mainline[ARCHIVE_STATE_KEY]
    if topic_id not in archive:
        archive[topic_id] = {
            ARCHIVE_OPEN_KEY: False,
            ARCHIVE_ENTRY_REWARD_KEY: False,
            ARCHIVE_NODES_KEY: {},
        }
    topic = archive[topic_id]
    for key, value in (
        (ARCHIVE_OPEN_KEY, False),
        (ARCHIVE_ENTRY_REWARD_KEY, False),
        (ARCHIVE_NODES_KEY, {}),
    ):
        if key not in topic:
            topic[key] = value
    return topic


def archive_node_state(player_data, node_id, topic_id=MISSION_ARCHIVE_TOPIC):
    """The state of a node of the archive."""
    nodes = archive_topic(player_data, topic_id)["nodes"]
    return nodes[node_id] if node_id in nodes else NODE_LOCKED


def _node_unlocked(player_data, node):
    """The condition of a node of the archive is met."""
    condition = archive_node_condition(node)
    if condition is None:
        return False
    kind, value, extra = condition
    if kind == "STAGE":
        if not value:
            return False
        return has_cleared_opening_stage(player_data, value, extra)
    if kind == "MISSIONS":
        from .opening_explore import completed_explore_missions

        return completed_explore_missions(player_data) >= int(value)
    return False


def refresh_mission_archive(player_data, topic_id=MISSION_ARCHIVE_TOPIC):
    """Unlock the archive nodes whose condition is met."""
    table = mission_archive_table(topic_id)
    if table is None:
        return False

    topic = archive_topic(player_data, topic_id)
    nodes = topic[ARCHIVE_NODES_KEY]
    for node in table["nodes"]:
        node_id = node["nodeId"]
        state = nodes[node_id] if node_id in nodes else NODE_LOCKED
        if state == NODE_CLAIMED:
            continue
        nodes[node_id] = NODE_UNLOCKED if _node_unlocked(player_data, node) else NODE_LOCKED

    entry_stage = archive_entry_stage(table)
    if entry_stage and has_cleared_opening_stage(player_data, entry_stage, STAGE_WATCHED):
        topic[ARCHIVE_OPEN_KEY] = True
    return True


def enter_mission_archive(player_data, topic_id=MISSION_ARCHIVE_TOPIC):
    """Open the archive and pay out the reward of the first visit."""
    if not refresh_mission_archive(player_data, topic_id):
        return None

    topic = archive_topic(player_data, topic_id)
    if not topic[ARCHIVE_OPEN_KEY]:
        return []

    items = []
    if not topic[ARCHIVE_ENTRY_REWARD_KEY]:
        operators = []
        grant_mission_reward(player_data, ARCHIVE_ENTRY_REWARD, operators)
        items.extend(
            {
                "id": ARCHIVE_ENTRY_REWARD["id"],
                "type": ARCHIVE_ENTRY_REWARD["type"],
                "count": 1,
                "charGet": operator,
            }
            for operator in operators
        )
        topic[ARCHIVE_ENTRY_REWARD_KEY] = True
    return items


def claim_mission_archive_node(player_data, node_id, topic_id=MISSION_ARCHIVE_TOPIC):
    """Pay out the reward of an unlocked archive node."""
    table = mission_archive_table(topic_id)
    if table is None or not refresh_mission_archive(player_data, topic_id):
        return None
    if node_id not in {node["nodeId"] for node in table["nodes"]}:
        return None

    topic = archive_topic(player_data, topic_id)
    nodes = topic[ARCHIVE_NODES_KEY]
    if archive_node_state(player_data, node_id, topic_id) != NODE_UNLOCKED:
        return None

    items = []
    grant_mission_reward(player_data, ARCHIVE_NODE_REWARD, items)
    nodes[node_id] = NODE_CLAIMED
    return items
