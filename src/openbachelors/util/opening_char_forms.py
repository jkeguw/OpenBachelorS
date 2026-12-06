"""Operator form (升变) support for patch characters such as 阿米娅.

A patch character keeps one skill, skin and equipment set per form. The client
only offers and renders a form when the matching entry exists in
``troop.chars[..].tmpl``, so every form of a patch character has to be prepared
on the server side, both for new profiles and for profiles saved before the
other forms were known.
"""

from ..const.filepath import CHARACTER_TABLE, CHAR_PATCH_TABLE, SKIN_TABLE
from .const_json_loader import const_json_loader
from .opening_growth import meets_phase_and_level


def patch_form_ids(char_id):
    """All form ids of a patch character, base form first."""
    infos = const_json_loader[CHAR_PATCH_TABLE]["infos"]
    if char_id not in infos:
        return []
    return [form_id for _, form_id in infos[char_id]["tmplIds"]]


def form_definition(form_id):
    """The operator definition of a form, the base form lives in character_table."""
    characters = const_json_loader[CHARACTER_TABLE]
    if form_id in characters:
        return characters[form_id]
    return const_json_loader[CHAR_PATCH_TABLE]["patchChars"][form_id]


def form_skin_id(char_id, form_id, phase):
    """Default skin of a form.

    The base form follows the promotion state, the other forms ship one default
    skin each which the skin table maps through ``buildinPatchMap``.
    """
    skin_table = const_json_loader[SKIN_TABLE]
    if form_id == char_id:
        evolve_map = skin_table["buildinEvolveMap"]
        if char_id in evolve_map:
            phase_key = str(phase)
            if phase_key in evolve_map[char_id]:
                return evolve_map[char_id][phase_key]
        return None
    patch_map = skin_table["buildinPatchMap"]
    if char_id in patch_map and form_id in patch_map[char_id]:
        return patch_map[char_id][form_id]
    return None


def build_form_template(char_id, form_id, phase, level):
    """Build the tmpl entry of one form."""
    definition = form_definition(form_id)
    skills = []
    default_skill_index = -1
    for index, skill in definition["skills"]:
        unlocked = int(meets_phase_and_level(phase, level, skill["unlockCond"]))
        if unlocked and default_skill_index < 0:
            default_skill_index = index
        skills.append(
            {
                "skillId": skill["skillId"],
                "unlock": unlocked,
                "state": 0,
                "specializeLevel": 0,
                "completeUpgradeTime": -1,
            }
        )
    if default_skill_index < 0:
        default_skill_index = 0
    return {
        "skinId": form_skin_id(char_id, form_id, phase),
        "defaultSkillIndex": default_skill_index,
        "skills": skills,
        "currentEquip": None,
        "equip": {},
    }


def build_form_templates(char_id, phase=0, level=1):
    """Build the complete tmpl map of a patch character."""
    return {
        form_id: build_form_template(char_id, form_id, phase, level)
        for form_id in patch_form_ids(char_id)
    }


def form_unlock_stage_ids(char_id):
    """Stage ids that unlock the other forms of a patch character."""
    unlock_conds = const_json_loader[CHAR_PATCH_TABLE]["unlockConds"]
    stage_ids = []
    for form_id in patch_form_ids(char_id):
        if form_id not in unlock_conds:
            continue
        for _, cond in unlock_conds[form_id]["conds"]:
            stage_id = cond["stageId"]
            if stage_id and stage_id not in stage_ids:
                stage_ids.append(stage_id)
    return stage_ids


def ensure_form_templates(char):
    """Add the missing form entries of a stored patch character.

    Profiles saved before the other forms existed only carry the base form,
    which leaves the client without any data for them. Returns True when the
    operator changed.
    """
    char_id = char["charId"]
    forms = patch_form_ids(char_id)
    if not forms or "tmpl" not in char:
        return False

    templates = char["tmpl"]
    changed = False
    for form_id in forms:
        if form_id in templates:
            continue
        templates[form_id] = build_form_template(
            char_id, form_id, char["evolvePhase"], char["level"]
        )
        changed = True

    if "currentTmpl" not in char or char["currentTmpl"] not in forms:
        char["currentTmpl"] = forms[0]
        changed = True
    return changed


def ensure_form_unlock_stages(player_data, char_id):
    """Report the stages that unlock the other forms as cleared.

    The client only offers a form once the stage behind its unlock condition is
    cleared, so the private server has to report those stages as cleared.
    """
    stages = player_data["dungeon"]["stages"]
    changed = False
    for stage_id in form_unlock_stage_ids(char_id):
        if stage_id in stages and stages[stage_id]["state"] >= 3:
            continue
        stages[stage_id] = {
            "stageId": stage_id,
            "completeTimes": 1,
            "startTimes": 1,
            "practiceTimes": 0,
            "state": 3,
            "hasBattleReplay": 0,
            "noCostCnt": 0,
        }
        changed = True
    return changed


def switch_operator_form(char, form_id):
    """Switch a patch character to another form, returns an error code or None."""
    char_id = char["charId"]
    forms = patch_form_ids(char_id)
    if not forms:
        return "operator_form_unsupported"
    if form_id not in forms:
        return "operator_form_unknown"
    if "tmpl" not in char:
        return "operator_form_unavailable"

    templates = char["tmpl"]
    if form_id not in templates:
        templates[form_id] = build_form_template(
            char_id, form_id, char["evolvePhase"], char["level"]
        )
    char["currentTmpl"] = form_id
    return None
