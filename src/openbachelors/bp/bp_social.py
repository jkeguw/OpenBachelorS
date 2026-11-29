from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from fastapi import Request

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.opening_base_visits import receive_opening_social_point
from ..util.player_data import is_opening_mode, player_data_decorator
from ..util.opening_social import (
    delete_opening_friend,
    opening_friend_and_sent_lists,
    opening_friend_details,
    opening_sort_friends,
    process_opening_friend_request,
    send_opening_friend_request,
)


router = APIRouter()


async def require_opening_mode():
    if not is_opening_mode():
        raise HTTPException(status_code=404)


opening_router = APIRouter(dependencies=[Depends(require_opening_mode)])


@router.post("/social/getSortListInfo")
@player_data_decorator
async def social_getSortListInfo(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        payload = request_json.get("param") or {}
        return opening_sort_friends(player_data, request_json.get("type", 1), payload.get("nickName", ""))
    return {"result": []}


@router.post("/social/getFriendList")
@player_data_decorator
async def social_getFriendList(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_friend_details(player_data, request_json["idList"], "friends")
    return {"friends": [], "friendAlias": [], "resultIdList": []}


@opening_router.post("/social/searchPlayer")
@player_data_decorator
async def social_searchPlayer(player_data, request: Request):
    payload = await request.json()
    return opening_friend_details(player_data, payload["idList"], "players")


@opening_router.post("/social/getFriendRequestList")
@player_data_decorator
async def social_getFriendRequestList(player_data, request: Request):
    payload = await request.json()
    return opening_friend_details(player_data, payload["idList"], "requestList")


@opening_router.post("/social/getFriendAndRequestSendList")
@player_data_decorator
async def social_getFriendAndRequestSendList(player_data, request: Request):
    return opening_friend_and_sent_lists(player_data)


@opening_router.post("/social/sendFriendRequest")
@player_data_decorator
async def social_sendFriendRequest(player_data, request: Request):
    payload = await request.json()
    return send_opening_friend_request(player_data, payload["friendId"])


@opening_router.post("/social/processFriendRequest")
@player_data_decorator
async def social_processFriendRequest(player_data, request: Request):
    payload = await request.json()
    return process_opening_friend_request(player_data, payload["friendId"], payload["action"])


@opening_router.post("/social/deleteFriend")
@player_data_decorator
async def social_deleteFriend(player_data, request: Request):
    payload = await request.json()
    return delete_opening_friend(player_data, payload["friendId"])


@opening_router.post("/social/receiveSocialPoint")
@player_data_decorator
async def social_receiveSocialPoint(player_data, request: Request):
    return receive_opening_social_point(player_data, int(faketime()))


@router.post("/social/setAssistCharList")
@player_data_decorator
async def social_setAssistCharList(player_data, request: Request):
    request_json = await request.json()

    assist_char_list = request_json["assistCharList"]

    player_data["social"]["assistCharList"] = assist_char_list

    response = {}
    return response


@router.post("/social/setCardShowMedal")
@player_data_decorator
async def social_setCardShowMedal(player_data, request: Request):
    request_json = await request.json()

    player_data["social"]["medalBoard"]["type"] = request_json["type"]
    player_data["social"]["medalBoard"]["custom"] = request_json["customIndex"]
    player_data["social"]["medalBoard"]["template"] = request_json["templateGroup"]

    response = {}
    return response


@router.post("/social/setStarFriendList")
@player_data_decorator
async def social_setStarFriendList(player_data, request: Request):
    request_json = await request.json()

    response = {
        "result": 0,
        "newIdList": [],
    }
    return response


router.include_router(opening_router)
