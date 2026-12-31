"""The 卫戍协议辅助 of the admin page: the state of a player's running game and its edits."""

import json

from ..modes.auto_chess_perm import cheat, state
from ..util.profile_store import backup_opening_profile, get_opening_profile_lock, write_opening_profile
from .players import existing_player_path, load_existing_player


def _saved(profile):
    return profile.get("extra", {}).get(state.SAVE_KEY) or {}


def _view(profile):
    run = _saved(profile).get("run")
    return {
        "run": cheat.summary(run),
        "waiting": bool(run) and not run.get("game"),
        "operators": cheat.catalog(),
    }


async def get_player_autochess(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
    return _view(profile)


async def edit_player_autochess(player_id, draft):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        saved = profile.setdefault("extra", {}).setdefault(state.SAVE_KEY, {})
        run = saved.get("run")
        if not run or not run.get("game"):
            raise ValueError("当前没有进行中的卫戍协议对局。")
        before = json.dumps(run)
        notice = cheat.edit(
            run, draft.action, mode=draft.mode, value=draft.value, bond=draft.bond, chess=draft.chess,
            count=draft.count,
        )
        if json.dumps(run) != before:
            backup_opening_profile(path, "autochess-cheat")
            write_opening_profile(path, profile)
        view = _view(profile)
    return {**view, "notice": notice}
