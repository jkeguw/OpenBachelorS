import re

from ..const.filepath import RES_EXCEL_DIRPATH, STAGE_TABLE, STORY_TABLE, TMPL_JSON
from .const_json_loader import const_json_loader


OPEN_SERVER_TABLE = RES_EXCEL_DIRPATH + "open_server_table.json"
FIRST_HEADHUNTING_GUIDE = "obt/guide/l0-0/1_recruit_adv"
GUIDE_STORIES = {
    "main_missions": "obt/guide/l0-1/0_mission_main",
    "recruitment": "obt/guide/l0-2/0_recruit_normal",
    "periodic_missions": "obt/guide/l0-9/0_mission_others",
    "resource_stages": "obt/guide/l0-10/0_weekly_daily",
    "building": "obt/guide/l0-11/0_building_init",
    "annihilation": "obt/guide/l1-5/0_campaign_stage",
    "chip_stages": "obt/guide/l2-3/0_weekly_evolve",
}
STAGE_STATES = {"PASS": 2, "COMPLETE": 3}


def opening_newcomer_data():
    return const_json_loader[OPEN_SERVER_TABLE]["openServerV3Data"]


def is_opening_feature_unlocked(player_data, feature):
    story = const_json_loader[STORY_TABLE][GUIDE_STORIES[feature]]
    stages = player_data["dungeon"]["stages"]
    return all(
        requirement["stageId"] in stages
        and stages[requirement["stageId"]]["state"]
        >= STAGE_STATES[requirement["minState"]]
        for _, requirement in story["condition"]["requiredStages"]
    )


def refresh_opening_guide_progress(player_data):
    status = player_data["status"]
    flags = status["flags"]
    stories = const_json_loader[STORY_TABLE]
    progress = max((
        stories[story_id]["setProgress"]
        for story_id, finished in flags
        if finished and story_id in stories
    ), default=status["progress"])
    progress = max(progress, status["progress"])

    if FIRST_HEADHUNTING_GUIDE in stories and not (
        FIRST_HEADHUNTING_GUIDE in flags and flags[FIRST_HEADHUNTING_GUIDE]
    ):
        story = stories[FIRST_HEADHUNTING_GUIDE]
        if progress >= story["condition"]["minProgress"]:
            pool = player_data["gacha"]["newbee"]
            initial = const_json_loader[TMPL_JSON]["gacha"]["newbee"]
            if not pool["openFlag"] or pool["cnt"] <= 0 or (
                pool["poolId"] == initial["poolId"] and pool["cnt"] < initial["cnt"]
            ):
                flags[FIRST_HEADHUNTING_GUIDE] = 1
                progress = max(progress, story["setProgress"])

    if progress > status["progress"]:
        status["progress"] = progress


def skip_opening_guides(status):
    flags = status["flags"]
    progress = status["progress"]
    changed = False
    for story_id, story in const_json_loader[STORY_TABLE]:
        if not story_id.startswith("obt/guide/") or story["repeatable"]:
            continue
        if story_id not in flags or not flags[story_id]:
            flags[story_id] = 1
            changed = True
        progress = max(progress, story["setProgress"])
    if progress > status["progress"]:
        status["progress"] = progress
        changed = True
    return changed


def initial_open_server_v3():
    return {
        "checkIn": {"groupId": "new_login_g_1", "history": [1]},
        "mission": {"milestone": {"groupId": "new_bp_g_1", "point": 0, "got": []}},
        "fullOpen": {"today": False, "remain": 0},
    }


def opening_items(mapping):
    return mapping.items() if isinstance(mapping, dict) else mapping


def count_control_rooms(player_data, level):
    return sum(
        room["roomId"] == "CONTROL" and room["level"] >= level and room["state"] == 2
        for _, room in opening_items(player_data["building"]["roomSlots"])
    )


def matched_operators(player_data, predicate):
    return sum(
        predicate(char) for _, char in opening_items(player_data["troop"]["chars"])
    )


def guide_target_met(player_data, rule, stages, counters):
    jump_type = rule["jumpType"]
    stage_id = rule["jumpPlace"]
    description = rule["description"]
    if jump_type == "MAIN_STAGE":
        if "突袭" in description:
            table = const_json_loader[STAGE_TABLE]["stages"]
            zone_id = table[stage_id]["zoneId"]
            return any(
                stage["state"] >= STAGE_STATES["PASS"]
                and key in table
                and table[key]["zoneId"] == zone_id
                and table[key]["difficulty"] == "FOUR_STAR"
                for key, stage in stages.items()
            )
        return stages.get(stage_id, {}).get("state", 0) >= 2
    if jump_type == "NONE":
        level = re.search(r"博士等级达到(\d+)级", description)
        return bool(level and player_data["status"]["level"] >= int(level[1]))
    if jump_type == "WEEKLY":
        if "芯片" in description:
            return any(key.startswith("pro_") and stage["state"] >= 2
                       for key, stage in stages.items())
        difficulty = re.search(r"难度(\d+)", description)
        stage_table = const_json_loader[STAGE_TABLE]["stages"]
        return bool(difficulty and any(
            key in stage_table
            and stage_table[key]["zoneId"].startswith("weekly_")
            and stage_table[key]["dailyStageDifficulty"] == int(difficulty[1])
            and stage["state"] >= 2
            for key, stage in stages.items()
        ))
    if jump_type == "BUILDING":
        level = re.search(r"LV\.(\d+)", description)
        if level:
            return count_control_rooms(player_data, int(level[1])) > 0
        if "专精" in description:
            return matched_operators(
                player_data,
                lambda char: any(
                    skill["specializeLevel"] > 0 for skill in char["skills"].copy()
                ),
            ) > 0
    if jump_type == "CHAR_REPO":
        count = int(re.search(r"任意(\d+)名", description)[1])
        level = re.search(r"(\d+)级", description)
        phase = re.search(r"精英(\d+)阶段", description)
        skill_rank = re.search(r"Rank(\d+)", description)
        if skill_rank:
            return matched_operators(
                player_data, lambda char: char["mainSkillLvl"] >= int(skill_rank[1])
            ) >= count
        if level:
            return matched_operators(
                player_data,
                lambda char: (
                    (phase and char["evolvePhase"] > int(phase[1]))
                    or (
                        char["evolvePhase"] >= (int(phase[1]) if phase else 0)
                        and char["level"] >= int(level[1])
                    )
                ),
            ) >= count
    if jump_type == "CAMPAIGN_STAGE":
        campaigns = player_data["campaignsV2"]["instances"]
        if "100名" in description:
            return stage_id in campaigns and campaigns[stage_id]["maxKills"] >= 100
        return any(
            "rewardStatus" in campaign and len(campaign["rewardStatus"]) and all(
                status == 1 for status in campaign["rewardStatus"].copy()
            )
            for _, campaign in opening_items(campaigns)
        )
    if jump_type == "SHOP":
        return counters.get("BuyShopItem", 0) >= 1
    return False


def update_opening_guide(player_data, mission, stages, counters):
    data = opening_newcomer_data()
    missions = data["missionData"]
    active = mission["missions"].setdefault("GUIDE_V3", {})
    opened = True
    groups = {}
    for mission_id, rule in missions:
        groups.setdefault(rule["missionGroup"], []).append((mission_id, rule))
    order = sorted(
        groups, key=lambda group_id: data["missionGroupData"][group_id]["sortId"]
    )
    for group_id in order:
        group = groups[group_id]
        if opened:
            mission["missionGroups"][group_id] = 1
        for mission_id, rule in group:
            if active.get(mission_id, {}).get("state") == 3:
                continue
            value = (
                int(guide_target_met(player_data, rule, stages, counters)) if opened else 0
            )
            active[mission_id] = {
                "state": 2 if opened else 1,
                "progress": [{"target": 1, "value": value}],
            }
        opened = opened and all(
            active[mission_id]["state"] == 3
            for mission_id, rule in group
            if rule["openServerMissionType"] == "NORMAL"
        )
