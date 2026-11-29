import os
import json
from typing import Any
from dataclasses import dataclass
import asyncio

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
from ..util import (
    gacha_bundle, gacha_history, gacha_linkage_asset, gacha_schedule, gacha_shop_bundle,
    opening_crisis_assets, opening_weekly_supply,
)
from ..util.mod_loader import mod_loader, mod_windows_loader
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


HOT_UPDATE_LIST_JSON = "hot_update_list.json"
ORIG_ASSET_URL_PREFIX_CN = "https://ak.hycdn.cn"
ORIG_ASSET_URL_PREFIX_EN = "https://ark-us-static-online.yo-star.com"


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


async def download_crisis_asset(res_version, source_version, asset_filename, *, force_local):
    cached = opening_crisis_assets.asset_path(res_version, asset_filename)
    if cached.is_file():
        return DownloadAssetResult.SendFile(file_path=cached)
    if asset_filename == HOT_UPDATE_LIST_JSON:
        source = await download_asset(source_version, HOT_UPDATE_LIST_JSON, "Android")
        match source:
            case DownloadAssetResult.SendFile(file_path=file_path):
                manifest = gacha_bundle.load_stock_manifest(file_path)
            case DownloadAssetResult.Response(response=manifest):
                pass
            case _:
                return source
        index, scripts = await asyncio.gather(
            download_asset(
                source_version, get_asset_filename(manifest["manifestName"]), "Android", force_local=True,
            ),
            download_asset(source_version, gacha_linkage_asset.ASSET_NAME, "Android", force_local=True),
        )
        if not isinstance(index, DownloadAssetResult.SendFile):
            return index
        if not isinstance(scripts, DownloadAssetResult.SendFile):
            return scripts
        result = await asyncio.to_thread(
            opening_crisis_assets.publish_manifest, res_version, manifest, index.file_path, scripts.file_path,
        )
        return DownloadAssetResult.Response(response=result)

    archived = opening_crisis_assets.archive_asset(asset_filename)
    if archived is not None and archived.is_file():
        return DownloadAssetResult.SendFile(file_path=archived)
    return await download_asset(source_version, asset_filename, "Android", force_local=force_local)


async def download_weekly_supply_asset(res_version, source_version, asset_filename, *, force_local):
    path = opening_weekly_supply.asset_path()
    if asset_filename not in (HOT_UPDATE_LIST_JSON, opening_weekly_supply.ASSET_NAME):
        return await download_asset(source_version, asset_filename, "Android", force_local=force_local)
    if not path.is_file():
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    if asset_filename == opening_weekly_supply.ASSET_NAME:
        return DownloadAssetResult.SendFile(file_path=path)

    source = await download_asset(source_version, HOT_UPDATE_LIST_JSON, "Android")
    match source:
        case DownloadAssetResult.SendFile(file_path=file_path):
            async with aiofiles.open(file_path, encoding="utf-8") as f:
                manifest = json.loads(await f.read())
        case DownloadAssetResult.Response(response=manifest):
            pass
        case _:
            return source
    entry = next((row for row in manifest["abInfos"] if row["name"] == opening_weekly_supply.ENTRY_NAME), None)
    if entry is None:
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    async with aiofiles.open(path, "rb") as f:
        opening_crisis_assets.replace_asset_entry(entry, await f.read())
    manifest["versionId"] = res_version
    return DownloadAssetResult.Response(response=manifest)


async def download_asset(res_version, asset_filename, platform_name, *, force_local=False):
    if not is_valid_res_version(res_version) or not is_valid_asset_filename(
        asset_filename
    ):
        return DownloadAssetResult.HttpStatusCode(status_code=400)

    match platform_name:
        case "Android":
            if gacha_schedule.schedule_supported():
                if weekly_source := opening_weekly_supply.source_version(res_version):
                    return await download_weekly_supply_asset(
                        res_version, weekly_source, asset_filename, force_local=force_local,
                    )
            if crisis_source := opening_crisis_assets.source_version(res_version):
                return await download_crisis_asset(
                    res_version, crisis_source, asset_filename, force_local=force_local,
                )
            src_res_version = const_json_loader[VERSION_JSON]["version"]["resVersion"]
        case "Windows":
            src_res_version = const_json_loader[VERSION_WINDOWS_JSON]["version"][
                "resVersion"
            ]

    local_gacha = platform_name == "Android" and gacha_schedule.schedule_supported()
    published = local_gacha and gacha_bundle.is_published_version(res_version)
    if local_gacha and not published and gacha_shop_bundle.has_publication(res_version):
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    if published:
        if asset_filename == gacha_bundle.ASSET_NAME:
            return DownloadAssetResult.SendFile(file_path=gacha_bundle.asset_path(res_version))
        if asset_filename == gacha_shop_bundle.ASSET_NAME:
            shop = gacha_shop_bundle.asset_path(res_version)
            if shop.is_file():
                return DownloadAssetResult.SendFile(file_path=shop)
        historical = gacha_history.history_asset(res_version, asset_filename)
        if historical is not None:
            return DownloadAssetResult.SendFile(file_path=historical)
        if asset_filename == HOT_UPDATE_LIST_JSON:
            base = await download_asset(src_res_version, HOT_UPDATE_LIST_JSON, platform_name)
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

    asset_dirpath = os.path.join(ASSET_DIRPATH, res_version)
    asset_filepath = os.path.join(asset_dirpath, asset_filename)
    asset_abs_filepath = os.path.abspath(asset_filepath)

    url = f"{ORIG_ASSET_URL_PREFIX}/assetbundle/official/{platform_name}/assets/{res_version}/{asset_filename}"

    while not try_get_filelock(url):
        await asyncio.sleep(10)

    try:
        if not os.path.isfile(asset_filepath):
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
                await download_file_with_httpx(url, asset_filename, asset_dirpath)
            else:
                await download_file(url, asset_filename, asset_dirpath)

        return DownloadAssetResult.SendFile(file_path=asset_abs_filepath)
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
            return FileResponse(file_path)
        case DownloadAssetResult.Redirect(url=url):
            return RedirectResponse(url)
        case _:
            raise AssertionError(result)
