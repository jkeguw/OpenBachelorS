from fastapi import APIRouter
from fastapi import Request

from ..util.player_data import player_data_decorator
from ..util.opening_explore import (
    explore_claim_missions,
    explore_choice_at,
    explore_confirm_pass_target,
    explore_give_up_game,
    explore_group_by_code,
    explore_select_event_option,
    explore_select_init_group,
    explore_select_target_option,
    explore_settle_game,
    explore_target_at,
)
from ..util.opening_mission_archive import (
    MISSION_ARCHIVE_TOPIC,
    claim_mission_archive_node,
    enter_mission_archive,
)


router = APIRouter()


def _first(payload, names, default=None):
    """Read the first field of the request that the client sent."""
    for name in names:
        if name in payload and payload[name] is not None:
            return payload[name]
    return default


def _rewards(items):
    """The rewards of a response.

    The client reads them from `GetReward`, the accessor of the field `rewards`
    of the official response class, and the rest of the server reports them as
    `items`.
    """
    return {"items": items, "rewards": items, "GetReward": items}


async def _body(request):
    """The body of the request, read once."""
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    return payload


@router.post("/mainline/enterCharVoiceRecord")
@player_data_decorator
async def mainline_enterCharVoiceRecord(player_data, request: Request):
    payload = await _body(request)

    topic_id = _first(payload, ("topicId", "topic"))
    items = enter_mission_archive(player_data, topic_id) if isinstance(topic_id, str) else None
    if items is None:
        return {"result": 1, "error": "The archive is not available"}
    return {"result": 0, "topicId": topic_id, **_rewards(items)}


@router.post("/mainline/confirmCharVoiceRecordReward")
@player_data_decorator
async def mainline_confirmCharVoiceRecordReward(player_data, request: Request):
    payload = await _body(request)

    topic_id = _first(payload, ("topicId", "topic"))
    node_id = _first(payload, ("nodeId", "id", "node"))
    if not isinstance(node_id, str):
        return {"result": 1, "error": "Unknown archive node"}
    if not isinstance(topic_id, str):
        topic_id = MISSION_ARCHIVE_TOPIC

    items = claim_mission_archive_node(player_data, node_id, topic_id)
    if items is None:
        return {"result": 1, "error": "The archive node is still locked"}
    return {"result": 0, "topicId": topic_id, "nodeId": node_id, **_rewards(items)}


@router.post("/explore/selectInitGroup")
@player_data_decorator
async def explore_selectInitGroup(player_data, request: Request):
    payload = await _body(request)

    heritage = _first(payload, ("heritage", "heritageAbilities"))
    group_id = _first(payload, ("groupId", "group", "id"))
    if not isinstance(group_id, str):
        group_id = None
    if group_id is None and isinstance(heritage, str):
        group_id = heritage
    if group_id is not None and not group_id.startswith("group_"):
        group_id = explore_group_by_code(group_id) or group_id
    if not isinstance(group_id, str):
        return {"result": 1, "error": "Unknown squad"}

    game = explore_select_init_group(player_data, group_id, heritage)
    if game is None:
        return {"result": 1, "error": "Unknown squad"}
    return {"result": 0}


@router.post("/explore/selectEventChoice")
@player_data_decorator
async def explore_selectEventChoice(player_data, request: Request):
    payload = await _body(request)

    choice_id = _first(payload, ("choiceId", "choiceChose", "choice", "id"))
    if not isinstance(choice_id, str):
        choice_id = explore_choice_at(
            player_data, _first(payload, ("index", "choiceIndex"))
        )
    if not isinstance(choice_id, str):
        return {"result": 1, "error": "Unknown choice"}

    result = explore_select_event_option(player_data, choice_id)
    if result is None:
        return {"result": 1, "error": "The choice is not available"}
    return {"result": 0, **result}


@router.post("/explore/selectTargetChoice")
@player_data_decorator
async def explore_selectTargetChoice(player_data, request: Request):
    payload = await _body(request)

    target_id = _first(payload, ("targetId", "target", "id"))
    if not isinstance(target_id, str):
        target_id = explore_target_at(
            player_data, _first(payload, ("index", "targetIndex"))
        )
    if not isinstance(target_id, str):
        return {"result": 1, "error": "Unknown target"}

    result = explore_select_target_option(player_data, target_id)
    if result is None:
        return {"result": 1, "error": "The target is not available"}
    return {"result": 0, **result}


@router.post("/explore/confirmPassTarget")
@player_data_decorator
async def explore_confirmPassTarget(player_data, request: Request):
    payload = await _body(request)

    target_id = _first(payload, ("targetId", "target", "id"))
    if target_id is not None and not isinstance(target_id, str):
        target_id = None

    result = explore_confirm_pass_target(player_data, target_id)
    if result is None:
        return {"result": 1, "error": "There is no checkpoint to pass"}
    return {"result": 0, **result}


@router.post("/explore/settleGame")
@player_data_decorator
async def explore_settleGame(player_data, request: Request):
    await _body(request)

    result = explore_settle_game(player_data)
    if result is None:
        return {"result": 1, "error": "There is no run to settle"}
    return {"result": 0, "lastGameResult": result}


@router.post("/explore/giveUpGame")
@player_data_decorator
async def explore_giveUpGame(player_data, request: Request):
    await _body(request)

    result = explore_give_up_game(player_data)
    if result is None:
        return {"result": 1, "error": "There is no run to give up"}
    return {"result": 0, "lastGameResult": result}


@router.post("/explore/confirmMission")
@player_data_decorator
async def explore_confirmMission(player_data, request: Request):
    payload = await _body(request)

    mission_id = _first(payload, ("id", "missionId"))
    if not isinstance(mission_id, str):
        return {"result": 1, "error": "Unknown mission"}

    items = explore_claim_missions(player_data, [mission_id])
    return {"result": 0, **_rewards(items)}


@router.post("/explore/confirmMissionList")
@player_data_decorator
async def explore_confirmMissionList(player_data, request: Request):
    payload = await _body(request)

    mission_ids = _first(payload, ("idList", "missionIds", "missionIdList"))
    if isinstance(mission_ids, str):
        mission_ids = [mission_ids]
    if not isinstance(mission_ids, list):
        mission_ids = []

    claimed = [
        mission_id for mission_id in mission_ids if isinstance(mission_id, str)
    ]
    items = explore_claim_missions(player_data, claimed)
    return {"result": 0, "idList": claimed, **_rewards(items)}
