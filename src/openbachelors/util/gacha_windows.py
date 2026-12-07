"""Publish the local gacha schedule to the PC client.

The PC client keeps its own copy of the gacha data bundle under a different
name than the mobile one, so the patched bundle has to be built from the PC
copy and announced with the PC manifest.  Both platforms share the short
asset hash of the bundle, which is how the PC copy is found.
"""
import json
from hashlib import md5
from io import BytesIO
from struct import pack_into
from zipfile import ZipFile

from ..const.filepath import VERSION_WINDOWS_JSON
from .const_json_loader import const_json_loader
from . import gacha_bundle, gacha_schedule, stock_base
from .helper import get_asset_filename
from .runtime_assets import generated_path


def base_version():
    """The stock resource version of the PC client."""
    return const_json_loader[VERSION_WINDOWS_JSON]["version"]["resVersion"]


def published_version(schedule):
    """Version id of the PC publication; it follows the schedule."""
    digest = md5(json.dumps(schedule, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return f"{base_version().rsplit('-', 1)[0]}-b{digest[:7]}"


def entry_name(manifest):
    """Name of the PC copy of the gacha data bundle in the PC manifest."""
    digest = stock_base.manifest_entry(gacha_bundle.entry_name()).get("hash")
    for entry in manifest.get("abInfos") or []:
        if entry.get("hash") == digest:
            return entry["name"]
    return None


def asset_filename(manifest):
    """Download name of the PC copy of the gacha data bundle."""
    name = entry_name(manifest)
    return None if name is None else get_asset_filename(name)


def build_asset(source, name, schedule):
    """Patch the PC copy of the gacha data with the local pool schedule."""
    with ZipFile(BytesIO(source)) as archive:
        bundle = archive.read(name)
    header, directory, payload = gacha_bundle.read_bundle(bundle)
    database = (header, directory, payload, stock_base.references(bytes(payload)))
    data = bytearray(payload)
    pools = gacha_schedule.schedule_pools()
    for pool_id, mode in schedule.items():
        pool = pools[pool_id]
        start, end, carousel_start, carousel_end, summary = gacha_bundle.locate_pool(
            database, pool_id, mode,
        )
        opens, closes = gacha_schedule.pool_window(pool, mode)
        for offset, new in ((start, opens), (end, closes), (carousel_start, opens), (carousel_end, closes)):
            if offset is not None:
                pack_into("<q", data, offset, new)
        if mode == "open":
            label = gacha_bundle.OPEN_LABEL.encode().ljust(len(pool["gachaPoolSummary"].encode()))
            data[summary:summary + len(label)] = label
    return gacha_bundle.pack_bundle(header, directory, data)


def publish(manifest_bytes, source, schedule):
    """Build the PC manifest and the patched bundle of the local schedule."""
    manifest = json.loads(manifest_bytes)
    name = entry_name(manifest)
    if name is None:
        raise ValueError("PC 热更新清单里找不到卡池数据资源。")
    member = build_asset(source, name, schedule)
    asset = gacha_bundle.pack_archive(name, member)
    digest = md5(member).hexdigest()
    for entry in manifest["abInfos"]:
        if entry["name"] == name:
            entry.update(hash=digest, md5=digest, totalSize=len(asset), abSize=len(member))
    return manifest, asset


def manifest_path(version):
    return generated_path(version, "windows_hot_update_list.json")


def asset_path(version, filename):
    return generated_path(version, filename)
