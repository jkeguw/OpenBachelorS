from hashlib import sha256
from pathlib import Path
from struct import pack, pack_into
from zipfile import ZipFile

from ..const.filepath import ASSET_DIRPATH
from .const_json_loader import const_json_loader
from .gacha_schedule import SHOP_CLIENT_TABLE, write_atomic
from .helper import get_asset_filename


ENTRY_NAME = "anon/af470c33885c747e5762f1c016a7b60c.bin"
ASSET_NAME = get_asset_filename(ENTRY_NAME)
STOCK_BUNDLE_SHA256 = "fe85170d2d1d6bac6a998821ef2993671564b7d3fe2914d78808c56f8f5523a3"


def shop_window_offsets(data):
    offsets = {}
    for _, row in const_json_loader[SHOP_CLIENT_TABLE]["ls"]:
        pool_id = row["gachaPoolId"]
        original = pack("<qq", row["startTime"], row["endTime"])
        offset = data.find(original)
        coin = row["LMTGSId"].encode() + b"\0"
        pool = pool_id.encode() + b"\0"
        # The pinned FlatBuffer row stores both timestamps before its coin and pool IDs.
        coin_offset = data.find(coin, offset + 16, offset + 80)
        if (
            offset < 0 or data.find(original, offset + 1) >= 0 or coin_offset < 0
            or data.find(pool, coin_offset + len(coin), offset + 120) < 0
        ):
            raise ValueError(f"{pool_id} 的客户端契约交换所档期与服务端记录不符。")
        offsets[pool_id] = offset
    return offsets


def patch_shop_bundle(source, windows):
    from .gacha_bundle import read_bundle

    with ZipFile(source) as archive:
        try:
            bundle = archive.read(ENTRY_NAME)
        except KeyError as error:
            raise ValueError("原始资源缺少寻访数据契约交换所。") from error
    if sha256(bundle).hexdigest() != STOCK_BUNDLE_SHA256:
        raise ValueError("契约交换所资源与当前支持的版本不符。")

    header, directory, data = read_bundle(bundle)
    offsets = shop_window_offsets(data)
    for pool_id, window in windows.items():
        pack_into("<qq", data, offsets[pool_id], *window)
    return header, directory, data


def asset_path(res_version):
    return Path(ASSET_DIRPATH) / res_version / ASSET_NAME


def publication_path(res_version):
    return asset_path(res_version).with_name("gacha_shop_publication")


def has_publication(res_version):
    return publication_path(res_version).is_file()


def publication_ready(res_version):
    try:
        state = publication_path(res_version).read_bytes()
    except FileNotFoundError:
        return False
    return state == b"ready" and asset_path(res_version).is_file()


def mark_publication(res_version, *, ready):
    write_atomic(publication_path(res_version), b"ready" if ready else b"pending")


def publish_shop_bundle(source, res_version, windows):
    from .gacha_bundle import pack_asset

    parts = patch_shop_bundle(source, windows)
    write_atomic(asset_path(res_version), pack_asset(ENTRY_NAME, *parts))
