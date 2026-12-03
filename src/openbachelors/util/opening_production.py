import re

from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader


DIRECT_POWER_SPEED = re.compile(r"power_rec_spd\[\d+\]")
DIRECT_FACTORY_SKILL = re.compile(r"manu_(prod_spd|prod_spd&limit|formula_spd)\[\d+\]")
PERCENT_BONUS = re.compile(r"<@cc\.vup>\+(\d+)%</>")
CAPACITY_BONUS = re.compile(r"仓库容量上限<@cc\.vup>\+(\d+)</>")
FORMULA_LABELS = {"F_EXP": "作战记录", "F_GOLD": "贵金属", "F_DIAMOND": "源石"}


def focused_production_staff(player_data, slot):
    if slot["state"] != 2:
        return []
    threshold = const_json_loader[BUILDING_DATA]["tiredApThreshold"]
    building_chars = player_data["building"]["chars"]
    troop_chars = player_data["troop"]["chars"]
    staff = [str(char_id) for _, char_id in slot["charInstIds"] if char_id != -1]
    return [
        troop_chars[char_id] for char_id in staff
        if char_id in building_chars and char_id in troop_chars
        and building_chars[char_id]["ap"] > threshold
    ]


def active_production_skills(config, char, room_type):
    char_id = char["charId"]
    if char_id not in config["chars"]:
        return
    for _, group in config["chars"][char_id]["buffChar"]:
        unlocked = None
        for _, skill in group["buffData"]:
            condition = skill["cond"]
            phase = int(condition["phase"][-1])
            if (char["evolvePhase"], char["level"]) >= (phase, condition["level"]):
                unlocked = skill["buffId"]
        if unlocked is not None and config["buffs"][unlocked]["roomType"] == room_type:
            yield unlocked, config["buffs"][unlocked]["description"]


def power_staff_bonus(player_data, slot):
    config = const_json_loader[BUILDING_DATA]
    staff = focused_production_staff(player_data, slot)
    speed = len(staff) * config["powerData"]["basicSpeedBuff"]
    for char in staff:
        for skill, description in active_production_skills(config, char, "POWER"):
            if DIRECT_POWER_SPEED.fullmatch(skill):
                speed += int(PERCENT_BONUS.search(description)[1]) / 100
    return round(speed, 4)


def factory_staff_bonus(player_data, slot, formula_type):
    config = const_json_loader[BUILDING_DATA]
    staff = focused_production_staff(player_data, slot)
    speed = len(staff) * config["manufactData"]["basicSpeedBuff"]
    capacity = 0
    for char in staff:
        for skill, description in active_production_skills(config, char, "MANUFACTURE"):
            match = DIRECT_FACTORY_SKILL.fullmatch(skill)
            if match is None:
                continue
            if match[1] == "formula_spd":
                label = FORMULA_LABELS.get(formula_type)
                if label is None or f"<@cc.kw>{label}</>" not in description:
                    continue
            speed += int(PERCENT_BONUS.search(description)[1]) / 100
            if match[1] == "prod_spd&limit":
                capacity += int(CAPACITY_BONUS.search(description)[1])
    return round(speed, 4), capacity
