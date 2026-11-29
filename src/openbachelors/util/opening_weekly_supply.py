import json
from pathlib import Path
from struct import pack_into, unpack_from
from zipfile import BadZipFile

from . import gacha_bundle, gacha_history, gacha_schedule
from .helper import get_asset_filename
from .runtime_assets import active_roots, generated_path, source_path as stock_path, version_key


SETTINGS_PATH = Path("admin_data/weekly_supply.json")
STOCK_VERSION = gacha_schedule.BASE_VERSION
VERSION_PREFIX = STOCK_VERSION.rsplit("-", 1)[0] + "-"
LOCAL_STOCK_VERSION = VERSION_PREFIX + "a0000000"
ENTRY_NAME = "anon/e1e261f5e953e2feabf05954ab6e3ee3.bin"
ASSET_NAME = get_asset_filename(ENTRY_NAME)
STOCK_BUNDLE_SHA256 = "fac6acd4f8eea0c2888e775f133e21c919e9da3430d8a390c0ad4ec8d485549c"
FORCE_OPEN_ROW = 4_919_912
OFFICIAL_WINDOW = (1_790_668_800, 1_792_439_999)
OPEN_WINDOW = gacha_schedule.OPEN_WINDOW
WEEKLY_ZONES = tuple(f"weekly_{index}" for index in range(1, 10))


def configured():
    try:
        return json.loads(SETTINGS_PATH.read_bytes())["enabled"] is True
    except FileNotFoundError:
        return False


def source_path():
    return stock_path(STOCK_VERSION, ASSET_NAME)


def local_stock_version():
    key = version_key("weekly")
    return VERSION_PREFIX + "a" + key if key else LOCAL_STOCK_VERSION


def asset_path():
    return generated_path(local_stock_version(), ASSET_NAME)


def unavailable_reason():
    if not gacha_schedule.schedule_supported():
        return "资源关全周开放需要开荒模式和国服 Android 2.7.91 的受支持资源版本。"
    if not source_path().is_file() or not stock_path(STOCK_VERSION, "hot_update_list.json").is_file():
        return "缺少原版关卡表或热更新清单，请安装带完整资源的启动器。"
    return None


def enabled():
    return configured() and unavailable_reason() is None and asset_path().is_file()


def zone_is_open(zone_id, timestamp):
    start, end = OPEN_WINDOW
    return zone_id in WEEKLY_ZONES and start <= timestamp <= end and enabled()


def prepare_asset():
    if reason := unavailable_reason():
        raise ValueError(reason)
    manifest = gacha_bundle.load_stock_manifest(stock_path(STOCK_VERSION, "hot_update_list.json"))
    if not any(row["name"] == ENTRY_NAME for row in manifest["abInfos"]):
        raise ValueError("原始热更新清单缺少关卡表。")
    if active_roots().generated is None or not asset_path().is_file():
        gacha_schedule.write_atomic(asset_path(), build_asset(source_path()))


def save_settings(value):
    if value:
        prepare_asset()
    gacha_schedule.write_atomic(SETTINGS_PATH, json.dumps({"enabled": value}).encode())


def build_asset(source):
    try:
        original = gacha_history.read_member(source, ENTRY_NAME, STOCK_BUNDLE_SHA256)
    except (BadZipFile, ValueError) as error:
        raise ValueError("原版关卡表与国服 Android 2.7.91 资源不符。") from error
    header, directory, data = gacha_bundle.read_bundle(original)
    fields = [gacha_history.field(data, FORCE_OPEN_ROW, slot) for slot in range(4)]
    id_field, start_field, end_field, list_field = fields
    zones = tuple(
        gacha_history.string(data, item)
        for item in gacha_history.vector_slots(data, list_field)
    )
    if (
        gacha_history.string(data, id_field) != "27"
        or zones != WEEKLY_ZONES
        or unpack_from("<qq", data, start_field) != OFFICIAL_WINDOW
        or end_field != start_field + 8
    ):
        raise ValueError("原版关卡表的资源关全开记录与预期不符。")
    pack_into("<qq", data, start_field, *OPEN_WINDOW)
    return gacha_bundle.pack_asset(ENTRY_NAME, header, directory, data)


def active_resource_version(res_version):
    if not enabled():
        return res_version
    if res_version == STOCK_VERSION:
        return local_stock_version()
    suffix = res_version.removeprefix(VERSION_PREFIX)
    # The outer marker preserves whether the source contains CC and/or a gacha schedule.
    marker = {"b": "d", "c": "a", "f": "e"}[suffix[0]]
    return VERSION_PREFIX + marker + suffix[1:]


def source_version(res_version):
    if res_version == local_stock_version():
        return STOCK_VERSION
    suffix = res_version.removeprefix(VERSION_PREFIX)
    if suffix != res_version and len(suffix) == 8:
        marker = {"a": "c", "d": "b", "e": "f"}.get(suffix[0])
        if marker is not None:
            return VERSION_PREFIX + marker + suffix[1:]
    return None
