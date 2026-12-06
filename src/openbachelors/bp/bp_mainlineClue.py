from fastapi import APIRouter
from fastapi import Request

from ..util.opening_mainline_clue import (
    claim_mainline_clues,
    read_mainline_clue,
    refresh_mainline_clues,
    unlock_mainline_clue,
)
from ..util.player_data import player_data_decorator


router = APIRouter()


async def _body(request: Request):
    """The body of the request, read once."""
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    return payload


def _rewards(items):
    """The rewards of a response."""
    return {"items": items, "GetReward": items}


@router.post("/mainlineClue/unlockClue")
@player_data_decorator
async def mainlineClue_unlockClue(player_data, request: Request):
    payload = await _body(request)

    clue_id = payload.get("id") or payload.get("clueId")
    if not isinstance(clue_id, str):
        return {"result": 1, "error": "Unknown clue"}
    if not unlock_mainline_clue(player_data, clue_id):
        return {"result": 1, "error": "The clue is still locked"}
    return {"result": 0, "id": clue_id}


@router.post("/mainlineClue/readClue")
@player_data_decorator
async def mainlineClue_readClue(player_data, request: Request):
    payload = await _body(request)

    clue_id = payload.get("id") or payload.get("clueId")
    if not isinstance(clue_id, str):
        return {"result": 1, "error": "Unknown clue"}
    if not read_mainline_clue(player_data, clue_id):
        return {"result": 1, "error": "The clue is still locked"}
    return {"result": 0, "id": clue_id}


@router.post("/mainlineClue/getRewards")
@player_data_decorator
async def mainlineClue_getRewards(player_data, request: Request):
    payload = await _body(request)

    record_ids = payload.get("ids")
    if isinstance(record_ids, str):
        record_ids = [record_ids]
    if not isinstance(record_ids, list):
        record_ids = []
    wanted = {record_id for record_id in record_ids if isinstance(record_id, str)}

    items = claim_mainline_clues(player_data, wanted)
    return {"result": 0, **_rewards(items)}
