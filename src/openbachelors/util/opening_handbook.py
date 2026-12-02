from ..const.filepath import HANDBOOK_INFO_TABLE, MEDAL_TABLE
from .const_json_loader import const_json_loader
from .helper import get_char_num_id
from .opening_equipment import FAVOR_TABLE
from .opening_mission import grant_mission_reward


def meets_story_requirement(char, condition):
    kind = condition["unlockType"]
    if kind == "AWAKE":
        minimum = int(condition["unlockParam1"]), int(condition["unlockParam2"])
        return (char["evolvePhase"], char["level"]) >= minimum
    if kind == "FAVOR":
        percent = int(condition["unlockParam1"])
        frames = const_json_loader[FAVOR_TABLE]["favorFrames"]
        return any(
            row["data"]["favorPoint"] <= char["favorPoint"]
            and row["data"]["percent"] >= percent
            for _, row in frames
        )
    return False


def award_story_medals(player_data, char_id, story_id, timestamp):
    medals = player_data["medal"]["medals"]
    for _, definition in const_json_loader[MEDAL_TABLE]["medalList"]:
        if definition["template"] != "CharStoryUnlock":
            continue
        if definition["unlockParam"].copy() != [char_id, story_id]:
            continue
        medal_id = definition["medalId"]
        if medal_id not in medals:
            medals[medal_id] = {"id": medal_id, "val": [], "fts": timestamp, "rts": timestamp}


def unlock_opening_handbook_story(player_data, char_id, story_id, timestamp):
    handbook = const_json_loader[HANDBOOK_INFO_TABLE]["handbookDict"]
    if not isinstance(char_id, str) or char_id not in handbook:
        return None, "handbook_story_not_found"
    story = next(
        (row for _, row in handbook[char_id]["handbookAvgList"] if row["storySetId"] == story_id),
        None,
    )
    if story is None or timestamp < story["storyGetTime"]:
        return None, "handbook_story_not_found"

    troop = player_data["troop"]
    addons = troop["addon"]
    if char_id in addons and "story" in addons[char_id]:
        stories = addons[char_id]["story"]
        if story_id in stories and stories[story_id]["fts"] > 0:
            return [], None

    inst_id = str(get_char_num_id(char_id))
    if inst_id not in troop["chars"] or not all(
        meets_story_requirement(troop["chars"][inst_id], condition)
        for _, condition in story["unlockParam"]
    ):
        return None, "handbook_story_requirement"

    rewards = []
    for _, item in story["rewardItem"]:
        grant_mission_reward(player_data, item, rewards)
    if char_id not in addons:
        addons[char_id] = {}
    if "story" not in addons[char_id]:
        addons[char_id]["story"] = {}
    addons[char_id]["story"][story_id] = {"fts": timestamp, "rts": timestamp}
    award_story_medals(player_data, char_id, story_id, timestamp)
    return rewards, None
