"""Open the stage page of the garrison protocol in the client.

The client reads the seasons of the garrison protocol from the `autoChessData`
of its own activity table.  The season that is open now is the last one of
the table, and the stage page of the protocol is the page of the season the
table gives a display entry: the page of a season stays open while the
display entry of that season is alive.

The season that is open now has no display entry of its own, so the display
entry of the season before it is moved over to it, and the time it
disappears is pushed to the end of the years.  Only the display entry of
the table is touched; every season of it stays as it is.
"""

from io import BytesIO
from struct import error as StructError, pack, pack_into, unpack_from
from zipfile import ZipFile

from ..const.filepath import ACTIVITY_TABLE
from ..resource import gacha_bundle, gacha_linkage_asset as unity, stock_base
from ..resource.stock_base import StockError
from .const_json_loader import const_json_loader

# The end of the years the stage page of the protocol stays open.
FUTURE = 4092580799  # 2099-12-31 23:59:59

TEXT_ASSET = 49
VERSION_SLOT = {"versionId": 0, "startTime": 14, "endTime": 15}
DISPLAY_SLOT = {"displayId": 0, "versionId": 1, "mainDisappearTime": 2, "stagePageDisappearTime": 3}


def season_rows():
    """The versions and the stage page displays of the protocol, from the table."""
    chess = const_json_loader[ACTIVITY_TABLE]["autoChessData"]
    return chess["versionInfoDict"], chess["stagePageDisplayDict"]


def current_version():
    """The version of the protocol that is open now: the last one of the table."""
    versions, _displays = season_rows()
    rows = sorted((row for _key, row in versions), key=lambda row: row["startTime"])
    if not rows:
        raise StockError("活动表里没有卫戍协议的版本。")
    return rows[-1]


def display_row():
    """The display entry of the stage page of the protocol, from the table."""
    _versions, displays = season_rows()
    rows = [value for _key, value in displays]
    if len(rows) != 1:
        raise StockError("活动表里的卫戍协议阶段页展示记录不是一条。")
    return rows[0]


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
    except (UnicodeDecodeError, IndexError, ValueError, StructError):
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
    """The tables of the season that is open now and of the stage page display."""
    season = current_version()
    display = display_row()
    season_table = _table_of(
        payload, pack("<q", season["startTime"]), VERSION_SLOT["versionId"], season["versionId"],
        {VERSION_SLOT["endTime"]: season["endTime"]},
    )
    display_table = _table_of(
        payload, pack("<q", display["mainDisappearTime"]), DISPLAY_SLOT["displayId"],
        display["displayId"], {DISPLAY_SLOT["stagePageDisappearTime"]: display["stagePageDisappearTime"]},
    )
    return season_table, display_table


def _room(payload, position):
    """How many bytes the string at `position` may take."""
    end = position + 4 + stock_base.uint(payload, position) + 1
    while end < len(payload) and payload[end] == 0:
        end += 1
    return end - (position + 4)


def edits(payload, payload_start):
    """The changes of the table, as offsets of the bundle."""
    season_table, display_table = locate(payload)
    changes = []
    # The display entry of the stage page belongs to the season that is open
    # now, so the name of the season it holds is the name of that season.
    field = stock_base.field(payload, display_table, DISPLAY_SLOT["versionId"])
    season_field = stock_base.field(payload, season_table, VERSION_SLOT["versionId"])
    if field is None or season_field is None:
        raise StockError("活动表里的阶段页展示记录没有版本。")
    name = stock_base.target(payload, field)
    wanted = stock_base.string(payload, season_field).encode()
    if len(wanted) + 1 > _room(payload, name):
        raise StockError("活动表里的阶段页展示记录没有放得下版本名的空位。")
    changes.append((payload_start + name, "length", len(wanted)))
    changes.append((payload_start + name + 4, "bytes", wanted + b"\0"))
    for slot in ("mainDisappearTime", "stagePageDisappearTime"):
        position = stock_base.field(payload, display_table, DISPLAY_SLOT[slot])
        if position is None:
            raise StockError("活动表里的阶段页展示记录没有消失时间。")
        changes.append((payload_start + position, "value", FUTURE))
    return changes


def build_asset(source, name):
    """The activity bundle of the client with the stage page of the protocol open."""
    with ZipFile(BytesIO(source)) as archive:
        bundle = archive.read(name)
    header, directory, cabinet = gacha_bundle.read_bundle(bundle)
    data = bytearray(cabinet)
    payload_start, payload = activity_table(bytes(cabinet))
    for offset, kind, value in edits(payload, payload_start):
        if kind == "length":
            pack_into("<I", data, offset, value)
        elif kind == "bytes":
            data[offset:offset + len(value)] = value
        else:
            pack_into("<q", data, offset, value)
    return gacha_bundle.pack_bundle(header, directory, data)
