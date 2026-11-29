_LIAISON = ("nCA3B", "npc_trademan_main1_2a", "BEFORE")
_AMBUSH = ("nED84", "npc_ttuye_main1_3", "AFTER")
_RETURN = ("n918E", "npc_tzumama_main1_5", "REACT")
_NPCS = {
    "act1_liaison": _LIAISON,
    "act1_ambush": _AMBUSH,
    "act1_return": _RETURN,
}

_GATE_NODE = "n8375"
_GATE_EVENT = "questevent_gate1"
_MILLSTONE_NODE = "nA1C6"
_MILLSTONE_EVENT = "questevent_main1"
_DEFENSE_DIALOG = "dialog_sandbox_1_main1_5_react"
_EVENTS = {
    "act1_gate_choice": (_GATE_NODE, _GATE_EVENT, "scene_gate1_enter"),
    "act1_gate_paid_exit": (_GATE_NODE, _GATE_EVENT, "scene_gate1_1"),
    "act1_millstone": (_MILLSTONE_NODE, _MILLSTONE_EVENT, "scene_main1_enter"),
}

_BATTLES = {
    "act1_liaison": (_LIAISON[0], "sandbox_1_55"),
    "act1_ambush": (_AMBUSH[0], "sandbox_1_80"),
    "act1_logging": ("nA659", "sandbox_1_39"),
    "act1_gate_clear": (_GATE_NODE, "sandbox_1_63"),
    "act1_return": (_RETURN[0], "sandbox_1_33"),
}
_BALLOON = ("act1_balloon", "balloon_group", (_GATE_NODE,))
_WILDER = ("act1_wilder", "wilder_group", ("n97C7", "n20CB", "n2259", "n88A8", "n8340", "nB32E"))
_KODO = ("act1_kodo", "kodo_group", ("n3740", "nCFA1", "n35C1", "n3259", "nB32E"))
_STEPS = _BATTLES.keys() | _EVENTS.keys() | {"act1_gate_raid", "act1_kodo"}


def act1_view(step, *, day, mode, visible_nodes, spawned_slots):
    view = {}
    npc = _NPCS.get(step)
    if npc is not None and npc[0] in visible_nodes:
        view["npc"] = (npc,)
    event = _EVENTS.get(step)
    if event is not None and event[0] in visible_nodes and (step != "act1_millstone" or day >= 30):
        view["events"] = (event,)
    if step in _STEPS and day == 25 and mode == 1 and _WILDER[0] not in spawned_slots:
        view["raids"] = (_WILDER,)
    return view


def _battle_proposal(step, action, visible_nodes):
    battle = _BATTLES.get(step)
    if battle is None or (action["nodeId"], action["stageId"]) != battle or battle[0] not in visible_nodes:
        return None
    npc = _NPCS.get(step)
    if npc is not None and (action["npcId"], action["phase"]) != npc[1:]:
        return None
    visited = action["won"] or action["retreat"]
    won = action["won"] and not action["retreat"]
    if step == "act1_liaison" and visited:
        return {"step": "act1_ambush"}
    if step == "act1_ambush" and won:
        return {"step": "act1_logging", "craft": ("sandbox_1_craft_2",)}
    if step == "act1_logging" and won:
        return {"step": "act1_gate_choice", "complete": ("mainline1a",)}
    if step == "act1_gate_clear" and won:
        return {"step": "act1_millstone", "gate": (_GATE_NODE, "cleared")}
    if step == "act1_return" and visited:
        return {"reactReady": True}


def _event_proposal(step, action, day, visible_nodes):
    event_id = action["eventId"]
    if event_id not in (_GATE_EVENT, _MILLSTONE_EVENT):
        return None
    event = _EVENTS.get(step)
    if (
        event is None or (action["nodeId"], event_id) != event[:2] or event[0] not in visible_nodes
        or (step == "act1_millstone" and day < 30)
    ):
        return {"error": "This Reclamation story event is unavailable."}

    choice = action["choiceId"]
    if step == "act1_gate_choice":
        if choice == "choice_gate1_1":
            return {
                "step": "act1_gate_paid_exit", "ap": 1,
                "materials": {"sandbox_1_wheat": 50}, "finish": False,
            }
        if choice == "choice_gate1_2":
            return {"step": "act1_gate_raid", "ap": 1, "raid": _BALLOON, "finish": True}
        if choice == "choice_gate1_leave":
            return {"finish": True}
    elif step == "act1_gate_paid_exit" and choice == "choice_gate1_leave_2":
        return {"step": "act1_gate_clear", "ap": 0, "finish": True}
    elif step == "act1_millstone":
        if choice == "choice_main1_1":
            return {"step": "act1_return", "ap": 1, "finish": True}
        if choice == "choice_main1_leave":
            return {"finish": True}
    return {"error": "This Reclamation story choice is unavailable."}


def _react_proposal(step, action, visible_nodes):
    if action["eventId"] != _DEFENSE_DIALOG:
        return None
    if step != "act1_return" or action["nodeId"] != _RETURN[0] or _RETURN[0] not in visible_nodes:
        return {"error": "This Reclamation story conversation is unavailable."}
    if action["choiceId"] == "1.1":
        return {"finish": True}
    if action["choiceId"] == "1.2":
        return {"step": "act1_kodo", "raid": _KODO, "finish": True, "reactReady": False}
    return {"error": "This Reclamation story choice is unavailable."}


def act1_proposal(step, action, *, day, visible_nodes):
    if step not in _STEPS:
        return None
    kind = action["kind"]
    if kind == "battle":
        return _battle_proposal(step, action, visible_nodes)
    if kind == "event":
        return _event_proposal(step, action, day, visible_nodes)
    if kind == "react":
        return _react_proposal(step, action, visible_nodes)
    if kind == "raid":
        if step == "act1_gate_raid" and action["slot"] == _BALLOON[0]:
            return {"step": "act1_gate_clear"}
        if step == "act1_kodo" and action["slot"] == _KODO[0]:
            return {"step": "act2_gift", "complete": ("mainline1b",)}
