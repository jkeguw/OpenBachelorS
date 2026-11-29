import asyncio
import json
import logging
from datetime import datetime, timezone
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from zipfile import BadZipFile, ZipFile

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, FiniteFloat, StrictBool, StrictInt

from ..const.filepath import CHARACTER_TABLE
from ..util import admin_backup, admin_gacha, admin_graduation, admin_mail, admin_players, admin_shop_bundles
from ..util import gacha_bundle, gacha_history, gacha_linkage_asset, gacha_schedule, gacha_shop_bundle
from ..util import opening_weekly_supply, runtime_assets
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_asset_filename, is_valid_asset_filename
from ..util.opening_draw_history import DRAW_HISTORY_LIMIT, group_draw_history, list_draw_history
from ..util.opening_drops import STAGE_DROPS_PATH, load_stage_drop_multiplier
from ..util.player_data import is_opening_mode
from .bp_assetbundle import DownloadAssetResult, HOT_UPDATE_LIST_JSON, download_asset
from .bp_config import prepare_android_assets


WEB_ROOT = Path(__file__).resolve().parents[1] / "web" / "admin"
logger = logging.getLogger(__name__)
pool_schedule_lock = asyncio.Lock()
weekly_supply_lock = asyncio.Lock()


def allow_local_admin(request: Request):
    try:
        local_peer = request.client is not None and ip_address(request.client.host).is_loopback
    except ValueError:
        local_peer = False
    if not local_peer or request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise HTTPException(status_code=404)
    if not is_opening_mode():
        raise HTTPException(status_code=404, detail="网页后台需要开荒存档模式。")


router = APIRouter(
    prefix="/admin", dependencies=[Depends(allow_local_admin)], include_in_schema=False
)


class Attachment(BaseModel):
    kind: admin_mail.AttachmentKind
    id: str
    count: StrictInt = 1


class MailDraft(BaseModel):
    subject: str
    content: str = ""
    attachments: list[Attachment] = Field(default_factory=list)


class IdentityDraft(BaseModel):
    name: str
    number: str


class PoolEntry(BaseModel):
    id: str
    weight: StrictInt


class PoolDraft(BaseModel):
    rows: list[PoolEntry]


class PoolScheduleDraft(BaseModel):
    mode: Literal["default", "open", "closed"]


class BulkPoolScheduleDraft(BaseModel):
    mode: Literal["default", "open"]


class StageDropDraft(BaseModel):
    # Keep stock per-run reward counts within the client's integer range.
    multiplier: FiniteFloat = Field(ge=0, le=100_000, strict=True)


class WeeklySupplyDraft(BaseModel):
    enabled: StrictBool


class SaveBackupResponse(StreamingResponse):
    def __init__(self, backup, filename):
        self.backup = backup
        super().__init__(
            self.stream_backup(), media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )

    async def stream_backup(self):
        while chunk := self.backup.read(65536):
            yield chunk

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.backup.close()


@router.get("")
async def admin_page():
    return FileResponse(WEB_ROOT / "index.html", media_type="text/html")


@router.get("/assets/{name}")
async def admin_asset(name: Literal["admin.css", "admin.js"]):
    return FileResponse(WEB_ROOT / name)


@router.get("/api/players")
async def players():
    return {"players": await admin_players.list_players()}


@router.get("/api/stage-drops")
async def stage_drop_settings():
    return {"multiplier": float(load_stage_drop_multiplier())}


@router.put("/api/stage-drops")
async def update_stage_drop_settings(draft: StageDropDraft):
    settings = draft.model_dump()
    try:
        await asyncio.to_thread(
            gacha_schedule.write_atomic, STAGE_DROPS_PATH, json.dumps(settings).encode()
        )
    except OSError as error:
        logger.warning("Could not save stage drop settings: %s", error)
        raise HTTPException(status_code=500, detail="保存关卡掉落倍率失败。") from error
    return settings


@router.get("/api/weekly-supply")
async def weekly_supply_settings():
    return {
        "enabled": opening_weekly_supply.configured(),
        "active": opening_weekly_supply.enabled(),
        "unavailableReason": opening_weekly_supply.unavailable_reason(),
    }


@router.put("/api/weekly-supply")
async def update_weekly_supply_settings(draft: WeeklySupplyDraft):
    async with weekly_supply_lock:
        try:
            await asyncio.to_thread(opening_weekly_supply.save_settings, draft.enabled)
        except (BadZipFile, ValueError) as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except OSError as error:
            logger.warning("Could not save the weekly supply setting: %s", error)
            raise HTTPException(status_code=500, detail="保存资源关设置失败。") from error
        return await weekly_supply_settings()


@router.get("/api/backup")
async def download_backup():
    try:
        backup = await admin_backup.create_save_backup()
    except OSError as error:
        logger.warning("Could not create save backup: %s", error)
        raise HTTPException(status_code=500, detail="生成存档备份失败。") from error
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return SaveBackupResponse(backup, f"OpenBachelorS-{stamp}.zip")


@router.post("/api/players/{player_id}/graduate")
async def graduate_player(player_id: str):
    try:
        return await admin_graduation.graduate_player(player_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.warning("Could not replace opening profile for graduation: %s", error)
        raise HTTPException(status_code=500, detail="加载完全体存档失败。") from error


@router.post("/api/players/{player_id}/skip-tutorial")
async def skip_player_tutorial(player_id: str):
    try:
        return await admin_players.skip_player_tutorial(player_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.warning("Could not skip opening tutorial: %s", error)
        raise HTTPException(status_code=500, detail="跳过新手教程失败。") from error


@router.get("/api/players/{player_id}/identity")
async def player_identity(player_id: str):
    try:
        return {"player": await admin_players.get_player_identity(player_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.put("/api/players/{player_id}/identity")
async def update_player_identity(player_id: str, draft: IdentityDraft):
    try:
        return {"player": await admin_players.update_player_identity(player_id, draft.name, draft.number)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/api/players/{player_id}/operators")
async def player_roster(player_id: str):
    try:
        return {"operators": await admin_players.get_player_roster(player_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.get("/api/players/{player_id}/shop-bundle-limits")
async def player_bundle_limits(player_id: str):
    try:
        return {"bundles": await admin_shop_bundles.get_bundle_limits(player_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.delete("/api/players/{player_id}/shop-bundle-limits/{good_id}")
async def reset_player_bundle_limit(player_id: str, good_id: str):
    try:
        return {"bundle": await admin_shop_bundles.reset_bundle_limit(player_id, good_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/api/players/{player_id}/gacha-history")
async def player_gacha_history(player_id: str, grouped: bool = False):
    try:
        history = await list_draw_history(player_id)
        if grouped:
            return group_draw_history(history)
        return {"history": history, "limit": DRAW_HISTORY_LIMIT}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.get("/api/catalog")
async def catalog(kind: admin_mail.AttachmentKind, q: str = "", min_rarity: int = 0):
    try:
        return {"items": admin_mail.search_catalog(kind, q, min_rarity=min_rarity)}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/api/players/{player_id}/mail")
async def player_mail(player_id: str):
    try:
        return {"mail": await admin_mail.list_admin_mail(player_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.post("/api/players/{player_id}/mail", status_code=201)
async def send_mail(player_id: str, draft: MailDraft):
    try:
        mail = await admin_mail.send_admin_mail(
            player_id, draft.subject, draft.content,
            [attachment.model_dump() for attachment in draft.attachments],
        )
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"mail": mail}


@router.get("/api/pools")
async def pools():
    return {"pools": admin_gacha.list_admin_pools()}


def pool_schedule_response(schedule):
    pools = gacha_schedule.list_schedule_pools(schedule, admin_gacha.load_pool_overrides())
    return {"pools": pools}


@router.get("/api/pool-schedules")
async def pool_schedules():
    return pool_schedule_response(gacha_schedule.load_configured_schedule())


async def prepare_historical_pools(version, pools, *, local_only=False):
    stock = (gacha_schedule.BASE_VERSION, gacha_history.BASE_INDEX)
    sources = {}
    requested = {stock: None}
    paths = {}
    linkage_scripts = (gacha_schedule.BASE_VERSION, gacha_linkage_asset.ENTRY_NAME)
    if pools.keys() & gacha_schedule.LINKAGE_NATIVE_UI_POOLS:
        requested[linkage_scripts] = None
    for pool_id, spec in pools.items():
        spec, local_index = gacha_history.preferred_index(pool_id, spec)
        index = spec["version"], spec["index"]
        banner = spec["version"], gacha_history.banner_name(pool_id)
        sources[pool_id] = spec, index, banner
        if local_index is None:
            requested[index] = None
        else:
            paths[index] = local_index
        requested[banner] = None
    dependencies = {
        name: (gacha_history.UNITY2017_SOURCE_VERSION, spec.member)
        for name, spec in gacha_history.archive_dependencies(pools.values()).items()
    }
    for dependency in dependencies.values():
        requested[dependency] = None
    options = {"force_local": True}
    if local_only:
        options["local_only"] = True
    files = await asyncio.gather(*(
        download_asset(asset_version, get_asset_filename(name), "Android", **options)
        for asset_version, name in requested
    ))
    if not all(isinstance(asset, DownloadAssetResult.SendFile) for asset in files):
        raise ValueError("未取得历史卡池的原版预制体与资源索引。")
    paths.update((key, asset.file_path) for key, asset in zip(requested, files))
    archives = {
        pool_id: (spec, paths[index], paths[banner])
        for pool_id, (spec, index, banner) in sources.items()
    }
    dependency_paths = {name: paths[source] for name, source in dependencies.items()}
    metadata = await asyncio.to_thread(
        gacha_history.prepare_history, paths[stock], archives, dependency_paths
    )
    path = gacha_bundle.asset_path(version).with_name("gacha_history.json")
    if linkage_scripts in paths:
        metadata["linkageScripts"] = await asyncio.to_thread(
            gacha_linkage_asset.publish_rule_scripts, paths[linkage_scripts],
            path.with_name(gacha_linkage_asset.ASSET_NAME),
        )
    gacha_schedule.write_atomic(path, json.dumps(metadata).encode())


def require_pool_schedule():
    if not gacha_schedule.schedule_supported():
        raise HTTPException(status_code=409, detail="目前仅支持 2.7.91 安卓指定资源版本的卡池档期。")


async def verify_local_android_manifest(version):
    result = await download_asset(
        version, HOT_UPDATE_LIST_JSON, "Android", force_local=True, local_only=True,
    )
    match result:
        case DownloadAssetResult.SendFile(file_path=path):
            manifest = json.loads(Path(path).read_bytes())
        case DownloadAssetResult.Response(response=manifest):
            pass
        case _:
            raise ValueError("The selected asset manifest is not available offline")
    if (
        not isinstance(manifest, dict)
        or manifest.get("versionId") != version
        or not isinstance(manifest.get("abInfos"), list)
    ):
        raise ValueError("The selected local manifest does not match its resource version")
    index_name = manifest.get("manifestName")
    if (
        not isinstance(index_name, str)
        or Path(index_name).suffix != ".idx"
        or not is_valid_asset_filename(index_name)
        or not any(isinstance(entry, dict) and entry.get("name") == index_name for entry in manifest["abInfos"])
    ):
        raise ValueError("The selected local manifest does not identify a native index")
    index = await download_asset(
        version, get_asset_filename(index_name), "Android", force_local=True, local_only=True,
    )
    if not isinstance(index, DownloadAssetResult.SendFile):
        raise ValueError("The selected native index is not available offline")
    with ZipFile(index.file_path) as archive:
        try:
            index_data = archive.read(index_name)
        except (KeyError, RuntimeError) as error:
            raise ValueError("The selected native index archive is unreadable") from error
    if not index_data:
        raise ValueError("The selected native index is empty")

    publication = runtime_assets.publication(version)
    if publication is not None and not all(Path(path).is_file() for path in publication.files.values()):
        raise ValueError("The selected local publication is incomplete")


async def publish_pool_schedule(schedule, *, local_only=False, save_settings=True):
    try:
        if schedule:
            options = {"force_local": True}
            if local_only:
                options["local_only"] = True
            version = gacha_schedule.resource_version(schedule)
            windows = gacha_schedule.open_contract_shop_windows(schedule)
            prepare_shop = windows and not gacha_bundle.is_published_version(version, require_shop=True)
            if prepare_shop:
                gacha_shop_bundle.mark_publication(version, ready=False)
            base_version = gacha_schedule.BASE_VERSION
            manifest = await download_asset(base_version, HOT_UPDATE_LIST_JSON, "Android", **options)
            if not isinstance(manifest, DownloadAssetResult.SendFile):
                raise ValueError("未取得原始热更新清单。")
            stock_manifest = gacha_bundle.load_stock_manifest(manifest.file_path)
            if gacha_schedule.needs_linkage_script_asset(schedule) and not any(
                entry["name"] == gacha_linkage_asset.ENTRY_NAME for entry in stock_manifest["abInfos"]
            ):
                raise ValueError("原始热更新清单缺少寻访脚本资源。")
            source = await download_asset(base_version, gacha_bundle.ASSET_NAME, "Android", **options)
            if not isinstance(source, DownloadAssetResult.SendFile):
                raise ValueError("未取得原始卡池资源。")
            if prepare_shop:
                if not any(entry["name"] == gacha_shop_bundle.ENTRY_NAME for entry in stock_manifest["abInfos"]):
                    raise ValueError("原始热更新清单缺少寻访数据契约交换所资源。")
                shop_source = await download_asset(base_version, gacha_shop_bundle.ASSET_NAME, "Android", **options)
                if not isinstance(shop_source, DownloadAssetResult.SendFile):
                    raise ValueError("未取得原始寻访数据契约交换所资源。")
                await asyncio.to_thread(gacha_shop_bundle.publish_shop_bundle, shop_source.file_path, version, windows)
            historical = gacha_schedule.history_catalog()
            opened = {
                key: historical[key] for key, mode in schedule.items()
                if mode == "open" and key in historical
            }
            if opened:
                if local_only:
                    await prepare_historical_pools(version, opened, local_only=True)
                else:
                    await prepare_historical_pools(version, opened)
            gacha_bundle.publish_asset(source.file_path, schedule, stock_manifest)
            if prepare_shop:
                gacha_shop_bundle.mark_publication(version, ready=True)
        if save_settings:
            if runtime_assets.active_roots().generated is not None:
                # Prepare the selected manifest without changing any other request's effective schedule.
                with gacha_schedule.preparing_schedule(schedule):
                    runtime_assets.validate_activation()
                    version = (await prepare_android_assets())["resVersion"]
                    await verify_local_android_manifest(version)
            gacha_schedule.write_atomic(gacha_schedule.SCHEDULE_PATH, json.dumps(schedule).encode())
            gacha_schedule.set_effective_schedule(None)
    except (BadZipFile, httpx.HTTPError, OSError, ValueError) as error:
        logger.warning("Could not publish gacha pool schedule: %s", error)
        raise HTTPException(status_code=503, detail="卡池热更新生成失败，原档期已保留。") from error


async def migrate_pool_schedules():
    if not gacha_schedule.schedule_supported():
        return
    async with pool_schedule_lock:
        active = gacha_schedule.load_configured_schedule()
        schedule = gacha_schedule.without_retired_pools(active)
        if schedule != active or schedule_needs_publish(schedule):
            try:
                await publish_pool_schedule(schedule)
            except HTTPException:
                # Keep the previous published revision available if rebuilding it fails.
                return


def schedule_needs_publish(schedule):
    versions = gacha_schedule.resource_versions(schedule)
    return len(versions) > 1 and not gacha_bundle.is_published_version(
        versions[0], require_shop=bool(gacha_schedule.open_contract_shop_windows(schedule)),
    )


@router.put("/api/pool-schedules")
async def save_all_pool_schedules(draft: BulkPoolScheduleDraft):
    require_pool_schedule()
    async with pool_schedule_lock:
        schedule = {pool_id: "open" for pool_id in gacha_schedule.schedule_pools()} if draft.mode == "open" else {}
        if (
            schedule != gacha_schedule.load_configured_schedule()
            or schedule != gacha_schedule.load_schedule()
            or schedule_needs_publish(schedule)
        ):
            await publish_pool_schedule(schedule)
    return pool_schedule_response(schedule)


@router.put("/api/pool-schedules/{pool_id}")
async def save_pool_schedule(pool_id: str, draft: PoolScheduleDraft):
    require_pool_schedule()
    if pool_id not in gacha_schedule.schedule_pools():
        raise HTTPException(status_code=404, detail="找不到可调整档期的卡池。")
    async with pool_schedule_lock:
        active = gacha_schedule.load_configured_schedule()
        schedule = gacha_schedule.without_retired_pools(active)
        if draft.mode == "default":
            schedule.pop(pool_id, None)
        else:
            schedule[pool_id] = draft.mode
        if schedule != active or schedule != gacha_schedule.load_schedule() or schedule_needs_publish(schedule):
            await publish_pool_schedule(schedule)
    return pool_schedule_response(schedule)


@router.get("/api/pools/{pool_id}")
async def pool_override(pool_id: str):
    try:
        rows = admin_gacha.get_pool_override(pool_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到可编辑的标准寻访卡池。") from error
    characters = const_json_loader[CHARACTER_TABLE]
    names = {row["id"]: characters[row["id"]]["name"] for row in rows or ()}
    return {"rows": rows, "names": names}


@router.put("/api/pools/{pool_id}")
async def save_pool_override(pool_id: str, draft: PoolDraft):
    try:
        return {"rows": admin_gacha.set_pool_override(pool_id, [row.model_dump() for row in draft.rows])}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到可编辑的标准寻访卡池。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.delete("/api/pools/{pool_id}")
async def remove_pool_override(pool_id: str):
    try:
        admin_gacha.clear_pool_override(pool_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到可编辑的标准寻访卡池。") from error
    return {"rows": None}
