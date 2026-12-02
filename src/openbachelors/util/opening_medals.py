from ..const.filepath import MEDAL_TABLE, RES_EXCEL_DIRPATH, STORY_REVIEW_TABLE
from .const_json_loader import const_json_loader


FAVOR_TABLE = RES_EXCEL_DIRPATH + "favor_table.json"
OPERATOR_FIELDS = {"CharEvolveCount": "evolvePhase", "CharSkillCount": "mainSkillLvl"}
MILESTONE_TEMPLATES = {
    "PlayerLevel", "JoinGameDays", "CharNum", "RecruitCount", "CharFavorCount",
    "GotChars", "CharPotential", "PassStageSome", "UnlockStoryGroup", *OPERATOR_FIELDS,
}


def medal_in_window(definition, timestamp):
    if definition["displayTime"] > timestamp:
        return False
    windows = definition["expireTimes"] or ()
    return not windows or any(
        window["start"] <= timestamp and (window["end"] < 0 or timestamp <= window["end"])
        for _, window in windows
    )


def story_group_unlocked(player_data, group_id):
    groups = player_data["storyreview"]["groups"]
    definitions = const_json_loader[STORY_REVIEW_TABLE]
    if group_id not in definitions or group_id not in groups:
        return False
    required = {
        story["storyId"] for _, story in definitions[group_id]["infoUnlockDatas"] if story["storyCanShow"]
    }
    unlocked = {story["id"] for _, story in groups[group_id]["stories"] if story["uts"] > 0}
    return bool(required) and required <= unlocked


def medal_milestone_met(player_data, template, params, counters, timestamp):
    status = player_data["status"]
    if template == "PlayerLevel":
        return status["level"] >= int(params[0])
    if template == "JoinGameDays":
        return status["registerTs"] > 0 and timestamp - status["registerTs"] >= int(params[0]) * 86400
    if template == "RecruitCount":
        return counters.get("NormalGacha", 0) >= int(params[0])
    if template == "UnlockStoryGroup":
        return story_group_unlocked(player_data, params[0])
    if template == "PassStageSome":
        stage_ids = set(params[1].split(";"))
        minimum = int(params[0])
        stages = player_data["dungeon"]["stages"]
        return sum(stage_id in stages and stages[stage_id]["state"] >= minimum for stage_id in stage_ids) >= (
            int(params[2]) if len(params) > 2 else len(stage_ids)
        )

    chars = {char["charId"]: char for _, char in player_data["troop"]["chars"]}
    if template == "CharNum":
        return len(chars) >= int(params[0])
    if template == "GotChars":
        return set(params[0].split(";")) <= chars.keys()
    if template == "CharPotential":
        return all(char_id in chars and chars[char_id]["potentialRank"] >= int(params[1])
                   for char_id in params[0].split(";"))
    if template == "CharFavorCount":
        favor = const_json_loader[FAVOR_TABLE]["favorFrames"]
        points = min((row["data"]["favorPoint"] for _, row in favor
                      if row["data"]["percent"] >= int(params[1])), default=None)
        return points is not None and sum(char["favorPoint"] >= points for char in chars.values()) >= int(params[0])
    field = OPERATOR_FIELDS[template]
    return sum(char[field] >= int(params[1]) for char in chars.values()) >= int(params[0])


def refresh_opening_medals(player_data, timestamp, counters=None):
    medals = player_data["medal"]["medals"]
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        template, medal_id = rule["template"], rule["medalId"]
        if template not in MILESTONE_TEMPLATES or (medal_id in medals and medals[medal_id]["fts"] > 0):
            continue
        if not medal_in_window(rule, timestamp) or any(
            earlier not in medals or medals[earlier]["fts"] <= 0 for _, earlier in (rule["preMedalIdList"] or ())
        ):
            continue
        if medal_milestone_met(player_data, template, rule["unlockParam"].copy(), counters or {}, timestamp):
            reward_time = -1 if rule["medalRewardGroup"] else timestamp
            medals[medal_id] = {"id": medal_id, "val": [], "fts": timestamp, "rts": reward_time}


def claim_opening_medal_reward(player_data, medal_id, group_id, timestamp):
    from .opening_mission import grant_mission_reward

    medals = player_data["medal"]["medals"]
    if not isinstance(medal_id, str) or medal_id not in medals:
        return []
    earned = medals[medal_id]
    if earned["fts"] <= 0 or earned["rts"] > 0 or ("reward" in earned and earned["reward"]):
        return []

    definition = next(
        (rule for _, rule in const_json_loader[MEDAL_TABLE]["medalList"] if rule["medalId"] == medal_id),
        None,
    )
    if definition is None:
        return []
    group = next((row for _, row in (definition["medalRewardGroup"] or ()) if row["groupId"] == group_id), None)
    if group is None:
        return []

    items = []
    for _, reward in group["itemList"]:
        grant_mission_reward(player_data, reward, items)
    earned["reward"] = group_id
    earned["rts"] = timestamp
    return items
