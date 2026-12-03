from ..const.filepath import CRISIS_V2_DATA_DIRPATH, CRISIS_V2_TABLE, VERSION_JSON
from .const_json_loader import const_json_loader
from .opening_quest import has_cleared_opening_stage


LOCAL_CATALOG_START = 0
LOCAL_CATALOG_REWARD_END = 2_147_483_647


def opening_crisis_catalog(season_id):
    season_info = const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]
    if not season_id or season_id not in season_info:
        return None
    path = f"{CRISIS_V2_DATA_DIRPATH}{season_id}.json"
    if path in const_json_loader:
        return const_json_loader[path]
    return None


def opening_crisis_map_progress(player_data, catalog, map_id):
    season = player_data["crisisV2"]["seasons"][catalog["seasonId"]]
    if catalog["mapStageDataMap"][map_id]["stageType"] == "PERMANENT":
        return season["permanent"]
    return season["temporary"][map_id]


def opening_crisis_open_rotations(catalog):
    return tuple(
        map_id
        for map_id, stage in catalog["mapStageDataMap"]
        if stage["stageType"] == "TEMPORARY"
    )


def project_opening_crisis_catalog(catalog, timestamp):
    info = catalog.copy()
    rotations = opening_crisis_open_rotations(catalog)
    # Express the always-open local rotation with a valid wire window.
    reward_end = max(LOCAL_CATALOG_REWARD_END, timestamp + 86400)
    for map_id in rotations:
        stage = info["mapStageDataMap"][map_id]
        stage["startTime"] = LOCAL_CATALOG_START
        stage["rewardEndTime"] = reward_end
    for detail in info["mapDetailDataMap"].values():
        for unlock in detail["dailyRuneUnlcokDataMap"].values():
            if unlock["mapAttachOn"] in rotations:
                unlock["startTs"] = LOCAL_CATALOG_START
    return info


def _fill_missing(data, defaults):
    for key, value in defaults.items():
        if key not in data:
            data[key] = value


def _initialize_season(season, catalog):
    _fill_missing(season, {"permanent": {}, "temporary": {}, "social": {}})
    _fill_missing(season["social"], {"assistCnt": 0, "maxPnt": -1, "chars": []})
    _fill_missing(
        season["permanent"],
        {
            "state": 0,
            "scoreTotal": [0] * 6,
            "scoreSingle": [0] * 6,
            "comment": [],
            "rune": {},
            "exRunes": {},
            "runePack": {},
            "challenge": {},
            "reward": {},
        },
    )
    temporary = season["temporary"]
    for map_id in opening_crisis_open_rotations(catalog):
        if map_id not in temporary:
            temporary[map_id] = {}
        _fill_missing(
            temporary[map_id],
            {"state": 0, "scoreTotal": [0] * 6, "rune": {}, "challenge": {}},
        )


def refresh_opening_crisis(player_data):
    if not player_data.is_opening:
        return None

    table = const_json_loader[CRISIS_V2_TABLE]
    version = const_json_loader[VERSION_JSON]
    selected = version["crisis_v2_season"] if "crisis_v2_season" in version else None
    unlock_stage = table["constData"]["stageId"]
    catalog = (
        opening_crisis_catalog(selected)
        if has_cleared_opening_stage(player_data, unlock_stage)
        else None
    )
    if catalog is None:
        if "crisisV2" in player_data:
            crisis = player_data["crisisV2"]
            if "current" in crisis and crisis["current"]:
                crisis["current"] = ""
        return None

    if "crisisV2" not in player_data:
        player_data["crisisV2"] = {}
    crisis = player_data["crisisV2"]
    _fill_missing(crisis, {"seasons": {}, "shop": {}, "newRecordTs": 0, "nst": 0})
    _fill_missing(crisis["shop"], {"coin": 0, "info": [], "progressInfo": {}})

    if "current" not in crisis or crisis["current"] != selected:
        crisis["current"] = selected
    seasons = crisis["seasons"]
    if selected not in seasons:
        seasons[selected] = {}
    _initialize_season(seasons[selected], catalog)
    return catalog
