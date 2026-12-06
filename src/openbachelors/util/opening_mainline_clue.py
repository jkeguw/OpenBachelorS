"""The clues of the seventh anniversary mainline (Episode 17).

The client reads the state of the clues from ``mainline.clue``: whether the
system is open, the state of every clue and the record rewards that were
taken. The official table describes the condition of a clue in a text, so the
conditions are read from that text instead of being written down again.
"""

import re

from ..const.filepath import ACTIVITY_TABLE
from .const_json_loader import const_json_loader
from .opening_mission import grant_mission_reward
from .opening_mission_archive import stage_id_by_code
from .opening_quest import COMPLETE, PASSED, has_cleared_opening_stage


CLUE_LOCKED = 1
CLUE_UNLOCKED = 2
# The client only shows a clue whose state is greater than one and the official
# account data holds two for every clue it unlocked, so two is the state of an
# unlocked clue. There is no separate state for a clue that was read.


def clue_table():
    """The official description of the clues of Episode 17."""
    return const_json_loader[ACTIVITY_TABLE]["anniv7thData"].copy()


def clue_data():
    """Every clue of Episode 17."""
    return clue_table()["clueData"]


def clue_reward_data():
    """The record rewards of the clues."""
    return clue_table()["clueRewardData"]


def clue_const():
    """The constants of the clue system."""
    return clue_table()["constData"]


def clue_state(player_data):
    """The clue state of the player, created when the save misses it."""
    mainline = player_data["mainline"]
    if "clue" not in mainline:
        mainline["clue"] = {}
    clue = mainline["clue"]
    for key, value in (
        ("unlock", False),
        ("state", {}),
        ("reward", {}),
    ):
        if key not in clue:
            clue[key] = value
    return clue


def clue_condition(clue):
    """The condition of a clue, read from the text of the official table.

    A perfect run and a three star rating both ask for the three star
    completion of a stage of the mainline.
    """
    desc = clue.get("unlockDesc") or ""
    match = re.search(r"通关([A-Za-z0-9-]+)", desc)
    if match:
        return "STAGE", stage_id_by_code(match.group(1)), COMPLETE
    return None


def _clue_unlocked(player_data, clue):
    """Whether the condition of a clue holds, when the server can read it."""
    condition = clue_condition(clue)
    if condition is None:
        return False
    kind, stage_id, state = condition
    if kind != "STAGE" or not stage_id:
        return False
    return has_cleared_opening_stage(player_data, stage_id, state)


def refresh_mainline_clues(player_data):
    """Open the clue system and unlock the clues whose condition holds."""
    state = clue_state(player_data)
    unlock_stage = clue_const().get("unlockStageId")
    if unlock_stage and has_cleared_opening_stage(player_data, unlock_stage, PASSED):
        state["unlock"] = True
    for clue_id, clue in clue_data().items():
        current = state["state"][clue_id] if clue_id in state["state"] else CLUE_LOCKED
        if current >= CLUE_UNLOCKED:
            continue
        if _clue_unlocked(player_data, clue):
            state["state"][clue_id] = CLUE_UNLOCKED
    return state


def unlock_mainline_clue(player_data, clue_id):
    """Unlock one clue.

    The client reports a clue whose condition the server cannot read itself,
    such as the leaks of Episode 17, because only the battle knows them.
    """
    clues = clue_data()
    if clue_id not in clues:
        return None
    refresh_mainline_clues(player_data)
    state = clue_state(player_data)
    current = state["state"][clue_id] if clue_id in state["state"] else CLUE_LOCKED
    if current >= CLUE_UNLOCKED:
        return True
    if clue_condition(clues[clue_id]) is not None and not _clue_unlocked(
        player_data, clues[clue_id]
    ):
        # The condition of this clue is known and does not hold yet.
        return None
    state["state"][clue_id] = CLUE_UNLOCKED
    return True


def read_mainline_clue(player_data, clue_id):
    """Accept the report that the player read a clue.

    Reading does not change the state of a clue: the official data holds the
    same state for a clue that was read and one that was only unlocked.
    """
    if clue_id not in clue_data():
        return None
    state = clue_state(player_data)
    current = state["state"][clue_id] if clue_id in state["state"] else CLUE_LOCKED
    if current < CLUE_UNLOCKED:
        return None
    return True


def unlocked_clue_count(player_data):
    """The number of clues the player has unlocked."""
    state = clue_state(player_data)
    return sum(
        1 for _, value in state["state"] if int(value) >= CLUE_UNLOCKED
    )


def claim_mainline_clues(player_data, record_ids):
    """Pay out the record rewards of the clues that were unlocked."""
    state = clue_state(player_data)
    unlocked = unlocked_clue_count(player_data)
    items = []
    for record in clue_reward_data():
        record_id = record["clueRecordId"]
        if record_ids and record_id not in record_ids:
            continue
        if int(record["clueRecord"]) > unlocked:
            continue
        if record_id in state["reward"]:
            continue
        for reward in record["rewards"]:
            grant_mission_reward(player_data, reward, items)
        state["reward"][record_id] = 1
    return items
