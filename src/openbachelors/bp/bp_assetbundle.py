import os
import json
import logging
from hashlib import md5
from typing import Any
from dataclasses import dataclass
from collections import defaultdict
from pathlib import Path
import asyncio
import re

from fastapi import APIRouter
from fastapi import Request, Response
from fastapi.responses import FileResponse
from fastapi.responses import RedirectResponse
import aiofiles

from ..const.json_const import true, false, null
from ..const.filepath import (
    CONFIG_JSON,
    VERSION_JSON,
    VERSION_WINDOWS_JSON,
    ASSET_DIRPATH,
    TMP_DIRPATH,
)
from ..util.const_json_loader import const_json_loader
from ..resource import gacha_bundle, gacha_history, gacha_linkage_asset, gacha_shop_bundle, runtime_assets, stock_base
from ..gacha import schedule
from ..crisis_v2 import assets as crisis_v2_assets
from ..quest import weekly_supply
from ..util import auto_chess_assets, gacha_windows, gacha_windows_pools
from ..util.mod_loader import mod_loader, mod_windows_loader
from ..resource.inputs import InvalidResource
from ..resource.publications import ResourcePublicationError
from ..resource.state import resource_runtime
from ..util.helper import (
    is_valid_res_version,
    is_valid_asset_filename,
    download_file,
    download_file_with_httpx,
    try_get_filelock,
    release_filelock,
    get_httpx_client,
    get_asset_filename,
)
from ..util.log_helper import IS_DEBUG
from ..const.region import GAME_REGION, GameRegion

router = APIRouter()
logger = logging.getLogger(__name__)


HOT_UPDATE_LIST_JSON = runtime_assets.MANIFEST_NAME
publication_locks = defaultdict(asyncio.Lock)
# The publication of the PC client that is on disk, by the version of the
# resources and the schedule it was built for.
_windows_publications: dict[tuple[str, str], str] = {}
ORIG_ASSET_URL_PREFIX_CN = "https://ak.hycdn.cn"
ORIG_ASSET_URL_PREFIX_EN = "https://ark-us-static-online.yo-star.com"
# The activity table of the client is published with the season of the garrison
# protocol open, so the publication carries it.
AUTO_CHESS_PUBLICATION = (b"auto-chess-display-version",)


match GAME_REGION:
    case GameRegion.GAME_REGION_CN:
        ORIG_ASSET_URL_PREFIX = ORIG_ASSET_URL_PREFIX_CN
    case GameRegion.GAME_REGION_EN:
        ORIG_ASSET_URL_PREFIX = ORIG_ASSET_URL_PREFIX_EN


class DownloadAssetResult:
    @dataclass
    class Response:
        response: Any

    @dataclass
    class HttpStatusCode:
        status_code: int

    @dataclass
    class SendFile:
        file_path: str

    @dataclass
    class Redirect:
        url: str


DownloadAssetResultType = (
    DownloadAssetResult.Response
    | DownloadAssetResult.HttpStatusCode
    | DownloadAssetResult.SendFile
    | DownloadAssetResult.Redirect
)


def get_platform_mod_loader(platform_name):
    match platform_name:
        case "Android":
            return mod_loader
        case "Windows":
            return mod_windows_loader


async def try_mod_result(res_version, asset_filename, src_res_version, platform_name):
    platform_mod_loader = get_platform_mod_loader(platform_name)

    if platform_mod_loader.hot_update_list is None:
        await download_asset(src_res_version, HOT_UPDATE_LIST_JSON, platform_name)
        async with aiofiles.open(
            os.path.join(ASSET_DIRPATH, src_res_version, HOT_UPDATE_LIST_JSON),
            encoding="utf-8",
        ) as f:
            src_hot_update_list = json.loads(await f.read())
        platform_mod_loader.build_hot_update_list(src_hot_update_list)
    if asset_filename == HOT_UPDATE_LIST_JSON:
        hot_update_list = platform_mod_loader.hot_update_list.copy()
        hot_update_list["versionId"] = res_version
        if IS_DEBUG:
            os.makedirs(TMP_DIRPATH, exist_ok=True)
            async with aiofiles.open(
                os.path.join(TMP_DIRPATH, HOT_UPDATE_LIST_JSON),
                "w",
                encoding="utf-8",
            ) as f:
                await f.write(json.dumps(hot_update_list, ensure_ascii=False, indent=4))
        return DownloadAssetResult.Response(response=hot_update_list)

    mod_filename = platform_mod_loader.get_mod_filename_by_asset_filename(
        asset_filename
    )
    if mod_filename is not None:
        mod_filepath = os.path.join(platform_mod_loader.mod_dirpath, mod_filename)
        mod_abs_filepath = os.path.abspath(mod_filepath)
        return DownloadAssetResult.SendFile(file_path=mod_abs_filepath)

    return None


async def download_crisis_asset(res_version, source_version, asset_filename, *, force_local, local_only, prepare):
    cached = crisis_v2_assets.asset_path(res_version, asset_filename)
    if cached.is_file():
        return DownloadAssetResult.SendFile(file_path=cached)
    if asset_filename == HOT_UPDATE_LIST_JSON:
        source = await download_asset(
            source_version, HOT_UPDATE_LIST_JSON, "Android", local_only=local_only, prepare=prepare,
        )
        match source:
            case DownloadAssetResult.SendFile(file_path=file_path):
                if source_version == schedule.base_version():
                    manifest = gacha_bundle.load_stock_manifest(file_path)
                else:
                    manifest = json.loads(Path(file_path).read_bytes())
            case DownloadAssetResult.Response(response=manifest):
                pass
            case _:
                return source
        scripts_name = gacha_linkage_asset.asset_name()
        if scripts_name is None:
            return DownloadAssetResult.HttpStatusCode(status_code=503)
        index, scripts = await asyncio.gather(
            download_asset(
                source_version, get_asset_filename(manifest["manifestName"]), "Android",
                force_local=True, local_only=local_only, prepare=prepare,
            ),
            download_asset(
                source_version, scripts_name, "Android",
                force_local=True, local_only=local_only, prepare=prepare,
            ),
        )
        if not isinstance(index, DownloadAssetResult.SendFile):
            return index
        if not isinstance(scripts, DownloadAssetResult.SendFile):
            return scripts
        result = await asyncio.to_thread(
            crisis_v2_assets.publish_manifest, res_version, manifest, index.file_path, scripts.file_path,
        )
        return DownloadAssetResult.Response(response=result)

    archived = crisis_v2_assets.archive_asset(asset_filename)
    if archived is not None and archived.is_file():
        return DownloadAssetResult.SendFile(file_path=archived)
    return await download_asset(
        source_version, asset_filename, "Android", force_local=force_local, local_only=local_only,
    )


async def download_weekly_supply_asset(res_version, source_version, asset_filename, *, force_local, local_only, prepare):
    asset_name = weekly_supply.asset_name()
    if asset_filename not in (HOT_UPDATE_LIST_JSON, asset_name):
        return await download_asset(
            source_version, asset_filename, "Android", force_local=force_local, local_only=local_only,
        )
    if asset_name is None or not (path := weekly_supply.asset_path()).is_file():
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    if asset_filename == asset_name:
        return DownloadAssetResult.SendFile(file_path=path)

    source = await download_asset(
        source_version, HOT_UPDATE_LIST_JSON, "Android", local_only=local_only, prepare=prepare,
    )
    match source:
        case DownloadAssetResult.SendFile(file_path=file_path):
            async with aiofiles.open(file_path, encoding="utf-8") as f:
                manifest = json.loads(await f.read())
        case DownloadAssetResult.Response(response=manifest):
            pass
        case _:
            return source
    entry = next((row for row in manifest["abInfos"] if row["name"] == weekly_supply.entry_name()), None)
    if entry is None:
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    async with aiofiles.open(path, "rb") as f:
        crisis_v2_assets.replace_asset_entry(entry, await f.read())
    manifest["versionId"] = res_version
    return DownloadAssetResult.Response(response=manifest)


def managed_generated_version(res_version):
    suffix = res_version.removeprefix(crisis_v2_assets.version_prefix())
    return (
        runtime_assets.active_roots().generated is not None
        and suffix != res_version
        and res_version != schedule.base_version()
        and re.fullmatch("[abcdef][0-9a-f]{7}", suffix) is not None
    )


def publication_files(res_version):
    weekly_source = weekly_supply.source_version(res_version)
    crisis_source = crisis_v2_assets.source_version(res_version)
    parent = weekly_source or crisis_source
    inherited = runtime_assets.publication(parent) if parent is not None else None
    files = dict(inherited.files) if inherited else {}
    if weekly_source:
        files[get_asset_filename(weekly_supply.entry_name())] = weekly_supply.asset_path()
        return files

    files.update(
        (path.name, path) for path in runtime_assets.generated_path(res_version).glob("*.dat")
    )
    if crisis_source:
        for season in crisis_v2_assets.published_seasons():
            for name in season.art:
                filename = get_asset_filename(name)
                files[filename] = crisis_v2_assets.archive_asset(filename)
    elif history := gacha_history.revision_history(res_version):
        entries = [history["index"], *history.get("dependencies", ())]
        entries.extend(banner["entry"] for banner in history["banners"])
        for entry in entries:
            filename = get_asset_filename(entry["name"])
            files[filename] = gacha_history.history_asset(res_version, filename)
    return files


async def serve_publication(publication, filename, *, force_local, local_only, prepare=False):
    if prepare and publication.roots.generated != runtime_assets.active_roots().generated:
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    if filename == HOT_UPDATE_LIST_JSON:
        path = publication.manifest
    elif filename in publication.files:
        path = Path(publication.files[filename])
    else:
        return await download_stock_asset(
            publication.source_version, filename, "Android",
            force_local=force_local, local_only=local_only, roots=publication.roots,
        )
    if path.is_file():
        return DownloadAssetResult.SendFile(file_path=path)
    return DownloadAssetResult.HttpStatusCode(status_code=404)


async def prepare_managed_publication(res_version):
    async with publication_locks[res_version]:
        if publication := runtime_assets.publication(res_version):
            return await serve_publication(
                publication, HOT_UPDATE_LIST_JSON, force_local=True, local_only=True, prepare=True,
            )
        result = await download_asset_overlay(
            res_version, HOT_UPDATE_LIST_JSON, "Android", force_local=True, local_only=True, prepare=True,
        )
        match result:
            case DownloadAssetResult.Response(response=manifest):
                data = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode()
            case DownloadAssetResult.SendFile(file_path=file_path):
                data = Path(file_path).read_bytes()
            case _:
                return result
        if json.loads(data).get("versionId") != res_version:
            return DownloadAssetResult.HttpStatusCode(status_code=503)
        try:
            files = publication_files(res_version)
        except stock_base.StockError:
            return DownloadAssetResult.HttpStatusCode(status_code=503)
        if not all(path is not None and Path(path).is_file() for path in files.values()):
            return DownloadAssetResult.HttpStatusCode(status_code=503)
        path = runtime_assets.freeze_publication(res_version, data, schedule.base_version(), files)
        return DownloadAssetResult.SendFile(file_path=path)


async def download_asset(res_version, asset_filename, platform_name, *, force_local=False, local_only=False, prepare=False):
    if not is_valid_res_version(res_version) or not is_valid_asset_filename(
        asset_filename
    ):
        return DownloadAssetResult.HttpStatusCode(status_code=400)

    if platform_name == "Android":
        if runtime := resource_runtime():
            try:
                path = await runtime.download(res_version, asset_filename, local_only=local_only, force_local=force_local)
            except (InvalidResource, ResourcePublicationError, OSError):
                return DownloadAssetResult.HttpStatusCode(status_code=503)
            if isinstance(path, str):
                return DownloadAssetResult.Redirect(url=path)
            if path is not None:
                return DownloadAssetResult.SendFile(file_path=path)
        if publication := runtime_assets.publication(res_version):
            return await serve_publication(
                publication, asset_filename, force_local=force_local, local_only=local_only, prepare=prepare,
            )
        if roots := runtime_assets.explicit_roots(res_version):
            if res_version != const_json_loader[VERSION_JSON]["version"]["resVersion"]:
                path = runtime_assets.explicit_version_path(roots, res_version, asset_filename)
                if path is not None:
                    return DownloadAssetResult.SendFile(file_path=path)
                return DownloadAssetResult.HttpStatusCode(status_code=404)
        if managed_generated_version(res_version):
            if prepare and asset_filename == HOT_UPDATE_LIST_JSON:
                return await prepare_managed_publication(res_version)
            # Older installations may have an exact file still in the shared cache.
            legacy = Path(ASSET_DIRPATH) / res_version / asset_filename
            if legacy.is_file():
                return DownloadAssetResult.SendFile(file_path=legacy)
            return DownloadAssetResult.HttpStatusCode(status_code=404)
        if runtime is not None and runtime.candidate_version(res_version):
            return DownloadAssetResult.HttpStatusCode(status_code=404)

    return await download_asset_overlay(
        res_version, asset_filename, platform_name, force_local=force_local, local_only=local_only, prepare=prepare,
    )


async def download_windows_stock(res_version, asset_filename):
    """The stock PC asset, downloaded once into the shared cache."""
    result = await download_stock_asset(
        res_version, asset_filename, "Windows", force_local=True, local_only=False,
    )
    match result:
        case DownloadAssetResult.SendFile(file_path=file_path):
            return Path(file_path).read_bytes()
        case _:
            return None


async def publish_windows_auto_chess(src_res_version, manifest):
    """Publish the activity table of the PC client with the protocol season open.

    The client reads the seasons of the garrison protocol from the `autoChessData`
    of its own activity table, so the table of the PC client is patched to keep
    the first season of the protocol the current one.
    """
    name = gacha_windows.entry_name_by_hash(
        manifest, stock_base.stock_index().locate("activity"),
    )
    if name is None:
        logger.warning("PC 卫戍协议发布失败：PC 热更新清单里没有活动表资源。")
        return None
    filename = get_asset_filename(name)
    source = await download_windows_stock(src_res_version, filename)
    if source is None:
        logger.warning("PC 卫戍协议发布失败：读不到 PC 活动表资源。")
        return None
    try:
        member = await asyncio.to_thread(auto_chess_assets.build_asset, source, name)
    except (ValueError, stock_base.StockError) as error:
        logger.warning("PC 卫戍协议发布失败：%s", error)
        return None
    asset = gacha_bundle.pack_archive(name, member, stable=True)
    digest = md5(member).hexdigest()
    for entry in manifest["abInfos"]:
        if entry["name"] == name:
            entry.update(hash=digest, md5=digest, totalSize=len(asset), abSize=len(member))
    return {filename: asset}


async def prepare_windows_publication(src_res_version, schedule):
    """Publish the local gacha schedule for the PC client, once at a time.

    The client asks for the version of the resources on every launch, and
    building the publication reads the whole gacha bundle of the PC client, so
    a publication that is already on disk is served from the memory.
    """
    key = (src_res_version, json.dumps(schedule, sort_keys=True))
    async with publication_locks[f"windows-{src_res_version}"]:
        published = _windows_publications.get(key)
        if published is not None and gacha_windows.publication_ready(published):
            return published
        published = await _prepare_windows_publication(src_res_version, schedule)
        if published is not None:
            _windows_publications[key] = published
        return published


async def warm_windows_publication():
    """Publish the PC resources before the client asks for them."""
    if not schedule.schedule_supported():
        return None
    version = const_json_loader[VERSION_WINDOWS_JSON]["version"]["resVersion"]
    return await prepare_windows_publication(version, schedule.load_schedule())


async def _prepare_windows_publication(src_res_version, schedule):
    """Publish the local gacha schedule for the PC client."""
    requested = schedule
    manifest_bytes = await download_windows_stock(src_res_version, HOT_UPDATE_LIST_JSON)
    if manifest_bytes is None:
        logger.warning("PC 卡池发布失败：读不到 PC 热更新清单。")
        return None
    try:
        manifest = json.loads(manifest_bytes)
    except ValueError:
        logger.warning("PC 卡池发布失败：PC 热更新清单无法解析。")
        return None
    try:
        filename = gacha_windows.asset_filename(manifest)
    except stock_base.StockError as error:
        logger.warning("PC 卡池发布失败：%s", error)
        return None
    if filename is None:
        logger.warning("PC 卡池发布失败：PC 热更新清单里没有卡池数据资源。")
        return None
    source = await download_windows_stock(src_res_version, filename)
    if source is None:
        logger.warning("PC 卡池发布失败：读不到 PC 卡池数据资源。")
        return None
    # The pools that the PC resources cannot carry are dropped first; the PC
    # assets are the ones that are checked, not the mobile ones.
    try:
        name = gacha_windows.entry_name(manifest)
        banners = gacha_windows.base_banners(manifest)
        database = gacha_windows.database(source, name)
        schedule = await asyncio.to_thread(
            gacha_windows.effective_schedule, requested, database, banners,
        )
    except (KeyError, ValueError, stock_base.StockError) as error:
        logger.warning("PC 卡池发布失败：%s", error)
        return None
    # The local profession pools are not part of the official table; they come
    # with their own prefabs, so they are published apart from the schedule.
    pools = gacha_windows_pools.selected(requested)
    if not schedule and not pools:
        logger.warning("PC 卡池发布失败：当前 PC 资源没有可发布的卡池。")
        return None
    # The client waits for the version of the resources, so a publication that
    # is already on disk is served without rebuilding it.  The version follows
    # the inputs of the publication, so the client keeps the same one as long
    # as the published files do not change.
    extra = AUTO_CHESS_PUBLICATION + tuple(sorted(pool.id for pool in pools))
    version = gacha_windows.publication_version(schedule, banners, extra)
    if gacha_windows.publication_ready(version):
        return version
    try:
        published, asset, member = gacha_windows.publish(manifest, source, schedule, banners)
    except (ValueError, stock_base.StockError) as error:
        logger.warning("PC 卡池发布失败：%s", error)
        return None
    files = {filename: asset}
    if pools:
        donor = gacha_windows_pools.donor_name(manifest)
        if donor is None:
            logger.warning("PC 职业卡池发布失败：PC 热更新清单里没有卡面模板。")
            return None
        index_archive = await download_windows_stock(
            src_res_version, get_asset_filename(manifest["manifestName"]),
        )
        donor_archive = await download_windows_stock(
            src_res_version, get_asset_filename(donor),
        )
        if index_archive is None or donor_archive is None:
            logger.warning("PC 职业卡池发布失败：读不到 PC 资产索引或卡面模板。")
            return None
        try:
            index_raw = gacha_windows_pools.transport_member(index_archive)
            donor_member = gacha_windows_pools.transport_member(donor_archive)
            published, extra = await asyncio.to_thread(
                gacha_windows_pools.publish, published, index_raw, name, member, donor_member, pools,
            )
        except (KeyError, ValueError, stock_base.StockError) as error:
            logger.warning("PC 职业卡池发布失败：%s", error)
            return None
        files.update(extra)
    activity = await publish_windows_auto_chess(src_res_version, published)
    if activity is not None:
        files.update(activity)
    published["versionId"] = version
    index_entry = next((entry for entry in published["abInfos"] if entry["name"] == published["manifestName"]), None)
    if index_entry is not None:
        index_entry["hash"] = version
    manifest_path = gacha_windows.manifest_path(version)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_bytes(json.dumps(published, ensure_ascii=False, separators=(",", ":")).encode())
    for key, data in files.items():
        gacha_windows.asset_path(version, key).write_bytes(data)
    gacha_windows.asset_path(version, "files.json").write_bytes(json.dumps(sorted(files)).encode())
    logger.warning("PC 卡池发布完成：%s", version)
    return version


async def serve_windows_publication(res_version, asset_filename):
    """The published PC manifest and the published bundles of the local schedule."""
    manifest_path = gacha_windows.manifest_path(res_version)
    if not manifest_path.is_file():
        return None
    if asset_filename == HOT_UPDATE_LIST_JSON:
        return DownloadAssetResult.Response(response=json.loads(manifest_path.read_bytes()))
    path = gacha_windows.published_path(res_version, asset_filename)
    if path is not None:
        return DownloadAssetResult.SendFile(file_path=str(path))
    return None


async def download_asset_overlay(res_version, asset_filename, platform_name, *, force_local, local_only, prepare):
    match platform_name:
        case "Android":
            if schedule.schedule_supported():
                if weekly_source := weekly_supply.source_version(res_version):
                    return await download_weekly_supply_asset(
                        res_version, weekly_source, asset_filename,
                        force_local=force_local, local_only=local_only, prepare=prepare,
                    )
            if crisis_source := crisis_v2_assets.source_version(res_version):
                return await download_crisis_asset(
                    res_version, crisis_source, asset_filename,
                    force_local=force_local, local_only=local_only, prepare=prepare,
                )
            src_res_version = const_json_loader[VERSION_JSON]["version"]["resVersion"]
        case "Windows":
            src_res_version = const_json_loader[VERSION_WINDOWS_JSON]["version"][
                "resVersion"
            ]

    if platform_name == "Windows":
        served = await serve_windows_publication(res_version, asset_filename)
        if served is not None:
            return served

    local_gacha = platform_name == "Android" and schedule.schedule_supported()
    published = local_gacha and gacha_bundle.is_published_version(res_version)
    if local_gacha and not published and gacha_shop_bundle.has_publication(res_version):
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    if published:
        if asset_filename == gacha_bundle.asset_name():
            return DownloadAssetResult.SendFile(file_path=gacha_bundle.asset_path(res_version))
        if asset_filename == gacha_shop_bundle.asset_name():
            shop = gacha_shop_bundle.asset_path(res_version)
            if shop.is_file():
                return DownloadAssetResult.SendFile(file_path=shop)
        historical = gacha_history.history_asset(res_version, asset_filename)
        if historical is not None:
            return DownloadAssetResult.SendFile(file_path=historical)
        if asset_filename == HOT_UPDATE_LIST_JSON:
            base = await download_asset(src_res_version, HOT_UPDATE_LIST_JSON, platform_name, local_only=local_only)
            if isinstance(base, DownloadAssetResult.SendFile):
                manifest = gacha_bundle.load_stock_manifest(base.file_path)
                return DownloadAssetResult.Response(
                    response=gacha_bundle.published_manifest(manifest, res_version)
                )
            return base
        res_version = src_res_version

    if const_json_loader[CONFIG_JSON]["mod"] and res_version != src_res_version:
        mod_result = await try_mod_result(
            res_version, asset_filename, src_res_version, platform_name
        )

        if mod_result is not None:
            return mod_result

        # not found in mod, fall back to src res version
        res_version = src_res_version

    if platform_name == "Windows" and res_version != src_res_version:
        # A published PC version carries only the files it publishes, and the
        # manifest of the publication declares the stock hash of the bundles it
        # does not publish.  Those bundles are still the ones of the stock
        # version, so they are served from there instead of being redirected to
        # the official CDN, which does not know the local version id.
        res_version = src_res_version

    return await download_stock_asset(
        res_version, asset_filename, platform_name, force_local=force_local, local_only=local_only,
    )


async def download_stock_asset(res_version, asset_filename, platform_name, *, force_local, local_only, roots=None):
    if platform_name == "Android":
        cached = runtime_assets.source_path(res_version, asset_filename, roots)
        destination = runtime_assets.download_path(res_version, asset_filename)
    else:
        cached = destination = Path(ASSET_DIRPATH) / res_version / asset_filename
    if cached.is_file():
        return DownloadAssetResult.SendFile(file_path=cached.absolute())
    # Serve old client requests without making a new publication depend on retired roots.
    if platform_name == "Android" and roots is None and not force_local and not local_only:
        for retained in runtime_assets.read_roots()[1:]:
            path = runtime_assets.source_path(res_version, asset_filename, retained)
            if path.is_file():
                return DownloadAssetResult.SendFile(file_path=path.absolute())
    if local_only:
        return DownloadAssetResult.HttpStatusCode(status_code=404)
    url = f"{ORIG_ASSET_URL_PREFIX}/assetbundle/official/{platform_name}/assets/{res_version}/{asset_filename}"

    while not try_get_filelock(url):
        await asyncio.sleep(10)

    try:
        if not destination.is_file():
            if (
                const_json_loader[CONFIG_JSON]["redirect_asset"]
                and asset_filename != HOT_UPDATE_LIST_JSON
                and not force_local
            ):
                return DownloadAssetResult.Redirect(url=url)

            client = get_httpx_client()
            req = await client.head(url)

            if req.status_code != 200:
                return DownloadAssetResult.HttpStatusCode(status_code=404)

            if force_local:
                await download_file_with_httpx(url, asset_filename, str(destination.parent))
            else:
                await download_file(url, asset_filename, str(destination.parent))

        return DownloadAssetResult.SendFile(file_path=destination.absolute())
    finally:
        release_filelock(url)


@router.get(
    "/assetbundle/official/{platform_name}/assets/{res_version}/{asset_filename}"
)
async def assetbundle_official_Android_assets(
    res_version: str, asset_filename: str, platform_name: str, request: Request
):
    result = await download_asset(res_version, asset_filename, platform_name)

    match result:
        case DownloadAssetResult.Response(response=response):
            return response
        case DownloadAssetResult.HttpStatusCode(status_code=status_code):
            return Response(status_code=status_code)
        case DownloadAssetResult.SendFile(file_path=file_path):
            media_type = "application/octet-stream" if asset_filename.endswith(".dat") else None
            return FileResponse(file_path, media_type=media_type)
        case DownloadAssetResult.Redirect(url=url):
            return RedirectResponse(url)
        case _:
            raise AssertionError(result)
