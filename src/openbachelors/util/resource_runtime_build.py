import asyncio
from dataclasses import dataclass, replace
from hashlib import sha256
import json

from . import gacha_schedule, opening_crisis_assets
from .const_json_loader import const_json_loader
from .opening_home_cosmetic_bundles import HOME_BUNDLE_PREFIX, home_bundle_definitions
from .opening_side_story_reopen import ReopenWindow, build_reopen_window
from .resource_inputs import AssetInput, InvalidResource, ResourceUnavailable, run_file_operation
from .resource_jobs import ApplyResources, ResourceJobFailure
from .resource_patch import FieldEdit, ResourcePatchError, _apply_routes, _collect, _order_patches, compose, composition_key
from .resource_patch_cosmetics import cosmetic_compilers, cosmetic_hub_name, cosmetic_patch
from .resource_patch_crisis import crisis_archive_inputs, crisis_member_names, crisis_patch
from .resource_patch_fields import field_compilers
from .resource_patch_gacha import HistoryInput, gacha_inputs, gacha_patch, supported_profession_pools
from .resource_patch_history import (
    ACTIVITY_ASSET_MAP, ACTIVITY_ASSET_MAP_COMPILER, build_history_patch, history_patch_members, history_remote_inputs,
)
from .resource_patch_hub import hub_compilers
from .resource_patch_index import ResourceIndex, read_resource_index
from .resource_patch_rogue import rogue_repair_input, rogue_repair_patch
from .resource_patch_weekly import weekly_patch
from .resource_publications import json_bytes
from .stock_base import StockError


OPTIONAL_INPUT_ERRORS = (InvalidResource, ResourceUnavailable, ResourcePatchError, StockError, OSError)


@dataclass(frozen=True)
class _BuildPlan:
    window: ReopenWindow | None
    stock_members: dict[str, AssetInput]
    histories: tuple[HistoryInput, ...]
    history_remotes: dict[str, AssetInput]
    gacha_catalog: dict
    pool_ids: list[str]
    crisis: dict[str, AssetInput]
    rogue: AssetInput | None
    graph: ResourceIndex
    gift_hub: tuple[str, AssetInput] | None
    gift_reason: str | None


def _requested_settings(settings):
    if not isinstance(settings, dict):
        raise ResourceJobFailure("资源设置必须是对象。", status_code=422, retryable=False)
    try:
        copied = json.loads(json_bytes(settings))
    except (TypeError, ValueError) as error:
        raise ResourceJobFailure("资源设置包含无法保存的值。", status_code=422, retryable=False) from error

    for key in ("weeklySupply", "rogueRepair", "crisis"):
        if type(copied.setdefault(key, False)) is not bool:
            raise ResourceJobFailure(f"资源设置 {key} 必须是开关。", status_code=422, retryable=False)
    schedule = copied.setdefault("gachaSchedule", {})
    if not isinstance(schedule, dict) or any(not pool or mode not in ("open", "closed") for pool, mode in schedule.items()):
        raise ResourceJobFailure("卡池设置只能包含卡池 ID 与开放或关闭状态。", status_code=422, retryable=False)
    retired = schedule.keys() & gacha_schedule.RETIRED_POOLS
    if retired:
        raise ResourceJobFailure("不能调整已退役的卡池：" + ", ".join(sorted(retired)), status_code=409, retryable=False)

    activity = copied.setdefault("sideStoryReopen", None)
    if activity is None:
        return copied, None
    if not isinstance(activity, dict) or not isinstance(activity.get("activityId"), str):
        raise ResourceJobFailure("需要活动 ID 和有效的战斗结束时间。", status_code=422, retryable=False)
    try:
        window = build_reopen_window(activity.get("battleEndTime"), activity["activityId"])
    except ValueError as error:
        raise ResourceJobFailure(str(error), status_code=422, retryable=False) from error
    return copied, window


def _gift_input(sources, stock, index):
    if not home_bundle_definitions():
        return None, None
    try:
        name = cosmetic_hub_name(index)
        return (name, sources.input_for_member(stock, name)), None
    except OPTIONAL_INPUT_ERRORS as error:
        return None, str(error)


def _plan_build(sources, stock, settings, window):
    schedule = settings["gachaSchedule"]
    catalog_path = gacha_schedule.HISTORY_CATALOG
    catalog = const_json_loader[catalog_path].copy() if catalog_path in const_json_loader else {}
    pool_ids = sorted(
        pool for pool in gacha_schedule.table_pool_ids() if pool.lower() in stock.manifest.banners or pool in catalog
    )
    pool_ids.extend(supported_profession_pools(stock.index))
    if unsupported := schedule.keys() - set(pool_ids):
        raise ResourceJobFailure("当前资源不支持卡池：" + ", ".join(sorted(unsupported)), status_code=409, retryable=False)
    gacha_names, histories = gacha_inputs(schedule, stock.manifest, stock.index, catalog=catalog)
    names = set(gacha_names)
    if settings["weeklySupply"]:
        names.add(stock.index.locate("stage"))
    if window is not None:
        names.update(history_patch_members(window, stock.manifest_bytes, stock.raw_index))
    crisis = crisis_archive_inputs() if settings["crisis"] else {}
    if crisis:
        names.update(crisis_member_names(stock.index))
    rogue = rogue_repair_input(stock.manifest_bytes, stock.raw_index, enabled=settings["rogueRepair"])
    graph = read_resource_index(stock.raw_index)
    gift_hub, gift_reason = _gift_input(sources, stock, graph)
    members = {name: sources.input_for_member(stock, name) for name in sorted(names)}
    history_remotes = history_remote_inputs(window) if window is not None else {}
    return _BuildPlan(window, members, histories, history_remotes, catalog, pool_ids, crisis, rogue, graph, gift_hub, gift_reason)


async def _try_optional(sources, asset, progress, *, allow_network=False):
    events = [] if progress is not None else None
    if allow_network and progress is not None:
        progress.resources((asset,))
    try:
        callback = progress.resource if allow_network and progress is not None else events.append if events is not None else None
        acquired = await sources.acquire(asset, allow_network=allow_network, on_progress=callback)
    except OPTIONAL_INPUT_ERRORS as error:
        return None, str(error)
    if progress is not None and not allow_network:
        progress.resources((asset,))
        for event in events:
            progress.resource(event)
    return acquired, None


async def _acquire_inputs(sources, plan, allow_network, progress):
    acquired = {}
    required = [*plan.stock_members.values(), *plan.crisis.values()]
    if plan.rogue is not None:
        required.append(plan.rogue)
    for history in plan.histories:
        alternative = history.local_alternative
        if alternative is not None:
            if alternative not in acquired:
                found, _ = await _try_optional(sources, alternative, progress)
                if found is not None:
                    acquired[alternative] = found
            if alternative in acquired:
                continue
        required.append(history.required)
    required = tuple(dict.fromkeys(required))
    if progress is not None:
        progress.resources((*required, *plan.history_remotes.values()))
    callback = progress.resource if progress is not None else None
    for asset in required:
        if asset not in acquired:
            acquired[asset] = await sources.acquire(asset, allow_network=allow_network, on_progress=callback)

    remote_files = {}
    remotes = tuple(plan.history_remotes.items())
    for offset in range(0, len(remotes), 4):
        batch = remotes[offset:offset + 4]
        outcomes = await asyncio.gather(*(
            sources.acquire(asset, allow_network=allow_network, on_progress=callback) for _, asset in batch
        ), return_exceptions=True)
        for (name, _), result in zip(batch, outcomes, strict=True):
            if isinstance(result, BaseException):
                raise result
            remote_files[name] = result.path

    gift_reason = plan.gift_reason
    if plan.gift_hub is not None:
        _, asset = plan.gift_hub
        if asset not in acquired:
            gift, _ = await _try_optional(sources, asset, progress, allow_network=allow_network and sources.online_bootstrap)
            if gift is None:
                gift_reason = "本机没有已验证的装扮礼包封面索引。"
            else:
                acquired[asset] = gift
    return acquired, remote_files, gift_reason


def _read_object(acquired):
    data = acquired.path.read_bytes()
    if (len(data), sha256(data).hexdigest()) != (acquired.ref.size, acquired.ref.sha256):
        raise InvalidResource("已验证的补丁输入在编译前发生变化。")
    return data


def _projected_index(graph, patches):
    _, _, _, changes = _collect(_order_patches(patches))
    if not changes:
        return graph
    addresses = graph.addresses.copy()
    _apply_routes(addresses, changes)
    return replace(graph, addresses=addresses)


def _cosmetic_result(sources, stock, plan, patches, acquired, members, gift_reason):
    definitions = home_bundle_definitions()
    if not definitions:
        return None, {}, {}
    if gift_reason is None and plan.gift_hub is not None:
        name, asset = plan.gift_hub
        projected = _projected_index(plan.graph, patches)
        try:
            if cosmetic_hub_name(projected) != name:
                raise ResourcePatchError("候选版本的礼包封面索引没有已验证的编译输入。")
            if name not in members:
                members[name] = sources.read_member(stock, name, acquired[asset])
            return cosmetic_patch(projected, members.__getitem__)
        except OPTIONAL_INPUT_ERRORS as error:
            gift_reason = str(error)
    reason = gift_reason or "当前资源索引缺少装扮礼包封面。"
    return None, {}, {HOME_BUNDLE_PREFIX + item["id"]: reason for item in definitions}


def _patches(sources, stock, settings, plan, acquired, remote_files, gift_reason):
    members = {name: sources.read_member(stock, name, acquired[asset]) for name, asset in plan.stock_members.items()}

    def read_history(asset):
        return _read_object(acquired[asset]) if asset in acquired else None

    gacha = gacha_patch(
        settings["gachaSchedule"], stock.manifest, stock.index, members.__getitem__, read_history,
        catalog=plan.gacha_catalog, graph=plan.graph,
    )
    weekly = weekly_patch(stock.index, members.__getitem__, enabled=settings["weeklySupply"])
    history = build_history_patch(
        plan.window, stock.manifest_bytes, stock.raw_index, members.__getitem__, remote_files=remote_files,
    ) if plan.window is not None else None
    crisis = crisis_patch(
        stock.index, members.__getitem__, lambda name: _read_object(acquired[plan.crisis[name]]),
    ) if settings["crisis"] else None
    rogue = rogue_repair_patch(
        stock.manifest_bytes, stock.raw_index, lambda asset: _read_object(acquired[asset]), enabled=settings["rogueRepair"],
    )
    for key, patch in (("gachaSchedule", gacha), ("weeklySupply", weekly), ("sideStoryReopen", history),
                       ("crisis", crisis), ("rogueRepair", rogue)):
        if settings[key] and patch is None:
            raise ResourceJobFailure(f"请求的补丁 {key} 无法应用到当前资源。", status_code=409, retryable=False)

    patches = [patch for patch in (gacha, weekly, history, crisis, rogue) if patch is not None]
    cosmetic, covers, reasons = _cosmetic_result(sources, stock, plan, patches, acquired, members, gift_reason)
    if cosmetic is not None:
        patches.append(cosmetic)
    effective = dict(settings, activeCrisisSeason=opening_crisis_assets.SEASON if crisis is not None else None,
                     cosmeticCovers=covers, cosmeticReasons=reasons, gachaPoolIds=plan.pool_ids)
    return patches, members, effective


def _build_identity(stock, patches, members, compilers):
    field_names = {edit.bundle for patch in patches for edit in patch.operations if isinstance(edit, FieldEdit)}
    digests = {name: sha256(members[name]).hexdigest() for name in field_names}
    key = composition_key(stock.manifest_bytes, stock.raw_index, patches, compilers=compilers, field_member_digests=digests)
    return key, digests


async def build_resource_candidate(publications, sources, settings, *, allow_network=False, progress=None) -> ApplyResources:
    """Prepare a verified candidate and its derived settings without changing the active publication."""
    requested, window = _requested_settings(settings)
    if requested["crisis"] and not opening_crisis_assets.active_season():
        # The client has no supported crisis season, so that patch cannot be
        # built.  Skipping it keeps the rest of the settings, the gacha pool
        # schedule in particular, publishable.
        requested["crisis"] = False
        requested["crisisReason"] = "当前客户端没有受支持的危机合约赛季，已跳过危机合约补丁。"
    if progress is not None:
        progress.phase("checking")
    callback = progress.resource if progress is not None else None
    stock = await sources.load_stock(allow_network=allow_network, on_progress=callback)
    plan = await run_file_operation(_plan_build, sources, stock, requested, window)
    acquired, remote_files, gift_reason = await _acquire_inputs(sources, plan, allow_network, progress)

    if progress is not None:
        progress.phase("compiling")
    patches, members, effective = await run_file_operation(_patches, sources, stock, requested, plan, acquired, remote_files, gift_reason)
    compilers = {**field_compilers(), **hub_compilers(), **cosmetic_compilers(), ACTIVITY_ASSET_MAP: ACTIVITY_ASSET_MAP_COMPILER}
    key, digests = await run_file_operation(_build_identity, stock, patches, members, compilers)
    cached = await run_file_operation(publications.cached_build, key)
    if cached is not None:
        if progress is not None:
            progress.phase("verifying")
        return ApplyResources(cached, effective)

    candidate = await run_file_operation(
        compose, stock.manifest_bytes, stock.raw_index, patches, read_member=members.__getitem__,
        compilers=compilers, field_member_digests=digests, on_compile=progress.compile if progress is not None else None,
    )
    if progress is not None:
        progress.phase("verifying")
    return ApplyResources(await publications.prepare(candidate), effective)
