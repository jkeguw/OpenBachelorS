# V079 uses these five skill-less operators in the V2 tutorial roster.
RESERVE_CHAR_IDS = (
    "char_507_rsnipe",
    "char_506_rmedic",
    "char_505_rcast",
    "char_504_rguard",
    "char_514_rdfend",
)


def reserve_recruits(level, initial_recruit_num, squad_max, excluded_char_ids, rng):
    excluded = set(excluded_char_ids)
    available = [char_id for char_id in RESERVE_CHAR_IDS if char_id not in excluded]
    count = min(level, len(available), max(0, squad_max - 1))
    selected = tuple(rng.sample(available, count)) if count else ()
    return selected, min(initial_recruit_num, squad_max - len(selected))


def reserve_operator(char_id, instance_id):
    slot = {"charInstId": instance_id, "skillIndex": -1, "currentEquip": None}
    char = {
        "instId": instance_id,
        "charId": char_id,
        "favorPoint": 200,
        "potentialRank": 0,
        "mainSkillLvl": 0,
        "skin": f"{char_id}#1",
        "level": 55,
        "exp": 0,
        "evolvePhase": 1,
        "defaultSkillIndex": -1,
        "gainTime": 0,
        "skills": [],
        "voiceLan": "NONE",
        "currentEquip": None,
        "equip": {},
        "starMark": 0,
    }
    return slot, char
