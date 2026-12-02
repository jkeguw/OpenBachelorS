from copy import deepcopy

from .opening_mission import copy_mission_state
from .opening_reclamation_v2_fixed_rift import (
    FIXED_RIFT_ID,
    FIXED_RIFT_MAP_ID,
    FIXED_RIFT_ORDER_NODE,
    MAX_DAYS as FIXED_RIFT_MAX_DAYS,
    build_fixed_rift_dungeon,
    fixed_rift_award,
)
from .opening_reclamation_v2_fixed_rift2 import (
    FIXED_RIFT2_ID,
    FIXED_RIFT2_MAP_ID,
    FIXED_RIFT2_ORDER_NODE,
    FIXED_RIFT2_ORDER_STAGE,
    FIXED_RIFT2_RAID_GROUP,
    MAX_DAYS as FIXED_RIFT2_MAX_DAYS,
    build_fixed_rift2_dungeon,
    fixed_rift2_award,
    fixed_rift2_wave,
)
from .opening_reclamation_v2_fixed_rift2_revisit import fixed2_revisit_award, fixed2_revisit_choice
from .opening_reclamation_v2_fixed_rift3 import (
    FIXED_RIFT3_ID,
    FIXED_RIFT3_MAP_ID,
    FIXED_RIFT3_ORDER_NODE,
    FIXED_RIFT3_ORDER_STAGE,
    FIXED_RIFT3_RAID_GROUP,
    FIXED_RIFT3_RAID_ID,
    MAX_DAYS as FIXED_RIFT3_MAX_DAYS,
    build_fixed_rift3_dungeon,
    fixed_rift3_award,
)
from .opening_reclamation_v2_fixed_rift4 import (
    FIXED_RIFT4_ID,
    FIXED_RIFT4_MAP_ID,
    FIXED_RIFT4_MESSENGER_UIDS,
    FIXED_RIFT4_ORDER_NODE,
    FIXED_RIFT4_ORDER_STAGE,
    FIXED_RIFT4_RAID_GROUP,
    MAX_DAYS as FIXED_RIFT4_MAX_DAYS,
    build_fixed_rift4_dungeon,
    fixed_rift4_award,
)
from .opening_reclamation_v2_fixed_rift5 import (
    FIXED_RIFT5_ID,
    FIXED_RIFT5_MAP_ID,
    FIXED_RIFT5_ORDER_NODE,
    FIXED_RIFT5_ORDER_STAGE,
    MAX_DAYS as FIXED_RIFT5_MAX_DAYS,
    build_fixed_rift5_dungeon,
    fixed_rift5_award,
    fixed_rift5_unavailable,
)
from .opening_reclamation_v2_hunt_rift import (
    HUNT_RIFT_FIRST_GIFT,
    HUNT_RIFT_ID,
    HUNT_RIFT_MAP_ID,
    HUNT_RIFT_TARGET_GROUP,
    HUNT_RIFT_TARGET_STAGE,
    HUNT_RIFT_TARGET_TYPE,
    MAX_DAYS as HUNT_RIFT_MAX_DAYS,
    hunt_rift_award,
    hunt_rift_reservation,
    hunt_rift_runes,
)
from .opening_reclamation_v2_random_rift import (
    RANDOM_RIFT_ID,
    RANDOM_RIFT_MAP_ID,
    RANDOM_RIFT_MAX_DAYS,
    RANDOM_RIFT_RAID_GROUP,
    RANDOM_RIFT_TARGET_STAGE,
    RANDOM_RIFT_TARGET_TYPE,
    random_rift_award,
    random_rift_reservation,
    random_rift_runes,
)
from .opening_reclamation_v2_special import BATTLE_ATTEMPT_KEY, special_error
from .opening_reclamation_v2_variant_rift_map import VARIANT_TARGET_NODE, build_variant_rift_dungeon


FIXED_RIFT_STATE = "opening_reclamation_v2_fixed_rift"
_FIXED_RIFT2_STATE = "opening_reclamation_v2_fixed_rift2"
_RIFT_STATES = {
    FIXED_RIFT_ID: FIXED_RIFT_STATE,
    FIXED_RIFT2_ID: _FIXED_RIFT2_STATE,
    FIXED_RIFT3_ID: "opening_reclamation_v2_fixed_rift3",
    FIXED_RIFT4_ID: "opening_reclamation_v2_fixed_rift4",
    FIXED_RIFT5_ID: "opening_reclamation_v2_fixed_rift5",
}
RIFT_EXTRA_FIELDS = tuple(_RIFT_STATES.values())
VARIANT_RIFT_STATE = "opening_reclamation_v2_variant_rifts"
FIXED_RIFT2_REVISIT_STATE = "opening_reclamation_v2_fixed_rift2_revisit"
_ORDER_SOURCE = "opening-rift-order"
_REAR_NODE = "n918E"
_REAR_STAGE = "sandbox_1_33"
_REVISIT_NPC = "npc_rift_mscskt"
_REVISIT_ORDER = "order_rift_fixed"
_RIFT_BADGE = 4
_RIFT_MAIN_SOURCE = 3
_VARIANT_NPCS = {
    "npc_rift_mailbox": RANDOM_RIFT_ID,
    "npc_rift_xbamai_temp": HUNT_RIFT_ID,
    "npc_rift_xbamai": HUNT_RIFT_ID,
}
_VARIANT_MAPS = {
    RANDOM_RIFT_ID: (RANDOM_RIFT_MAP_ID, RANDOM_RIFT_TARGET_STAGE, RANDOM_RIFT_TARGET_TYPE, RANDOM_RIFT_RAID_GROUP),
    HUNT_RIFT_ID: (HUNT_RIFT_MAP_ID, HUNT_RIFT_TARGET_STAGE, HUNT_RIFT_TARGET_TYPE, HUNT_RIFT_TARGET_GROUP),
}
_VARIANT_RESERVATIONS = {RANDOM_RIFT_ID: random_rift_reservation, HUNT_RIFT_ID: hunt_rift_reservation}
_VARIANT_RUNES = {RANDOM_RIFT_ID: random_rift_runes, HUNT_RIFT_ID: hunt_rift_runes}
_VARIANT_AWARDS = {RANDOM_RIFT_ID: random_rift_award, HUNT_RIFT_ID: hunt_rift_award}
_PREVIOUS_RIFTS = {
    FIXED_RIFT2_ID: FIXED_RIFT_ID,
    FIXED_RIFT3_ID: FIXED_RIFT2_ID,
    FIXED_RIFT4_ID: FIXED_RIFT3_ID,
    FIXED_RIFT5_ID: FIXED_RIFT4_ID,
}
_TARGET_COUNTS = {
    FIXED_RIFT2_ID: FIXED_RIFT2_MAX_DAYS - 1, FIXED_RIFT4_ID: len(FIXED_RIFT4_MESSENGER_UIDS),
}
_MAX_DAYS = {
    FIXED_RIFT_MAP_ID: FIXED_RIFT_MAX_DAYS,
    FIXED_RIFT2_MAP_ID: FIXED_RIFT2_MAX_DAYS,
    FIXED_RIFT3_MAP_ID: FIXED_RIFT3_MAX_DAYS,
    FIXED_RIFT4_MAP_ID: FIXED_RIFT4_MAX_DAYS,
    FIXED_RIFT5_MAP_ID: FIXED_RIFT5_MAX_DAYS,
    RANDOM_RIFT_MAP_ID: RANDOM_RIFT_MAX_DAYS,
    HUNT_RIFT_MAP_ID: HUNT_RIFT_MAX_DAYS,
}
_AWARDS = {
    FIXED_RIFT_ID: fixed_rift_award,
    FIXED_RIFT2_ID: fixed_rift2_award,
    FIXED_RIFT3_ID: fixed_rift3_award,
    FIXED_RIFT4_ID: fixed_rift4_award,
    FIXED_RIFT5_ID: fixed_rift5_award,
}
_FIXED_RIFT_SEQUENCE = "opening_reclamation_v2_fixed_rift_sequence"
_ORDER_STAGE = "sandbox_1_02"
_FIXED_RESERVATION = {
    "rift": FIXED_RIFT_ID, "mainTarget": "wild_hunt_2", "subTarget": "",
    "climate": "sandbox_1_climate_01", "terrain": "sandbox_1_landscape_01",
    "map": FIXED_RIFT_MAP_ID, "enemy": "sandbox_1_enemy_none", "effect": "",
    "difficulty": "", "team": "",
}
_FIXED2_RESERVATION = {
    **_FIXED_RESERVATION, "rift": FIXED_RIFT2_ID, "mainTarget": "defend_base_2",
    "climate": "sandbox_1_climate_02", "map": FIXED_RIFT2_MAP_ID, "effect": "sandbox_1_special_02",
}
_FIXED3_RESERVATION = {
    **_FIXED_RESERVATION, "rift": FIXED_RIFT3_ID, "mainTarget": "thief_cap_1",
    "map": FIXED_RIFT3_MAP_ID, "effect": "sandbox_1_special_03",
}
_FIXED4_RESERVATION = {
    **_FIXED2_RESERVATION, "rift": FIXED_RIFT4_ID, "mainTarget": "miner_convoy_1",
    "map": FIXED_RIFT4_MAP_ID, "effect": "sandbox_1_special_04",
}
_FIXED5_RESERVATION = {
    **_FIXED_RESERVATION, "rift": FIXED_RIFT5_ID, "mainTarget": "boss_hunt_7",
    "climate": "sandbox_1_climate_03", "map": FIXED_RIFT5_MAP_ID, "effect": "sandbox_1_special_05",
}
_ORDERS = {
    (FIXED_RIFT_ORDER_NODE, _ORDER_STAGE): _FIXED_RESERVATION,
    (FIXED_RIFT2_ORDER_NODE, FIXED_RIFT2_ORDER_STAGE): _FIXED2_RESERVATION,
    (FIXED_RIFT3_ORDER_NODE, FIXED_RIFT3_ORDER_STAGE): _FIXED3_RESERVATION,
    (FIXED_RIFT4_ORDER_NODE, FIXED_RIFT4_ORDER_STAGE): _FIXED4_RESERVATION,
    (FIXED_RIFT5_ORDER_NODE, FIXED_RIFT5_ORDER_STAGE): _FIXED5_RESERVATION,
}


def refresh_v2_rift(theme):
    if "riftInfo" not in theme or theme["riftInfo"] is None:
        theme["riftInfo"] = {
            "isUnlocked": False, "randomRemain": 0, "reservedRifts": {},
            "completedDifficultyLevel": {}, "teamLv": 1, "fixFinish": [],
            "reservation": None, "gameInfo": None, "settleInfo": None,
        }


def _reserved_rift(world):
    state = world.theme["riftInfo"]
    return state["reservation"] if "reservation" in state else None


def _rift_state(world, rift_id):
    if rift_id in _VARIANT_MAPS:
        prepared = world.extra.get(VARIANT_RIFT_STATE, {}).get("prepared", {})
        return prepared if prepared.get("rift") == rift_id else {}
    return world.extra.get(_RIFT_STATES.get(rift_id), {})


def _revisit_preparation(world, reservation):
    if reservation["rift"] != FIXED_RIFT2_ID or "instId" not in reservation:
        return
    revisit = world.extra.get(FIXED_RIFT2_REVISIT_STATE, {}).get("prepared")
    if revisit and revisit["reservation"] == reservation.copy():
        return revisit


def _open_revisit_receipt(revisit):
    return next((receipt for receipt in revisit.get("receipts", {}).values() if receipt["display"]), None)


def active_rift(world):
    status = world.theme["status"]
    if (
        "isRift" not in status or not status["isRift"]
        or "rift" not in world.theme or world.theme["rift"] is None
    ):
        return
    reservation = _reserved_rift(world)
    if reservation is not None and "rift" in reservation:
        state = _revisit_preparation(world, reservation) or _rift_state(world, reservation["rift"])
        if state.get("phase") == "active" and state["id"] == reservation["instId"]:
            return state


def _original_rear_pins(nodes):
    if _REAR_NODE not in nodes:
        return {}
    return {
        row["id"]: row for row in nodes[_REAR_NODE].copy()
        if (row.get("src") or {}).get("id") != _ORDER_SOURCE
    }


def _project_rift_orders(theme, orders, *, choices=False):
    from .opening_reclamation_v2_story_progress import sync_reclamation_pins

    main = theme["main"]
    day = main["game"]["day"]
    npcs, events = main["npc"]["node"], main["event"]["node"]
    original_npcs = _original_rear_pins(npcs)
    original_events = _original_rear_pins(events)
    sync_reclamation_pins(npcs, (
        (_REAR_NODE, {"id": npc, "type": 1, "enable": True, "dialog": {"2": {}}, "badge": 0})
        for npc, _ in orders if npc not in original_npcs
    ), day, source=_ORDER_SOURCE)
    sync_reclamation_pins(events, (
        (_REAR_NODE, {"id": event, "scene": event})
        for _, event in orders if choices and event not in original_events
    ), day, source=_ORDER_SOURCE)


def _revisit_box_instance(theme):
    npcs = theme["main"]["npc"]["node"]
    if _REAR_NODE in npcs:
        return next(
            (row["instId"] for row in npcs[_REAR_NODE].copy() if row["id"] == _REVISIT_NPC and row["enable"]),
            None,
        )


def _has_rift_display(info):
    return any(key in info and info[key] is not None for key in ("gameInfo", "settleInfo"))


def bind_rift_order_visit(world, node_id, stage_id):
    if node_id != _REAR_NODE:
        return {}
    info = world.theme["riftInfo"]
    if _has_rift_display(info):
        return {}
    finished = set(info["fixFinish"].copy()) if "fixFinish" in info else set()
    npcs = []
    if _RIFT_STATES.keys() <= finished:
        npcs.append("npc_rift_mailbox")
        if stage_id == _REAR_STAGE:
            npcs.append(_REVISIT_NPC)
    status = world.theme["status"]
    main = world.theme["main"]
    day = main["game"]["day"]
    if (
        status["ver"] >= 3 and day > world.game_const["daysBetweenAssessment"]
        and "settle" in main["report"] and main["report"]["settle"] is not None
    ):
        original_hunt = _original_rear_pins(main["npc"]["node"]).get("npc_rift_xbamai", {})
        gifted = world.extra.get(VARIANT_RIFT_STATE, {}).get("gifted") or original_hunt.get("enable")
        npcs.append("npc_rift_xbamai" if gifted else "npc_rift_xbamai_temp")
    orders = [(npc, world.detail["npcData"][npc]["dialogIds"]["REACT"]) for npc in npcs]
    if not orders:
        return {}
    _project_rift_orders(world.theme, orders)
    binding = {"riftOrders": orders}
    if _REVISIT_NPC in npcs:
        binding["riftRevisitNpc"] = _revisit_box_instance(world.theme)
    return binding


def finish_rift_order_visit(world, attempt, *, won, retreat):
    orders = attempt.get("riftOrders")
    if not orders:
        return
    state = world.extra.setdefault(VARIANT_RIFT_STATE, {})
    state.pop("visit", None)
    if won or retreat:
        instance = attempt.get("riftRevisitNpc")
        if instance is None or instance != _revisit_box_instance(world.theme):
            orders = [(npc, event) for npc, event in orders if event != _REVISIT_ORDER]
            instance = None
        _project_rift_orders(world.theme, orders, choices=True)
        state["visit"] = {"day": attempt["day"], "events": {event: npc for npc, event in orders}, "replies": {}}
        if instance is not None:
            state["visit"]["revisitNpc"] = instance


def expire_rift_order_visit(snapshot):
    state = snapshot.get(VARIANT_RIFT_STATE)
    if state is not None and state.pop("visit", None) is not None:
        _project_rift_orders(snapshot, ())


def _unlock_variant_rifts(info, state):
    if not info["isUnlocked"]:
        state["unlocked"] = True
        info["isUnlocked"] = True


def _give_first_hunt_supplies(world, state):
    from .opening_reclamation_v2_economy import add_balance, add_food_stack

    cook = world.theme["cook"]
    tactical = world.theme["build"]["tactical"]
    for item, count in HUNT_RIFT_FIRST_GIFT:
        if item == "sandbox_1_food_52":
            add_food_stack(cook["food"], item, [], count)
        elif item == "sandbox_1_stamina":
            cook["drink"] += count
        else:
            add_balance(tactical, item, count)
    state["gifted"] = True
    _unlock_variant_rifts(world.theme["riftInfo"], state)


def _book_rear_rift(world, state, fields):
    inst_id = world.extra.get(_FIXED_RIFT_SEQUENCE, 0) + 1
    world.extra[_FIXED_RIFT_SEQUENCE] = inst_id
    day = world._game()["day"]
    interval = world.game_const["daysBetweenAssessment"]
    reservation = {**fields, "instId": inst_id}
    state["prepared"] = {
        "phase": "prepared", "id": inst_id, "rift": reservation["rift"],
        "readyDay": day + (-day % interval), "reservation": reservation.copy(),
    }
    world.theme["riftInfo"]["reservation"] = reservation


def _choose_fixed2_revisit(world, request):
    info = world.theme["riftInfo"]
    visit = world.extra.get(VARIANT_RIFT_STATE, {}).get("visit", {})
    instance = visit.get("revisitNpc")
    in_visit = (
        request.get("nodeId") == _REAR_NODE and visit.get("day") == world._game()["day"]
        and instance is not None and instance == _revisit_box_instance(world.theme)
    )
    choice = request.get("choiceId")
    key = f"{_REVISIT_ORDER}/{choice}"
    if in_visit and key in visit["replies"]:
        return dict(visit["replies"][key])

    completed = info["fixFinish"].copy() if "fixFinish" in info else ()
    action = fixed2_revisit_choice(
        completed, has_reservation=_reserved_rift(world) is not None,
        visible_receipt=_has_rift_display(info), in_current_visit=in_visit and not visit.get("revisitClosed"),
        menu_open=visit.get("revisitMenuOpen", False), choice_id=choice,
    )
    if action is None:
        return special_error("This Reclamation rift revisit choice is unavailable")
    if action == "prepare":
        revisit = world.extra.setdefault(FIXED_RIFT2_REVISIT_STATE, {})
        _book_rear_rift(world, revisit, _FIXED2_RESERVATION)
    finished = action != "show_revisits"
    visit["revisitMenuOpen"] = not finished
    visit["revisitClosed"] = finished
    reply = {"success": True, "items": [], "finish": finished}
    visit["replies"][key] = reply
    return dict(reply)


def choose_rift_order(world, request):
    event_id = request.get("eventId")
    if event_id == _REVISIT_ORDER:
        return _choose_fixed2_revisit(world, request)
    if event_id not in ("order_rift_random", "order_rift_hunt", "order_rift_hunt_temp1"):
        return
    day = world._game()["day"]
    state = world.extra.get(VARIANT_RIFT_STATE, {})
    visit = state.get("visit", {})
    npc = visit.get("events", {}).get(event_id)
    choice = request.get("choiceId")
    if (
        request.get("nodeId") != _REAR_NODE or visit.get("day") != day or npc is None
        or choice not in ("1.1", "1.2", "1.3", "1.4")
    ):
        return special_error("Visit the current Reclamation rift order first")
    key = f"{event_id}/{choice}"
    if key in visit["replies"]:
        return dict(visit["replies"][key])

    info = world.theme["riftInfo"]
    rift_id = _VARIANT_NPCS[npc]
    if choice in ("1.1", "1.2"):
        reservation = _reserved_rift(world)
        prepared = state.get("prepared", {})
        if choice == "1.1" and reservation is not None:
            return special_error("A Reclamation rift is already reserved")
        if choice == "1.2" and (
            reservation is None or prepared.get("phase") != "prepared"
            or reservation["rift"] == rift_id or prepared["id"] != reservation["instId"]
        ):
            return special_error("This Reclamation rift reservation cannot be replaced")
        next_order = state.get("nextOrderDay", {})
        if day < next_order.get(rift_id, 0):
            return special_error("This Reclamation rift order is cooling down")
        if any(name in info and info[name] is not None for name in ("gameInfo", "settleInfo")):
            return special_error("Close the previous Reclamation rift report first")

        _book_rear_rift(world, state, _VARIANT_RESERVATIONS[rift_id]())
        state.setdefault("nextOrderDay", {})[rift_id] = day + world.game_const["daysBetweenAssessment"]
        _unlock_variant_rifts(info, state)

    items = []
    if npc == "npc_rift_xbamai_temp" and not state.get("gifted"):
        _give_first_hunt_supplies(world, state)
        items = [{"id": item, "count": count} for item, count in HUNT_RIFT_FIRST_GIFT]
    reply = {"success": True, "items": items, "finish": True}
    visit["replies"][key] = reply
    return dict(reply)


def variant_rift_runes(state):
    rift_id = state.get("rift")
    return _VARIANT_RUNES[rift_id](state["difficultyLevel"]) if rift_id in _VARIANT_RUNES else ()


def prepare_fixed_rift(world, node_id, stage_id):
    fields = _ORDERS.get((node_id, stage_id))
    if fields is None:
        return
    rift_id = fields["rift"]
    info = world.theme["riftInfo"]
    finished = info["fixFinish"].copy() if "fixFinish" in info else []
    if rift_id in finished or any(key in info and info[key] is not None for key in ("gameInfo", "settleInfo")):
        return
    day = world._game()["day"]
    previous_id = _PREVIOUS_RIFTS.get(rift_id)
    if previous_id is not None:
        previous = _rift_state(world, previous_id)
        if previous_id not in finished or (previous.get("score") and day < previous["day"] + 3):
            return

    state = _rift_state(world, rift_id)
    if state.get("phase") == "prepared":
        return
    reservation = _reserved_rift(world)
    if reservation is not None and (
        "rift" not in reservation or reservation["rift"] != rift_id
        or any(key in reservation and reservation[key] != fields[key]
               for key in ("map", "mainTarget"))
    ):
        return

    carried = reservation.copy() if reservation is not None else {}
    sequence = world.extra.get(_FIXED_RIFT_SEQUENCE, 0)
    inst_id = carried.get("instId", sequence + 1)
    if type(inst_id) is not int:
        return
    world.extra[_FIXED_RIFT_SEQUENCE] = max(sequence, inst_id)
    if "fixFinish" not in info:
        info["fixFinish"] = []
    info["reservation"] = {**fields, **carried, "instId": inst_id}
    interval = world.game_const["daysBetweenAssessment"]
    prepared = {"phase": "prepared", "id": inst_id, "readyDay": day + (-day % interval)}
    if "unlockBefore" in state:
        prepared["unlockBefore"] = state["unlockBefore"]
    elif "isUnlocked" not in info or not info["isUnlocked"]:
        prepared["unlockBefore"] = {"isUnlocked": info["isUnlocked"]} if "isUnlocked" in info else {}
    info["isUnlocked"] = True
    world.extra[_RIFT_STATES[rift_id]] = prepared


def legacy_rift_info(world, snapshot):
    info = copy_mission_state(world.theme["riftInfo"])
    current_revisit = world.extra.get(FIXED_RIFT2_REVISIT_STATE, {})
    reservation = info.get("reservation")
    if reservation and _revisit_preparation(world, reservation):
        info["reservation"] = None
    if _open_revisit_receipt(current_revisit):
        info["gameInfo"] = None
        info["settleInfo"] = None

    unlocked = any(key in snapshot for key in RIFT_EXTRA_FIELDS)
    for rift_id, key in _RIFT_STATES.items():
        state = world.extra.get(key, {})
        saved = snapshot.get(key, {})
        # Without a public projection, use only local evidence for each visit.
        if not unlocked and "unlockBefore" in state:
            info.pop("isUnlocked", None)
            info.update(state["unlockBefore"])
        if saved.get("score"):
            if rift_id not in info["fixFinish"]:
                info["fixFinish"].append(rift_id)
        elif state.get("score"):
            info["fixFinish"] = [item for item in info["fixFinish"] if item != rift_id]
        same_visit = saved.get("id") == state.get("id")
        if state.get("display") and (not same_visit or not saved.get("display")):
            info["gameInfo"] = None
            info["settleInfo"] = None
        reservation = info.get("reservation")
        if (
            reservation and reservation.get("rift") == rift_id
            and reservation.get("instId") == state.get("id")
            and (not same_visit or saved.get("phase") != "prepared")
        ):
            info["reservation"] = None
    if unlocked:
        info["isUnlocked"] = True
    _restore_legacy_variant_info(world, snapshot, info, fixed_unlocked=unlocked)
    _restore_legacy_revisit_info(snapshot.get(FIXED_RIFT2_REVISIT_STATE, {}), info)
    return info


def _restore_legacy_revisit_info(saved, info):
    reservation = saved.get("prepared", {}).get("reservation")
    if reservation is not None and info.get("reservation") is None:
        info["reservation"] = reservation.copy()
    receipt = _open_revisit_receipt(saved)
    if receipt and not _has_rift_display(info):
        info["gameInfo"] = deepcopy(receipt["gameInfo"])
        info["settleInfo"] = deepcopy(receipt["settleInfo"])


def _restore_legacy_variant_info(world, snapshot, info, *, fixed_unlocked):
    current = world.extra.get(VARIANT_RIFT_STATE, {})
    saved = snapshot.get(VARIANT_RIFT_STATE, {})
    if saved.get("unlocked"):
        info["isUnlocked"] = True
    elif current.get("unlocked") and not fixed_unlocked:
        info["isUnlocked"] = False

    live_reservation = current.get("prepared", {}).get("reservation")
    saved_reservation = saved.get("prepared", {}).get("reservation")
    if saved_reservation is not None:
        info["reservation"] = saved_reservation.copy()
    elif live_reservation is not None and (info.get("reservation") or {}).get("instId") == live_reservation["instId"]:
        info["reservation"] = None

    display = saved.get("display")
    if display:
        info["gameInfo"] = copy_mission_state(display["gameInfo"])
        info["settleInfo"] = copy_mission_state(display["settleInfo"])
    elif current.get("display"):
        info["gameInfo"] = None
        info["settleInfo"] = None

    for rift_id, original in current.get("completionBefore", {}).items():
        completed = info.setdefault("completedDifficultyLevel", {})
        level = saved.get("completed", {}).get(rift_id, original)
        if level is None:
            completed.pop(rift_id, None)
        else:
            completed[rift_id] = level
    info.setdefault("completedDifficultyLevel", {}).update(saved.get("completed", {}))


def fixed_rift_score(world, week):
    score = 0
    for key in RIFT_EXTRA_FIELDS:
        state = world.extra.get(key, {})
        if state.get("day") in week:
            score += state.get("score", 0)
    variants = world.extra.get(VARIANT_RIFT_STATE, {})
    return score + sum(row["score"] for row in variants.get("receipts", {}).values() if row["day"] in week)


def _raid_counts(world, kind, group_id):
    groups = world.detail["rushEnemyData"]["rushEnemyGroupConfigs"][kind]
    group = next(row for _, row in groups if row["enemyGroupKey"] == group_id)
    return [enemy["count"] for _, enemy in group["enemy"]]


def _local_variant_booking(world, reservation):
    rift_id = reservation["rift"]
    if rift_id in _VARIANT_MAPS and "instId" in reservation:
        state = _rift_state(world, rift_id)
        if state.get("phase") == "prepared" and state["id"] == reservation["instId"]:
            return state


def set_rift_difficulty(world, request):
    error = world._require_main_world()
    if error:
        return error
    reservation = _reserved_rift(world)
    difficulty = request.get("difficulty")
    table = world.detail["riftDifficultyData"]
    if reservation is None or not isinstance(difficulty, str) or difficulty not in table:
        return special_error("Reclamation rift difficulty is unavailable")
    row = table[difficulty]
    rift_id = reservation["rift"]
    if row["riftId"] != rift_id:
        return special_error("Reclamation rift difficulty belongs to another domain")
    local = _local_variant_booking(world, reservation)
    if local is not None and _VARIANT_RUNES[rift_id](row["difficultyLevel"]) is None:
        return special_error("Reclamation rift pressure is unavailable")
    state = world.theme["riftInfo"]
    limits = state["completedDifficultyLevel"] if "completedDifficultyLevel" in state else {}
    highest = limits[row["riftId"]] + 1 if row["riftId"] in limits else 0
    if "difficultyLvMax" in state and row["riftId"] in state["difficultyLvMax"]:
        highest = max(highest, state["difficultyLvMax"][row["riftId"]])
    if row["difficultyLevel"] > highest:
        return special_error("Reclamation rift difficulty is locked")
    reservation["difficulty"] = difficulty
    if local is not None:
        local["reservation"]["difficulty"] = difficulty
    return {}


def set_rift_team(world, request):
    error = world._require_main_world()
    if error:
        return error
    reservation = _reserved_rift(world)
    team = request.get("team")
    if reservation is None or not isinstance(team, str) or (team and team not in world.detail["riftTeamBuffData"]):
        return special_error("Reclamation rift team is unavailable")
    local = _revisit_preparation(world, reservation) or _local_variant_booking(world, reservation)
    if local is not None:
        local["reservation"]["team"] = team
    reservation["team"] = team
    return {}


def create_rift(world, _request):
    if active_rift(world):
        return {}
    error = world._require_day_transition()
    if error:
        return error
    reservation = _reserved_rift(world)
    info = world.theme["riftInfo"]
    if reservation is None or "rift" not in reservation:
        return special_error("Reclamation rift map data is unavailable")
    rift_id = reservation["rift"]
    revisit = _revisit_preparation(world, reservation)
    state = revisit or _rift_state(world, rift_id)
    if (
        state.get("phase") != "prepared" or reservation["instId"] != state["id"]
        or (revisit is None and rift_id in info["fixFinish"].copy())
    ):
        return special_error("Reclamation rift map data is unavailable")
    game = world._game()
    day = game["day"]
    if (
        day < state["readyDay"] or day % world.game_const["daysBetweenAssessment"]
        or game["ap"] != 0 or world.checkpoints.get("assessment_day") == day
    ):
        return special_error("Enter the Reclamation rift before the next assessment")

    graph = world.detail["mapData"][reservation["map"]]
    distances = {node_id: row["minDistance"] for node_id, row in graph["nodes"]}
    if rift_id in _VARIANT_MAPS:
        map_id, stage_id, node_type, raid_group = _VARIANT_MAPS[rift_id]
        level = world.detail["riftDifficultyData"][reservation["difficulty"]]["difficultyLevel"]
        state["difficultyLevel"] = level
        dungeon = build_variant_rift_dungeon(
            distances, map_id=map_id, rift_id=rift_id, target_stage_id=stage_id, target_node_type=node_type,
            max_days=_MAX_DAYS[map_id], raid_group_key=raid_group, raid_counts=_raid_counts(world, "NORMAL", raid_group),
        )
    elif rift_id == FIXED_RIFT2_ID:
        dungeon = build_fixed_rift2_dungeon(distances, _raid_counts(world, "NORMAL", FIXED_RIFT2_RAID_GROUP))
    elif rift_id == FIXED_RIFT3_ID:
        dungeon = build_fixed_rift3_dungeon(distances, _raid_counts(world, "THIEF", FIXED_RIFT3_RAID_GROUP))
    elif rift_id == FIXED_RIFT4_ID:
        counts = _raid_counts(world, "MESSENGER", FIXED_RIFT4_RAID_GROUP)
        dungeon = build_fixed_rift4_dungeon(distances, counts)
    elif rift_id == FIXED_RIFT5_ID:
        dungeon = build_fixed_rift5_dungeon(distances)
        state["usedDays"] = {}
    else:
        dungeon = build_fixed_rift_dungeon(distances)
    world.theme["rift"] = dungeon
    world.theme["status"]["isRift"] = True
    troop = world.theme["troop"]
    state.update(phase="active", parentUsedChar=troop["usedChar"].copy(), coreComplete=False)
    troop["usedChar"] = []
    info["gameInfo"] = {
        "status": 0, "mainProgress": [0, _TARGET_COUNTS.get(rift_id, 1)],
        "subProgress": [], "mainFail": False, "pin": None,
    }
    if rift_id in _VARIANT_MAPS:
        info["gameInfo"]["pin"] = {
            "nodeId": VARIANT_TARGET_NODE, "badge": _RIFT_BADGE,
            "src": {"type": _RIFT_MAIN_SOURCE, "id": reservation["mainTarget"]},
        }
    info["settleInfo"] = None
    world.extra.pop(BATTLE_ATTEMPT_KEY, None)
    return {}


def _rift_battle_pending(world):
    attempt = world.extra.get(BATTLE_ATTEMPT_KEY)
    return attempt and "finish" not in attempt


def discard_rift_ap(world):
    if _rift_battle_pending(world):
        return special_error("Reclamation Algorithm battle is still active")
    world.theme["rift"]["game"]["ap"] = 0
    return {}


def _advance_fixed_rift3_thief(world, rift):
    raids = rift["enemy"]["enemyRush"]
    if FIXED_RIFT3_RAID_ID not in raids:
        return
    thief = raids[FIXED_RIFT3_RAID_ID]
    if thief["state"]:
        return
    path = thief["path"].copy()
    if len(path) > 1:
        thief["path"] = path[1:]
    else:
        del raids[FIXED_RIFT3_RAID_ID]
        world.theme["riftInfo"]["gameInfo"]["mainFail"] = True


def next_rift_day(world):
    if _rift_battle_pending(world):
        return special_error("Reclamation Algorithm battle is still active")
    rift = world.theme["rift"]
    game = rift["game"]
    if game["ap"] != 0:
        return special_error("Reclamation Algorithm decisions remain")
    day = game["day"]
    map_id = game["mapId"]
    max_days = _MAX_DAYS[map_id]
    if day == max_days:
        return settle_rift(world, {})
    if map_id == FIXED_RIFT2_MAP_ID:
        state = active_rift(world)
        if state.get("defendedDay") != day:
            return special_error("Defend the Reclamation rift camp before the next night")
        state["coreComplete"] = day == max_days - 1
        world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [day, max_days - 1]
        counts = _raid_counts(world, "NORMAL", FIXED_RIFT2_RAID_GROUP)
        for raid_id, raid in fixed_rift2_wave(day + 1, counts).items():
            rift["enemy"]["enemyRush"][raid_id] = raid
    elif map_id == FIXED_RIFT3_MAP_ID:
        _advance_fixed_rift3_thief(world, rift)
    game["day"] = day + 1
    game["maxDay"] = day
    game["ap"] = game["maxAp"]
    rift["map"]["season"]["remain"] = max_days - day
    used = []
    if map_id == FIXED_RIFT5_MAP_ID:
        state = active_rift(world)
        used = list(fixed_rift5_unavailable(state["usedDays"], day=day + 1))
    world.theme["troop"]["usedChar"] = used
    return {}


def settle_rift(world, _request, *, final_battle=None):
    from .opening_reclamation_v2_economy import add_balance

    state = active_rift(world)
    variants = world.extra.get(VARIANT_RIFT_STATE, {})
    revisits = world.extra.get(FIXED_RIFT2_REVISIT_STATE, {})
    if not state:
        status = world.theme["status"]
        has_receipt = variants.get("receipts") or revisits.get("receipts") or any(
            world.extra.get(key, {}).get("phase") == "settled" for key in RIFT_EXTRA_FIELDS
        )
        if _reserved_rift(world) is None and has_receipt and ("isRift" not in status or not status["isRift"]):
            return {}
        return special_error("Reclamation rift settlement data is unavailable")
    if _rift_battle_pending(world):
        return special_error("Reclamation Algorithm battle is still active")

    theme = world.theme
    info = theme["riftInfo"]
    done = state["coreComplete"]
    finished = info["fixFinish"].copy()
    reservation = info["reservation"]
    rift_id = reservation["rift"]
    if done:
        from .opening_reclamation_medals import record_opening_reclamation_rift_clear

        record_opening_reclamation_rift_clear(world.player_data, "sandbox_1", theme)
    revisit = _revisit_preparation(world, reservation)
    if revisit is not None:
        items, score = fixed2_revisit_award()
    elif rift_id in _VARIANT_MAPS:
        level = state["difficultyLevel"]
        items, score = _VARIANT_AWARDS[rift_id](level, core_complete=done)
        if done:
            if "completedDifficultyLevel" not in info:
                info["completedDifficultyLevel"] = {}
            levels = info["completedDifficultyLevel"]
            previous = levels[rift_id] if rift_id in levels else None
            if previous is None or level > previous:
                variants.setdefault("completionBefore", {}).setdefault(rift_id, previous)
                variants.setdefault("completed", {})[rift_id] = level
                levels[rift_id] = level
    else:
        items, score = _AWARDS[rift_id](core_complete=done and rift_id not in finished)
    for item in items:
        item_id = item["id"]
        coins = theme["bank"]["coin"]
        balance = coins if item_id in coins else theme["bag"]["material"]
        add_balance(balance, item_id, item["count"])
    if items and rift_id not in _VARIANT_MAPS:
        info["fixFinish"] = [*finished, rift_id]

    info["gameInfo"]["status"] = 1
    info["gameInfo"]["mainFail"] = not done
    if rift_id in _VARIANT_MAPS:
        info["gameInfo"]["pin"] = None
    info["settleInfo"] = {"reward": {"main": items, "sub": []}, "portHp": state.get("portHp", 10000)}
    info["reservation"] = None
    theme["troop"]["usedChar"] = state["parentUsedChar"]
    theme["status"]["isRift"] = False
    theme["rift"] = None
    settled = {
        "phase": "settled", "id": state["id"], "day": world._game()["day"],
        "score": score, "display": True,
    }
    if "unlockBefore" in state:
        settled["unlockBefore"] = state["unlockBefore"]
    if final_battle is not None:
        settled["lastBattle"] = {
            "id": final_battle["id"], "stageId": final_battle["stageId"],
            "reply": final_battle["finish"],
        }
    if revisit is not None:
        settled["gameInfo"] = copy_mission_state(info["gameInfo"])
        settled["settleInfo"] = copy_mission_state(info["settleInfo"])
        revisits.setdefault("receipts", {})[str(settled["id"])] = settled
        revisits.pop("prepared")
    elif rift_id in _VARIANT_MAPS:
        variants["receipts"] = {
            **{key: row for key, row in variants.get("receipts", {}).items()
               if row["day"] > settled["day"] - world.game_const["daysBetweenAssessment"]},
            str(state["id"]): {"day": settled["day"], "score": score},
        }
        variants["display"] = {
            "gameInfo": copy_mission_state(info["gameInfo"]),
            "settleInfo": copy_mission_state(info["settleInfo"]),
        }
        variants.pop("prepared")
    else:
        world.extra[_RIFT_STATES[rift_id]] = settled
    world.extra.pop(BATTLE_ATTEMPT_KEY, None)
    return {}


def replay_finished_rift_battle(world, result):
    revisits = world.extra.get(FIXED_RIFT2_REVISIT_STATE, {}).get("receipts", {})
    for state in (_rift_state(world, FIXED_RIFT2_ID), *revisits.values()):
        battle = state.get("lastBattle")
        if (
            battle and state["day"] == world._game()["day"]
            and result.get("battleId") == battle["id"]
            and result.get("stageId") in (None, "", battle["stageId"])
        ):
            return dict(battle["reply"])


def close_rift(world, _request):
    if "isRift" in world.theme["status"] and world.theme["status"]["isRift"]:
        return special_error("The active Reclamation rift needs its original outcome data")
    state = world.theme["riftInfo"]
    if "settleInfo" in state and state["settleInfo"] is not None:
        state["settleInfo"] = None
        revisit = _open_revisit_receipt(world.extra.get(FIXED_RIFT2_REVISIT_STATE, {}))
        if revisit is not None:
            state["gameInfo"] = None
            revisit["display"] = False
        variant = world.extra.get(VARIANT_RIFT_STATE, {})
        if variant.pop("display", None) is not None:
            state["gameInfo"] = None
        for key in RIFT_EXTRA_FIELDS:
            local = world.extra.get(key, {})
            if local.get("display"):
                state["gameInfo"] = None
                local["display"] = False
    return {}
