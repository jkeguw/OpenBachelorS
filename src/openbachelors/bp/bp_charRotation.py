from fastapi import APIRouter
from fastapi import Request
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..util.opening_profile_cosmetics import player_owns_opening_cosmetic
from ..util.player_data import player_data_decorator
from ..util.helper import get_char_id_from_skin_id

router = APIRouter()

_PRESET_COSMETICS = {"background": "HOME_BACKGROUND", "homeTheme": "HOME_THEME"}
_SECRETARY_FIELDS = {"profile", "profileInst", "profileSp"}


def _preset_edit_error(info):
    return JSONResponse(
        {"code": 5847, "msg": "invalid parameter", "info": info, "message": "server error"},
        status_code=400,
    )


def _preset_cosmetics_are_owned(player_data, values, *, partial=False):
    for field, item_type in _PRESET_COSMETICS.items():
        if partial and field not in values:
            continue
        if field not in values or not player_owns_opening_cosmetic(
            player_data, item_type, values[field]
        ):
            return False
    return True


def update_player_data_based_on_preset(player_data, changes=None):
    preset_id = player_data["charRotation"]["current"]
    preset = player_data["charRotation"]["preset"][preset_id]

    if changes is None or _SECRETARY_FIELDS.intersection(changes):
        char_inst_id = preset["profileInst"]
        char_id = player_data["troop"]["chars"][str(char_inst_id)]["charId"]
        player_data["status"]["secretary"] = char_id
        player_data["status"]["secretarySkinId"] = preset["profile"]
        player_data["status"]["secretarySkinSp"] = (
            bool(preset["profileSp"]) if "profileSp" in preset else False
        )

    for field in _PRESET_COSMETICS:
        if changes is None or field in changes:
            player_data[field]["selected"] = preset[field]


@router.post("/charRotation/createPreset")
@player_data_decorator
async def charRotation_createPreset(player_data, request: Request):
    request_json = await request.json()

    max_preset_id = 1
    for i, _ in player_data["charRotation"]["preset"]:
        i = int(i)
        max_preset_id = max(max_preset_id, i)

    max_preset_id += 1
    player_data["charRotation"]["preset"][str(max_preset_id)] = {
        "name": "未命名界面配置",
        "background": "bg_rhodes_day",
        "homeTheme": "tm_rhodes_day",
        "profile": "char_002_amiya#1",
        "profileInst": 2,
        "profileSp": false,
        "slots": [
            {
                "charId": "char_002_amiya",
                "skinId": "char_002_amiya#1",
                "skinSp": false,
            }
        ],
    }

    response = {}
    return response


@router.post("/charRotation/setCurrent")
@player_data_decorator
async def charRotation_setCurrent(player_data, request: Request):
    request_json = await request.json()

    preset_id = request_json["instId"]
    if player_data.is_opening:
        presets = player_data["charRotation"]["preset"]
        if preset_id not in presets:
            return _preset_edit_error("home preset does not exist")
        if not _preset_cosmetics_are_owned(player_data, presets[preset_id]):
            return _preset_edit_error("home preset contains unavailable cosmetics")

    player_data["charRotation"]["current"] = preset_id

    update_player_data_based_on_preset(player_data)

    response = {}
    return response


@router.post("/charRotation/deletePreset")
@player_data_decorator
async def charRotation_deletePreset(player_data, request: Request):
    request_json = await request.json()

    preset_id = request_json["instId"]
    del player_data["charRotation"]["preset"][preset_id]

    response = {}
    return response


@router.post("/charRotation/updatePreset")
@player_data_decorator
async def charRotation_updatePreset(player_data, request: Request):
    request_json = await request.json()

    preset_id = request_json["instId"]
    changes = {
        key: int(value) if key == "profileInst" else value
        for key, value in request_json["data"].items()
        if value is not None
    }
    rotation = player_data["charRotation"]
    if player_data.is_opening:
        if preset_id not in rotation["preset"]:
            return _preset_edit_error("home preset does not exist")
        if not _preset_cosmetics_are_owned(player_data, changes, partial=True):
            return _preset_edit_error("home preset contains unavailable cosmetics")

    preset = rotation["preset"][preset_id]
    for key, value in changes.items():
        preset[key] = value

    if not player_data.is_opening:
        update_player_data_based_on_preset(player_data)
    elif preset_id == rotation["current"]:
        update_player_data_based_on_preset(player_data, changes)

    response = {}
    return response
