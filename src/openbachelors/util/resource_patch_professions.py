from dataclasses import replace
from hashlib import sha256
from struct import pack, pack_into, unpack_from

from . import gacha_bundle, gacha_linkage_asset as unity, gacha_professions as professions, stock_base as stock
from .gacha_history import IndexPrefix
from .gacha_schedule import OPEN_WINDOW
from .resource_patch import AddBundle, AddressEdit, BundleIndexEdit
from .resource_patch_fields import _pack_member

ASTC_HEADER_SIZE = 16
ASTC_BLOCK_SIZE = 5
ASTC_RGB_5X5 = 49  # Unity TextureFormat
RGBA32 = 4


def _extend_table(source, pools):
    root = stock.target(source, 0)
    vtable = root - unpack_from("<i", source, root)[0]
    slot_count = (unpack_from("<H", source, vtable)[0] - 4) // 2
    if not 11 <= slot_count <= 19:
        raise stock.StockError("当前寻访表的字段布局无法用于坚如磐石。")
    old_slots = [stock.field(source, root, slot) for slot in range(slot_count)]
    old_vector = list(stock.vector_slots(source, old_slots[0]))
    if not old_vector:
        raise stock.StockError("当前寻访表没有卡池列表。")

    prefix = IndexPrefix()
    slots = [4 * (i + 1) if position is not None else 0 for i, position in enumerate(old_slots)]
    root = prefix.table(4 * (slot_count + 1), *slots)
    prefix.link(0, root)
    vector = prefix.vector([0] * (len(old_vector) + len(pools)))
    prefix.link(root + slots[0], vector)
    # The root's field 10 is the boolean controlling the log button. Its other fields are offsets.
    reused = [(vector + 4 * (i + 1), stock.target(source, pos)) for i, pos in enumerate(old_vector)]
    for i, position in enumerate(old_slots[1:], 1):
        if position is None:
            continue
        if i == 10:
            prefix.data[root + slots[i]] = source[position]
        else:
            reused.append((root + slots[i], stock.target(source, position)))

    for i, pool in enumerate(pools, len(old_vector)):
        # GachaPoolClientData: the two consecutive int64 timestamps require 8-byte alignment.
        prefix.data.extend(bytes((-len(prefix.data) - 24) % 8))
        row = prefix.table(48, 4, 8, 16, 24, 32, 36, 0, 40, 44, 12)
        prefix.link(vector + 4 * (i + 1), row)
        pack_into("<iiqq", prefix.data, row + 8, pool.index, professions.GUARANTEE_COUNT, *OPEN_WINDOW)
        pack_into("<i", prefix.data, row + 44, 1)
        fields = ((4, pool.id), (32, pool.title), (36, f"本地{pool.label}寻访"), (40, f"{pool.label}寻访"))
        for offset, value in fields:
            prefix.link(row + offset, prefix.string(value))
    prefix.data.extend(bytes(-len(prefix.data) % 8))
    for slot, offset in reused:
        prefix.link(slot, len(prefix.data) + offset)
    return prefix.data + source


def _objects(cabinet, class_id):
    _, classes, first, count = unity.object_rows(cabinet)
    base, = unpack_from(">Q", cabinet, 32)
    for row in range(first, first + count * unity.OBJECT_SIZE, unity.OBJECT_SIZE):
        _, offset, size, type_id = unpack_from(unity.OBJECT_FORMAT, cabinet, row)
        if classes[type_id] == class_id:
            yield row, base + offset, size


def _hide_donor_previews(cabinet):
    # The click buttons carry RecruitGachaCharButton for the donor's two operators.
    previews = {b"spine_container", b"flag_container", b"flag_container_2", b"click_button (1)", b"click_button (2)"}
    for _, start, size in _objects(cabinet, 1):
        components = stock.uint(cabinet, start)
        name = start + 8 + components * 12
        length = stock.uint(cabinet, name)
        value = bytes(cabinet[name + 4:name + 4 + length])
        if value not in previews:
            continue
        if name + ((length + 7) & ~3) + 3 != start + size:
            raise stock.StockError("职业池模板的预览控件布局与预期不符。")
        cabinet[start + size - 1] = 0
        previews.remove(value)
    if previews:
        raise stock.StockError("职业池模板缺少已知的预览控件。")


def add_pools(name, member, pools):
    header, directory, cabinet = gacha_bundle.read_bundle(member)
    if unpack_from(">IQQ", directory) != (1, 0, len(cabinet)):
        raise stock.StockError("当前寻访表资源包的目录布局不符。")
    row, start, size = stock.only(list(_objects(cabinet, 49)), "寻访表 TextAsset")
    name_end = start + ((stock.uint(cabinet, start) + 7) & ~3)
    length = stock.uint(cabinet, name_end)
    if length + name_end + 4 != start + size or length <= stock.PAYLOAD_OFFSET:
        raise stock.StockError("当前寻访表 TextAsset 长度不符。")
    payload = _extend_table(bytes(cabinet[name_end + 4 + stock.PAYLOAD_OFFSET:start + size]), pools)
    # This generated local table has no publisher signature.
    new_record = cabinet[start:name_end] + pack("<I", stock.PAYLOAD_OFFSET + len(payload))
    new_record += bytes(stock.PAYLOAD_OFFSET) + payload
    base, = unpack_from(">Q", cabinet, 32)
    cabinet.extend(bytes(-len(cabinet) % 8))
    pack_into("<QI", cabinet, row + 8, len(cabinet) - base, len(new_record))
    cabinet.extend(new_record)
    pack_into(">Q", cabinet, 24, len(cabinet))
    directory = bytearray(directory)
    pack_into(">Q", directory, 12, len(cabinet))
    return _pack_member(name, header, directory, cabinet)


def _astc_pixels(artwork, width, height):
    block = ASTC_BLOCK_SIZE
    header = (
        b"\x13\xab\xa1\x5c" + bytes((block, block, 1))
        + width.to_bytes(3, "little") + height.to_bytes(3, "little") + b"\x01\x00\x00"
    )
    size = ((width + block - 1) // block) * ((height + block - 1) // block) * 16
    if artwork[:ASTC_HEADER_SIZE] != header or len(artwork) != ASTC_HEADER_SIZE + size:
        raise stock.StockError("职业池的 ASTC 卡面与原生纹理尺寸或格式不匹配。")
    return memoryview(artwork)[ASTC_HEADER_SIZE:]


def _paint(member, artwork, pool):
    header, directory, data = gacha_bundle.read_bundle(member)
    directory = bytearray(directory)
    nodes, offset, size = unpack_from(">IQQ", directory)
    first_name = gacha_bundle.bundle_cab(member).encode()
    stream_node = directory.index(0, 24) + 1
    if (nodes, offset, unpack_from(">QQ", directory, stream_node)) != (2, 0, (size, len(data) - size)):
        raise stock.StockError("坚如磐石的卡面模板没有预期的纹理流。")
    cabinet = data[:size]
    _hide_donor_previews(cabinet)
    stream = bytearray()
    changed = set()
    for _, start, length in _objects(cabinet, 28):
        text_length = stock.uint(cabinet, start)
        name = cabinet[start + 4:start + 4 + text_length].decode()
        fields = start + ((text_length + 7) & ~3)
        path = cabinet.index(b"archive:/", fields, start + length)
        old_offset, old_size = unpack_from("<QI", cabinet, path - 16)
        if old_offset + old_size > len(data) - size:
            raise stock.StockError("卡面模板的纹理流范围不符。")
        if name.startswith("classic_gacha#"):
            pixels = data[size + old_offset:size + old_offset + old_size]
        else:
            width, height = unpack_from("<ii", cabinet, fields + 8)
            if not (0 < width <= 2048 and 0 < height <= 2048):
                raise stock.StockError("卡面纹理尺寸超出模板范围。")
            if name == "BK":
                if stock.uint(cabinet, fields + 28) != 1:
                    raise stock.StockError("职业池的背景纹理需要单层 mipmap。")
                pixels = _astc_pixels(artwork, width, height)
                texture_format = ASTC_RGB_5X5
            else:
                pixels = bytes(width * height * 4)
                texture_format = RGBA32
            pack_into("<i", cabinet, fields + 16, len(pixels))
            pack_into("<i", cabinet, fields + 24, texture_format)
            changed.add(name)
        pack_into("<QI", cabinet, path - 16, len(stream), len(pixels))
        stream.extend(pixels)
    if changed != {"BK", "char1", "char2", "name1", "name2", "name3", "name4", "name5", "up"}:
        raise stock.StockError("坚如磐石的卡面模板图层与预期不符。")
    pack_into(">Q", directory, stream_node + 8, len(stream))
    new_cab = b"CAB-" + sha256(cabinet + artwork).hexdigest()[:32].encode()
    old_key = professions.DONOR_ADDRESS.rsplit("/", 1)[1].encode()
    new_key = pool.id.lower().encode()
    if len(old_key) != len(new_key):
        raise stock.StockError(f"{pool.id} 的卡面名称长度与模板不符。")
    cabinet = cabinet.replace(first_name, new_cab).replace(old_key, new_key)
    cabinet = cabinet.replace(old_key.upper(), new_key.upper())
    return _pack_member(pool.banner_name, header, directory.replace(first_name, new_cab), cabinet + stream)


def banner_edits(graph, read_member, pool):
    donor = graph.addresses[professions.DONOR_ADDRESS]
    route = graph.bundles[donor.bundle]
    donor_address = professions.DONOR_ADDRESS
    if (donor.asset, donor.path) != (donor_address.rsplit("/", 1)[1], f"dyn/{donor_address}.prefab"):
        raise stock.StockError("坚如磐石所用的卡面模板地址与预期不符。")
    artwork = pool.artwork.read_bytes()
    return [
        AddBundle(pool.banner_name, _paint(read_member(donor.bundle), artwork, pool)),
        BundleIndexEdit(pool.banner_name, None, replace(route, name=pool.banner_name, scc=None)),
        AddressEdit(pool.banner_address, None, replace(
            donor, address=pool.banner_address, bundle=pool.banner_name,
            asset=pool.id.lower(), path=f"dyn/{pool.banner_address}.prefab",
        )),
    ]
