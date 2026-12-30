from fastapi import APIRouter
from fastapi import Request
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON, CHARWORD_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.player_data import player_data_decorator, char_id_lst
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.faketime import faketime
from ..quest.addon_battle import finish_opening_paradox, start_opening_paradox
from ..char_build.char_template import has_unlocked_form
from ..char_build.voice_lang import is_voice_lang
from ..char_build.handbook import unlock_opening_handbook_story
from ..char_build.upgrade import (
    boost_opening_potential,
    evolve_opening_operator,
    upgrade_opening_operator,
    upgrade_opening_skill,
)
from ..medals.award import refresh_opening_medals
from ..mission.missions import (
    record_opening_mission_progress,
    refresh_opening_missions,
)
from ..char_build.equipment import active_equipment_node, select_opening_equipment, upgrade_opening_module
from ..special_operator import TRAINING_ONLY, is_special_operator

router = APIRouter()


def get_owned_operator(player_data, char_inst_id):
    chars = player_data["troop"]["chars"]
    inst_id = str(char_inst_id)
    return chars[inst_id] if inst_id in chars else None


def growth_error(message):
    return JSONResponse({"result": 2, "error": message})


@router.post("/charBuild/upgradeChar")
@player_data_decorator
async def charBuild_upgradeChar(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    request_json = await request.json()
    char = get_owned_operator(player_data, request_json["charInstId"])
    if char is None:
        return growth_error("operator_not_owned")
    if is_special_operator(char["charId"]):
        return growth_error(TRAINING_ONLY)
    error = upgrade_opening_operator(player_data, char, request_json["expMats"])
    if error:
        return growth_error(error)
    record_opening_mission_progress(player_data, "UpgradeChar")
    return {"result": 0}


@router.post("/charBuild/upgradeSkill")
@player_data_decorator
async def charBuild_upgradeSkill(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    request_json = await request.json()
    char = get_owned_operator(player_data, request_json["charInstId"])
    if char is None:
        return growth_error("operator_not_owned")
    if is_special_operator(char["charId"]):
        return growth_error(TRAINING_ONLY)
    error = upgrade_opening_skill(player_data, char, request_json["targetLevel"])
    if error:
        return growth_error(error)
    record_opening_mission_progress(player_data, "UpgradeSkill")
    return {}


@router.post("/charBuild/evolveChar")
@player_data_decorator
async def charBuild_evolveChar(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    request_json = await request.json()
    char = get_owned_operator(player_data, request_json["charInstId"])
    if char is None:
        return growth_error("operator_not_owned")
    if is_special_operator(char["charId"]):
        return growth_error(TRAINING_ONLY)
    error = evolve_opening_operator(player_data, char, request_json["destEvolvePhase"])
    if error:
        return growth_error(error)
    refresh_opening_missions(player_data)
    return {}


@router.post("/charBuild/boostPotential")
@player_data_decorator
async def charBuild_boostPotential(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    request_json = await request.json()
    char = get_owned_operator(player_data, request_json["charInstId"])
    if char is None:
        return growth_error("operator_not_owned")
    error = boost_opening_potential(
        player_data, char, request_json["targetRank"], request_json["itemId"]
    )
    if error:
        return growth_error(error)
    refresh_opening_medals(
        player_data, int(faketime()), templates={"CharPotential"}, changed_char_id=char["charId"],
    )
    return {"result": 1}


@router.post("/charBuild/setDefaultSkill")
@player_data_decorator
async def charBuild_setDefaultSkill(player_data, request: Request):
    request_json = await request.json()

    char_num_id = request_json["charInstId"]
    default_skill_index = request_json["defaultSkillIndex"]

    if (
        "currentTmpl" in player_data["troop"]["chars"][str(char_num_id)]
        and player_data["troop"]["chars"][str(char_num_id)]["currentTmpl"] is not None
    ):
        tmpl_id = player_data["troop"]["chars"][str(char_num_id)]["currentTmpl"]
        player_data["troop"]["chars"][str(char_num_id)]["tmpl"][tmpl_id][
            "defaultSkillIndex"
        ] = default_skill_index
    else:
        player_data["troop"]["chars"][str(char_num_id)]["defaultSkillIndex"] = (
            default_skill_index
        )

    response = {}
    return response


@router.post("/charBuild/setEquipment")
@player_data_decorator
async def charBuild_setEquipment(player_data, request: Request):
    request_json = await request.json()

    char_num_id = request_json["charInstId"]
    equip_id = request_json["equipId"]
    if player_data.is_opening:
        char = get_owned_operator(player_data, char_num_id)
        if char is None:
            return growth_error("operator_not_owned")
        template_id = request_json.get("templateId")
        node, _ = active_equipment_node(char, template_id)
        if node is None:
            return growth_error("module_unavailable")
        if equip_id and not select_opening_equipment(char, equip_id, template_id):
            return growth_error("module_is_locked")
        node["currentEquip"] = equip_id
        return {}

    if (
        "currentTmpl" in player_data["troop"]["chars"][str(char_num_id)]
        and player_data["troop"]["chars"][str(char_num_id)]["currentTmpl"] is not None
    ):
        tmpl_id = player_data["troop"]["chars"][str(char_num_id)]["currentTmpl"]
        player_data["troop"]["chars"][str(char_num_id)]["tmpl"][tmpl_id][
            "currentEquip"
        ] = equip_id
    else:
        player_data["troop"]["chars"][str(char_num_id)]["currentEquip"] = equip_id

    response = {}
    return response


@router.post("/charBuild/unlockEquipment")
@router.post("/charBuild/upgradeEquipment")
@player_data_decorator
async def charBuild_upgradeEquipment(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    payload = await request.json()
    char = get_owned_operator(player_data, payload["charInstId"])
    if char is None:
        return growth_error("operator_not_owned")
    if is_special_operator(char["charId"]):
        return growth_error(TRAINING_ONLY)
    level = 1 if request.url.path.endswith("/unlockEquipment") else payload["targetLevel"]
    error = upgrade_opening_module(
        player_data, char, payload.get("templateId"), payload["equipId"], level
    )
    if error:
        return growth_error(error)
    refresh_opening_missions(player_data)
    return {"result": 0}


def resolve_owned_operators(player_data, identifiers):
    """Find the owned operators a request names.

    The client names an operator either by its instance id or by its character
    id, and it may name one the account does not own.
    """
    chars = player_data["troop"]["chars"]
    entries = list(chars.items()) if isinstance(chars, dict) else list(chars)
    by_instance = {}
    by_character = {}
    for inst_id, char in entries:
        by_instance[str(inst_id)] = char
        if char["charId"] not in by_character:
            by_character[char["charId"]] = char

    found = []
    for identifier in identifiers:
        key = str(identifier)
        char = by_instance.get(key)
        if char is None:
            char = by_character.get(key)
        if char is not None:
            found.append(char)
    return found


@router.post("/charBuild/setCharVoiceLan")
@player_data_decorator
async def charBuild_setCharVoiceLan(player_data, request: Request):
    request_json = await request.json()
    voice_lan = request_json.get("voiceLan")
    if not isinstance(voice_lan, str):
        return {}
    char_list = request_json.get("charList")
    if not isinstance(char_list, list):
        char_list = []

    for char in resolve_owned_operators(player_data, char_list):
        char["voiceLan"] = voice_lan

    response = {}
    return response


@router.post("/charBuild/changeCharSkin")
@player_data_decorator
async def charBuild_changeCharSkin(player_data, request: Request):
    request_json = await request.json()

    char_num_id = request_json["charInstId"]
    skin_id = request_json["skinId"]

    if (
        "currentTmpl" in player_data["troop"]["chars"][str(char_num_id)]
        and player_data["troop"]["chars"][str(char_num_id)]["currentTmpl"] is not None
    ):
        tmpl_id = player_data["troop"]["chars"][str(char_num_id)]["currentTmpl"]
        player_data["troop"]["chars"][str(char_num_id)]["tmpl"][tmpl_id]["skinId"] = (
            skin_id
        )
    else:
        player_data["troop"]["chars"][str(char_num_id)]["skin"] = skin_id

    response = {}
    return response


@router.post("/charBuild/batchSetCharVoiceLan")
@player_data_decorator
async def charBuild_batchSetCharVoiceLan(player_data, request: Request):
    request_json = await request.json()
    target_voice_lan = request_json.get("voiceLan")
    if not isinstance(target_voice_lan, str):
        return {}
    if not is_voice_lang(target_voice_lan):
        # The client reads this value as an enum, so one it does not know would
        # keep it from reading the player data at all.
        return growth_error("voice_lan_not_supported")

    charword_table = const_json_loader[CHARWORD_TABLE]["voiceLangDict"]
    chars = player_data["troop"]["chars"]
    entries = list(chars.items()) if isinstance(chars, dict) else list(chars)

    # The client sends the operators it wants to change, either as instance ids or
    # as character ids. An empty list, or a list that covers every owned operator,
    # is the "all operators" choice.
    wanted = request_json.get("charList")
    selected = None
    if isinstance(wanted, list) and wanted:
        selected = {str(item) for item in wanted}

    def wanted_operator(inst_id, char_id):
        if selected is None:
            return True
        return str(inst_id) in selected or str(char_id) in selected

    applies_to_all = all(wanted_operator(inst_id, char["charId"]) for inst_id, char in entries)

    for inst_id, char in entries:
        char_id = char["charId"]
        if not wanted_operator(inst_id, char_id):
            continue
        if char_id not in charword_table:
            continue
        if target_voice_lan not in charword_table[char_id]["dict"]:
            # The operator has no such voice, so its own setting stays.
            continue
        char["voiceLan"] = target_voice_lan

    if applies_to_all:
        # The operators the account does not own follow the global voice.
        status = player_data["status"]
        if "globalVoiceLan" in status:
            status["globalVoiceLan"] = target_voice_lan

    response = {}
    return response


@router.post("/charBuild/changeCharTemplate")
@player_data_decorator
async def charBuild_changeCharTemplate(player_data, request: Request):
    request_json = await request.json()

    char_num_id = request_json.get("charInstId")
    tmpl_id = request_json.get("templateId")

    if player_data.is_opening:
        char = get_owned_operator(player_data, char_num_id)
        if char is None:
            return growth_error("operator_not_owned")
        if not has_unlocked_form(char, tmpl_id):
            return growth_error("operator_form_locked")
        char["currentTmpl"] = tmpl_id
        return {}

    player_data["troop"]["chars"][str(char_num_id)]["currentTmpl"] = tmpl_id

    response = {}
    return response


@router.post("/charBuild/addonStory/unlock")
@player_data_decorator
async def charBuild_addonStory_unlock(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    payload = await request.json()
    rewards, error = unlock_opening_handbook_story(
        player_data, payload.get("charId"), payload.get("storyId"), int(faketime())
    )
    return growth_error(error) if error else {"rewards": rewards}


@router.post("/charBuild/addonStage/battleStart")
@player_data_decorator
async def charBuild_addonStage_battleStart(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return start_opening_paradox(
            player_data, request_json.get("charId"), request_json.get("stageId"),
        )

    response = {
        "result": 0,
        "battleId": "00000000-0000-0000-0000-000000000000",
    }
    return response


@router.post("/charBuild/addonStage/battleFinish")
@player_data_decorator
async def charBuild_addonStage_battleFinish(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return finish_opening_paradox(player_data, request_json)

    log_battle_log_if_necessary(player_data, request_json["data"])

    response = {
        "result": 0,
        "firstRewards": [],
    }
    return response


@router.post("/charBuild/changeSkinSpState")
@player_data_decorator
async def charBuild_changeSkinSpState(player_data, request: Request):
    request_json = await request.json()

    skin_id = request_json["skinId"]

    player_data["skin"]["skinSp"][skin_id] = request_json["isSpecial"]

    response = {}
    return response
