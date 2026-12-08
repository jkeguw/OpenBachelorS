"""The state of the garrison protocol of a player.

The client reads the section of the player data under the name
``autochessPerm`` into its own class, so the shape of the section is the
shape of that class: ``band``, ``trainingModeFin``, ``shop``, ``seasons``,
``latestVersion``, ``skinSelect``, ``skins`` and ``globalBan``.

The names of the bands, of the modes and of the versions come from the table
of the activity in ``activity_table.json``.  The state of a run is not part of
the section: it changes while the player plays, so it is kept in the extra
store of the save instead.
"""
from ..const.filepath import ACTIVITY_TABLE
from .const_json_loader import const_json_loader


# The name of the section of the player data the client reads.
SECTION = "autochessPerm"

# The names of the entries of the extra store that hold the state of a player.
RUN_KEY = "autoChessRun"
POOL_KEY = "autoChessPool"
DIY_POOL_KEY = "autoChessDiyPool"

# Torappu.ActAutoChessGameStatus: NO_GAME, IN_GAMING, SETTLE.
GAME_NO_GAME = 0
GAME_IN_GAMING = 1
GAME_SETTLE = 2

# Torappu.UI.AutoChess.AutoChessServiceCommonResultType.
RESULT_OK = 0
RESULT_NO_SCENE_INFO = 6

# The state of a band that the player may use.  The other states of the
# player data use the same order: the first state is the locked one and the
# second one is the unlocked one.
BAND_LOCKED = 0
BAND_UNLOCKED = 1


def _table():
    return const_json_loader[ACTIVITY_TABLE]["autoChessData"]


def _read(node, key, default=None):
    """The value of a key of a table, or the default when it is not there."""
    if node is None:
        return default
    try:
        if key in node:
            value = node[key]
    except TypeError:
        return default
    if value is None:
        return default
    return value


def _rows(node):
    """The rows of a table of the activity."""
    if node is None:
        return []
    return [value for _, value in node]


def version_rows():
    """Every version of the activity, in the order of the table."""
    return _rows(_read(_table(), "versionInfoDict"))


def _open_version(timestamp):
    """The version of the activity that is open at the given time."""
    rows = sorted(version_rows(), key=lambda row: _read(row, "startTime", 0))
    for row in rows:
        if _read(row, "startTime", 0) <= timestamp < _read(row, "endTime", 0):
            return row
    return rows[-1] if rows else None


def latest_version(timestamp):
    """The name of the version of the activity that is open at the given time."""
    return _read(_open_version(timestamp), "versionId", "")


def activity_id(timestamp):
    """The activity the open version of the activity belongs to."""
    return _read(_open_version(timestamp), "activityId", "")


def mode_ids():
    """The name of every mode of the activity."""
    return [key for key, _ in _read(_table(), "turnInfoDataDict", {})]


def band_ids():
    """The name of every band of the activity."""
    return [key for key, _ in _read(_table(), "bandDataDict", {})]


def band_unlock_rows():
    """The state of every band of the activity.

    The client reads the state of a band as a number: zero when the band is
    locked and one when the band is unlocked.  A band is unlocked when the
    player has won enough games with it, so the number of wins the player
    made with the band is what the table of the activity holds.
    """
    return {band_id: BAND_UNLOCKED for band_id in band_ids()}


def shop_template():
    """The shop of the activity, in the shape the client reads it.

    The permanent shop holds the goods the player bought and the season shop
    holds the goods of the season.  The table of the activity names the shop
    of the season but does not hold the goods of either of them, so both are
    empty.
    """
    return {
        "permShop": {
            "coin": 0,
            "info": [],
            "progressInfo": {},
            "coinUsed": 0,
            "mainRewardRecv": [],
        },
        "seasonShop": {},
    }


def section_template(timestamp):
    """The section of the player data for a player that has not played."""
    return {
        "band": band_unlock_rows(),
        "trainingModeFin": {},
        "shop": shop_template(),
        "seasons": {},
        "latestVersion": latest_version(timestamp),
        "skinSelect": _read(
            _read(_table(), "skinConsts", {}), "defaultAutoChessSkinId", ""
        ),
        "skins": {},
        "globalBan": False,
    }


def sync_section(player_data, timestamp):
    """Write the section of the player data the way the client reads it.

    The section holds the bands of the activity and the version that is open,
    so a save of a player that has not played still names the bands and the
    version.
    """
    template = section_template(timestamp)
    if SECTION not in player_data:
        player_data[SECTION] = {}
    section = player_data[SECTION]
    changed = False
    for key, value in template.items():
        if key == "band":
            continue
        if key not in section:
            section[key] = value
            changed = True
    # The version and the skin are named by the table of the activity, so they
    # are written every time.
    for key in ("latestVersion", "skinSelect"):
        if section[key] != template[key]:
            section[key] = template[key]
            changed = True
    if "band" not in section:
        section["band"] = template["band"]
        changed = True
    else:
        band = section["band"]
        for band_id, row in template["band"].items():
            if band_id not in band:
                band[band_id] = row
                changed = True
            elif not isinstance(band[band_id], int):
                # An earlier build held the state of a band as an object,
                # which the client refuses to read.
                band[band_id] = row
                changed = True
    return changed


def _store(player_data):
    return player_data.extra_save.save_obj


def run_of(player_data):
    """The run of the player, or None when there is none."""
    run = _store(player_data).get(RUN_KEY)
    return run if isinstance(run, dict) else None


def store_run(player_data, run):
    """Hold the run of the player."""
    _store(player_data)[RUN_KEY] = run


def clear_run(player_data):
    """Drop the run of the player."""
    _store(player_data).pop(RUN_KEY, None)


def battle_info(player_data, timestamp):
    """The state of the run of the player, in the shape the client reads."""
    run = run_of(player_data)
    if run is None:
        return {
            "modeId": "",
            "gameId": "",
            "status": GAME_NO_GAME,
            "curRound": 0,
        }
    return {
        "modeId": run.get("modeId", ""),
        "gameId": run.get("gameId", ""),
        "status": run.get("status", GAME_IN_GAMING),
        "curRound": run.get("curRound", 0),
    }


def pool_of(player_data, key):
    """The chess pool the player set up, as a map of the chess pieces."""
    pool = _store(player_data).get(key)
    return pool if isinstance(pool, dict) else {}


def set_pool(player_data, key, pool) -> None:
    """Hold the chess pool the player set up."""
    _store(player_data)[key] = pool if isinstance(pool, dict) else {}


def chess_pool(player_data):
    """The chess pool the player set up."""
    return pool_of(player_data, POOL_KEY)


def diy_pool(player_data):
    """The chess pool the player wrote by hand."""
    return pool_of(player_data, DIY_POOL_KEY)


def remove_pool_char(player_data, chess_id) -> bool:
    """Take a chess piece out of the pools of the player."""
    removed = False
    for key in (POOL_KEY, DIY_POOL_KEY):
        pool = pool_of(player_data, key)
        kept = {
            card_id: card
            for card_id, card in pool.items()
            if card_id != chess_id
            and not (isinstance(card, dict) and card.get("chessId") == chess_id)
        }
        if len(kept) != len(pool):
            set_pool(player_data, key, kept)
            removed = True
    return removed


def set_skin(player_data, skin_id) -> None:
    """Hold the skin the player chose."""
    if SECTION not in player_data:
        return
    section = player_data[SECTION]
    section["skinSelect"] = skin_id


def skin_voice(player_data, skin_id, voice_lan) -> None:
    """Hold the voice of the skin the player chose."""
    if SECTION not in player_data:
        return
    section = player_data[SECTION]
    if "skins" not in section:
        section["skins"] = {}
    skins = section["skins"]
    if skin_id not in skins:
        skins[skin_id] = {"unlockTs": 0, "voiceLan": voice_lan}
    else:
        skins[skin_id]["voiceLan"] = voice_lan
