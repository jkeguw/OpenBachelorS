"""Open the stage page of the garrison protocol in the client.

The client reads the seasons of the garrison protocol from the `autoChessData`
of its own activity table: the version whose window holds the current time is
the current one, and the stage page of a version only opens while the display
entry of that version is alive.  The first season of the protocol is over, so
the table of the client is patched to keep that season the current one.

The patch only rewrites the windows of the table; the shape of the table and
every other season of it stay as they are.
"""

from io import BytesIO
from struct import pack, pack_into, unpack_from
from zipfile import ZipFile

from ..const.filepath import ACTIVITY_TABLE
from . import gacha_bundle, gacha_linkage_asset as unity, stock_base
from .const_json_loader import const_json_loader
from .stock_base import StockError

# The season that has a display entry, the end of the years it may run and the
# start of the years that follow it.
SEASON = "V3_1"
FUTURE = 4092580799  # 2099-12-31 23:59:59
AFTER = 4102444800  # 2100-01-01 00:00:00

TEXT_ASSET = 49
VERSION_SLOT = {"versionId": 0, "startTime": 14, "endTime": 15}
DISPLAY_SLOT = {"displayId": 0, "versionId": 1, "mainDisappearTime": 2, "stagePageDisappearTime": 3}


def season_rows():
    """The versions and the stage page displays of the protocol, from the table."""
    chess = const_json_loader[ACTIVITY_TABLE]["autoChessData"]
    return chess["versionInfoDict"], chess["stagePageDisplayDict"]


def _objects(cabinet, class_id):
    _, classes, first, count = unity.object_rows(cabinet)
    base, = unpack_from(">Q", cabinet, 32)
    for row in range(first, first + count * unity.OBJECT_SIZE, unity.OBJECT_SIZE):
        _, offset, size, type_id = unpack_from(unity.OBJECT_FORMAT, cabinet, row)
        if classes[type_id] == class_id:
            yield base + offset, size


def activity_table(cabinet):
    """The payload of the activity table and where it starts inside the cabinet."""
    for start, size in _objects(cabinet, TEXT_ASSET):
        name_end = start + ((stock_base.uint(cabinet, start) + 7) & ~3)
        name = cabinet[start + 4:start + 4 + stock_base.uint(cabinet, start)].decode()
        if not name.startswith("activity_table"):
            continue
        payload_start = name_end + 4 + stock_base.PAYLOAD_OFFSET
        return payload_start, cabinet[payload_start:start + size]
    raise StockError("活动表资源里找不到 activity_table。")


def _field_text(payload, table, slot):
    position = stock_base.field(payload, table, slot)
    if position is None:
        return None
    try:
        return stock_base.string(payload, position)
    except (UnicodeDecodeError, IndexError, ValueError):
        return None


def _table_of(payload, needle, slot, text, windows):
    """The table that holds `needle` and whose slot `slot` reads `text`."""
    rows = []
    position = payload.find(needle)
    while position >= 0:
        found = stock_base.table_at(payload, position)
        if found is not None:
            table = found[0]
            if (
                table not in rows
                and _field_text(payload, table, slot) == text
                and all(
                    _window(payload, table, index) == value for index, value in windows.items()
                )
            ):
                rows.append(table)
        position = payload.find(needle, position + 1)
    if len(rows) != 1:
        raise StockError(f"活动表里的 {text} 记录找不到或不唯一。")
    return rows[0]


def _window(payload, table, slot):
    position = stock_base.field(payload, table, slot)
    if position is None:
        return None
    return unpack_from("<q", payload, position)[0]


def locate(payload):
    """The positions of the windows of the season and of its display entry."""
    versions, displays = season_rows()
    season = versions[SEASON]
    display = next(
        (value for _key, value in displays if value["versionId"] == SEASON), None,
    )
    if display is None:
        raise StockError("活动表里没有卫戍协议的阶段页展示记录。")
    season_table = _table_of(
        payload, pack("<q", season["startTime"]), VERSION_SLOT["versionId"], SEASON,
        {VERSION_SLOT["endTime"]: season["endTime"]},
    )
    display_table = _table_of(
        payload, pack("<q", display["mainDisappearTime"]), DISPLAY_SLOT["displayId"],
        display["displayId"], {DISPLAY_SLOT["stagePageDisappearTime"]: display["stagePageDisappearTime"]},
    )
    later = None
    for _key, row in versions:
        if row["versionId"] == SEASON:
            continue
        if later is None or row["startTime"] > later["startTime"]:
            later = row
    later_table = None
    if later is not None:
        later_table = _table_of(
            payload, pack("<q", later["startTime"]), VERSION_SLOT["versionId"], later["versionId"],
            {VERSION_SLOT["endTime"]: later["endTime"]},
        )
    return season_table, later_table, display_table


def edits(payload, payload_start):
    """The window positions of the table, as offsets of the bundle."""
    season_table, later_table, display_table = locate(payload)
    changes = []
    for table, slot, value in (
        (season_table, VERSION_SLOT["endTime"], FUTURE),
        (display_table, DISPLAY_SLOT["mainDisappearTime"], FUTURE),
        (display_table, DISPLAY_SLOT["stagePageDisappearTime"], FUTURE),
    ):
        position = stock_base.field(payload, table, slot)
        changes.append((payload_start + position, value))
    if later_table is not None:
        for slot, value in (
            (VERSION_SLOT["startTime"], AFTER),
            (VERSION_SLOT["endTime"], AFTER - 1),
        ):
            position = stock_base.field(payload, later_table, slot)
            changes.append((payload_start + position, value))
    return changes


def build_asset(source, name):
    """The activity bundle of the client with the season of the protocol open."""
    with ZipFile(BytesIO(source)) as archive:
        bundle = archive.read(name)
    header, directory, cabinet = gacha_bundle.read_bundle(bundle)
    data = bytearray(cabinet)
    payload_start, payload = activity_table(bytes(cabinet))
    for offset, value in edits(payload, payload_start):
        pack_into("<q", data, offset, value)
    return gacha_bundle.pack_bundle(header, directory, data)
