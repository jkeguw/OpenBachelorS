from random import sample

from .opening_roguelike_challenge import opening_challenge_battle_gold
from .opening_roguelike_meta import opening_roguelike_experience_gain
from .opening_roguelike_sarkaz_lotus import sarkaz_lotus_battle_rewards
from .opening_roguelike_yan_memory import YAN_RECORDING, YAN_SCOPE, yan_memory_battle_earn


STARTING_PROFESSIONS = {
    "recruit_group_1": ("pioneer", "sniper", "special"),
    "recruit_group_2": ("tank", "caster", "sniper"),
    "recruit_group_3": ("warrior", "support", "medic"),
    "recruit_group_4": ("pioneer", "support", "special"),
    "recruit_group_5": ("tank", "caster", "medic"),
    "recruit_group_c4": ("sniper", "sniper", "caster", "caster"),
    "recruit_group_c5": ("warrior", "warrior", "tank", "tank"),
}
RECRUIT_COST = (0, 0, 0, 2, 3, 6)
DIRECT_RESOURCES = {
    "GOLD": "gold",
    "SHIELD": "shield",
    "SQUAD_CAPACITY": "capacity",
}
BATTLE_BUFFS = {
    "char_ability_new", "char_attribute_add", "char_attribute_mul", "char_skill",
    "global_buff_normal", "global_buff_stack", "level_char_limit_add",
    "squad_attribute_add", "squad_attribute_mul", "zone_into_buff",
}


def starting_roguelike_property(init, levels):
    return {
        "exp": 0, "level": 1, "maxLevel": len(levels),
        "hp": {"current": init["initialHp"], "max": init["initialMaxHp"] or init["initialHp"]},
        "gold": init["initialGold"], "shield": init["initialShield"],
        "capacity": init["initialSquadCapacity"],
        "population": {"cost": 0, "max": init["initialPopulation"]},
        "conPerfectBattle": 0, "hpShowState": "NORMAL",
    }


def available_run_relics(theme, inventory):
    owned = {relic["id"] for _, relic in inventory["relic"]}
    definitions = theme["relics"]
    return [
        (item_id, item["rarity"])
        for item_id, item in theme["items"]
        if item["type"] == "RELIC" and item["subType"] == "NONE"
        and item["unlockCondDesc"] in ("", None) and item_id not in owned
        and item_id in definitions and len(definitions[item_id]["buffs"])
        and all(buff["key"] in BATTLE_BUFFS for _, buff in definitions[item_id]["buffs"])
    ]


def apply_run_resource(prop, kind, count):
    if kind in DIRECT_RESOURCES:
        field = DIRECT_RESOURCES[kind]
        prop[field] = max(0, prop[field] + count)
    elif kind == "HP":
        hp = prop["hp"]
        hp["current"] = max(1, min(hp["max"], hp["current"] + count))
    elif kind == "HPMAX":
        hp = prop["hp"]
        hp["max"] = max(1, hp["max"] + count)
        hp["current"] = max(1, min(hp["max"], hp["current"] + count))
    elif kind == "POPULATION":
        pop = prop["population"]
        pop["max"] = max(pop["cost"], pop["max"] + count)


def apply_immediate_relic(theme, prop, item_id):
    relics = theme["relics"]
    if item_id not in relics:
        return
    for _, buff in relics[item_id]["buffs"]:
        if buff["key"] != "immediate_reward":
            continue
        fields = {item["key"]: item for _, item in buff["blackboard"]}
        resource = fields["id"]["valueStr"] if "id" in fields else None
        if resource in theme["items"] and "count" in fields:
            kind = theme["items"][resource]["type"]
            count = int(fields["count"]["value"])
            apply_run_resource(prop, kind, count)


def run_relic_buffs(theme, inventory):
    relics = theme["relics"]
    return [
        buff.copy()
        for _, item in inventory["relic"]
        if item["id"] in relics
        for _, buff in relics[item["id"]]["buffs"]
        if buff["key"] in BATTLE_BUFFS
    ]


def opening_battle_rewards(
    player_data, theme, current, battle_type, *, levels=None, experience=None, lotus_petal=False, stage_id=None,
):
    amount, default_experience = {
        "cntBattleNormal": (4, 8),
        "cntBattleElite": (6, 12),
        "cntBattleBoss": (8, 16),
    }[battle_type]
    game = current["game"]
    held_ids = ()
    if (
        stage_id is not None and game["theme"] == "rogue_5" and game["mode"] == "NORMAL"
        and ("predefined" not in game or game["predefined"] is None)
    ):
        held_ids = tuple(item["id"] for _, item in current["inventory"]["relic"])
    if YAN_SCOPE in held_ids and stage_id == YAN_RECORDING:
        amount, default_experience = 8, 70
    if experience is None:
        experience = opening_roguelike_experience_gain(player_data, default_experience)
    experience, gold_amount = sarkaz_lotus_battle_rewards(
        has_petal=lotus_petal, experience=experience, gold=opening_challenge_battle_gold(theme, current, amount),
    )
    if YAN_SCOPE in held_ids:
        experience, gold_amount = yan_memory_battle_earn(exp=experience, gold=gold_amount, held_ids=held_ids)
    prop = current["player"]["property"]
    levels = levels or theme["detailConst"]["playerLevelTable"]
    level = prop["level"]
    xp = prop["exp"] + experience
    earn = {"populationMax": 0, "squadCapacity": 0, "maxHpUp": 0}
    while level < prop["maxLevel"]:
        upgrade = levels[str(level + 1)]
        required = upgrade["exp"] - levels[str(level)]["exp"]
        if xp < required:
            break
        level += 1
        xp -= required
        earn["populationMax"] += upgrade["populationUp"]
        earn["squadCapacity"] += upgrade["squadCapacityUp"]
        earn["maxHpUp"] += upgrade["maxHpUp"]
    prop["level"] = level
    prop["exp"] = xp if level < prop["maxLevel"] else 0
    prop["population"]["max"] += earn["populationMax"]
    prop["capacity"] += earn["squadCapacity"]
    if earn["maxHpUp"]:
        apply_run_resource(prop, "HPMAX", earn["maxHpUp"])

    gold = {
        "sub": 0, "id": theme["gameConst"]["goldItemId"],
        "count": gold_amount,
    }
    groups = [{"index": 0, "items": [gold], "done": False}]
    relics = available_run_relics(theme, current["inventory"])
    if relics:
        choices = [
            {"sub": sub, "id": item_id, "count": 1}
            for sub, (item_id, _) in enumerate(sample(relics, min(2, len(relics))))
        ]
        groups.append({"index": 1, "items": choices, "done": False})
    earn.update(damage=0, hp=0, shield=0, exp=experience)
    return {"earn": earn, "rewards": groups, "show": "1", "state": 0, "isPerfect": 1}
