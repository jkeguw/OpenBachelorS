import logging
import re
from pathlib import Path

from ..const.filepath import CHAR_PATCH_TABLE, CHARACTER_TABLE, OPENING_SAV_DIRPATH
from .const_json_loader import ConstJson, const_json_loader
from .helper import str_tag_cn_dict
from .opening_guide import skip_opening_guides
from .opening_save import (
    backup_opening_profile,
    get_opening_profile_lock,
    get_opening_profile_path,
    load_opening_profile,
    write_opening_profile,
)
from .player_data import DeltaJson, OverlayJson


logger = logging.getLogger(__name__)


def existing_player_path(player_id):
    if (
        not isinstance(player_id, str)
        or not player_id
        or player_id in (".", "..")
        or Path(player_id).name != player_id
    ):
        raise FileNotFoundError("未找到该开荒存档")
    return get_opening_profile_path(OPENING_SAV_DIRPATH, player_id)


async def load_existing_player(path):
    profile = await load_opening_profile(path)
    if profile is None:
        raise FileNotFoundError("未找到该开荒存档")
    return profile


def profile_view(profile):
    saved = profile["delta"]
    pending = profile["pending_delta"]
    saved_view = OverlayJson(
        ConstJson(profile["template"]),
        DeltaJson(saved["modified"].copy(), saved["deleted"].copy()),
    )
    return OverlayJson(
        saved_view, DeltaJson(pending["modified"], pending["deleted"])
    )


def profile_status(profile):
    return profile_view(profile)["status"]


def player_identity(player_id, status):
    return {
        "id": player_id,
        "name": (status["nickName"] or player_id) if "nickName" in status else player_id,
        "number": status["nickNumber"] if "nickNumber" in status else "",
    }


async def list_players():
    players = []
    for path in sorted(Path(OPENING_SAV_DIRPATH).glob("*/profile.json")):
        async with get_opening_profile_lock(path):
            try:
                profile = await load_existing_player(path)
                players.append(player_identity(path.parent.name, profile_status(profile)))
            except (FileNotFoundError, ValueError, KeyError) as error:
                logger.warning("Could not read opening profile %s: %s", path, error)
    return players


async def get_player_identity(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        return player_identity(player_id, profile_status(profile))


async def get_player_snapshot(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
    return profile_view(profile).copy()


async def get_player_roster(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        owned = profile_view(profile)["troop"]["chars"]
        characters = const_json_loader[CHARACTER_TABLE]
        forms = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
        operators = []
        for _, char in owned:
            char_id = char["charId"]
            form_id = char["currentTmpl"] if "currentTmpl" in char else None
            definition = characters[char_id] if char_id in characters else None
            form = forms[form_id] if form_id in forms else definition
            profession = form["profession"] if form is not None else ""
            operators.append({
                "id": char_id,
                "name": definition["name"] if definition is not None else char_id,
                "profession": str_tag_cn_dict.get(profession, profession).removesuffix("干员"),
                "rarity": int(definition["rarity"].rpartition("_")[2]) if definition is not None else None,
                "phase": char["evolvePhase"],
                "level": char["level"],
                "potential": char["potentialRank"] + 1,
            })
    return sorted(operators, key=lambda row: (
        -(row["rarity"] or 0), -row["phase"], -row["level"], row["name"], row["id"],
    ))


async def update_player_identity(player_id, name, number):
    name = name.strip()
    number = number.strip()
    if not 1 <= len(name) <= 20:
        raise ValueError("昵称需为 1 至 20 个字符。")
    if not re.fullmatch(r"[0-9]{4}", number):
        raise ValueError("后缀需为四位数字。")

    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        status = profile_status(profile)
        status["nickName"] = name
        status["nickNumber"] = number
        write_opening_profile(path, profile)
        return player_identity(player_id, status)


async def skip_player_tutorial(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        if not skip_opening_guides(profile_status(profile)):
            return {"id": player_id, "backup": None}
        backup = backup_opening_profile(path, "skip-tutorial")
        write_opening_profile(path, profile)
    return {"id": player_id, "backup": backup.as_posix()}
