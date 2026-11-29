from ..const.filepath import CHARACTER_TABLE
from .const_json_loader import const_json_loader
from .opening_reclamation_v2_economy import add_balance, economy_error
from .opening_reclamation_v2_progress import ASSESSMENT_KEY, record_v2_decisions
from .opening_reclamation_v2_rift import choose_rift_order
from .opening_reclamation_v2_story_progress import choose_story_event
from .opening_reclamation_v2_town_mission import (
    STONE_ITEM, STONE_MISSION_CHOICES, STONE_MISSION_EVENT, STONE_MISSION_NODE,
    STONE_MISSION_SCENE, STONE_RETURN, stone_station_opened,
)


# Both of these descriptions in the pinned table state a return of 28–32 wood.
WOOD_EXPEDITIONS = {"mission_wood_m2_1", "mission_wood_m2_2"}
WOOD_ITEM = "sandbox_1_wood"
WOOD_RETURN = 28
STONE_MISSION_READY_DAY = "opening_reclamation_v2_stone_mission_day"
_STONE_SOURCE = "opening-stone-mission"
_STONE_EXPEDITIONS = set(STONE_MISSION_CHOICES.values())
_EXPEDITION_REWARDS = {
    **dict.fromkeys(WOOD_EXPEDITIONS, (WOOD_ITEM, WOOD_RETURN)),
    **dict.fromkeys(_STONE_EXPEDITIONS, (STONE_ITEM, STONE_RETURN)),
}


def _event_choice(world, request):
    node_id, event_id, choice_id = (
        request.get("nodeId"), request.get("eventId"), request.get("choiceId"),
    )
    if not all(isinstance(key, str) for key in (node_id, event_id, choice_id)):
        return None
    nodes = world.theme["main"]["event"]["node"]
    events = world.detail["eventData"]
    choices = world.detail["eventChoiceData"]
    if node_id not in nodes or event_id not in events or choice_id not in choices:
        return None
    scenes = world.detail["eventSceneData"]
    for _, event in nodes[node_id]:
        scene = event["scene"]
        if event["id"] == event_id and scene in scenes:
            if choice_id in scenes[scene]["choiceIds"].copy():
                return choices[choice_id]


def choose_event(world, request):
    rift_reply = choose_rift_order(world, request)
    if rift_reply is not None:
        return rift_reply
    choice = _event_choice(world, request)
    story_reply = choose_story_event(world, request, choice)
    if story_reply is not None:
        return story_reply
    if choice is None:
        return economy_error("Unknown Reclamation event choice")
    if choice["type"] != "LEAVE" or choice["costAction"] != 0:
        return economy_error("This Reclamation event requires an unavailable story script")
    return {"success": True, "items": [], "finish": True}


def _mission_rows(theme):
    if "mission" in theme and theme["mission"] is not None:
        return theme["mission"]["squad"].copy()
    return []


def _stone_mission_row(row):
    return (
        row.get("nodeId") == STONE_MISSION_NODE
        and row.get("eventId") == STONE_MISSION_EVENT
        and row.get("expeditionId") in _STONE_EXPEDITIONS
    )


def refresh_v2_stone_mission(theme, ready_day):
    if ready_day is None:
        return
    main = theme["main"]
    day = main["game"]["day"]
    nodes = main["event"]["node"]
    rows = nodes[STONE_MISSION_NODE].copy() if STONE_MISSION_NODE in nodes else []
    other_events = [row for row in rows if (row.get("src") or {}).get("id") != _STONE_SOURCE]
    has_offer = len(other_events) != len(rows)
    if day < ready_day or any(_stone_mission_row(row) for row in _mission_rows(theme)):
        if has_offer:
            nodes[STONE_MISSION_NODE] = other_events
    elif not has_offer:
        occupied = {row["instId"] for pins in nodes.copy().values() for row in pins if "instId" in row}
        # Keep the next offer distinct after removing the prior day's pin.
        instance = ready_day * 1000
        while instance in occupied:
            instance += 1
        nodes[STONE_MISSION_NODE] = [*rows, {
            "id": STONE_MISSION_EVENT, "scene": STONE_MISSION_SCENE,
            "src": {"type": 2, "id": _STONE_SOURCE}, "day": day, "instId": instance,
        }]


def finish_stone_mission_battle(world, rows):
    if STONE_MISSION_READY_DAY not in world.extra and stone_station_opened(rows):
        day = world._game()["day"]
        world.extra[STONE_MISSION_READY_DAY] = day
        refresh_v2_stone_mission(world.theme, day)


def _supply_operators(theme):
    if "supply" in theme and theme["supply"] is not None:
        return theme["supply"]["char"].copy()
    return []


def _available_operators(player_data, theme, requested, *, other=()):
    if not isinstance(requested, list) or any(type(char) is not int for char in requested):
        return False
    if len(set(requested)) != len(requested):
        return False
    roster = player_data["troop"]["chars"]
    busy = set(theme["troop"]["usedChar"].copy()) | set(other)
    return all(str(char) in roster and char not in busy for char in requested)


def start_mission(world, request):
    node, event, choice_id = request.get("nodeId"), request.get("eventId"), request.get("choiceId")
    stone_choice = None
    if (node, event) == (STONE_MISSION_NODE, STONE_MISSION_EVENT) and isinstance(choice_id, str):
        stone_choice = STONE_MISSION_CHOICES.get(choice_id)
    choice = _event_choice(world, request)
    ready_day = world.extra.get(STONE_MISSION_READY_DAY)
    if choice is not None and choice["type"] == "MISSION":
        expedition_id = choice["expeditionId"]
    elif stone_choice is not None and ready_day is not None:
        expedition_id = stone_choice
    else:
        return economy_error("Unknown Reclamation expedition")
    if expedition_id not in _EXPEDITION_REWARDS:
        return economy_error("Reclamation expedition reward data is unavailable")
    theme = world.theme
    rows = _mission_rows(theme)
    chars = request.get("charList")
    for row in rows:
        if row.get("nodeId") == node and row.get("eventId") == event:
            if row.get("charList") == chars and row.get("expeditionId") == expedition_id:
                return {"finish": True}
            return economy_error("That Reclamation expedition is already active")
    if choice is None or choice["type"] != "MISSION":
        return economy_error("Unknown Reclamation expedition")
    game = world._game()
    if expedition_id in _STONE_EXPEDITIONS and (
        stone_choice != expedition_id or ready_day is None or game["day"] < ready_day
    ):
        return economy_error("Reclamation expedition is unavailable")
    unavailable = _supply_operators(theme)
    for row in rows:
        unavailable.extend(row.get("charList", []))
    info = world.detail["expeditionData"][expedition_id]
    if not _available_operators(world.player_data, theme, chars, other=unavailable):
        return economy_error("Invalid Reclamation expedition operators")
    if len(chars) != info["charCnt"]:
        return economy_error("Wrong Reclamation expedition squad size")
    operators = world.player_data["troop"]["chars"]
    catalogue = const_json_loader[CHARACTER_TABLE]
    professions = set(info["professions"].copy())
    for char in chars:
        operator = operators[str(char)]
        if (
            operator["evolvePhase"] < info["minEliteRank"]
            or catalogue[operator["charId"]]["profession"] not in professions
        ):
            return economy_error("Reclamation expedition operator requirement is incomplete")
    cook = theme["cook"]
    if game["ap"] < info["costAction"] or cook["drink"] < info["costDrink"]:
        return economy_error("Not enough Reclamation expedition resources")
    game["ap"] -= info["costAction"]
    cook["drink"] -= info["costDrink"]
    record_v2_decisions(world, info["costAction"])
    rows.append({
        "expeditionId": expedition_id, "nodeId": node, "eventId": event,
        "charList": chars, "endDay": game["day"] + info["duration"],
    })
    theme["mission"] = {"squad": rows}
    if expedition_id in _STONE_EXPEDITIONS:
        refresh_v2_stone_mission(theme, ready_day)
    return {"finish": True}


def advance_v2_missions(world, day):
    mission = world.get("mission")
    if not mission:
        return
    squads = mission["squad"]
    completing = [
        row for row in squads
        if (
            row.get("expeditionId") in WOOD_EXPEDITIONS
            or (STONE_MISSION_READY_DAY in world and _stone_mission_row(row))
        ) and row["endDay"] <= day
    ]
    if not completing:
        return
    material = world["bag"]["material"]
    rewards = {}
    for row in completing:
        item, count = _EXPEDITION_REWARDS[row["expeditionId"]]
        add_balance(material, item, count)
        add_balance(rewards, item, count)
        if item == STONE_ITEM:
            world[STONE_MISSION_READY_DAY] = day + 1
    mission["squad"] = [row for row in squads if row not in completing]
    world["main"]["report"]["daily"]["mission"] = {
        "squad": [row["charList"] for row in completing],
        "reward": [{"itemId": item, "count": count} for item, count in rewards.items()],
    }


def _week(world, day):
    days = world.game_const["daysBetweenAssessment"]
    return (day - 1) // days


def set_supply(world, request):
    theme = world.theme
    level = theme["base"]["baseLv"]
    basic = world.detail["basicConst"]
    if level < basic["logisticsUnlockLevel"]:
        return economy_error("Reclamation logistics is locked")
    requested = request.get("charList")
    unavailable = [char for row in _mission_rows(theme) for char in row.get("charList", [])]
    if not _available_operators(world.player_data, theme, requested, other=unavailable):
        return economy_error("Invalid Reclamation logistics operators")
    prior = _supply_operators(theme)
    added = [char for char in requested if char not in prior]
    slot_count = world.detail["baseUpdate"][level - 1]["entryCount"]
    removed = world.checkpoints.get("supply_removals", {})
    week = _week(world, world._game()["day"])
    if any(str(char) in removed and _week(world, removed[str(char)]) == week for char in added):
        return economy_error("That operator can only return in the next Reclamation week")
    if len(prior) + len(added) > slot_count:
        return economy_error("Not enough Reclamation logistics slots")
    if not added:
        return {}
    if (world._game()["day"] - 1) % world.game_const["daysBetweenAssessment"]:
        return economy_error("Assign Reclamation logistics at the start of a week")
    cook = theme["cook"]
    cost = len(added) * basic["logisticsDrinkCost"]
    if cook["drink"] < cost:
        return economy_error("Not enough Reclamation energy drinks")
    cook["drink"] -= cost
    theme["supply"] = {"unlock": True, "enable": True, "slotCnt": slot_count,
                       "char": [*prior, *added]}
    return {}


def remove_supply(world, request):
    theme = world.theme
    char = request.get("charInstId")
    assigned = _supply_operators(theme)
    if type(char) is not int or char not in assigned:
        return economy_error("Unknown Reclamation logistics operator")
    assigned.remove(char)
    theme["supply"]["char"] = assigned
    theme["supply"]["enable"] = bool(assigned)
    removals = world.checkpoints.setdefault("supply_removals", {})
    removals[str(char)] = world._game()["day"]
    world.extra[ASSESSMENT_KEY] = world.checkpoints
    return {}
