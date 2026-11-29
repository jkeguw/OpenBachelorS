from fastapi import APIRouter, Depends, Request

from ..util.faketime import faketime
from ..util.opening_mission import grant_mission_reward
from ..util.opening_quest import unlock_opening_stages
from ..util.opening_retro import (
    opening_retro_opened,
    opening_retro_reward_supported,
    opening_retro_stars,
    opening_retro_trail,
    unlock_opening_retro,
)
from ..util.operator_reward import award_opening_operator
from ..util.player_data import player_data_decorator
from .bp_mission import require_opening_missions


router = APIRouter(dependencies=[Depends(require_opening_missions)])


@router.post("/retro/unlockRetroBlock")
@player_data_decorator
async def retro_unlockRetroBlock(player_data, request: Request):
    retro_id = (await request.json())["retroId"]
    if not unlock_opening_retro(player_data, retro_id, int(faketime())):
        return {"result": 1}
    unlock_opening_stages(player_data)
    return {"result": 0}


@router.post("/retro/getRetroTrailReward")
@player_data_decorator
async def retro_getRetroTrailReward(player_data, request: Request):
    payload = await request.json()
    retro_id, reward_id = payload["retroId"], payload["rewardId"]
    trail = opening_retro_trail(retro_id)
    items = []
    now = int(faketime())
    if trail is None or now < trail["trailStartTime"]:
        return {"items": items}
    reward = next(
        (row for _, row in trail["trailRewardList"] if row["trailRewardId"] == reward_id),
        None,
    )
    if (
        reward is None or not opening_retro_reward_supported(retro_id, reward)
        or not opening_retro_opened(player_data, retro_id)
        or opening_retro_stars(player_data, trail) < reward["starCount"]
    ):
        return {"items": items}
    trails = player_data["retro"]["trail"]
    if retro_id not in trails:
        trails[retro_id] = {}
    claimed = trails[retro_id]
    if reward_id not in claimed or not claimed[reward_id]:
        item = reward["rewardItem"]
        if item["type"] == "CHAR":
            char_get = award_opening_operator(player_data, item["id"], now)
            items.append({**item.copy(), "charGet": char_get})
        else:
            grant_mission_reward(player_data, item, items)
        claimed[reward_id] = 1
    return {"items": items}
