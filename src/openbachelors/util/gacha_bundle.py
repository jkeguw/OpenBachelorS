import io
import json
from hashlib import md5, sha256
from pathlib import Path
from struct import pack, pack_into, unpack_from
from zipfile import ZIP_DEFLATED, ZipFile

from ..const.filepath import ASSET_DIRPATH
from . import gacha_shop_bundle
from .gacha_history import BASE_INDEX, revision_history
from .gacha_schedule import (
    BASE_VERSION, open_contract_shop_windows, pool_fields, pool_window, resource_version,
    resource_versions, schedule_pools, write_atomic,
)
from .helper import get_asset_filename


ENTRY_NAME = "anon/963487daff049a09bf3100e4a18a3474.bin"
ASSET_NAME = get_asset_filename(ENTRY_NAME)
STOCK_BUNDLE_SHA256 = "af5dbad7ff49769d0363275ddebffcd482e2af081004dddbd3933b1d42deb546"


def decode_lz4(data, swapped):
    output = bytearray()
    cursor = 0
    while cursor < len(data):
        token = data[cursor]
        cursor += 1
        if swapped:
            token = (token & 15) << 4 | token >> 4
        literals = token >> 4
        if literals == 15:
            while True:
                extra = data[cursor]
                cursor += 1
                literals += extra
                if extra < 255:
                    break
        output += data[cursor:cursor + literals]
        cursor += literals
        if cursor == len(data):
            break
        distance = int.from_bytes(data[cursor:cursor + 2], "big" if swapped else "little")
        cursor += 2
        length = (token & 15) + 4
        if length == 19:
            while True:
                extra = data[cursor]
                cursor += 1
                length += extra
                if extra < 255:
                    break
        tail = output[-distance:]
        output += (tail * ((length + distance - 1) // distance))[:length]
    return output


def read_bundle(bundle):
    # The base bundle has an LZ4 index and game-specific LZ4 blocks.
    header = bundle.index(b"\0", bundle.index(b"\0", 12) + 1) + 1
    _, compressed, _, flags = unpack_from(">QIII", bundle, header)
    cursor = (header + 35) & ~15
    index = bundle[cursor:cursor + compressed]
    if flags & 63:
        index = decode_lz4(index, swapped=False)
    cursor = (cursor + compressed + 15) & ~15
    data = bytearray()
    block_count = unpack_from(">I", index, 16)[0]
    for block in range(block_count):
        size, compressed, codec = unpack_from(">IIH", index, 20 + block * 10)
        chunk = bundle[cursor:cursor + compressed]
        cursor += compressed
        chunk = decode_lz4(chunk, swapped=codec == 4) if codec else chunk
        if len(chunk) != size:
            raise ValueError("卡池资源的数据块长度不符。")
        data += chunk
    return bundle[:header], index[20 + block_count * 10:], data


def build_asset(source, schedule):
    with ZipFile(source) as archive:
        try:
            bundle = archive.read(ENTRY_NAME)
        except KeyError as error:
            raise ValueError("原始资源缺少卡池数据。") from error
    if sha256(bundle).hexdigest() != STOCK_BUNDLE_SHA256:
        raise ValueError("卡池资源与当前支持的版本不符。")
    header, directory, data = read_bundle(bundle)
    pools = schedule_pools()
    for pool_id, mode in schedule.items():
        pool = pools[pool_id]
        start, end, carousel_start, carousel_end, summary = pool_fields(pool_id)
        opens, closes = pool_window(pool, mode)
        for offset, old, new in (
            (start, pool["openTime"], opens), (end, pool["endTime"], closes),
            (carousel_start, pool["openTime"], opens), (carousel_end, pool["endTime"], closes),
        ):
            if offset is None:
                continue
            if unpack_from("<q", data, offset)[0] != old:
                raise ValueError(f"{pool_id} 的客户端档期与服务端记录不符。")
            pack_into("<q", data, offset, new)
        original = pool["gachaPoolSummary"].encode()
        if data[summary:summary + len(original)] != original:
            raise ValueError(f"{pool_id} 的客户端档期文案与服务端记录不符。")
        if mode == "open":
            label = "本地开放中".encode().ljust(len(original))
            data[summary:summary + len(label)] = label

    return pack_asset(ENTRY_NAME, header, directory, data)


def pack_asset(name, header, directory, data):
    # Ship a stored UnityFS block inside a compressed download archive.
    index = bytes(16) + pack(">IIIH", 1, len(data), len(data), 0) + directory
    prefix_size = (len(header) + 35) & ~15
    index_size = (len(index) + 15) & ~15
    header += pack(">QIII", prefix_size + index_size + len(data), len(index), len(index), 0x240)
    bundle = header.ljust(prefix_size, b"\0") + index.ljust(index_size, b"\0") + data
    result = io.BytesIO()
    with ZipFile(result, "w", ZIP_DEFLATED) as archive:
        archive.writestr(name, bundle)
    return result.getvalue()


def asset_path(res_version):
    return Path(ASSET_DIRPATH) / res_version / ASSET_NAME


def publish_asset(source, schedule, stock_manifest):
    res_version = resource_version(schedule)
    path = asset_path(res_version)
    if open_contract_shop_windows(schedule) and not gacha_shop_bundle.asset_path(res_version).is_file():
        raise ValueError("缺少已生成的寻访数据契约交换所资源。")
    if path.is_file():
        published_manifest(stock_manifest, res_version)
        return
    asset = build_asset(source, schedule)
    published_manifest(stock_manifest, res_version, asset=asset)
    write_atomic(path, asset)


def is_published_version(res_version, *, require_shop=False):
    prefix = BASE_VERSION.rsplit("-", 1)[0] + "-b"
    return (
        res_version.startswith(prefix) and len(res_version) == len(BASE_VERSION)
        and asset_path(res_version).is_file()
        and (
            not (require_shop or gacha_shop_bundle.has_publication(res_version))
            or gacha_shop_bundle.publication_ready(res_version)
        )
    )


def active_resource_version(schedule):
    versions = resource_versions(schedule)
    if len(versions) == 1:
        return versions[0]
    current, *previous = versions
    if is_published_version(current, require_shop=bool(open_contract_shop_windows(schedule))):
        return current
    return next((version for version in previous if is_published_version(version)), BASE_VERSION)


def load_stock_manifest(base_manifest):
    manifest = json.loads(Path(base_manifest).read_bytes())
    if not isinstance(manifest, dict) or manifest.get("versionId") != BASE_VERSION:
        raise ValueError("原始热更新清单与当前资源版本不符。")
    entries = manifest.get("abInfos")
    packs = manifest.get("packInfos")
    if packs is None:
        packs = []
    if (
        not isinstance(entries, list) or not isinstance(packs, list)
        or not all(
            isinstance(entry, dict) and isinstance(entry.get("name"), str)
            and isinstance(entry.get("cid"), int)
            for entry in entries + packs
        )
        or sum(entry["name"] == ENTRY_NAME for entry in entries) != 1
    ):
        raise ValueError("原始热更新清单缺少有效卡池条目。")
    return manifest


def published_manifest(manifest, res_version, *, asset=None):
    if asset is None:
        asset = asset_path(res_version).read_bytes()
    with ZipFile(io.BytesIO(asset)) as archive:
        bundle = archive.read(ENTRY_NAME)
    digest = md5(bundle).hexdigest()
    entries = [entry for entry in manifest["abInfos"] if entry["name"] != ENTRY_NAME]
    next_cid = max(
        entry["cid"] for entry in manifest["abInfos"] + (manifest.get("packInfos") or [])
    ) + 1
    entries.append({
        "name": ENTRY_NAME, "hash": digest, "md5": digest,
        "totalSize": len(asset), "abSize": len(bundle),
        "cid": next_cid,
    })
    shop_patch = gacha_shop_bundle.asset_path(res_version)
    if shop_patch.is_file():
        shop_entry = next((entry for entry in entries if entry["name"] == gacha_shop_bundle.ENTRY_NAME), None)
        if shop_entry is None:
            raise ValueError("热更新清单缺少当前的寻访数据契约交换所资源。")
        with ZipFile(shop_patch) as archive:
            shop_bundle = archive.read(gacha_shop_bundle.ENTRY_NAME)
        shop_digest = md5(shop_bundle).hexdigest()
        shop_entry.update(
            hash=shop_digest, md5=shop_digest,
            totalSize=shop_patch.stat().st_size, abSize=len(shop_bundle),
        )
    history = revision_history(res_version)
    if history:
        current = next((entry for entry in entries if entry["name"] == BASE_INDEX), None)
        if current is None or manifest.get("manifestName") != BASE_INDEX:
            raise ValueError("找不到可供合并的当前资源索引。")
        current.update(history["index"], hash=res_version)
        manifest["manifestName"] = current["name"]
        replacement = history.get("linkageScripts")
        if replacement:
            original = next((entry for entry in entries if entry["name"] == replacement["name"]), None)
            if original is None:
                raise ValueError("热更新清单缺少当前的寻访脚本资源。")
            original.update(replacement)
        archived = list(history.get("dependencies", ())) + [banner["entry"] for banner in history["banners"]]
        entries.extend(dict(entry, cid=cid) for cid, entry in enumerate(archived, start=next_cid + 1))
    manifest["versionId"] = res_version
    manifest["abInfos"] = entries
    return manifest
