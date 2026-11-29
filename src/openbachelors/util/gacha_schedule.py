import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from ..const.filepath import CHARACTER_TABLE, CONFIG_JSON, GACHA_DATA, GACHA_TABLE, RES_EXCEL_DIRPATH, VERSION_JSON
from ..const.region import GAME_REGION, GameRegion
from .const_json_loader import const_json_loader
from .faketime import faketime
from .runtime_assets import active_version, version_key


SCHEDULE_PATH = Path("admin_data/gacha_schedule.json")
HISTORY_CATALOG = "data/gacha_history_catalog.json"
SHOP_CLIENT_TABLE = RES_EXCEL_DIRPATH + "shop_client_table.json"
BASE_VERSION = "26-11-13-06-37-23-89286612"
CLIENT_VERSION = "2.7.91"
OPEN_WINDOW = (1546300800, 2145916799)
CLOSED_WINDOW = (2145916798, 2145916799)
_effective_schedule = None
_preparing_schedule = ContextVar("preparing_gacha_schedule", default=None)

# The later reruns carry the same limited operators.
RETIRED_POOLS = {"LINKAGE_17_0_1", "LINKAGE_36_0_1"}
LINKAGE_NATIVE_UI_POOLS = {"LINKAGE_65_0_1", "LINKAGE_74_0_1", "LINKAGE_74_0_3", "LINKAGE_77_0_1"}

# Date and summary locations in this resource revision's serialized GachaDB.
POOL_FIELDS = {
    "LIMITED_79_0_1": (128588, 128612, 210788, 210804, 128816),
    "DOUBLE_79_0_5": (137532, 137556, 210484, 210500, 137608),
    "NORM_79_0_4": (137708, 137732, 210564, 210580, 137760),
    "DOUBLE_79_0_2": (138412, 138436, 210708, 210724, 138488),
    "DOUBLE_78_0_2": (138588, 138612, 210868, 210884, 138664),
}


def history_catalog():
    if HISTORY_CATALOG in const_json_loader:
        return const_json_loader[HISTORY_CATALOG].copy()
    return {}


def pool_fields(pool_id):
    if pool_id in POOL_FIELDS:
        return POOL_FIELDS[pool_id]
    catalog = history_catalog()
    return catalog[pool_id]["fields"] if pool_id in catalog else None


def stock_schedule_supported():
    config = const_json_loader[CONFIG_JSON]
    version = const_json_loader[VERSION_JSON]["version"]
    return (
        GAME_REGION == GameRegion.GAME_REGION_CN
        and "opening_mode" in config
        and config["opening_mode"]
        and not config["mod"]
        and version["clientVersion"] == CLIENT_VERSION
        and version["resVersion"] == BASE_VERSION
    )


def schedule_supported():
    return stock_schedule_supported() and active_version() in (None, BASE_VERSION)


def load_configured_schedule():
    try:
        return json.loads(SCHEDULE_PATH.read_bytes())
    except FileNotFoundError:
        return {}


def load_schedule():
    preparing = _preparing_schedule.get()
    if preparing is not None:
        return preparing.copy()
    if _effective_schedule is not None:
        return _effective_schedule.copy()
    return load_configured_schedule()


def load_schedule_for_settlement():
    schedule = load_schedule()
    if _effective_schedule is not None:
        # A deferred publication must not convert contracts that the saved schedule would keep active.
        desired = without_retired_pools(load_configured_schedule())
        schedule.update(
            (pool_id, "open") for pool_id, mode in desired.items()
            if mode == "open" and pool_fields(pool_id) is not None
        )
    return schedule


def set_effective_schedule(schedule):
    global _effective_schedule
    _effective_schedule = schedule.copy() if schedule is not None else None


@contextmanager
def preparing_schedule(schedule):
    token = _preparing_schedule.set(schedule)
    try:
        yield
    finally:
        _preparing_schedule.reset(token)


def without_retired_pools(schedule):
    return {pool_id: mode for pool_id, mode in schedule.items() if pool_id not in RETIRED_POOLS}


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as f:
            temporary = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def needs_linkage_script_asset(schedule):
    return any(schedule.get(pool_id) == "open" for pool_id in LINKAGE_NATIVE_UI_POOLS)


def contract_shop_window(shop, mode):
    if mode == "open":
        return OPEN_WINDOW
    return shop["startTime"], shop["endTime"]


def open_contract_shop_windows(schedule):
    supported = POOL_FIELDS.keys() | history_catalog().keys()
    return {
        pool_id: contract_shop_window(shop, "open")
        for _, shop in const_json_loader[SHOP_CLIENT_TABLE]["ls"]
        if (pool_id := shop["gachaPoolId"]) in supported and schedule.get(pool_id) == "open"
    }


def resource_versions(schedule):
    if not schedule:
        return (BASE_VERSION,)
    serialized = json.dumps(schedule, sort_keys=True)
    if namespace := version_key("gacha"):
        serialized += ":" + namespace
    generations = [1]
    if needs_linkage_script_asset(schedule):
        generations.append(2)
    if open_contract_shop_windows(schedule):
        generations.append(3)
    prefix = BASE_VERSION.rsplit("-", 1)[0]
    return tuple(
        f"{prefix}-b" + sha256(f"gacha-{generation}:{serialized}".encode()).hexdigest()[:7]
        for generation in reversed(generations)
    )


def resource_version(schedule, *, previous=False):
    versions = resource_versions(schedule)
    return versions[-1] if previous else versions[0]


def schedule_pools():
    supported = POOL_FIELDS.keys() | history_catalog().keys()
    return {
        row["gachaPoolId"]: row
        for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"]
        if row["gachaPoolId"] in supported
    }


def pool_window(pool, mode):
    if mode == "open":
        return OPEN_WINDOW
    if mode == "closed":
        return CLOSED_WINDOW
    return pool["openTime"], pool["endTime"]


def pool_is_live(pool, mode=None):
    pool_id = pool["gachaPoolId"]
    if mode is None and (pool_id in RETIRED_POOLS or pool_fields(pool_id) is not None) and schedule_supported():
        mode = load_schedule().get(pool_id)
    if pool_id in RETIRED_POOLS and mode != "open":
        return False
    opens, closes = pool_window(pool, mode)
    return opens <= int(faketime()) <= closes


def list_schedule_pools(schedule, overrides):
    if not schedule_supported():
        return []
    table = const_json_loader[GACHA_TABLE]["gachaPoolClient"]
    limited_ids = {
        pool["limitParam"]["limitedCharId"] for _, pool in table if pool["limitParam"]
    }
    gacha_data = const_json_loader[GACHA_DATA]
    limited_data = gacha_data["limit_info"]
    featured = gacha_data["up_char_info"]
    for _, pool in table:
        pool_id = pool["gachaPoolId"]
        if pool["gachaRuleType"] == "LINKAGE" and pool_id in featured:
            for _, rate in featured[pool_id]:
                limited_ids.update(char_id for _, char_id in rate["char_id_lst"])
    characters = const_json_loader[CHARACTER_TABLE]
    rows = []
    effective = schedule if _effective_schedule is None else _effective_schedule
    for pool_id, pool in schedule_pools().items():
        limited = {pool["limitParam"]["limitedCharId"]} if pool["limitParam"] else set()
        if pool_id in limited_data:
            for _, rate in limited_data[pool_id]["weight_up_char_info"]:
                limited.update(char_id for _, char_id in rate["char_id_lst"])
        if pool["gachaRuleType"] == "LINKAGE" and pool_id in featured:
            for _, rate in featured[pool_id]:
                limited.update(char_id for _, char_id in rate["char_id_lst"])
        limited.update(row["id"] for row in overrides.get(pool_id, ()) if row["id"] in limited_ids)
        display_name = pool["gachaPoolName"]
        if pool["gachaRuleType"] == "DOUBLE":
            stars = featured[pool_id]["TIER_6"]["char_id_lst"]
            display_name = "标准选调 · " + " / ".join(characters[char_id]["name"] for _, char_id in stars)
        elif pool_id == "NORM_79_0_4":
            display_name = "联合行动"
        mode = schedule.get(pool_id, "default")
        rows.append({
            "id": pool_id,
            "name": display_name,
            "limited": sorted(characters[char_id]["name"] for char_id in limited),
            "active": pool_is_live(pool, effective.get(pool_id, "default")),
            "mode": mode,
            "originalStart": pool["openTime"],
            "originalEnd": pool["endTime"],
        })
    return rows
