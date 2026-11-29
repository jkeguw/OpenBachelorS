import json
from hashlib import md5
from io import BytesIO
from struct import pack_into, unpack_from
from zipfile import ZIP_DEFLATED, ZipFile

from ..const.filepath import VERSION_JSON
from . import gacha_bundle, gacha_history, gacha_linkage_asset, gacha_schedule
from . import opening_crisis_entry_hub as entry_hub
from .const_json_loader import const_json_loader
from .helper import get_asset_filename
from .opening_crisis import LOCAL_CATALOG_REWARD_END, LOCAL_CATALOG_START
from .runtime_assets import generated_path, source_path, version_key


SEASON = "crisis_v2_season_5_1"
ARCHIVE_VERSION = "26-06-23-12-12-11_556baa"
STOCK_VERSION = gacha_schedule.BASE_VERSION
VERSION_PREFIX = STOCK_VERSION.rsplit("-", 1)[0] + "-"
LOCAL_VERSION = VERSION_PREFIX + "c0000003"
GACHA_VERSION_MARKER = "f"
SEASON_DIR = f"crisisv2seasons/[uc]{SEASON}"
SEASON_BUNDLE = SEASON_DIR + ".ab"
THEME_BUNDLE = f"spritepack/ui_zone_home_theme_{SEASON}.ab"
TABLE_BUNDLE = "anon/b53f526952ea7529e2f0ea82e6d06e20.bin"
TABLE_SHA256 = "57ebcc4ea60662ddceb846a0ecc40c3a16cc816e95ea014c1050ed4f90117548"
TABLE_WINDOW_OFFSET = 4568
OFFICIAL_WINDOW = (1782460800, 1783627199)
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


def local_version():
    key = version_key("crisis")
    return VERSION_PREFIX + "c" + key if key else LOCAL_VERSION


def stock_overlay_available(roots=None):
    if not gacha_schedule.stock_schedule_supported() or not active_season():
        return False
    files = [source_path(ARCHIVE_VERSION, get_asset_filename(name), roots) for name in ART_ENTRIES]
    files.extend(source_path(STOCK_VERSION, filename, roots) for filename in (
        get_asset_filename(gacha_history.BASE_INDEX), gacha_linkage_asset.ASSET_NAME,
        get_asset_filename(TABLE_BUNDLE), get_asset_filename(entry_hub.ENTRY_NAME),
    ))
    return all(path.is_file() for path in files)


def active_resource_version(res_version):
    if not supported() or not stock_overlay_available():
        return res_version
    if res_version == STOCK_VERSION:
        return local_version()
    return VERSION_PREFIX + GACHA_VERSION_MARKER + res_version[-7:]


def active_season():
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
        return STOCK_VERSION
    if res_version.startswith(VERSION_PREFIX + GACHA_VERSION_MARKER) and len(res_version) == len(STOCK_VERSION):
        return VERSION_PREFIX + "b" + res_version[-7:]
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
        if reader.string(data, reader.field(data, bundle, 0)) == gacha_linkage_asset.ENTRY_NAME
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
    filename = get_asset_filename(TABLE_BUNDLE)
    bundle = gacha_history.read_member(source_path(STOCK_VERSION, filename), TABLE_BUNDLE, TABLE_SHA256)
    header, directory, data = gacha_bundle.read_bundle(bundle)
    # Keep the client DB's active window consistent with the local server season.
    if unpack_from("<qq", data, TABLE_WINDOW_OFFSET) != OFFICIAL_WINDOW:
        raise ValueError("危机合约 #5 的客户端档期与预期不符。")
    pack_into("<qq", data, TABLE_WINDOW_OFFSET, LOCAL_CATALOG_START, LOCAL_CATALOG_REWARD_END)
    return gacha_bundle.pack_asset(TABLE_BUNDLE, header, directory, data)


def replace_asset_entry(entry, asset):
    with ZipFile(BytesIO(asset)) as archive:
        bundle = archive.read(entry["name"])
    digest = md5(bundle).hexdigest()
    entry.update(hash=digest, md5=digest, totalSize=len(asset), abSize=len(bundle))


def publish_manifest(res_version, manifest, index_path, scripts_path):
    entries = {entry["name"]: entry for entry in manifest["abInfos"]}
    index_entry = entries[manifest["manifestName"]]
    scripts_entry = entries[gacha_linkage_asset.ENTRY_NAME]
    index = extend_crisis_index(read_bundle(index_path, index_entry))
    scripts = gacha_linkage_asset.build_script_archive(
        read_bundle(scripts_path, scripts_entry), SCRIPTS, "Torappu.UI.CrisisV2",
    )
    season_table = build_season_table()
    hub_filename = get_asset_filename(entry_hub.ENTRY_NAME)
    hub = entry_hub.build_asset(
        source_path(STOCK_VERSION, hub_filename), SEASON, f"{SEASON_DIR}/entry/img_home",
    )
    replace_asset_entry(entries[TABLE_BUNDLE], season_table)
    hub_entry = entries[entry_hub.ENTRY_NAME]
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
    gacha_schedule.write_atomic(asset_path(res_version, gacha_linkage_asset.ASSET_NAME), scripts)
    gacha_schedule.write_atomic(asset_path(res_version, get_asset_filename(TABLE_BUNDLE)), season_table)
    gacha_schedule.write_atomic(asset_path(res_version, hub_filename), hub)
    gacha_schedule.write_atomic(asset_path(res_version, "hot_update_list.json"), json.dumps(manifest).encode())
    return manifest
