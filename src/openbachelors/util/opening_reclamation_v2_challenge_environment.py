from copy import deepcopy

from .opening_reclamation_v2_base import PLANTER
from .opening_reclamation_v2_missions import WOOD_EXPEDITIONS, WOOD_ITEM, WOOD_RETURN


def challenge_entry_returns(squads):
    remaining_squads = []
    returned_teams = []
    for squad in squads:
        if squad.get("expeditionId") in WOOD_EXPEDITIONS:
            returned_teams.append(squad["charList"].copy())
        else:
            remaining_squads.append(deepcopy(squad))

    if not returned_teams:
        return remaining_squads, 0, None
    wood_count = WOOD_RETURN * len(returned_teams)
    mission_report = {
        "squad": returned_teams,
        "reward": [{"itemId": WOOD_ITEM, "count": wood_count}],
    }
    return remaining_squads, wood_count, mission_report


def challenge_planter_yield(buildings):
    return sum(row["key"] == PLANTER and row["hpRatio"] > 0 for row in buildings)
