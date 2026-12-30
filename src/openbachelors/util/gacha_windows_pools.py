"""Publish the local profession gacha pools to the PC client.

The PC client resolves the prefab of a pool through its own asset index, so a
local pool needs a prefab bundle of its own, an index route for that bundle
and an index route for the address of the prefab.  The copy of the gacha table
of the PC client also needs the rows of the local pools.

The bundles and the index of the PC client carry the publisher signature of
the official resources, so the local ones only work with a client that skips
the signature check.
"""
from hashlib import md5
from io import BytesIO
from zipfile import ZipFile

from ..gacha import professions
from ..resource import gacha_bundle, stock_base
from ..resource.patch import AddBundle, AddressEdit, BundleIndexEdit
from ..resource.patch_index import read_resource_index, write_resource_index
from ..resource.patch_professions import (
    BC7_FORMAT, add_pools, artwork_files, banner_edits, bc7_pixels,
)
from .helper import get_asset_filename


def artwork_ready(pool):
    """Whether the card art of a pool is present in the storage format of the PC client."""
    try:
        files = artwork_files(pool, ".bc7")
    except stock_base.StockError:
        return False
    return all(path.is_file() for path in files.values())


def selected(schedule):
    """The local profession pools that the schedule opens and that the server can draw."""
    pools = []
    for pool in professions.POOLS.values():
        if schedule.get(pool.id) != "open":
            continue
        if not artwork_ready(pool):
            continue
        if not all(pool.roster()[3:]):
            continue
        pools.append(pool)
    return pools


def transport_member(archive):
    """The single member of a download archive."""
    with ZipFile(BytesIO(archive)) as package:
        names = package.namelist()
        if len(names) != 1:
            raise stock_base.StockError("PC 资源下载包的成员数量不符。")
        return package.read(names[0])


def donor_name(manifest):
    """The name of the PC copy of the banner bundle that the local pools use."""
    for entry in manifest.get("abInfos") or []:
        match = stock_base.BANNER.fullmatch(entry.get("name") or "")
        if match and match[1] == professions.DONOR_ADDRESS.rsplit("/", 1)[1]:
            return entry["name"]
    return None


def build(index_raw, table_name, table_member, donor_member, pools):
    """The prefab bundles, the new asset index and the new table of the local pools."""
    index = read_resource_index(index_raw)
    bundles = dict(index.bundles)
    addresses = dict(index.addresses)
    members = {}
    for pool in pools:
        # The PC client stores its textures as BC7, so the card art is repainted
        # from the BC7 copy of the artwork instead of the ASTC one.  Its BC7
        # blocks only work with a texture size that is a multiple of four.
        for edit in banner_edits(
            index, lambda name: donor_member, pool, ".bc7", bc7_pixels, BC7_FORMAT, 4,
        ):
            if isinstance(edit, AddBundle):
                members[edit.name] = edit.member
            elif isinstance(edit, BundleIndexEdit):
                bundles[edit.name] = edit.value
            elif isinstance(edit, AddressEdit):
                addresses[edit.address] = edit.value
    new_index = write_resource_index(index, bundles, addresses)
    new_table = add_pools(table_name, table_member, pools)
    return members, new_index, new_table


def publish(manifest, index_raw, table_name, table_member, donor_member, pools):
    """Add the local pools to the PC manifest; return the manifest and the published files."""
    members, new_index, new_table = build(index_raw, table_name, table_member, donor_member, pools)
    files = {}
    entries = manifest["abInfos"]
    index_entry = next((entry for entry in entries if entry["name"] == manifest["manifestName"]), None)
    if index_entry is None:
        raise stock_base.StockError("PC 热更新清单里没有资产索引。")
    number = max(entry["cid"] for entry in entries + (manifest.get("packInfos") or [])) + 1
    for name, member in members.items():
        archive = gacha_bundle.pack_archive(name, member, stable=True)
        files[get_asset_filename(name)] = archive
        checksum = md5(member).hexdigest()
        entries.append({
            "name": name, "hash": checksum, "md5": checksum,
            "totalSize": len(archive), "abSize": len(member), "cid": number,
        })
        number += 1
    index_name = f"{md5(new_index).hexdigest()}.idx"
    index_archive = gacha_bundle.pack_archive(index_name, new_index, stable=True)
    files[get_asset_filename(index_name)] = index_archive
    index_entry.update(
        name=index_name, hash="", md5=md5(new_index).hexdigest(),
        abSize=len(new_index), totalSize=len(index_archive),
    )
    manifest["manifestName"] = index_name
    table_archive = gacha_bundle.pack_archive(table_name, new_table, stable=True)
    files[get_asset_filename(table_name)] = table_archive
    table_entry = next((entry for entry in entries if entry["name"] == table_name), None)
    if table_entry is None:
        raise stock_base.StockError("PC 热更新清单里没有卡池数据资源。")
    checksum = md5(new_table).hexdigest()
    table_entry.update(
        hash=checksum, md5=checksum, totalSize=len(table_archive), abSize=len(new_table),
    )
    return manifest, files
