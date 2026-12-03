import json
from hashlib import md5
from io import BytesIO
from struct import pack, pack_into
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from ..const.filepath import CRISIS_V2_TABLE, VERSION_JSON
from . import gacha_bundle, gacha_history, gacha_linkage_asset, gacha_schedule, stock_base
from . import opening_crisis_entry_hub as entry_hub
from .const_json_loader import const_json_loader
from .helper import get_asset_filename
from .opening_crisis import LOCAL_CATALOG_REWARD_END, LOCAL_CATALOG_START
from .resource_runtime_state import active_resources
from .runtime_assets import generated_path, source_path, version_key
from .stock_base import StockError


SEASON = "crisis_v2_season_5_1"
ARCHIVE_VERSION = "26-06-23-12-12-11_556baa"
GACHA_VERSION_MARKER = "f"
SEASON_DIR = f"crisisv2seasons/[uc]{SEASON}"
SEASON_BUNDLE = SEASON_DIR + ".ab"
THEME_BUNDLE = f"spritepack/ui_zone_home_theme_{SEASON}.ab"
SCRIPTS = (
    (-9056857990360666414, "CrisisV2SeasonAtlasResHolder", "3db7f91ef10e7fac6a9a663a22e4773c"),
    (1982648692164491783, "CrisisV2EntrySeasonResHolder", "c334a02c44035ae2a8c2fcc1f66d2912"),
)

# Original CN Android entries and addresses from the #5 release index.
ART_ENTRIES = {
    SEASON_BUNDLE: (
        "2acbf5cc2e964ff868a5662d3cd2f4fc", "b2ae1d978871e2cf1f4cb0ae16646504", 462421, 495890,
    ),
    THEME_BUNDLE: (
        "f24c25676a0cf1df127e578cc94ea96e", "1eaf169c0b75f1f07ac7f5e9f4f9e857", 421833, 452411,
    ),
}
SEASON_ASSETS = (
    "entry_res_holder.prefab", "season_atlas_res_holder.prefab",
    f"atlas/{SEASON}_atlas#0.png", f"atlas/{SEASON}_atlas#0a.png",
    f"atlas/{SEASON}_atlas#1.png", f"atlas/{SEASON}_atlas#1a.png", f"atlas/{SEASON}_atlas.asset",
    "entry/img_daily.png", "entry/img_home.png", "entry/img_home_multi.png",
)


def asset_path(res_version, filename):
    return generated_path(res_version, filename)


def stock_version():
    return gacha_schedule.base_version()


def version_prefix():
    return stock_version().rsplit("-", 1)[0] + "-"


def local_version():
    key = version_key("crisis")
    return version_prefix() + "c" + key if key else version_prefix() + "c0000003"


def table_entry():
    return stock_base.stock_index().locate("crisis")


def season_window():
    season = const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]
    if SEASON not in season:
        raise StockError(f"危机合约数据表中没有赛季 {SEASON}。")
    return season[SEASON]["startTs"], season[SEASON]["endTs"]


def locate_window(data):
    window = pack("<qq", *season_window())
    positions = []
    position = data.find(window)
    while position >= 0:
        positions.append(position)
        position = data.find(window, position + 1)
    return stock_base.only(positions, "危机合约赛季档期")


def read_season_table(path=None):
    name = table_entry()
    return gacha_bundle.read_bundle(
        stock_base.read_member_checked(path if path is not None else stock_base.local_path(name), name)
    )


def archive_path(name, roots=None):
    return source_path(ARCHIVE_VERSION, get_asset_filename(name), roots)


def check_archive(name):
    """The archive art file is local and equals its recorded size and md5, as `publish_manifest` requires."""
    path = archive_path(name)
    version_hash, md5_hash, size, raw_size = ART_ENTRIES[name]
    try:
        if path.stat().st_size != size:
            raise ValueError("size")
        read_bundle(path, dict(name=name, md5=md5_hash, abSize=raw_size))
    except FileNotFoundError as error:
        raise StockError(f"缺少危机合约赛季资源 {path.name}。") from error
    except (OSError, BadZipFile, KeyError, ValueError) as error:
        raise StockError(f"危机合约赛季资源与记录不符：{path.name}。") from error


def check(roots=None):
    """Read-only: every input of the entry overlay is local, located and checked; a failure names its file."""
    index = stock_base.stock_index()
    names = (index.name, gacha_linkage_asset.entry_name(), table_entry(), entry_hub.entry_name())
    for path in (
        *(archive_path(name, roots) for name in ART_ENTRIES),
        *(source_path(stock_version(), get_asset_filename(name), roots) for name in names),
    ):
        if not path.is_file():
            raise StockError(f"缺少危机合约入口所需的资源 {path.name}。")
    gacha_linkage_asset.check(SCRIPTS)
    entry_hub.check()
    table = stock_base.local_path(table_entry())
    stock_base.memoized("crisis-table", [table], lambda: locate_window(read_season_table(table)[2]))
    stock_base.memoized(
        "crisis-art", [archive_path(name) for name in ART_ENTRIES], lambda: [check_archive(name) for name in ART_ENTRIES],
    )


def stock_overlay_available(roots=None):
    if not gacha_schedule.stock_schedule_supported() or not active_season():
        return False
    try:
        check(roots)
    except StockError as error:
        stock_base.log_off("crisis-entry", str(error))
        return False
    return True


def active_resource_version(res_version):
    if not supported() or not stock_overlay_available():
        return res_version
    if res_version == stock_version():
        return local_version()
    return version_prefix() + GACHA_VERSION_MARKER + res_version[-7:]


def active_season():
    if active := active_resources():
        return active.settings["activeCrisisSeason"] == SEASON
    version = const_json_loader[VERSION_JSON]
    return (
        "crisis_v2_season" in version
        and version["crisis_v2_season"] == SEASON
    )


def supported():
    return gacha_schedule.schedule_supported() and active_season()


def source_version(res_version):
    if not supported():
        return None
    if res_version == local_version():
        return stock_version()
    if res_version.startswith(version_prefix() + GACHA_VERSION_MARKER) and len(res_version) == len(stock_version()):
        return version_prefix() + "b" + res_version[-7:]
    return None


def archive_asset(filename):
    if any(filename == get_asset_filename(name) for name in ART_ENTRIES):
        return source_path(ARCHIVE_VERSION, filename)
    return None


def resource_addresses(directory, entries):
    for entry in entries:
        stem = entry.rsplit(".", 1)[0]
        yield f"{directory}/{stem}", stem.rsplit("/", 1)[-1], f"dyn/{directory}/{entry}"


def extend_crisis_index(index):
    reader = gacha_history
    data = index[reader.PAYLOAD_OFFSET:]
    raw_count, bundles, assets = reader.read_index(data)
    scripts = next(
        number for number, bundle in enumerate(bundles)
        if reader.string(data, reader.field(data, bundle, 0)) == gacha_linkage_asset.entry_name()
    )
    additions = [
        (SEASON_BUNDLE, tuple(resource_addresses(SEASON_DIR, SEASON_ASSETS)), 0, [scripts], []),
        (THEME_BUNDLE, tuple(resource_addresses("arts/ui/stage/hometheme", (SEASON + ".png",))), 0, [], []),
    ]
    return reader.extend_index(index, raw_count, bundles, assets, additions)


def read_bundle(path, entry):
    with ZipFile(path) as archive:
        data = archive.read(entry["name"])
    digest = entry["md5"]
    if len(data) != entry["abSize"] or (len(digest) == 32 and md5(data).hexdigest() != digest):
        raise ValueError(f"Resource bundle does not match its manifest: {entry['name']}")
    return data


def build_season_table():
    header, directory, data = read_season_table()
    # Keep the client DB's active window consistent with the local server season.
    pack_into("<qq", data, locate_window(data), LOCAL_CATALOG_START, LOCAL_CATALOG_REWARD_END)
    return gacha_bundle.pack_asset(table_entry(), header, directory, data)


def replace_asset_entry(entry, asset):
    with ZipFile(BytesIO(asset)) as archive:
        bundle = archive.read(entry["name"])
    digest = md5(bundle).hexdigest()
    entry.update(hash=digest, md5=digest, totalSize=len(asset), abSize=len(bundle))


def publish_manifest(res_version, manifest, index_path, scripts_path):
    entries = {entry["name"]: entry for entry in manifest["abInfos"]}
    index_entry = entries[manifest["manifestName"]]
    scripts_entry = entries[gacha_linkage_asset.entry_name()]
    index = extend_crisis_index(read_bundle(index_path, index_entry))
    scripts = gacha_linkage_asset.build_script_archive(
        read_bundle(scripts_path, scripts_entry), SCRIPTS, "Torappu.UI.CrisisV2",
    )
    season_table = build_season_table()
    hub_filename = get_asset_filename(entry_hub.entry_name())
    hub = entry_hub.build_asset(
        source_path(stock_version(), hub_filename), SEASON, f"{SEASON_DIR}/entry/img_home",
    )
    replace_asset_entry(entries[table_entry()], season_table)
    hub_entry = entries[entry_hub.entry_name()]
    replace_asset_entry(hub_entry, hub)
    # The client can download the modified hub separately from the stock lpack_init5.
    del hub_entry["pid"]
    next_cid = max(row["cid"] for row in manifest["abInfos"] + (manifest.get("packInfos") or [])) + 1
    for cid, (name, (version_hash, md5_hash, size, raw_size)) in enumerate(ART_ENTRIES.items(), next_cid):
        entry = dict(name=name, hash=version_hash, md5=md5_hash, totalSize=size, abSize=raw_size, cid=cid)
        path = archive_asset(get_asset_filename(name))
        if path.stat().st_size != size:
            raise ValueError(f"Resource archive size does not match its manifest: {name}")
        read_bundle(path, entry)
        manifest["abInfos"].append(entry)

    digest = md5(index).hexdigest()
    name = digest + ".idx"
    index_archive = BytesIO()
    with ZipFile(index_archive, "w", ZIP_DEFLATED, compresslevel=3) as archive:
        archive.writestr(name, index)
    index_entry.update(
        name=name, hash=res_version, md5=digest, totalSize=index_archive.tell(), abSize=len(index),
    )
    scripts_entry.update(gacha_linkage_asset.script_archive_entry(scripts))
    manifest.update(versionId=res_version, manifestName=name)
    gacha_schedule.write_atomic(asset_path(res_version, get_asset_filename(name)), index_archive.getvalue())
    gacha_schedule.write_atomic(asset_path(res_version, get_asset_filename(gacha_linkage_asset.entry_name())), scripts)
    gacha_schedule.write_atomic(asset_path(res_version, get_asset_filename(table_entry())), season_table)
    gacha_schedule.write_atomic(asset_path(res_version, hub_filename), hub)
    gacha_schedule.write_atomic(asset_path(res_version, "hot_update_list.json"), json.dumps(manifest).encode())
    return manifest
