import json
import logging

from ..const.filepath import CHARACTER_TABLE, RES_EXCEL_DIRPATH, STAGE_TABLE, UNIEQUIP_TABLE
from .const_json_loader import const_json_loader
from .opening_growth import spend_upgrade_cost
from .opening_side_story import is_side_story_stage, side_story_local_rewards, side_story_stage_is_open


MODULE_PROGRESS = "opening_module_missions"
LEGACY_DOBERMANN_MISSIONS = ("uniequip_002_doberm_1", "uniequip_002_doberm_2")
FAVOR_TABLE = RES_EXCEL_DIRPATH + "favor_table.json"
logger = logging.getLogger(__name__)

MISSION_TARGET_PARAMETER = {
    "EquipmentCharKilled": 1,
    "EquipmentDamageTotal": 1,
    "EquipmentDeployTotal": 0,
    "EquipmentSkillCast": 2,
    "EquipmentSquadStarStage": 0,
}


def active_equipment_node(char, template_id):
    if "tmpl" in char and len(char["tmpl"]):
        form = template_id or char["currentTmpl"]
        if form in char["tmpl"]:
            return char["tmpl"][form], form
        return None, None
    if template_id and template_id != char["charId"]:
        return None, None
    return char, char["charId"]


def upgrade_opening_module(player_data, char, template_id, equip_id, level):
    node, form = active_equipment_node(char, template_id)
    definitions = const_json_loader[UNIEQUIP_TABLE]["equipDict"]
    if node is None or equip_id not in definitions:
        return "module_unavailable"
    equip = definitions[equip_id]
    if (
        equip["type"] != "ADVANCED" or equip["isSpecialEquip"]
        or equip["charId"] not in (char["charId"], form)
        or (equip["tmplId"] and equip["tmplId"] != form)
    ):
        return "module_unavailable"
    requirement = int(equip["unlockEvolvePhase"][-1]), equip["unlockLevel"]
    if (char["evolvePhase"], char["level"]) < requirement:
        return "module_level_requirement"
    slots = node["equip"]
    current = slots[equip_id]["level"] if equip_id in slots and not slots[equip_id]["locked"] else 0
    costs = equip["itemCost"]
    if level != current + 1 or str(level) not in costs:
        return "invalid_module_level"
    favors = equip["unlockFavors"]
    if favors and str(level) in favors and char["favorPoint"] < favors[str(level)]:
        return "module_trust_requirement"
    if level == 1:
        missions = const_json_loader[UNIEQUIP_TABLE]["missionList"]
        for _, mission_id in equip["missionList"]:
            if module_mission_count(player_data, mission_id) < module_mission_target(missions[mission_id]):
                return "module_objective_incomplete"
    gold = 0
    materials = {}
    for _, item in costs[str(level)]:
        if item["type"] == "GOLD":
            gold += item["count"]
        else:
            materials[item["id"]] = materials.get(item["id"], 0) + item["count"]
    if not spend_upgrade_cost(player_data, materials, gold):
        return "not_enough_module_materials"
    slots[equip_id] = {"hide": 0, "locked": 0, "level": level}
    from .opening_modes import has_opening_tower_pass

    if has_opening_tower_pass(player_data):
        player_data["tower"]["outer"]["hasTowerPass"] = 1
    return None


def select_opening_equipment(char, equip_id):
    node, form = active_equipment_node(char, None)
    slots = node["equip"]
    if equip_id in slots:
        return not slots[equip_id]["locked"]
    table = const_json_loader[UNIEQUIP_TABLE]["equipDict"]
    if equip_id not in table:
        return False
    equip = table[equip_id]
    if (
        equip["type"] != "INITIAL"
        or equip["charId"] not in (char["charId"], form)
        or (equip["tmplId"] and equip["tmplId"] != form)
    ):
        return False
    slots[equip_id] = {"hide": 0, "locked": 0, "level": 1}
    return True


def remember_opening_battle_squad(player_data, attempt, squad, squad_id=None):
    if squad is None and squad_id is not None:
        squads = player_data["troop"]["squads"]
        squad_id = str(squad_id)
        if squad_id in squads:
            squad = squads[squad_id].copy()
    if not squad:
        return
    owned = player_data["troop"]["chars"]
    attempt["moduleSquad"] = {
        str(slot["charInstId"]): owned[str(slot["charInstId"])]["charId"]
        for slot in squad["slots"]
        if slot and str(slot["charInstId"]) in owned
    }


def opening_battle_stats(summary):
    battle = summary.get("battleData", {})
    if isinstance(battle, str):
        try:
            battle = json.loads(battle)
        except ValueError:
            return {}
    if not isinstance(battle, dict):
        return {}
    stats = battle.get("stats")
    return stats if isinstance(stats, dict) else {}


def opening_battle_deployments(summary):
    deployed = opening_battle_stats(summary).get("charList")
    return deployed if isinstance(deployed, dict) else {}


def award_opening_battle_trust(player_data, attempt, summary):
    if attempt["practice"] or attempt["completeState"] < 2:
        return
    troop = player_data["troop"]
    chars = troop["chars"]
    squad = attempt.get("moduleSquad")
    if squad is None:
        by_char = {char["charId"]: inst_id for inst_id, char in chars}
        squad = {
            key if key in chars else by_char.get(key)
            for key in opening_battle_deployments(summary)
        } - {None}
    if not squad:
        return
    stage = const_json_loader[STAGE_TABLE]["stages"][attempt["stageId"]]
    completed = attempt["completeState"] >= 3
    amount = stage["completeFavor" if completed else "passFavor"]
    battle_times = attempt.get("battleTimes", 1) if completed else 1
    boost = ()
    if is_side_story_stage(attempt["stageId"]) and side_story_stage_is_open(
        stage, attempt["stageConfigTs"], battle_end=attempt.get("sideStoryBattleEnd"),
    ):
        data = side_story_local_rewards()
        if data is not None:
            boost = data["favorOperators"].copy()
    add_opening_squad_trust(troop, squad, amount, battle_times=battle_times, boost=boost)


def add_opening_squad_trust(troop, squad, amount, *, battle_times=1, boost=()):
    chars = troop["chars"]
    cap = const_json_loader[FAVOR_TABLE]["maxFavor"]
    for inst_id in squad:
        if inst_id not in chars:
            continue
        char = chars[inst_id]
        gain = amount * 3 // 2 if char["charId"] in boost else amount
        favor = min(cap, char["favorPoint"] + gain * battle_times)
        if favor != char["favorPoint"]:
            char["favorPoint"] = favor
            troop["charGroup"][char["charId"]]["favorPoint"] = favor


def module_mission_target(rule):
    position = MISSION_TARGET_PARAMETER.get(rule["template"])
    return int(rule["paramList"][position]) if position is not None else 1


def module_mission_count(player_data, mission_id):
    missions = player_data["equipment"]["missions"]
    previous = player_data.extra_save.save_obj.get(MODULE_PROGRESS, {}).get(mission_id, 0)
    if mission_id in missions:
        return max(previous, missions[mission_id]["value"])
    return previous


def refresh_opening_module_missions(player_data):
    legacy = player_data.extra_save.save_obj.get(MODULE_PROGRESS)
    if not legacy:
        return
    rules = const_json_loader[UNIEQUIP_TABLE]["missionList"]
    missions = player_data["equipment"]["missions"]
    for mission_id in LEGACY_DOBERMANN_MISSIONS:
        count = legacy.get(mission_id)
        if type(count) is not int or count <= 0 or mission_id not in rules:
            continue
        target = module_mission_target(rules[mission_id])
        value = min(module_mission_count(player_data, mission_id), target)
        wire = {"value": value, "target": target}
        if mission_id not in missions or missions[mission_id].copy() != wire:
            missions[mission_id] = wire


def add_module_mission_count(player_data, mission_id, delta, target):
    previous = module_mission_count(player_data, mission_id)
    if delta > 0 and previous < target:
        value = min(previous + delta, target)
        # The older runtime reads a non-zero counter as done unless it is the star-stage count, so write partial counts only for Dobermann.
        if mission_id in LEGACY_DOBERMANN_MISSIONS or value >= target:
            player_data.extra_save.save_obj.setdefault(MODULE_PROGRESS, {})[mission_id] = value
        player_data["equipment"]["missions"][mission_id] = {
            "value": value, "target": target,
        }


def battle_counter(stats, field, **expected):
    rows = stats.get(field)
    if not isinstance(rows, list):
        return 0
    return sum(
        row["Value"] for row in rows
        if isinstance(row, dict) and isinstance(row.get("Key"), dict)
        and all(row["Key"].get(key) == value for key, value in expected.items())
        and type(row.get("Value")) is int and row["Value"] > 0
    )


def extra_battle_count(stats, key):
    counters = stats.get("extraBattleInfo")
    count = counters.get(key) if isinstance(counters, dict) else None
    return count if type(count) is int and count > 0 else 0


def module_mission_delta(rule, attempt, stats, char_id, other_members):
    template, params = rule["template"], rule["paramList"]
    if template == "EquipmentCharKilled" and params[2] == char_id:
        return sum(extra_battle_count(stats, f"KILL_COUNT,{actor}") for actor in params[0].split(";"))
    if template == "EquipmentSkillCast" and params[3] == char_id:
        return battle_counter(stats, "skillTrigStats", charId=params[0], skillId=params[1])
    if template == "EquipmentDeployTotal" and params[2] == char_id:
        return battle_counter(stats, "charStats", charId=params[1], counterType="SPAWN")
    if template == "EquipmentDamageTotal" and params[0] == char_id and params[2] == "0":
        return extra_battle_count(stats, f"OUTPUT_DAMAGE_TOTAL,{char_id}")
    if template in ("EquipmentSquadNum", "EquipmentEventStageMore"):
        if (attempt["stageId"] != params[1] or params[2] != char_id
                or attempt["completeState"] < int(params[0])):
            return 0
        if template == "EquipmentSquadNum":
            return int(other_members <= int(params[3]))
        return int(extra_battle_count(stats, params[3]) >= int(params[4]))
    return 0


def record_dobermann_module_battle(player_data, attempt, squad):

    # This module's two objectives use the deployed operator and the submitted squad.
    char_id = "char_130_doberm"
    characters = const_json_loader[CHARACTER_TABLE]
    if attempt["usedAssist"] or any(
        value != char_id and characters[value]["rarity"] != "TIER_3"
        for value in squad.values()
    ):
        return
    total, stage_mission = LEGACY_DOBERMANN_MISSIONS
    missions = const_json_loader[UNIEQUIP_TABLE]["missionList"]
    if total in missions:
        add_module_mission_count(player_data, total, 1, module_mission_target(missions[total]))
    if attempt["stageId"] == "main_01-12" and attempt["completeState"] == 3:
        add_module_mission_count(player_data, stage_mission, 1, 1)


def record_opening_module_battle(player_data, attempt, summary):
    squad = attempt.get("moduleSquad", {})
    if not squad or attempt["practice"] or attempt["completeState"] < 2:
        return
    stats = opening_battle_stats(summary)
    for field, expected in (("charStats", list), ("skillTrigStats", list), ("extraBattleInfo", dict)):
        if field in stats and not isinstance(stats[field], expected):
            logger.warning("Ignoring unreadable module objective battle counters in %s", field)
    deployments = stats.get("charList")
    if not isinstance(deployments, dict):
        deployments = {}
    table = const_json_loader[UNIEQUIP_TABLE]
    others = len(squad) - 1 + int(attempt["usedAssist"])
    for inst_id, char_id in squad.items():
        if not (
            deployments.get(char_id) or deployments.get(inst_id)
            or battle_counter(stats, "charStats", charId=char_id, counterType="SPAWN")
        ):
            continue
        if char_id == "char_130_doberm":
            record_dobermann_module_battle(player_data, attempt, squad)
        if char_id not in table["charEquip"]:
            continue
        for _, equip_id in table["charEquip"][char_id]:
            for _, mission_id in table["equipDict"][equip_id]["missionList"]:
                rule = table["missionList"][mission_id]
                try:
                    delta = module_mission_delta(rule, attempt, stats, char_id, others)
                    target = module_mission_target(rule)
                except (IndexError, ValueError):
                    logger.warning("Invalid module objective parameters for %s", mission_id)
                    continue
                add_module_mission_count(player_data, mission_id, delta, target)
