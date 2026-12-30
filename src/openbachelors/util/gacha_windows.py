"""Publish the local gacha schedule to the PC client.

The PC client keeps its own copy of the gacha data bundle under a different
name than the mobile one, so the patched bundle has to be built from the PC
copy and announced with the PC manifest.  Both platforms share the short
asset hash of the bundle, which is how the PC copy is found.

The schedule is checked against the PC assets on their own: a server that
only keeps the PC resources still publishes the local schedule, and the
pools the PC client cannot draw are left out of it.
"""
from hashlib import md5
from io import BytesIO
import json
from struct import pack_into
from zipfile import ZipFile

from ..const.filepath import GACHA_TABLE, VERSION_WINDOWS_JSON
from ..gacha import professions as gacha_professions, schedule as gacha_schedule
from ..resource import gacha_bundle, stock_base
from ..resource.runtime_assets import generated_path
from .const_json_loader import const_json_loader
from .helper import get_asset_filename


def base_version():
    """The stock resource version of the PC client."""
    return const_json_loader[VERSION_WINDOWS_JSON]["version"]["resVersion"]


def publication_version(schedule, banners, extra=()):
    """Version id of the PC publication; it follows the inputs of the publication.

    The id has to stay the same while the published files stay the same, so the
    client does not download them again on every launch.
    """
    digest = md5()
    digest.update(base_version().encode())
    digest.update(json.dumps(schedule, sort_keys=True).encode())
    digest.update(json.dumps(sorted(banners)).encode())
    for part in extra:
        digest.update(part.encode() if isinstance(part, str) else part)
    return f"{base_version().rsplit('-', 1)[0]}-b{digest.hexdigest()[:7]}"


def publication_ready(version):
    """Whether the publication of this version is already on disk."""
    if not manifest_path(version).is_file():
        return False
    try:
        names = json.loads(asset_path(version, "files.json").read_bytes())
    except (FileNotFoundError, ValueError):
        return False
    return all(asset_path(version, name).is_file() for name in names)


def entry_name_by_hash(manifest, source_name):
    """Name of the PC copy of a bundle in the PC manifest, found by its hash.

    The PC client keeps its own copy of a bundle under a different name than the
    mobile one, but both copies share the short asset hash of the bundle.
    """
    digest = stock_base.manifest_entry(source_name).get("hash")
    found = [
        entry["name"] for entry in manifest.get("abInfos") or [] if entry.get("hash") == digest
    ]
    return found[0] if len(found) == 1 else None


def entry_name(manifest):
    """Name of the PC copy of the gacha data bundle in the PC manifest."""
    return entry_name_by_hash(manifest, gacha_bundle.entry_name())


def asset_filename(manifest):
    """Download name of the PC copy of the gacha data bundle."""
    name = entry_name(manifest)
    return None if name is None else get_asset_filename(name)


def base_banners(manifest):
    """Lower-case pool ids whose banner the PC manifest carries."""
    banners = set()
    for entry in manifest.get("abInfos") or []:
        match = stock_base.BANNER.fullmatch(entry.get("name") or "")
        if match:
            banners.add(match[1])
    return frozenset(banners)


def database(source, name):
    """The decoded PC gacha database and its reference map."""
    with ZipFile(BytesIO(source)) as archive:
        bundle = archive.read(name)
    header, directory, payload = gacha_bundle.read_bundle(bundle)
    payload = bytes(payload)
    return header, directory, payload, stock_base.references(payload)


def pool_row(pool_id):
    """The client table row of a pool, or None when the table has no such pool."""
    for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        if row["gachaPoolId"] == pool_id:
            return row
    return None


def locate_pool(db, pool_id, mode=None, *, banners):
    """Positions of a pool's schedule cells in the PC gacha data."""
    return gacha_bundle.locate_pool(db, pool_id, mode, base_banners=banners)


def effective_schedule(schedule, db, banners):
    """The pools of the schedule that the PC resources can carry.

    A pool needs its own row in the PC gacha data and a banner the PC client
    can load.  The pools the mobile publication restores from its history
    have no such banner, so the PC client never learns about them.  The local
    profession pools are published with their own prefabs, so they are not
    part of this schedule.
    """
    effective = {}
    for pool_id, mode in sorted(schedule.items()):
        if pool_id in gacha_professions.POOLS:
            continue
        if pool_id.lower() not in banners:
            stock_base.log_off(f"gacha-pool:{pool_id}", "当前 PC 资源里没有此卡池的卡面。")
            continue
        try:
            locate_pool(db, pool_id, mode, banners=banners)
        except stock_base.StockError as error:
            stock_base.log_off(f"gacha-pool:{pool_id}", str(error))
            continue
        effective[pool_id] = mode
    return effective


def build_asset(source, name, schedule, banners):
    """Patch the PC copy of the gacha data with the local pool schedule."""
    db = database(source, name)
    header, directory, payload, _ = db
    data = bytearray(payload)
    for pool_id, mode in schedule.items():
        pool = pool_row(pool_id)
        if pool is None:
            continue
        start, end, carousel_start, carousel_end, summary = locate_pool(
            db, pool_id, mode, banners=banners,
        )
        opens, closes = gacha_schedule.pool_window(pool, mode)
        for offset, new in ((start, opens), (end, closes), (carousel_start, opens), (carousel_end, closes)):
            if offset is not None:
                pack_into("<q", data, offset, new)
        if mode == "open":
            label = gacha_bundle.OPEN_LABEL.encode().ljust(len(pool["gachaPoolSummary"].encode()))
            data[summary:summary + len(label)] = label
    return gacha_bundle.pack_bundle(header, directory, data)


def publish(manifest, source, schedule, banners):
    """Build the PC manifest, the patched bundle of the local schedule and that bundle."""
    name = entry_name(manifest)
    if name is None:
        raise ValueError("PC 热更新清单里找不到卡池数据资源。")
    member = build_asset(source, name, schedule, banners)
    asset = gacha_bundle.pack_archive(name, member, stable=True)
    digest = md5(member).hexdigest()
    for entry in manifest["abInfos"]:
        if entry["name"] == name:
            entry.update(hash=digest, md5=digest, totalSize=len(asset), abSize=len(member))
    return manifest, asset, member


def manifest_path(version):
    return generated_path(version, "windows_hot_update_list.json")


def asset_path(version, filename):
    return generated_path(version, filename)


def published_path(version, filename):
    """The path of a published file, when the publication carries it."""
    record = asset_path(version, "files.json")
    try:
        names = json.loads(record.read_bytes())
    except (FileNotFoundError, ValueError):
        names = None
    if names is not None and filename not in names:
        return None
    path = asset_path(version, filename)
    return path if path.is_file() else None
