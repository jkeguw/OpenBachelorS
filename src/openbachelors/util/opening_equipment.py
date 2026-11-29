import json

from ..const.filepath import CHARACTER_TABLE, RES_EXCEL_DIRPATH, STAGE_TABLE, UNIEQUIP_TABLE
from .const_json_loader import const_json_loader
from .opening_growth import spend_upgrade_cost


MODULE_PROGRESS = "opening_module_missions"
FAVOR_TABLE = RES_EXCEL_DIRPATH + "favor_table.json"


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
        progress = player_data.extra_save.save_obj.get(MODULE_PROGRESS, {})
        missions = const_json_loader[UNIEQUIP_TABLE]["missionList"]
        for _, mission_id in equip["missionList"]:
            rule = missions[mission_id]
            target = int(rule["paramList"][0]) if rule["template"] == "EquipmentSquadStarStage" else 1
            if progress.get(mission_id, 0) < target:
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


def opening_battle_deployments(summary):
    battle = summary.get("battleData", {})
    if isinstance(battle, str):
        try:
            battle = json.loads(battle)
        except ValueError:
            return {}
    if not isinstance(battle, dict):
        return {}
    stats = battle.get("stats") or {}
    deployed = stats.get("charList") or {}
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
    add_opening_squad_trust(troop, squad, amount * battle_times)


def add_opening_squad_trust(troop, squad, amount):
    chars = troop["chars"]
    cap = const_json_loader[FAVOR_TABLE]["maxFavor"]
    for inst_id in squad:
        if inst_id not in chars:
            continue
        char = chars[inst_id]
        favor = min(cap, char["favorPoint"] + amount)
        if favor != char["favorPoint"]:
            char["favorPoint"] = favor
            troop["charGroup"][char["charId"]]["favorPoint"] = favor


def record_opening_module_battle(player_data, attempt, summary):
    squad = attempt.get("moduleSquad", {})
    if not squad or attempt["practice"] or attempt["completeState"] < 2:
        return
    deployed = opening_battle_deployments(summary)
    if not deployed:
        return

    # This module's two objectives use the deployed operator and the submitted squad.
    char_id = "char_130_doberm"
    char_inst_ids = [key for key, value in squad.items() if value == char_id]
    if not char_inst_ids or not (
        deployed.get(char_id) or any(deployed.get(key) for key in char_inst_ids)
    ):
        return
    characters = const_json_loader[CHARACTER_TABLE]
    if attempt["usedAssist"] or any(
        value != char_id and characters[value]["rarity"] != "TIER_3"
        for value in squad.values()
    ):
        return
    progress = player_data.extra_save.save_obj.setdefault(MODULE_PROGRESS, {})
    total = "uniequip_002_doberm_1"
    target = int(const_json_loader[UNIEQUIP_TABLE]["missionList"][total]["paramList"][0])
    progress[total] = min(progress.get(total, 0) + 1, target)
    if attempt["stageId"] == "main_01-12" and attempt["completeState"] == 3:
        progress["uniequip_002_doberm_2"] = 1
