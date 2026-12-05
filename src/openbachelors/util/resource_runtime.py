import asyncio
import logging
import os
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, Request

from ..const.filepath import ASSET_DIRPATH
from . import gacha_schedule, opening_crisis_assets, opening_side_story_reopen, opening_weekly_supply, runtime_assets
from .opening_side_story_frozen import frozen_snapshot_for_activity
from .opening_state_epoch import OPENING_STATE_EPOCH
from .resource_inputs import AcquiredResource, AssetInput, Digest, InvalidResource, ResourceProgress, ResourceUnavailable, run_file_operation
from .resource_jobs import PreparedInputs, ResourceJobConflict, ResourceJobFailure, ResourceJobRequest, ResourceJobs
from .resource_patch import ResourcePatchError
from .resource_patch_crisis import crisis_archive_inputs
from .gacha_professions import POOLS as PROFESSION_POOLS
from .resource_patch_gacha import gacha_inputs, supported_profession_pools
from .resource_patch_rogue import BLACKFLOW_REPAIR, rogue_repair_input
from .resource_publications import RESOURCE_SETTING_KEYS, ResourcePublicationError, ResourcePublications, ResourceRevisionConflict
from .resource_runtime_build import build_resource_candidate
from .resource_runtime_sources import ResourceRuntimeSources, online_bootstrap_enabled, packaged_cdn_input
from .resource_runtime_state import resource_view
from .stock_base import StockError


STATE_ROOT = Path("admin_data")
logger = logging.getLogger(__name__)


def _blackflow_setting():
    setting = os.environ.get("OBS_RESOURCE_BLACKFLOW_REPAIR")
    if setting not in (None, "0", "1"):
        raise ValueError("OBS_RESOURCE_BLACKFLOW_REPAIR must be 0 or 1")
    return None if setting is None else setting == "1"


def _reopen_settings(input):
    end = input.get("battleEndTime")
    activity_id = input.get("activityId", opening_side_story_reopen.ACTIVITY_ID if end is not None else None)
    if activity_id is None:
        if end is not None:
            raise ResourceJobFailure("官方默认活动使用官服结束时间。", status_code=422, retryable=False)
        return None
    if end is None:
        snapshot = frozen_snapshot_for_activity(activity_id)
        if snapshot is None:
            raise ResourceJobFailure("请选择本地活动的关卡结束时间。", status_code=422, retryable=False)
        end = snapshot.window.battle_end
    try:
        window = opening_side_story_reopen.build_reopen_window(end, activity_id)
    except ValueError as error:
        raise ResourceJobFailure(str(error), status_code=422, retryable=False) from error
    return {"activityId": window.activity_id, "battleEndTime": window.battle_end}


def _legacy_settings():
    activity = opening_side_story_reopen.configured_reopen()
    old_reopen = opening_side_story_reopen._read_settings()
    if activity is None and old_reopen.get("battleEndTime") is not None:
        raise ResourceJobFailure("当前活动数据无法读取原有重开设置。")
    return {
        "gachaSchedule": gacha_schedule.without_retired_pools(gacha_schedule.load_configured_schedule()),
        "weeklySupply": opening_weekly_supply.configured(),
        "sideStoryReopen": {"activityId": activity.activity_id, "battleEndTime": activity.battle_end} if activity else None,
        "crisis": False,
        "rogueRepair": bool(_blackflow_setting()),
    }


class OpeningResourceRuntime:
    def __init__(self, roots):
        self.publications = ResourcePublications(
            STATE_ROOT, roots[0].generated or Path(ASSET_DIRPATH),
            retained_generated=tuple(root.generated for root in roots[1:] if root.generated is not None),
        )
        self.sources = ResourceRuntimeSources(self.publications.cache, base_version=gacha_schedule.base_version(), roots=roots)
        self.jobs = ResourceJobs(self.publications, self.prepare)
        self.ready = False

    async def start(self):
        active = self.publications.current()
        if active is not None:
            restored = await self.publications.restore_active()
            if restored.base_version != gacha_schedule.base_version():
                raise ResourceJobFailure("已发布资源的基线与当前客户端不符。")
            settings = active.settings.copy()
            repair = _blackflow_setting()
            if repair is not None:
                settings["rogueRepair"] = repair
            applied = await self._apply_startup_draft(active, settings)
            if applied is not None:
                active, settings = applied, applied.settings
            else:
                settings = await self._startup_settings(settings)
                if settings == active.settings:
                    await self._refresh_profession_choices(active, restored)
        else:
            settings = await self._startup_settings(_legacy_settings(), initial=True)
        if active is None or active.settings != settings:
            try:
                candidate = await build_resource_candidate(
                    self.publications, self.sources, settings, allow_network=active is None and self.sources.online_bootstrap,
                )
            except ResourceUnavailable as error:
                if active is None or settings["rogueRepair"] != active.settings["rogueRepair"]:
                    raise
                logger.warning("Retaining the verified publication while optional resources remain pending: %s", error)
            else:
                revision = active.revision if active is not None else 0
                await self.publications.activate(candidate.frozen, candidate.settings, base_revision=revision, job_id=f"startup:{revision}")
        await self.jobs.recover()
        self.ready = True

    async def _refresh_profession_choices(self, active, restored):
        allowed = active.settings["gachaPoolIds"]
        if not any(pool.id not in allowed and pool.artwork.is_file() for pool in PROFESSION_POOLS.values()):
            return
        try:
            stock = await self.sources.load_stock(allow_network=False)
            new_choices = [pool for pool in supported_profession_pools(stock.index) if pool not in allowed]
            if new_choices:
                # Adding closed choices changes the admin catalog without changing installed client resources.
                settings = {**active.settings, "gachaPoolIds": [*allowed, *new_choices]}
                await self.publications.activate(
                    restored, settings, base_revision=active.revision, job_id=f"startup-profession-pools:{active.revision}",
                )
        except (ResourceUnavailable, InvalidResource, ResourceRevisionConflict, StockError, OSError) as error:
            logger.warning("Keeping the published pool catalog while profession choices are unavailable: %s", error)

    async def _startup_settings(self, settings, *, initial=False):
        if initial or settings.get("gachaPending"):
            try:
                settings = await self._prepare_saved_schedule(settings, initial=initial)
            except ResourceUnavailable as error:
                if initial:
                    raise
                logger.warning("Keeping the verified publication while saved pools remain pending: %s", error)
        if not settings["crisis"]:
            settings["crisis"] = await self._crisis_available(allow_network=initial and self.sources.online_bootstrap)
        return settings

    async def _apply_startup_draft(self, active, settings):
        try:
            draft = await run_file_operation(self.publications.draft, active)
            if not draft.changes:
                return None
            desired = await self._startup_settings({**settings, **draft.changes})
            candidate = await build_resource_candidate(
                self.publications, self.sources, desired, allow_network=self.sources.online_bootstrap,
            )
            return await self.publications.activate(
                candidate.frozen, candidate.settings, base_revision=active.revision,
                job_id=f"startup-draft:{active.revision}:{draft.revision}", draft_revision=draft.revision,
            )
        except (ResourceJobFailure, ResourceUnavailable, InvalidResource, ResourcePublicationError, ResourcePatchError, StockError, OSError) as error:
            logger.warning("Keeping the verified publication while saved resource settings remain pending: %s", error)
            return None

    async def _crisis_available(self, *, allow_network):
        if not opening_crisis_assets.active_season():
            return False
        try:
            for asset in crisis_archive_inputs().values():
                await self.sources.acquire(asset, allow_network=allow_network)
        except ResourceUnavailable:
            return False
        return True

    async def _prepare_saved_schedule(self, settings, *, initial=False):
        desired = settings["gachaSchedule"] if initial else settings.get("gachaPending", {})
        effective = {} if initial else settings["gachaSchedule"].copy()
        pending, checked = {}, {}

        async def available(asset, *, allow_network=False):
            key = asset, allow_network
            if key not in checked:
                try:
                    await self.sources.acquire(asset, allow_network=allow_network)
                except ResourceUnavailable:
                    checked[key] = False
                else:
                    checked[key] = True
            return checked[key]

        if desired:
            online = initial and self.sources.online_bootstrap
            stock = await self.sources.load_stock(allow_network=online)
            custom_pools = supported_profession_pools(stock.index)
            for pool_id, mode in desired.items():
                if pool_id in PROFESSION_POOLS and pool_id not in custom_pools:
                    logger.warning("%s 所需的卡面或角色表未通过当前资源检查。", pool_id)
                    pending[pool_id] = mode
                    continue
                names, histories = gacha_inputs({pool_id: mode}, stock.manifest, stock.index)
                inputs = [self.sources.input_for_member(stock, name) for name in names]
                for history in histories:
                    if history.local_alternative is None or not await available(history.local_alternative):
                        inputs.append(history.required)
                for asset in inputs:
                    if not await available(asset, allow_network=online):
                        pending[pool_id] = mode
                        break
                else:
                    effective[pool_id] = mode
        return {**settings, "gachaSchedule": effective, "gachaPending": pending}

    async def close(self):
        self.ready = False
        await self.jobs.close()

    async def resource_settings(self, change=None):
        if change is None:
            active = await run_file_operation(self.publications.current)
            if active is None:
                raise ResourceJobFailure("已生效资源尚未就绪。")
            draft = await run_file_operation(self.publications.draft, active)
        else:
            active, draft = await self.publications.stage_settings(
                lambda settings: self.updated_settings(change, settings), scope=change.scope, pool_id=change.input.get("poolId"),
            )
        desired = {**active.settings, **draft.changes}
        return {
            "revision": active.revision,
            "draftRevision": draft.revision,
            "pending": [scope for scope, keys in RESOURCE_SETTING_KEYS.items() if draft.changes.keys() & set(keys)],
            "schedule": {**desired["gachaSchedule"], **desired.get("gachaPending", {})},
            "weeklySupply": desired["weeklySupply"],
            "sideStoryReopen": desired["sideStoryReopen"],
        }

    async def prepare(self, request, active, progress):
        with resource_view(None, None):
            if request.scope == "prepare":
                return await self.prepare_inputs(request.input["assetIds"], active, progress)
            if active is None:
                raise ResourceJobFailure("已生效资源尚未就绪。")
            if request.scope == "rebuild":
                draft = await run_file_operation(self.publications.draft, active)
                if draft.revision != request.input["draftRevision"] or not draft.changes:
                    raise ResourceRevisionConflict("保存的资源设定已更新，请重新确认后重建。")
                settings = {**active.settings, **draft.changes}
            else:
                settings = self.updated_settings(request, active.settings)
            return await build_resource_candidate(self.publications, self.sources, settings, allow_network=True, progress=progress)

    def updated_settings(self, request, settings):
        settings = settings.copy()
        match request.scope:
            case "weekly-supply":
                settings["weeklySupply"] = request.input["enabled"]
            case "side-story-reopen":
                settings["sideStoryReopen"] = _reopen_settings(request.input)
            case "pool-schedules":
                pool_id, mode = request.input.get("poolId"), request.input["mode"]
                allowed = settings["gachaPoolIds"]
                selected = settings["gachaSchedule"].copy()
                pending = settings.get("gachaPending", {}).copy()
                if pool_id is None:
                    selected = {pool: value for pool, value in selected.items() if pool in PROFESSION_POOLS}
                    pending = {pool: value for pool, value in pending.items() if pool in PROFESSION_POOLS}
                    if mode == "open":
                        selected.update((pool, "open") for pool in allowed if pool not in PROFESSION_POOLS)
                elif pool_id not in allowed:
                    raise ResourceJobFailure("找不到可调整档期的卡池。", status_code=404, retryable=False)
                elif mode == "default":
                    selected.pop(pool_id, None)
                else:
                    selected[pool_id] = mode
                pending.pop(pool_id, None)
                settings["gachaSchedule"] = gacha_schedule.without_retired_pools(selected)
                settings["gachaPending"] = pending
        return settings

    async def prepare_inputs(self, asset_ids, active, progress):
        if active is None:
            raise ResourceJobFailure("已生效资源尚未就绪。")
        snapshot = self.publications.snapshot(active.version)
        if snapshot is None:
            raise ResourceJobFailure("已生效的资源版本不可读取。")
        assets, inputs, cached_inputs = {}, {}, {}
        crisis_inputs = {asset.filename: asset for asset in crisis_archive_inputs().values()}
        for asset_id in asset_ids:
            if asset_id == BLACKFLOW_REPAIR.stage:
                stock = await self.sources.load_stock(allow_network=True, on_progress=progress.resource)
                inputs[asset_id] = rogue_repair_input(stock.manifest_bytes, stock.raw_index, enabled=True)
                continue
            download = snapshot.files.get(asset_id)
            if download is None:
                if asset_id in crisis_inputs:
                    inputs[asset_id] = crisis_inputs[asset_id]
                    continue
                raise ResourceJobFailure(f"资源 {asset_id} 未登记。", status_code=404, retryable=False)
            if download.ref is not None:
                path = await asyncio.to_thread(snapshot.cache.read_object, download.ref)
                assets[asset_id] = AcquiredResource(download.ref, path, "冻结版本", cached=True)
                cached_inputs[asset_id] = AssetInput(
                    "Android", snapshot.version, asset_id,
                    transport=(Digest("sha256", download.ref.sha256, download.ref.size),),
                )
            else:
                inputs[asset_id] = self.sources.input_for_download(download, asset_id)
        progress.resources((*cached_inputs.values(), *inputs.values()))
        for descriptor in cached_inputs.values():
            progress.resource(ResourceProgress("available", descriptor, source="冻结版本", cached=True))
        for asset_id, descriptor in inputs.items():
            assets[asset_id] = await self.sources.acquire(descriptor, allow_network=True, on_progress=progress.resource)
        return PreparedInputs(assets)

    async def legacy_save(self, scope, input, revision):
        request = ResourceJobRequest(scope=scope, input=input, baseRevision=revision, requestId=uuid4().hex)
        try:
            job = await self.jobs.submit(request)
        except ResourceJobConflict as error:
            raise HTTPException(409, str(error)) from error
        except ResourceJobFailure as error:
            raise HTTPException(error.status_code, str(error)) from error
        result = await self.jobs.wait(job["jobId"])
        if result is None or result["status"] != "done":
            error = result["error"] if result else None
            if error is None:
                raise HTTPException(503, "资源任务尚未完成。")
            raise HTTPException(error["statusCode"], error["message"])
        committed = await asyncio.to_thread(self.publications.result, job["jobId"])
        if committed is None or (committed.revision, committed.version) != (result["result"]["revision"], result["result"]["resVersion"]):
            raise HTTPException(503, "资源任务的提交记录不可用。")
        return committed

    def candidate_version(self, version):
        prefix = gacha_schedule.base_version().rpartition("-")[0] + "-"
        suffix = version.removeprefix(prefix)
        return version.startswith(prefix) and len(suffix) == 16 and all(char in "0123456789abcdef" for char in suffix)

    async def download(self, version, filename, *, local_only):
        snapshot = await asyncio.to_thread(self.publications.snapshot, version)
        if snapshot is None:
            if self.publications.manages(version):
                raise HTTPException(404, "资源版本未发布。")
            return None
        if filename == runtime_assets.MANIFEST_NAME:
            return snapshot.manifest
        item = snapshot.files.get(filename)
        if item is None:
            raise HTTPException(404, "资源未列入该版本。")
        if item.ref is not None:
            return await asyncio.to_thread(snapshot.cache.read_object, item.ref)
        asset = self.sources.input_for_download(item, filename)
        try:
            result = await self.sources.acquire(asset, allow_network=not local_only)
        except ResourceUnavailable as error:
            raise HTTPException(404 if local_only else 503, str(error)) from error
        return result.path

    async def download_packaged(self, version, filename, *, local_only):
        catalog = runtime_assets.packaged_assets(runtime_assets.SIDE_STORY_RESOURCES.absolute())
        row = catalog.get(f"{version}/{filename}")
        if row is None or "cdnVersion" not in row:
            return None
        try:
            result = await self.sources.acquire(packaged_cdn_input(row), allow_network=not local_only)
        except ResourceUnavailable as error:
            raise HTTPException(404 if local_only else 503, str(error)) from error
        return result.path


def runtime_for_app(app):
    embedded = getattr(app.state, "obc_embedded_runtime", False)
    delivery = getattr(app.state, "obc_delivery", None)
    if embedded and (not isinstance(delivery, dict) or delivery.get("stateEpoch") != OPENING_STATE_EPOCH):
        return None
    if gacha_schedule.base_client_version() != "2.8.01" or not gacha_schedule.schedule_supported():
        return None
    if not embedded and not (os.environ.get("OBS_RESOURCE_MANAGER") == "1" or online_bootstrap_enabled()):
        return None
    roots = runtime_assets.read_roots()
    if embedded and (roots[0].release is None or roots[0].generated is None):
        return None
    return OpeningResourceRuntime(roots)


def require_resource_runtime(request: Request):
    runtime = getattr(request.app.state, "opening_resources", None)
    if runtime is None:
        raise HTTPException(404, "当前服务未启用资源任务。")
    if not runtime.ready:
        raise HTTPException(503, "资源管理器尚未就绪。")
    return runtime


def require_resource_jobs(request: Request):
    runtime = getattr(request.app.state, "opening_resources", None)
    if runtime is None or not runtime.ready:
        raise HTTPException(404, "当前服务未启用资源任务。")
    return runtime.jobs
