from struct import pack, pack_into, unpack_from

from .gacha_bundle import pack_asset, read_bundle
from .gacha_history import read_member
from .gacha_linkage_asset import unity_string


ENTRY_NAME = "arts/ui/stage/[uc]homeentry.ab"
STOCK_SHA256 = "9c81664a3954668a0cde0eff1ce23bd942aece38d75774f0a1ab304c52fd18b8"
HUB_PATH_ID = 1676805932422710779
HUB_OBJECT_ROW = 13592
HUB_KEYS_OFFSET = 164
HUB_VALUES_OFFSET = 508


def extend_hub(record, key, address):
    count, = unpack_from("<I", record, HUB_KEYS_OFFSET)
    values_count, = unpack_from("<I", record, HUB_VALUES_OFFSET)
    if count != 23 or values_count != count:
        raise ValueError("2.7.91 的终端入口图索引与预期不符。")
    count_bytes = pack("<I", count + 1)
    return (
        record[:HUB_KEYS_OFFSET] + count_bytes
        + record[HUB_KEYS_OFFSET + 4:HUB_VALUES_OFFSET] + unity_string(key)
        + count_bytes + record[HUB_VALUES_OFFSET + 4:] + unity_string(address)
    )


def build_asset(source, key, address):
    original = read_member(source, ENTRY_NAME, STOCK_SHA256)
    header, directory, data = read_bundle(original)
    _, cab_size, data_offset = unpack_from(">IQQ", data, 20)
    path_id, position, size = unpack_from("<qQI", data, HUB_OBJECT_ROW)
    if path_id != HUB_PATH_ID:
        raise ValueError("2.7.91 的终端入口图索引缺少 entry_hub 对象。")
    start = data_offset + position
    record = extend_hub(data[start:start + size], key, address)

    # Move only entry_hub. The original textures still reference unchanged offsets in resS.
    cab = data[:cab_size] + bytes(-cab_size % 8)
    start = len(cab)
    cab += record
    pack_into(">Q", cab, 24, len(cab))
    pack_into("<QI", cab, HUB_OBJECT_ROW + 8, start - data_offset, len(record))

    directory = bytearray(directory)
    res_node = directory.index(0, 24) + 1
    pack_into(">Q", directory, 12, len(cab))
    pack_into(">Q", directory, res_node, len(cab))
    return pack_asset(ENTRY_NAME, header, directory, cab + data[cab_size:])
