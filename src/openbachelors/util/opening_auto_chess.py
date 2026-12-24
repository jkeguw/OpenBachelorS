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
from copy import deepcopy
import random

from ..const.filepath import ACTIVITY_TABLE
from .const_json_loader import const_json_loader


# The name of the section of the player data the client reads.
SECTION = "autochessPerm"

# The client reads the state of the activity of the garrison protocol out of
# the player data, in the list of the activities of its type, and the name of
# the activity is the key of that list.
ACTIVITY_ID = "act3autochess"

# The player data names the list of the activities of a type with the name of
# the type, which the client reads out of its own enum of the types of an
# activity and not out of the name of the field of its class.  The type of the
# garrison protocol has two names in that enum, so both of them are written,
# and the name of the field is written as well: a name the client does not
# read is left alone.
ACTIVITY_LIST = "actAutoChessActivityList"
ACTIVITY_GROUPS = ("AUTOCHESS", "AUTOCHESS_SEASON")

# The names of the entries of the extra store that hold the state of a player.
RUN_KEY = "autoChessRun"
POOL_KEY = "autoChessPool"
DIY_POOL_KEY = "autoChessDiyPool"
SKIN_VOICE_KEY = "autoChessSkinVoices"

# The names of the chess pieces the player was told about the last time.
# The client is told about the whole pool every time, so nothing is kept.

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

# The number of the bonds that are banned in a run.  The official server
# bans five of the core bonds and five of the extra bonds in every group.
BANNED_BOND_COUNT = 5

# A non-empty squad is required before the client builds the deploy card pool.
# The squad of the player is the collection of the chess pieces the player
# brings into the simulation, and the names of the pieces and the operators
# of them come from the table of the activity, so every piece of the table
# is given to the player.  The state of a piece is the one of the table: the
# operator of it, the module of it and the skill of it.
#
# The type of a piece tells the client where the piece comes from:
# Torappu.AutoChessCharType: OWN, BACK_UP, ASSIST_BY_FRIEND, DIY.  A piece of
# the own lineup of the player is a slot the player fills by hand, so the
# operator of it is the one the player picked.
CHESS_TYPE_OWN = 0
CHESS_TYPE_DIY = 3


def _table():
    return const_json_loader[ACTIVITY_TABLE]["autoChessData"]


def _read(node, key, default=None):
    """The value of a key of a table, or the default when it is not there."""
    if node is None:
        return default
    value = default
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


def _items(node):
    """The entries of a table of the activity, as pairs."""
    if node is None:
        return []
    if isinstance(node, dict):
        return list(node.items())
    return [(key, value) for key, value in node]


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


def _version_block(version):
    """The block of the activity of a version of the garrison protocol.

    The chess pieces of the mode are not part of the data of the mode but of
    the block of the version of the activity, so they are read from there.
    """
    table = const_json_loader[ACTIVITY_TABLE]
    if "activity" not in table:
        return {}
    activity = table["activity"]
    if "AUTOCHESS" not in activity:
        return {}
    groups = activity["AUTOCHESS"]
    if ACTIVITY_ID not in groups:
        return {}
    versions = groups[ACTIVITY_ID]
    if version not in versions:
        return {}
    return versions[version]


def chess_squad_rows(timestamp):
    """The chess pieces of the player, in the shape the client reads.

    The client reads the pieces of the player into its own class, which
    holds the piece, the operator of it, the module of it and the skill of
    it.  The names of the pieces and the operators of them come from the
    table of the activity, so a private server gives every piece of the
    table to the player.

    The pieces of the own lineup of the player are in the squad as well:
    the client tells them from the others by their type, and it reads the
    operator the player picked for them out of the squad.
    """
    version = latest_version(timestamp)
    chess = _read(_version_block(version), "charShopChessDatas", {})
    rows = {}
    for chess_id, row in _items(chess):
        if _read(row, "isHidden", False):
            continue
        if _read(row, "chessType", "") == "DIY":
            # A piece of the own lineup is a slot the player fills by hand,
            # so the operator of it is the one the player picked, and the
            # slot is empty until the player picks one.
            rows[chess_id] = {
                "chessId": chess_id,
                "charId": "",
                "tmplId": "",
                "diyBackupChessId": "",
                "cultivateEffect": "",
                "currentEquip": "",
                "skin": "",
                "type": CHESS_TYPE_DIY,
                "potentialRank": 0,
                "skillIndex": 0,
                "assistInfo": {
                    "uid": "",
                    "nickName": "",
                    "nickNumber": "",
                    "alias": "",
                },
            }
            continue
        rows[chess_id] = {
            "chessId": chess_id,
            "charId": _read(row, "charId", ""),
            "tmplId": _read(row, "tmplId", ""),
            "diyBackupChessId": "",
            "cultivateEffect": "",
            "currentEquip": _read(row, "defaultUniEquipId", ""),
            "skin": "",
            "type": CHESS_TYPE_OWN,
            "potentialRank": 0,
            "skillIndex": _read(row, "defaultSkillIndex", 0),
            "assistInfo": {
                "uid": "",
                "nickName": "",
                "nickNumber": "",
                "alias": "",
            },
        }
    return rows


def card_pool_ids(timestamp):
    """The names of the chess pieces the player can bring into the simulation.

    The client reads the pool of the cards as the list of the names of the
    chess pieces of the mode, and the table of the activity holds the pieces
    of every version of the activity.  The slots of the own lineup of the
    player hold no operator until the player picks one, so they are not part
    of the pool of the cards.
    """
    return [
        chess_id
        for chess_id, row in chess_squad_rows(timestamp).items()
        if row.get("type") != CHESS_TYPE_DIY
    ]


def _is_core_bond(row):
    """Whether a bond of the table is a core bond.

    The core bonds are the bonds of the races of the operators: they need
    three operators of one race to be active, while the extra bonds need
    two of them or one.  The bond of the investor needs three operators as
    well, but it is not one of the races, and it is not in the pool of the
    bonds of a run.
    """
    return _read(row, "activeCount", 0) == 3 and _read(row, "weight", 0) > 0


def mode_bond_rows(mode_id, timestamp):
    """The bonds of a mode, with their rows of the table, in the order of it.

    The order of the table is the order of the numbers of the bonds, and the
    core bonds come before the extra ones in it.
    """
    block = _version_block(latest_version(timestamp))
    modes = _read(block, "modeDataDict", {})
    row = _read(modes, mode_id, {})
    table = _read(block, "bondInfoDict", {})
    rows = [(str(bond), _read(table, bond, {})) for bond in _rows(_read(row, "activeBondIdList", []))]
    rows.sort(key=lambda item: _read(item[1], "identifier", 0))
    return rows


def banned_bond_groups(mode_id, seed, timestamp):
    """The two groups of the bonds that are banned in a run.

    The bonds of a mode come in two kinds: the core bonds are the bonds of
    the races of the operators, and the other bonds are the extra ones.  The
    official server bans five of the core bonds and five of the extra bonds
    in every group, and the player takes one of the two groups, so the bonds
    of the other group stay banned.  A private server bans the same number
    of bonds, and the seed keeps the groups of a run the same while it goes
    on.
    """
    rows = mode_bond_rows(mode_id, timestamp)
    # A bond that cannot be picked is never banned, and the client drops a
    # bond without any piece out of the group of the bonds of it.
    rows = [(bond, row) for bond, row in rows if not _read(row, "noSelect", False)]
    core = [bond for bond, row in rows if _is_core_bond(row)]
    extra = [bond for bond, row in rows if not _is_core_bond(row)]
    picker = random.Random(seed)
    core_picked = picker.sample(core, min(len(core), 2 * BANNED_BOND_COUNT))
    extra_picked = picker.sample(extra, min(len(extra), 2 * BANNED_BOND_COUNT))
    groups = []
    for index in range(2):
        start = index * BANNED_BOND_COUNT
        groups.append(
            core_picked[start : start + BANNED_BOND_COUNT]
            + extra_picked[start : start + BANNED_BOND_COUNT]
        )
    return groups


def chess_identifier(chess_id, timestamp):
    """The number of a chess piece of the activity.

    The client names a chess piece by its number in the protocol of the scene,
    and the number of a piece is the identifier of it among the pieces of the
    activity.
    """
    block = _version_block(latest_version(timestamp))
    pieces = _read(block, "charChessDataDict", {})
    return int(_read(_read(pieces, chess_id, {}), "identifier", 0) or 0)


def shop_chess_ids(mode_id, timestamp):
    """The pieces in the shop of the preparation of a player.

    The shop of a mode holds the pieces of the table of the activity, and the
    client names them by their numbers.  The shop of the first level of the
    mode is the one the run begins with.
    """
    block = _version_block(latest_version(timestamp))
    levels = _read(_read(block, "shopLevelDataDict", {}), mode_id, {})
    count = int(_read(_read(levels, "1", {}), "charChessCount", 0) or 0)
    pieces = []
    for chess_id, row in _items(_read(block, "charShopChessDatas", {})):
        if _read(row, "isHidden", False):
            continue
        if int(_read(row, "chessLevel", 0) or 0) != 1:
            continue
        pieces.append((int(_read(row, "shopLevelSortId", 0) or 0), chess_id))
    pieces.sort()
    return [chess_id for _sort_id, chess_id in pieces[:count]]


def shop_price(timestamp):
    """The price of a piece in the shop of the preparation."""
    block = _version_block(latest_version(timestamp))
    for row in _rows(_read(_read(block, "shopCharChessInfoData", {}), "1", [])):
        if not _read(row, "isGolden", False):
            return int(_read(row, "purchasePrice", 0) or 0)
    return 0


def bond_infos(mode_id, timestamp, chess_ids=()):
    """The bonds of a mode, in the shape the client reads them.

    The client names a bond by its number in the table of the activity, and
    it counts the pieces of the player of every bond, so the panel of the
    strategy of the player is filled with the bonds of the mode.
    """
    infos = []
    numbers = {chess_identifier(chess_id, timestamp) for chess_id in chess_ids}
    for bond_id, row in mode_bond_rows(mode_id, timestamp):
        number = _read(row, "identifier")
        if number is None:
            continue
        pieces = set(bond_chess_ids(bond_id, timestamp))
        count = len([piece for piece in numbers if piece in pieces])
        active = _read(row, "activeCount", 0)
        infos.append((int(number), count, bool(active) and count >= int(active)))
    return infos


def bond_chess_ids(bond_id, timestamp):
    """The numbers of the chess pieces a bond touches.

    The client reads the pieces of a bond as numbers, and the number of a
    piece is the identifier of it among the pieces of the activity.  A bond
    without any piece is not read by the client at all: it drops the bond
    out of the group of the bonds, so a bond that is banned has to name the
    pieces of it.
    """
    block = _version_block(latest_version(timestamp))
    row = _read(_read(block, "bondInfoDict", {}), bond_id, {})
    pieces = _read(block, "charChessDataDict", {})
    numbers = []
    for piece in _rows(_read(row, "chessIdList", [])):
        number = _read(_read(pieces, piece, {}), "identifier")
        if number is not None:
            numbers.append(int(number))
    return numbers


def banned_bond_units(mode_id, seed, timestamp):
    """The groups of the banned bonds, with the pieces of every bond."""
    return [
        [(bond, bond_chess_ids(bond, timestamp)) for bond in group]
        for group in banned_bond_groups(mode_id, seed, timestamp)
    ]


def pool_changes(timestamp):
    """The chess pieces the player may bring into the simulation.

    The client reads the list as the pool of the cards it may use and builds
    the pages of the activity out of it.  A pool that comes back empty leaves
    the page of the activity without a single piece, the client never finishes
    that page and it stays behind the transition cover, which takes every
    click.  So the whole pool is sent every time, the same way the pieces the
    player picked by hand are sent.
    """
    return card_pool_ids(timestamp)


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


def band_progress_rows(timestamp):
    """The state of every band in the season of the activity.

    The client reads the bands of a season into a dictionary of its own, and
    every entry of it holds the number of the games the player finished with
    the band and the progress of the band.  The client looks a band up in
    this dictionary before it offers the band to the player, so a season
    without a band leaves the page of the choice of the band empty.

    The number of the games a band needs comes from the block of the version
    of the activity, so every band of the table is given to the player with
    the number of the games it needs.
    """
    block = _version_block(latest_version(timestamp))
    rows = {}
    for band_id, row in _items(_read(block, "bandDataListDict", {})):
        count = int(_read(row, "victorCount", 0) or 0)
        rows[band_id] = {
            "progress": {"value": count, "target": count},
            "passCnt": count,
        }
    return rows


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


def training_mode_rows():
    """The training modes of the activity the player finished.

    The client holds the first entry into the protocol for a player that never
    finished a training mode, and it only lets the player start the other
    modes once the training is done, so a private server finishes the training
    for the player.  The names of the training modes come from the table of
    the activity.
    """
    return {
        mode_id: 1 for mode_id in mode_ids() if mode_id.startswith("mode_training")
    }


def season_data(timestamp):
    """The data of the season of the activity, in the shape the client reads.

    The client reads the season of the activity into its own class, and the
    first field of that class is the version the season belongs to: the client
    takes the version it shows the stage page of out of the season of the
    player and not out of the table, so a season that names no version leaves
    the client without the data of the modes.
    """
    return {
        "versionId": latest_version(timestamp),
        "chessSquad": chess_squad_rows(timestamp),
        "mode": mode_rows(),
        "band": band_progress_rows(timestamp),
        "protectTs": 0,
        "trophyNum": 0,
        "team": {"teamId": "", "serverAddress": "", "serverToken": ""},
        "match": {"bannedUntilTs": 0},
        "scene": {"lastMate": []},
        "farmCoin": 0,
        "soldOut": False,
        "missionPoint": {"point": 0, "recv": []},
    }


def season_rows(timestamp):
    """The data of the season of the activity.

    The client reads the season of the activity out of the player data under
    the name of the activity, so the key of the row is the name of the
    activity and not the name of the version.
    """
    return {ACTIVITY_ID: season_data(timestamp)}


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
        "trainingModeFin": training_mode_rows(),
        "shop": shop_template(),
        "seasons": season_rows(timestamp),
        "latestVersion": latest_version(timestamp),
        "skinSelect": _read(
            _read(_table(), "skinConsts", {}), "defaultAutoChessSkinId", ""
        ),
        "skins": skin_rows(),
        "globalBan": False,
    }


def activity_state():
    """The state of the activity of the protocol, in the shape the client reads.

    The state of an activity of the protocol holds its daily missions and its
    milestones.  The class the client reads the row of the list into is not
    written in the table of the client, so the parts of the class of another
    activity of the same list are sent as well: a part the client does not
    read is left alone.
    """
    return {
        "dailyMission": {"process": 0, "state": 0},
        "milestone": {"point": 0, "got": []},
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
    activities of its type, so it is written there every time, under every
    name the client may read that list with.
    """
    activity = player_data["activity"]
    changed = False
    for key in (ACTIVITY_LIST,) + ACTIVITY_GROUPS:
        if key not in activity:
            activity[key] = {}
            changed = True
        group = activity[key]
        if ACTIVITY_ID not in group:
            group[ACTIVITY_ID] = activity_state()
            changed = True
            continue
        current = _plain(group[ACTIVITY_ID])
        if not isinstance(current, dict) or "dailyMission" not in current:
            # An earlier build held the row in another shape, so the row is
            # written again and the old one is taken away.
            del group[ACTIVITY_ID]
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
    for key in ("latestVersion", "skinSelect", "trainingModeFin"):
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
    changed |= apply_diy_pool(player_data)
    changed |= sync_activity(player_data)
    return changed


def _sync_seasons(section, rows):
    """Write the seasons of the section, and report the change.

    The client reads the season of the activity under the name of the
    activity, so the seasons of an earlier build, which were held under the
    name of the version, are taken away.  A season the client reads keeps
    what the player did and gains the parts an earlier build left out; the
    version, the modes and the bands of a season come from the table of the
    activity, so they are written every time.
    """
    if "seasons" not in section:
        section["seasons"] = rows
        return True
    held = section["seasons"]
    changed = False
    for season_id, _value in _items(held):
        if season_id not in rows:
            del held[season_id]
            changed = True
    for season_id, row in rows.items():
        if season_id not in held:
            held[season_id] = row
            changed = True
            continue
        current = _plain(held[season_id])
        if not isinstance(current, dict) or "versionId" not in current:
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
        if not isinstance(_plain(held[season_id]["chessSquad"]), dict):
            del held[season_id]["chessSquad"]
            held[season_id]["chessSquad"] = {}
            changed = True
        squad = held[season_id]["chessSquad"]
        for chess_id, slot in (row.get("chessSquad") or {}).items():
            if chess_id not in squad:
                # The pieces of the table are given to the player, and a
                # piece the player already has keeps what the player did
                # with it.
                squad[chess_id] = deepcopy(slot)
                changed = True
        for key in ("versionId", "mode", "band"):
            if held[season_id][key] != row[key]:
                held[season_id][key] = row[key]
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


def squad_of(player_data):
    """The squad of the player, out of the player data.

    The client reads the pieces of the player out of the squad of the season
    of the activity, so the picks of the player are written into it.
    """
    section = _read(player_data, SECTION, {})
    seasons = _read(section, "seasons", {})
    season = _read(seasons, ACTIVITY_ID, {})
    return _read(season, "chessSquad", {})


def apply_diy_pool(player_data):
    """Write the operators the player picked into the squad of the player.

    The client tells a slot of the own lineup of the player from the other
    pieces by its type and reads the operator the player picked for it out
    of the squad, so the picks of the player have to be written into the
    squad and not only into the store of the save.
    """
    squad = squad_of(player_data)
    if not squad:
        return False
    changed = False
    for slot_id, deploy in _items(diy_pool(player_data)):
        if not isinstance(deploy, dict):
            continue
        if slot_id not in squad:
            continue
        slot = squad[slot_id]
        for key, value in (
            ("charId", str(_read(deploy, "diyChar", "") or "")),
            ("currentEquip", str(_read(deploy, "currentEquip", "") or "")),
            ("diyBackupChessId", str(_read(deploy, "origChessId", "") or "")),
            ("skillIndex", int(_read(deploy, "skillIndex", 0) or 0)),
        ):
            if _read(slot, key, None) != value:
                slot[key] = value
                changed = True
    return changed


def set_diy_pool(player_data, pool):
    """Hold the slots of the own lineup the player filled.

    The client sends only the slot it changed, so the slots the player
    filled before are kept.
    """
    stored = dict(diy_pool(player_data))
    for slot_id, deploy in _items(pool):
        stored[slot_id] = deploy
    set_pool(player_data, DIY_POOL_KEY, stored)
    apply_diy_pool(player_data)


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
    if removed:
        # The squad of the player holds the picks of the player, so it is
        # written again after a piece was taken out.
        apply_diy_pool(player_data)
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
