import io
import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from struct import pack, pack_into, unpack_from
from threading import Lock
from zipfile import BadZipFile, ZipFile

from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE, ZONE_TABLE
from . import gacha_bundle, gacha_schedule, opening_crisis_assets, runtime_assets, stock_base as stock
from .const_json_loader import const_json_loader
from .helper import get_asset_filename
from .opening_side_story_reopen import ACTIVITY_ID, side_story_basic


ITEM_ID = f"activity-reopen:{ACTIVITY_ID}"
_MARKER = "side-story.json"
_publication_lock = Lock()
_published = None
_unavailable = None


@dataclass(frozen=True)
class _Windows:
    start: int
    battle_end: int
    reward_end: int
    shop_id: str
    mission_start: int
    mission_ids: tuple[str, ...]
    theme_id: str
    theme_start: int
    token_id: str
    sync_points: tuple[int, ...]
    zones: dict[str, tuple[int, int]]
    stages: dict[str, tuple[int, int]]


def _windows():
    activity = const_json_loader[ACTIVITY_TABLE]
    basic = side_story_basic()
    if basic is None:
        raise stock.StockError(f"当前活动表缺少 {ACTIVITY_ID}。")
    missions = [row for _, row in activity["missionGroup"] if row["id"] == ACTIVITY_ID]
    themes = [row for _, row in activity["actThemes"] if row["type"] == "ACTIVITY" and row["funcId"] == ACTIVITY_ID]
    mission = stock.only(missions, "活动任务组")
    theme = stock.only(themes, "活动入口主题")
    battle_end, reward_end = basic["endTime"], basic["rewardEndTime"]
    if mission["endTs"] != reward_end or theme["endTs"] != battle_end:
        raise stock.StockError("活动入口或任务组窗口与活动基础窗口不一致。")
    stage_table = const_json_loader[STAGE_TABLE]
    zone_table = const_json_loader[ZONE_TABLE]
    zone_ids = {zone for zone, owner in activity["zoneToActivity"] if owner == ACTIVITY_ID}

    def shared_ends(ids, rows):
        return {
            key: (rows[key]["startTs"], battle_end)
            for key in sorted(ids)
            if key in rows and rows[key] is not None and rows[key]["endTs"] == battle_end
        }

    zones = shared_ends(zone_ids, zone_table["zoneValidInfo"])
    stages = shared_ends(
        (key for key, row in stage_table["stages"] if row["zoneId"] in zone_ids and row["stageType"] == "ACTIVITY"),
        stage_table["stageValidInfo"],
    )
    if not zones or not stages:
        raise stock.StockError("活动缺少可延长窗口的区域或关卡。")
    points = activity["syncPoints"]
    sync_points = tuple(value for _, value in points[ACTIVITY_ID]) if ACTIVITY_ID in points else ()
    return _Windows(
        basic["startTime"], battle_end, reward_end, basic["templateShopId"],
        mission["startTs"], tuple(value for _, value in mission["missionIds"]),
        theme["id"], theme["startTs"], theme["itemId"], sync_points, zones, stages,
    )


def _references(data, keys):
    targets = set()
    for key in keys:
        raw = key.encode()
        marker = pack("<I", len(raw)) + raw + b"\0"
        pos = data.find(marker)
        while pos >= 0:
            targets.add(pos)
            pos = data.find(marker, pos + 1)
    return stock.references(data, targets)


def _vector(data, slot, length, item_size):
    if slot is not None and 0 <= slot <= len(data) - 4:
        target = stock.target(data, slot)
        if target + 4 + length * item_size <= len(data) and stock.uint(data, target) == length:
            return range(target + 4, target + 4 + length * item_size, item_size)
    return ()


def _text_at(data, slot, text):
    if slot is None or not 0 <= slot <= len(data) - 4:
        return False
    target = stock.target(data, slot)
    encoded = text.encode()
    return data[target:target + 5 + len(encoded)] == pack("<I", len(encoded)) + encoded + b"\0"


def _has_strings(data, table, slots, expected):
    for offset in slots:
        elements = _vector(data, table + offset, len(expected), 4)
        if elements and all(_text_at(data, item, text) for item, text in zip(elements, expected)):
            return True
    return False


def _activity_row(data, refs, key, times, *, strings=(), mission_ids=()):
    rows = []
    for table, slots in stock.string_tables(data, refs, key).items():
        if not all(stock.string_slots(data, table, slots, text) for text in strings):
            continue
        if mission_ids and not _has_strings(data, table, slots, mission_ids):
            continue
        fields = [stock.int64_slots(data, table, slots, timestamp) for timestamp in times]
        if all(len(field) == 1 for field in fields):
            rows.append(tuple(field[0] for field in fields))
    return stock.only(rows, f"{key} 的活动窗口")


def _dict_value(data, table, key):
    key_slot = stock.field(data, table, 0)
    if _text_at(data, key_slot, key):
        value = stock.field(data, table, 1)
        if value is not None and 0 <= value <= len(data) - 4:
            return stock.target(data, value)


def _sync_end(data, refs, key, values, battle_end):
    matches = []
    for table in stock.string_tables(data, refs, key):
        vector = _dict_value(data, table, key)
        if vector is None or vector + 4 + len(values) * 8 > len(data) or stock.uint(data, vector) != len(values):
            continue
        offsets = range(vector + 4, vector + 4 + len(values) * 8, 8)
        if tuple(unpack_from("<q", data, offset)[0] for offset in offsets) == values:
            matches.append(offsets[values.index(battle_end)])
    return stock.only(matches, f"{key} 的活动同步时点")


def _valid_until(data, refs, key, start, end):
    matches = []
    for table in stock.string_tables(data, refs, key):
        value = _dict_value(data, table, key)
        if value is None or value > len(data) - 4:
            continue
        vtable = value - unpack_from("<i", data, value)[0]
        if not 0 <= vtable <= len(data) - 8 or unpack_from("<H", data, vtable)[0] != 8:
            continue
        first, last = (stock.field(data, value, slot) for slot in (0, 1))
        if first is None or last is None or max(first, last) + 8 > len(data):
            continue
        if unpack_from("<q", data, first)[0] == start and unpack_from("<q", data, last)[0] == end:
            matches.append(last)
    return stock.only(matches, f"{key} 的关卡或区域窗口")


def _activity_updates(data, plan, window):
    refs = _references(data, (ACTIVITY_ID, plan.theme_id))
    _, end, reward = _activity_row(data, refs, ACTIVITY_ID, (plan.start, plan.battle_end, plan.reward_end), strings=(plan.shop_id,))
    _, mission_end = _activity_row(data, refs, ACTIVITY_ID, (plan.mission_start, plan.reward_end), mission_ids=plan.mission_ids)
    _, theme_end = _activity_row(data, refs, plan.theme_id, (plan.theme_start, plan.battle_end), strings=(ACTIVITY_ID, plan.token_id))
    changes = [(end, window.battle_end), (reward, window.reward_end), (mission_end, window.reward_end), (theme_end, window.battle_end)]
    if plan.battle_end in plan.sync_points:
        changes.append((_sync_end(data, refs, ACTIVITY_ID, plan.sync_points, plan.battle_end), window.battle_end))
    return changes


def _rewrite(kind, name, bundle, plan, window):
    header, directory, data = gacha_bundle.read_bundle(bundle)
    try:
        if kind == "activity":
            changes = _activity_updates(data, plan, window)
        else:
            rows = plan.zones if kind == "zone" else plan.stages
            refs = _references(data, rows)
            changes = [(_valid_until(data, refs, key, *times), window.battle_end) for key, times in rows.items()]
    except stock.StockError:
        raise
    except (*stock.PARSE_ERRORS, TypeError) as error:
        raise stock.StockError(f"无法定位活动重开的{stock.ASSET_LABELS[kind]}窗口。") from error
    offsets = sorted(offset for offset, _ in changes)
    if any(b - a < 8 for a, b in zip(offsets, offsets[1:])):
        raise stock.StockError(f"活动重开的{stock.ASSET_LABELS[kind]}窗口相互重叠。")
    for offset, timestamp in changes:
        pack_into("<q", data, offset, timestamp)
    return gacha_bundle.pack_asset(name, header, directory, data, stable=True)


def _parent(version, roots):
    base = stock.base_version()
    parent = runtime_assets.publication(version)
    if parent is not None:
        if parent.roots != roots or parent.source_version != base:
            raise stock.StockError("活动重开的父资源版本不属于当前基础资源。")
        return parent.manifest, parent.files
    if version != base:
        raise stock.StockError("活动重开的父资源版本尚未完整发布。")
    return runtime_assets.source_path(base, runtime_assets.MANIFEST_NAME, roots), {}


def _parent_bundle(path, entry):
    name = entry["name"]
    if entry.get("pid"):
        raise stock.StockError(f"活动重开暂无法替换合包中的 {name}。")
    try:
        with ZipFile(path) as archive:
            bundle = archive.read(name)
            size = path.stat().st_size
    except (BadZipFile, KeyError, OSError) as error:
        raise stock.StockError(f"活动重开缺少或无法读取父资源 {name}。") from error
    if size != entry["totalSize"] or not stock.matches_entry(bundle, entry):
        raise stock.StockError(f"活动重开的父资源 {name} 与清单不符。")
    return bundle


def _json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def _publication_identity(version):
    return runtime_assets.generated_path(version, ".published", _MARKER)


def _publication_marker(identity, window):
    return {"identity": identity, "battleEndTime": window.battle_end, "rewardEndTime": window.reward_end}


def _write_publication(parent_version, window, roots, plan):
    base = stock.base_version()
    manifest_path, inherited = _parent(parent_version, roots)
    manifest = json.loads(manifest_path.read_bytes())
    if problem := stock.manifest_problem(manifest, parent_version):
        raise stock.StockError(problem)
    entries = stock.Manifest(manifest)
    selected = []
    for kind in ("activity", "zone", "stage"):
        entry_name = stock.stock_index().locate(kind)
        if entry_name in entries.duplicates or entry_name not in entries.entries:
            raise stock.StockError(f"活动重开的父清单没有唯一的 {entry_name}。")
        filename = get_asset_filename(entry_name)
        path = Path(inherited[filename]) if filename in inherited else runtime_assets.source_path(base, filename, roots)
        entry = entries.entries[entry_name]
        selected.append((kind, entry, filename, _parent_bundle(path, entry)))

    identity = sha256(_json_bytes([
        "side-story-reopen-v1", manifest, asdict(plan), window.battle_end, window.reward_end,
        [sha256(bundle).hexdigest() for _, _, _, bundle in selected],
    ])).hexdigest()
    version = f"{base.rsplit('-', 1)[0]}-{identity[:16]}"
    marker_path = _publication_identity(version)
    marker = _publication_marker(identity, window)
    if ready := runtime_assets.publication(version):
        if ready.roots != roots or not marker_path.is_file() or json.loads(marker_path.read_bytes()) != marker:
            raise stock.StockError("活动重开的资源版本与现有发布版本冲突。")
        if not ready.manifest.is_file() or not all(Path(path).is_file() for path in ready.files.values()):
            raise stock.StockError("活动重开的既有发布缺少必要文件。")
        return version

    replacements = [
        (entry, filename, _rewrite(kind, entry["name"], bundle, plan, window))
        for kind, entry, filename, bundle in selected
    ]
    paths = dict(inherited)
    for entry, filename, archive in replacements:
        opening_crisis_assets.replace_asset_entry(entry, archive)
        path = runtime_assets.generated_path(version, filename)
        gacha_schedule.write_atomic(path, archive)
        paths[filename] = path
    if not all(Path(path).is_file() for path in paths.values()):
        raise stock.StockError("活动重开的父版本缺少已发布资源。")
    manifest["versionId"] = version
    gacha_schedule.write_atomic(marker_path, _json_bytes(marker))
    runtime_assets.freeze_publication(version, _json_bytes(manifest), base, paths)
    return version


def publish_reopen(parent_version, window):
    global _published
    roots = runtime_assets.active_roots()
    if roots.generated is None:
        raise stock.StockError("活动重开需要配置独立的 OBS_ASSET_GENERATED_ROOT。")
    if problem := gacha_schedule.schedule_gate():
        raise stock.StockError(problem)
    try:
        stock.stock_manifest()
        with _publication_lock:
            key = (roots, stock.base_version(), parent_version, window, stock.signature(_parent(parent_version, roots)[0]))
            if _published is not None and _published[0] == key and reopen_publication_ready(_published[1], window):
                return _published[1]
            plan = _windows()
            if (
                type(window.battle_end) is not int or type(window.reward_end) is not int
                or not plan.battle_end < window.battle_end <= window.reward_end < (1 << 63)
                or window.reward_end - window.battle_end != plan.reward_end - plan.battle_end
            ):
                raise stock.StockError("活动重开窗口与当前活动和领奖尾窗不一致。")
            version = _write_publication(parent_version, window, roots, plan)
            _published = key, version
            return version
    except stock.StockError:
        raise
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise stock.StockError("无法读取或写入活动重开的本地资源。") from error


def report_reopen_problem(window, reason):
    global _unavailable
    if reason:
        _unavailable = stock.base_version(), window, reason
        stock.log_off(ITEM_ID, reason)
    elif reopen_publication_problem(window):
        _unavailable = None


def reopen_publication_problem(window):
    if _unavailable is not None and _unavailable[:2] == (stock.base_version(), window):
        return _unavailable[2]
    return None


def reopen_publication_ready(version, window):
    if reopen_publication_problem(window) or gacha_schedule.schedule_gate():
        return False
    try:
        ready = runtime_assets.publication(version)
        if ready is None or ready.source_version != stock.base_version() or not ready.manifest.is_file():
            return False
        marker = json.loads(ready.manifest.with_name(_MARKER).read_bytes())
        identity = marker["identity"]
        return (
            isinstance(identity, str) and identity[:16] == version.rsplit("-", 1)[-1]
            and marker == _publication_marker(identity, window)
            and all(Path(path).is_file() for path in ready.files.values())
        )
    except (OSError, ValueError, KeyError, TypeError):
        return False
