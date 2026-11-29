from hashlib import md5
from io import BytesIO
from struct import pack, pack_into, unpack_from
from zipfile import ZipFile

from .gacha_bundle import pack_asset, read_bundle
from .gacha_history import read_member
from .gacha_schedule import write_atomic
from .helper import get_asset_filename


ENTRY_NAME = "anon/e4562f0c159b799ada716b4d12ef0003.bin"
ASSET_NAME = get_asset_filename(ENTRY_NAME)
STOCK_SHA256 = "48b437b4eb1b354d62e3edb1bb208b37a33c346014ec87d1bb1863cbf36cbf51"
OBJECT_COUNT_OFFSET = 3580
OBJECT_FORMAT = "<qQIi"
OBJECT_SIZE = 24

# Original MonoScripts from the V065 and V077 anonymous script bundles.
RULE_SCRIPTS = (
    (-8499765873132524980, "RecruitGachaRule1701", "efe599a6f61c4c2fa4bd31cbe2ba38fc"),
    (5173383185455012039, "RecruitGachaRuleLinkAgeLoop", "96c5b516f23c6621f305ac861865b882"),
)


def unity_string(text):
    raw = text.encode()
    return pack("<I", len(raw)) + raw + bytes(-len(raw) % 4)


def mono_script(name, properties_hash, namespace):
    name_field = unity_string(name)
    return (
        name_field + bytes(4) + bytes.fromhex(properties_hash) + name_field
        + unity_string(namespace) + unity_string("Assembly-CSharp.dll")
    )


def append_scripts(serialized, scripts, namespace):
    metadata_size, _, data_offset = unpack_from(">IQQ", serialized, 20)
    count, = unpack_from("<I", serialized, OBJECT_COUNT_OFFSET)
    index_start = OBJECT_COUNT_OFFSET + 4
    index_end = index_start + count * OBJECT_SIZE
    rows = [serialized[pos:pos + OBJECT_SIZE] for pos in range(index_start, index_end, OBJECT_SIZE)]
    data = bytearray(serialized[data_offset:])
    # The stock v22 file uses type 0 for MonoScript and sorted PathIDs.
    for path_id, name, properties_hash in scripts:
        record = mono_script(name, properties_hash, namespace)
        data.extend(bytes(-len(data) % 8))
        rows.append(pack(OBJECT_FORMAT, path_id, len(data), len(record), 0))
        data.extend(record)
    rows.sort(key=lambda row: unpack_from("<q", row)[0])
    metadata = (
        bytearray(serialized[:OBJECT_COUNT_OFFSET]) + pack("<I", len(rows))
        + b"".join(rows) + serialized[index_end:data_offset]
    )
    pack_into(">IQQ", metadata, 20,
              metadata_size + OBJECT_SIZE * len(RULE_SCRIPTS), len(metadata) + len(data), len(metadata))
    return metadata + data


def build_script_archive(bundle, scripts, namespace):
    header, directory, serialized = read_bundle(bundle)
    data = append_scripts(serialized, scripts, namespace)
    directory = bytearray(directory)
    # The pinned bundle has one member. Its directory offset and CAB name stay the same.
    pack_into(">Q", directory, 12, len(data))
    return pack_asset(ENTRY_NAME, header, directory, data)


def script_archive_entry(archive):
    with ZipFile(BytesIO(archive)) as package:
        bundle = package.read(ENTRY_NAME)
    digest = md5(bundle).hexdigest()
    return {
        "name": ENTRY_NAME, "hash": digest, "md5": digest,
        "abSize": len(bundle), "totalSize": len(archive),
    }


def publish_rule_scripts(source, destination):
    bundle = read_member(source, ENTRY_NAME, STOCK_SHA256)
    archive = build_script_archive(bundle, RULE_SCRIPTS, "Torappu.UI.Recruit.GachaPlugins")
    write_atomic(destination, archive)
    return script_archive_entry(archive)
