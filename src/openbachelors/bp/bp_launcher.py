"""Endpoints used by the official Arknights PC launcher and its account service.

The PC client is redirected here by pointing the official host names at
127.0.0.1 (see ``pc-hijack.ps1``).  The launcher spreads its calls over three
official hosts, and this module answers all of them:

* ``launcher.hypergryph.com``   -- launcher API and the web UI batch calls
* ``game-config.hypergryph.com`` -- remote configuration
* ``as.hypergryph.com``          -- account login

The account service hands out the phone number as the login token.  The game
client passes that token on to ``/account/login``, which uses it as the player
name, so logging in with the same phone number as the other clients lands on
the same save file.
"""

import json
import time

from fastapi import APIRouter
from fastapi import Request
from fastapi.responses import JSONResponse

from ..const.filepath import VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..util.server_url import get_server_url


router = APIRouter()

GAME_APP_CODE = "GzD1CpaWgmSq1wew"
LAUNCHER_APP_CODE = "abYeZZ16BPluCFyT"
# The md5 of the installed game package, as reported by the official service.
# The launcher only compares it when it is asked to verify the local files.
GAME_FILES_MD5 = "dfd0e83bf27c2431b2034ae51e9e897a"


def client_version():
    return const_json_loader[VERSION_JSON]["version"]["clientVersion"]


def now_ms():
    return str(int(time.time() * 1000))


def envelope(data=None, msg="OK", status=0, type_="A"):
    return {"data": data if data is not None else {}, "msg": msg, "status": status, "type": type_}


async def read_json(request):
    try:
        return await request.json()
    except (json.JSONDecodeError, ValueError):
        return {}


def game_package(version):
    return {
        "packs": [],
        "total_size": "0",
        "file_path": f"https://ak.hycdn.cn/{GAME_APP_CODE}/{version}/update/1/1/Windows/{version}/files",
        "url": "",
        "md5": "",
        "package_size": "0",
        "file_id": "0",
        "sub_channel": "1",
        "game_files_md5": GAME_FILES_MD5,
        "new_game_files_md5": "",
        "package_type": "ALL_PACKAGE",
    }


def latest_game_rsp(version):
    return {
        "action": 0,
        "version": version,
        "request_version": version,
        "pkg": game_package(version),
        "other_pkgs": [],
        "patch": None,
        "state": 0,
        "launcher_action": 0,
        "pre_patch": None,
        "client_version": client_version(),
        "package_splitting": -1,
        "local_version_tip": 0,
    }


def latest_launcher_rsp(version):
    return {
        "action": 0,
        "version": version,
        "request_version": version,
        "zip_package_url": "",
        "md5": "",
        "package_size": "0",
        "total_size": "0",
        "description": "",
    }


@router.post("/api/proxy/batch_proxy")
async def api_proxy_batch_proxy(request: Request):
    payload = await read_json(request)
    responses = []
    for item in payload.get("proxy_reqs", []):
        kind = item.get("kind")
        if kind == "get_protocol":
            responses.append({
                "kind": "get_protocol",
                "get_protocol": {"dataVersion": "", "protocol": {"version": "0"}},
            })
        elif kind == "get_latest_launcher":
            req = item.get("get_latest_launcher_req", {})
            responses.append({
                "kind": "get_latest_launcher",
                "get_latest_launcher_rsp": latest_launcher_rsp(req.get("version", "")),
            })
        elif kind == "get_latest_game":
            req = item.get("get_latest_game_req", {})
            responses.append({
                "kind": "get_latest_game",
                "get_latest_game_rsp": latest_game_rsp(req.get("version", "")),
            })
        elif kind == "batch_get_latest_game":
            responses.append({
                "kind": "batch_get_latest_game",
                "batch_get_latest_game_rsp": {"latest_games": {}},
            })
        elif kind == "batch_get_launcher_action":
            req = item.get("batch_get_launcher_action_req", {})
            games = {}
            for appcode in req.get("appcodes", []):
                games[appcode] = {"launcher_action": 0}
            responses.append({
                "kind": "batch_get_launcher_action",
                "batch_get_launcher_action_rsp": {"games": games},
            })
    return {"proxy_rsps": responses, "timestamp": now_ms(), "seq": payload.get("seq", "")}


@router.post("/api/proxy/web/batch_proxy")
async def api_proxy_web_batch_proxy(request: Request):
    payload = await read_json(request)
    responses = []
    for item in payload.get("proxy_reqs", []):
        kind = item.get("kind")
        if kind == "get_sidebar":
            responses.append({
                "kind": "get_sidebar",
                "get_sidebar_rsp": {"data_version": "", "sidebars": []},
            })
        elif kind == "get_single_ent":
            responses.append({
                "kind": "get_single_ent",
                "get_single_ent_rsp": {
                    "single_ent": {
                        "version_url": "",
                        "version_md5": "",
                        "jump_url": "",
                        "button_url": "",
                        "button_md5": "",
                        "button_hover_url": "",
                        "button_hover_md5": "",
                        "need_token": False,
                    },
                    "video_single_ent": {
                        "version_url": "",
                        "version_md5": "",
                        "jump_url": "",
                        "button_url": "",
                        "button_md5": "",
                        "button_hover_url": "",
                        "button_hover_md5": "",
                        "need_token": False,
                    },
                },
            })
        elif kind == "get_main_bg_image":
            responses.append({
                "kind": "get_main_bg_image",
                "get_main_bg_image_rsp": {
                    "data_version": "",
                    "main_bg_image": {"url": "", "md5": "", "video_url": ""},
                },
            })
        elif kind == "get_banner":
            responses.append({
                "kind": "get_banner",
                "get_banner_rsp": {"data_version": "", "banners": []},
            })
        elif kind == "get_announcement":
            responses.append({
                "kind": "get_announcement",
                "get_announcement_rsp": {"data_version": "", "tabs": []},
            })
        elif kind == "get_url_config":
            url = get_server_url(request)
            responses.append({
                "kind": "get_url_config",
                "get_url_config_rsp": {
                    "payment_url": f"{url}/ak?hg_token=%s&source_from=sdk",
                    "survey_url": "",
                },
            })
    return {"proxy_rsps": responses, "timestamp": now_ms(), "seq": payload.get("seq", "")}


@router.get("/api/remote_config/103/prod/default/Windows/launcher_intel_microcode_version_detect")
async def api_remote_config_launcher_intel_microcode_version_detect():
    return {"enable_microcode_detect": True}


@router.get("/api/remote_config/103/prod/default/Windows/launcher_nvidia_driver_high_version_warn")
async def api_remote_config_launcher_nvidia_driver_high_version_warn():
    return {
        "warn_version_list": "595.79,595.71",
        "alert_silence_days": 7,
        "enable_high_version_warn": True,
    }


@router.get("/api/remote_config/103/prod/official/Windows/launcher-web-XVTwrlFR")
async def api_remote_config_launcher_web():
    return {
        "cdn": "https://launcher.hycdn.cn/launcher_web/hg/prod/0.2.11_edghnKWZ/build.zip",
        "version": "0.2.11",
    }


def account_data(identifier):
    return {
        "token": identifier,
        "userId": identifier,
        "uid": identifier,
        "channelUid": identifier,
        "nickname": identifier,
        "name": identifier,
        "bindPhone": True,
        "isBindPhone": True,
        "areaCode": "86",
        "countryCode": "86",
        "email": "",
        "verifyPhone": identifier,
    }


@router.post("/user/auth/v1/token_by_phone_password")
async def user_auth_v1_token_by_phone_password(request: Request):
    payload = await read_json(request)
    phone = payload.get("phone") or payload.get("phoneNumber") or ""
    if not phone:
        return envelope(None, "invalid phone", 100, "C1")
    return envelope(account_data(phone))


@router.post("/user/auth/v2/token_by_phone_code")
async def user_auth_v2_token_by_phone_code(request: Request):
    payload = await read_json(request)
    phone = payload.get("phone") or payload.get("phoneNumber") or ""
    if not phone:
        return envelope(None, "invalid phone", 100, "C1")
    return envelope(account_data(phone))


@router.post("/user/auth/v1/token_by_email_password")
async def user_auth_v1_token_by_email_password(request: Request):
    payload = await read_json(request)
    email = payload.get("email") or ""
    if not email:
        return envelope(None, "invalid email", 100, "C1")
    return envelope(account_data(email))


@router.post("/user/auth/v1/logout")
async def user_auth_v1_logout():
    return envelope()


@router.post("/user/info/v1/basic")
async def user_info_v1_basic(request: Request):
    payload = await read_json(request)
    identifier = payload.get("token") or payload.get("phone") or ""
    data = account_data(identifier)
    data.update({
        "level": 100,
        "avatar": "",
        "medal": [],
        "isRealName": True,
        "canModifyLevel": True,
        "isEmailVerified": True,
    })
    return envelope(data)


@router.post("/user/info/v1/logout")
async def user_info_v1_logout():
    return envelope()


@router.post("/general/v1/send_phone_code")
async def general_v1_send_phone_code(request: Request):
    payload = await read_json(request)
    phone = payload.get("phone") or payload.get("phoneNumber") or ""
    return envelope({"phone": phone, "code": "000000"})


@router.post("/general/v1/gen_scan/login")
async def general_v1_gen_scan_login(request: Request):
    return envelope({"scanId": "00000000-0000-0000-0000-000000000000"})


@router.post("/general/v1/scan_status")
async def general_v1_scan_status(request: Request):
    return envelope({"status": 2, "token": ""})


@router.get("/api/game/get_paid_info")
async def api_game_get_paid_info():
    return {"packs": [], "total_size": "0", "file_path": "", "url": "", "md5": ""}


@router.get("/api/launcher/get_log_upload_params")
async def api_launcher_get_log_upload_params():
    return JSONResponse({}, status_code=404)
