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

# The client reads the state of the activity of the garrison protocol out of
# the player data, in the list of the activities of its type.  The name of the
# list is the name of the field of the class of the activities of the client,
# and the name of the activity is the key of that list.
ACTIVITY_LIST = "actAutoChessActivityList"
ACTIVITY_ID = "act3autochess"

# An earlier build kept the state of the activity under the name of the type
# of the activity, which the client does not read.
ACTIVITY_GROUP = "AUTOCHESS"

# The names of the entries of the extra store that hold the state of a player.
RUN_KEY = "autoChessRun"
POOL_KEY = "autoChessPool"
DIY_POOL_KEY = "autoChessDiyPool"
SKIN_VOICE_KEY = "autoChessSkinVoices"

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

# Torappu.VoiceLangType: NONE, JP, CN_MANDARIN, EN, KR, ...
VOICE_LANG_NONE = 0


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


def version_ids():
    """The name of every version of the activity."""
    return [key for key, _ in _read(_table(), "versionInfoDict", {})]


def _open_version(timestamp):
    """The version of the activity that is open at the given time."""
    rows = sorted(version_rows(), key=lambda row: _read(row, "startTime", 0))
    for row in rows:
        if _read(row, "startTime", 0) <= timestamp < _read(row, "endTime", 0):
            return row
    return rows[-1] if rows else None


def displayed_version():
    """The version of the activity whose stage page the client shows.

    The table of the activity holds a display for the stage page of the
    activity, and every display names the version it belongs to.  The client
    shows the stage page of the version the server names as the latest one,
    so the server names the version of the display.
    """
    version = ""
    for row in _rows(_read(_table(), "stagePageDisplayDict", {})):
        version = _read(row, "versionId", version)
    return version


def latest_version(timestamp):
    """The name of the version of the activity the client shows.

    The client shows the stage page of the version the server names, and the
    version has to be one the client accepts, which is the one that is open at
    the given time.  The display of the stage page names a version as well,
    and it is only used when it is the open one.
    """
    open_version = _read(_open_version(timestamp), "versionId", "")
    displayed = displayed_version()
    if displayed and displayed == open_version:
        return displayed
    return open_version or displayed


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


def skin_rows():
    """Every skin of the activity, in the shape the client reads it.

    The client reads the skins of the activity into its own class, which holds
    the time the skin was unlocked and the voice of it.  The rest of a skin
    comes from the table of the activity, so only the two parts of the class
    are sent.
    """
    rows = {}
    for skin_id, row in _read(_table(), "skinDataDict", {}):
        rows[skin_id] = {
            "unlockTs": _read(row, "skinStartTime", 0),
            "voiceLan": VOICE_LANG_NONE,
        }
    return rows


def mode_rows():
    """The state of every mode of the activity.

    The client reads the state of a mode into its own class, which holds
    whether the mode is unlocked, how many games the player finished with it
    and whether the mode is open.  The names of the modes come from the table
    of the activity, and a private server lets the player use all of them.
    """
    return {
        mode_id: {"unlock": True, "completeCnt": 0, "open": True}
        for mode_id in mode_ids()
    }


def season_data():
    """The data of the season of the activity, in the shape the client reads.

    The client reads the season of the activity into the class of a season of
    the game, so the data of a season of a player that has not played still
    holds every part of it.
    """
    return {
        "collection": {
            "info": {"finishCnt": 0, "mentorCnt": 0, "likeCnt": 0},
            "title": {"unlock": [], "select": []},
            "photo": {"template": {}, "album": {}},
        },
        "troop": {
            "buff": {"unlock": [], "coin": 0, "star": 0},
            "squads": {},
        },
        "match": {
            "bannedUntilTs": 0,
            "lastModeList": [],
            "lastMentorType": 0,
            "lastReverse": 0,
        },
        "milestone": {"point": 0, "got": []},
        "daily": {"process": 0, "state": 0},
        "stage": {},
        "scene": {"lastMate": []},
        "globalBan": False,
    }


def season_rows():
    """The data of the season of the activity.

    The client reads the season of the activity out of the player data under
    the name of the activity, so the key of the row is the name of the
    activity and not the name of the version.
    """
    return {ACTIVITY_ID: season_data()}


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
        "seasons": season_rows(),
        "latestVersion": latest_version(timestamp),
        "skinSelect": _read(
            _read(_table(), "skinConsts", {}), "defaultAutoChessSkinId", ""
        ),
        "skins": skin_rows(),
        "globalBan": False,
    }


def activity_state():
    """The state of the activity of the protocol, in the shape the client reads.

    The client reads the state of every activity out of the player data, in
    the list of the activities of its type, and it holds the activity closed
    while the state of the activity is not there.  The state of a player that
    has not played the activity holds its daily missions and its milestones.
    """
    return {
        "coin": 0,
        "secretary": "",
        "secretarySkinId": "",
        "secretarySkinSp": False,
        "protectTs": 0,
        "squads": [],
        "globalBan": False,
        "scene": {"lastMate": []},
    }


def sync_activity(player_data):
    """Write the state of the activity of the protocol into the player data.

    The state of the activity is kept in the player data, in the list of the
    activities of its type, so it is written there every time.  An earlier
    build kept it under the name of the type of the activity, which the
    client does not read, so that name is taken away.
    """
    activity = player_data["activity"]
    changed = False
    if ACTIVITY_GROUP in activity:
        del activity[ACTIVITY_GROUP]
        changed = True
    if ACTIVITY_LIST not in activity:
        activity[ACTIVITY_LIST] = {}
        changed = True
    group = activity[ACTIVITY_LIST]
    if ACTIVITY_ID not in group:
        group[ACTIVITY_ID] = activity_state()
        changed = True
    return changed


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
    changed |= _sync_rows(section, "skins", template["skins"], replace=True)
    changed |= _sync_seasons(section, template["seasons"])
    changed |= sync_activity(player_data)
    return changed


def _sync_seasons(section, rows):
    """Write the seasons of the section, and report the change.

    The client reads the season of the activity under the name of the
    activity, so the seasons of an earlier build, which were held under the
    name of the version, are taken away.  A season the client reads keeps
    what the player did and gains the parts an earlier build left out.
    """
    if "seasons" not in section:
        section["seasons"] = rows
        return True
    held = section["seasons"]
    changed = False
    for season_id, _value in list(held):
        if season_id not in rows:
            del held[season_id]
            changed = True
    for season_id, row in rows.items():
        if season_id not in held:
            held[season_id] = row
            changed = True
            continue
        current = _plain(held[season_id])
        if not isinstance(current, dict) or "milestone" not in current:
            # An earlier build held the season in another shape, so the season
            # is written again and the old one is taken away.
            del held[season_id]
            held[season_id] = row
            changed = True
            continue
        for key, value in row.items():
            if key not in held[season_id]:
                held[season_id][key] = value
                changed = True
    return changed


def _plain(node):
    """The data of a node of the player data."""
    return node.copy() if hasattr(node, "copy") else node


def _sync_rows(section, key, rows, replace=False):
    """Write the rows of a table of the section, and report the change.

    A row that an earlier build held in another shape is written again, so a
    save of an earlier build becomes a save the client reads.  A row the
    player filled is only written when the table of the activity holds it.
    """
    if key not in section:
        section[key] = rows
        return True
    held = section[key]
    changed = False
    for row_id, row in rows.items():
        if row_id not in held:
            held[row_id] = row
            changed = True
            continue
        current = _plain(held[row_id])
        if not isinstance(current, dict) or (replace and current != row):
            # An earlier build held the row in another shape, so the row is
            # written again and the old one is taken away.
            del held[row_id]
            held[row_id] = row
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
    """Hold the voice of the skin the player chose.

    The client reads a skin of the activity into its own class, and that
    class holds no voice of the skin, so the voice is kept in the extra store
    of the save.
    """
    voices = _store(player_data).get(SKIN_VOICE_KEY)
    if not isinstance(voices, dict):
        voices = {}
        _store(player_data)[SKIN_VOICE_KEY] = voices
    voices[skin_id] = voice_lan
