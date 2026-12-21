"""HTTP state and room setup for the garrison protocol.

The client asks for activity state under ``autoChessPerm``. Solo matches also
need a team socket for room and strategy messages; the battle itself runs on
the client.
"""
from fastapi import APIRouter, Depends, HTTPException, Request

from ..util.faketime import faketime
from ..util.auto_chess_team import AutoChessTeamServer
from ..util.opening_auto_chess import (
    GAME_IN_GAMING,
    GAME_SETTLE,
    POOL_KEY,
    RESULT_NO_SCENE_INFO,
    RESULT_OK,
    battle_info,
    clear_run,
    diy_pool,
    mode_ids,
    pool_changes,
    remove_pool_char,
    run_of,
    set_diy_pool,
    set_pool,
    set_skin,
    skin_voice,
    store_run,
    sync_section,
)
from ..util.player_data import player_data_decorator
from .bp_social import require_opening_mode


router = APIRouter(dependencies=[Depends(require_opening_mode)])


async def _payload(request):
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid request")
    return payload


def _cards(pool):
    """The names of the cards of a chess pool, in the order the client reads them.

    The client reads the cards of a chess pool as a list of names, so the
    names of the cards of the pool are what the service answers with.
    """
    if isinstance(pool, dict):
        return list(pool.keys())
    if isinstance(pool, list):
        names = []
        for card in pool:
            if isinstance(card, dict):
                names.append(card.get("chessId", ""))
            else:
                names.append(str(card))
        return names
    return []


def _mode_of(payload):
    """The mode the player wants to play.

    The client sends the mode of the run in the option of the request, and the
    name of it is the name of the mode of the table of the activity.
    """
    option = payload.get("option")
    option = option if isinstance(option, dict) else {}
    modes = mode_ids()
    for source in (option, payload):
        for key in ("mode", "modeId", "mode_id"):
            mode = source.get(key)
            if isinstance(mode, str) and mode in modes:
                return mode
    return modes[0] if modes else ""


def _player_uid(player_data):
    """The uid of the player, which the status of the player data carries."""
    try:
        return str(player_data["status"]["uid"])
    except (KeyError, TypeError):
        return "123456789"


def _settle_data(player_data, timestamp):
    """The record of a finished run, in the shape the client reads it."""
    run = run_of(player_data) or {}
    return {
        "modeId": run.get("modeId", ""),
        "bandId": run.get("bandId", ""),
        "startTs": run.get("startTs", timestamp),
        "endTs": timestamp,
        "gameFinished": True,
        "isViolation": False,
        "bossRecord": [],
        "onStageChars": [],
        "onStageBond": [],
        "teamInfo": [],
        "recordInfos": {"trophy": 0, "farmCoinDelta": 0, "farmCoin": 0},
    }


@router.post("/autoChessPerm/syncInfo")
@router.post("/autoChessPerm/syncInfo6")
@player_data_decorator
async def auto_chess_sync_info(player_data, request: Request):
    await _payload(request)
    timestamp = int(faketime())
    sync_section(player_data, timestamp)
    return {
        "changed": pool_changes(player_data, timestamp),
        "diyChanged": _cards(diy_pool(player_data)),
        "battleInfo": battle_info(player_data, timestamp),
    }


@router.post("/autoChessPerm/getSceneInfo")
@player_data_decorator
async def auto_chess_get_scene_info(player_data, request: Request):
    await _payload(request)
    run = run_of(player_data)
    scene_id = run.get("sceneId", "") if run else ""
    # A player plays the game on the client, so there is no battle server to
    # connect to.
    return {"result": RESULT_OK, "sceneId": scene_id, "address": "", "token": ""}


@router.post("/autoChessPerm/getGoodList")
@player_data_decorator
async def auto_chess_get_good_list(player_data, request: Request):
    await _payload(request)
    # The table of the activity names the shop of the season but does not hold
    # the goods of the shop, so the shop holds nothing.
    return {
        "goods": [],
        "goodList": [],
        "charGoods": [],
        "trapGoods": [],
        "level": 1,
        "coin": 0,
        "upgradePrice": 0,
        "refreshPrice": 0,
        "isSpecialGoods": 0,
        "freeRefreshCnt": 0,
        "specialRefresh": False,
        "refreshSeq": 0,
        "data": {"shopId": "shop_autochess_permanent", "type": "SHOP_RARITY_GROUP"},
        "nextSyncTime": -1,
    }


@router.post("/autoChessPerm/startMatch")
@router.post("/autoChessPerm/startMatch2")
@player_data_decorator
async def auto_chess_start_match(player_data, request: Request):
    payload = await _payload(request)
    timestamp = int(faketime())
    mode = _mode_of(payload)
    if mode.startswith("mode_multi_"):
        return {"result": RESULT_NO_SCENE_INFO}
    game_id = f"auto_chess_{timestamp}"
    store_run(
        player_data,
        {
            "gameId": game_id,
            "sceneId": f"scene_{game_id}",
            "modeId": mode,
            "bandId": "",
            "status": GAME_IN_GAMING,
            "curRound": 0,
            "startTs": timestamp,
        },
    )
    return {"result": RESULT_OK}


@router.post("/autoChessPerm/multiBattleStart")
@player_data_decorator
async def auto_chess_multi_battle_start(player_data, request: Request):
    await _payload(request)
    return {}


@router.post("/autoChessPerm/multiBattleFinish")
@router.post("/autoChessPerm/multiBattleFinish2")
@player_data_decorator
async def auto_chess_multi_battle_finish(player_data, request: Request):
    await _payload(request)
    return {}


@router.post("/autoChessPerm/settleGame")
@player_data_decorator
async def auto_chess_settle_game(player_data, request: Request):
    await _payload(request)
    timestamp = int(faketime())
    data = _settle_data(player_data, timestamp)
    run = run_of(player_data)
    if run is not None:
        run["status"] = GAME_SETTLE
        run["curRound"] = 0
    return {"result": RESULT_OK, "gameSettleData": data}


@router.post("/autoChessPerm/quitGame")
@router.post("/autoChessPerm/quitGame2")
@player_data_decorator
async def auto_chess_quit_game(player_data, request: Request):
    await _payload(request)
    timestamp = int(faketime())
    clear_run(player_data)
    info = battle_info(player_data, timestamp)
    return {"result": RESULT_OK, "battleInfo": info}


@router.post("/autoChessPerm/setChessPoolDeploy")
@router.post("/autoChessPerm/setChessPoolDeployD")
@player_data_decorator
async def auto_chess_set_chess_pool(player_data, request: Request):
    payload = await _payload(request)
    pool = payload.get("chessPool")
    set_pool(player_data, POOL_KEY, pool if isinstance(pool, dict) else {})
    return {}


@router.post("/autoChessPerm/setChessPoolDiyChar")
@router.post("/autoChessPerm/setChessPoolDiyCharD")
@player_data_decorator
async def auto_chess_set_diy_pool(player_data, request: Request):
    payload = await _payload(request)
    pool = payload.get("diyChessPool")
    # The client reads the picks of the player out of the squad of the
    # player, so the squad is written first: the slots of the own lineup of
    # the player are part of it.
    sync_section(player_data, int(faketime()))
    # The client sends only the slot it changed, so the slots the player
    # filled before are kept.
    set_diy_pool(player_data, pool if isinstance(pool, dict) else {})
    return {}


@router.post("/autoChessPerm/removeChessPoolChar")
@router.post("/autoChessPerm/removeChessPoolChar2")
@player_data_decorator
async def auto_chess_remove_chess_pool_char(player_data, request: Request):
    payload = await _payload(request)
    remove_pool_char(player_data, payload.get("chessId"))
    return {}


@router.post("/autoChessPerm/chooseSkin")
@player_data_decorator
async def auto_chess_choose_skin(player_data, request: Request):
    payload = await _payload(request)
    skin_id = payload.get("skinId")
    if isinstance(skin_id, str) and skin_id:
        set_skin(player_data, skin_id)
    return {}


@router.post("/autoChessPerm/chooseSkinVoice")
@player_data_decorator
async def auto_chess_choose_skin_voice(player_data, request: Request):
    payload = await _payload(request)
    skin_id = payload.get("skinId")
    if isinstance(skin_id, str) and skin_id:
        skin_voice(player_data, skin_id, payload.get("voiceLan"))
    return {}


@router.post("/autoChessPerm/settleLike")
@router.post("/autoChessPerm/settleLike4")
@player_data_decorator
async def auto_chess_settle_like(player_data, request: Request):
    await _payload(request)
    return {}


@router.post("/autoChessPerm/getFriendCharAssistList")
@router.post("/autoChessPerm/getFriendCharAssistListB")
@player_data_decorator
async def auto_chess_get_friend_assist_list(player_data, request: Request):
    await _payload(request)
    return {"assistList": []}


@router.post("/autoChessPerm/setChessPoolAssist")
@router.post("/autoChessPerm/setChessPoolAssistB")
@player_data_decorator
async def auto_chess_set_chess_pool_assist(player_data, request: Request):
    await _payload(request)
    return {}


@router.post("/autoChessPerm/buyGood")
@router.post("/autoChessPerm/buyGoodH")
@player_data_decorator
async def auto_chess_buy_good(player_data, request: Request):
    await _payload(request)
    # The table of the activity does not hold the goods of the shop, so there
    # is nothing to buy.
    return {}


@router.post("/autoChessPerm/recvAccumulativePrize")
@router.post("/autoChessPerm/recvAccumulativePrize2")
@player_data_decorator
async def auto_chess_recv_accumulative_prize(player_data, request: Request):
    await _payload(request)
    return {}


@router.post("/autoChessPerm/report")
@router.post("/autoChessPerm/report2")
@player_data_decorator
async def auto_chess_report(player_data, request: Request):
    await _payload(request)
    return {}


@router.post("/autoChessPerm/startGuideBattle")
@player_data_decorator
async def auto_chess_start_guide_battle(player_data, request: Request):
    await _payload(request)
    return {}


@router.post("/autoChessPerm/finishGuideBattle")
@player_data_decorator
async def auto_chess_finish_guide_battle(player_data, request: Request):
    await _payload(request)
    return {}


@router.post("/autoChessPerm/createTeam")
@player_data_decorator
async def auto_chess_create_team(player_data, request: Request):
    payload = await _payload(request)
    service = getattr(request.app.state, "auto_chess_team_service", None)
    if service is None:
        service = AutoChessTeamServer()
        await service.start()
        request.app.state.auto_chess_team_service = service
    mode_id = payload.get("modeId")
    team = service.create_team(player_data, mode_id)
    return {"result": RESULT_OK, "team": service.team_info(team)}


@router.post("/autoChessPerm/joinTeam")
@player_data_decorator
async def auto_chess_join_team(player_data, request: Request):
    payload = await _payload(request)
    service = getattr(request.app.state, "auto_chess_team_service", None)
    team = service.find_team(payload.get("teamId")) if service is not None else None
    if team is None or team.uid != _player_uid(player_data):
        return {"result": RESULT_OK, "team": _team_info()}
    return {"result": RESULT_OK, "team": service.team_info(team)}


@router.post("/autoChessPerm/queryMatch")
@player_data_decorator
async def auto_chess_query_match(player_data, request: Request):
    await _payload(request)
    service = getattr(request.app.state, "auto_chess_team_service", None)
    team = service.find_player_team(_player_uid(player_data)) if service is not None else None
    info = service.team_info(team) if team is not None else _team_info()
    return {"result": RESULT_OK, "team": info}


def _team_info():
    return {"teamId": "", "serverAddress": "", "serverToken": ""}
