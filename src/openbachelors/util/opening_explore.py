"""The hidden front (隐秘战线) of Episode 14.

The official tables describe the squads, the stages, the events, the choices,
the checkpoints and the missions of the mode. The official server decides the
outcome of every decision and the layout of the map, and neither of them is
part of the shipped data, so this implementation derives the outcome of a
decision from the choice itself and keeps the official tables as the source of
the texts, of the goals and of the shape of a run.

The client keeps the state of the mode inside the player data, below
`mainline.explore`: the run that is going on is `mainline.explore.game` and
everything that outlives a run is `mainline.explore.outer`.

The run follows the model of the client, because the client reads the save
into these classes and refuses a member that does not fit: the game holds the
state of the squad, the node that waits for a decision, the map of the run and
the log of the run, and the state of the squad holds its abilities, the
squad itself, the state of the run, the targets of the node, the stage of the
run and the moment the run started.

What the runs gathered is kept in the extra save of the player, because the
client reads the path of a run and not what it gathered.
"""

import random
import re
import time

from ..const.filepath import ACTIVITY_TABLE
from .const_json_loader import const_json_loader
from .opening_mission import grant_mission_reward
from .opening_quest import has_cleared_opening_stage


VALUE_TYPES = ("TEAMVALUE_1", "TEAMVALUE_2", "TEAMVALUE_3")
# The kinds of node the client knows: an event to decide and a checkpoint to
# pass.
NODE_NONE = "NONE"
NODE_CHECK = "CHECK"
NODE_EVENT = "EVENT"
# The kind of a checkpoint that ends the run. The client knows no other kind
# of checkpoint, it reads the ending from the target of the checkpoint.
NODE_END = "END"
# The states of a run the client knows.
STATE_NONE = "NONE"
STATE_WIN = "WIN"
STATE_FINISH_NODE = "FINISH_NODE"
STATE_BLOCKING = "BLOCKING"
STATE_WAIT_CONFIRM = "WAIT_CONFIRM"
STATE_FAIL = "FAIL"
# The state of a mission of the hidden front, as the official template keeps
# it: an open mission carries its progress, a claimed one is done.
MISSION_ACTIVE = 2
MISSION_CLAIMED = 3
# The suffix the official template puts behind the code of a squad.
GROUP_CODE_SUFFIX = "-001"
# The result of a run that is over.
RESULT_WIN = "WIN"
# The three styles of the official choices. The style of a choice tells how
# much it gives and how much the squad needs before it can be taken.
CHOICE_STYLES = {
    "稳健": {"own": 6, "others": 3, "condition": 0},
    "灵活": {"own": 16, "others": 4, "condition": 30},
    "激进": {"own": 30, "others": 2, "condition": 90},
}
# The choices of the story events carry no style and give a little of
# everything, the choices of the plain events give less.
STORY_STYLE = {"own": 10, "others": 4, "condition": 0}
PLAIN_STYLE = {"own": 4, "others": 4, "condition": 0}


def _plain(node):
    """The node as plain data, so that the save can store it."""
    if isinstance(node, dict):
        return {key: _plain(value) for key, value in node.items()}
    if isinstance(node, list):
        return [_plain(value) for value in node]
    if hasattr(node, "copy") and not isinstance(node, (str, bytes, int, float)):
        return _plain(node.copy())
    return node


def _get(node, key, default=None):
    """Read a field of a player data node."""
    if node is None:
        return default
    if isinstance(node, dict):
        return node.get(key, default)
    try:
        if key in node:
            return node[key]
    except TypeError:
        return default
    return default


def _elements(node):
    """The elements of a player data list."""
    if node is None:
        return []
    if isinstance(node, dict):
        return [_plain(value) for value in node.values()]
    if isinstance(node, (list, tuple)):
        return [_plain(value) for value in node]
    return [_plain(value) for _, value in node]


def _items(node):
    """The fields of a player data dictionary."""
    if node is None:
        return []
    if isinstance(node, dict):
        return list(node.items())
    if isinstance(node, (list, tuple)):
        return list(enumerate(node))
    return [(key, value) for key, value in node]


def explore_table():
    """The official tables of the hidden front."""
    return const_json_loader[ACTIVITY_TABLE]["fifthAnnivExploreData"].copy()


def explore_const():
    """The official constants of the hidden front."""
    return explore_table()["exploreConst"]


def explore_value_max():
    """The largest amount of an ability a single run can gather."""
    return int(explore_const().get("valueMax", 300))


def explore_record_limit():
    """The number of the runs the squad inherits from."""
    return int(explore_const().get("prevRecordNum", 3))


def explore_outer(player_data):
    """The persistent part of the hidden front."""
    mainline = player_data["mainline"]
    if "explore" not in mainline:
        mainline["explore"] = {}
    explore = mainline["explore"]
    if "game" not in explore:
        explore["game"] = None
    if "outer" not in explore:
        explore["outer"] = {}
    outer = explore["outer"]
    for key, value in (
        ("isOpen", True),
        ("lastGameResult", None),
        ("historyPaths", []),
        ("mission", {}),
    ):
        if key not in outer:
            outer[key] = value
    return outer


def explore_state(game):
    """The state of the run."""
    if game is None:
        return {}
    state = _get(game, "state")
    if state is None:
        return {}
    return state


def explore_game(player_data):
    """The run of the player, if there is one."""
    explore = _get(player_data["mainline"], "explore")
    game = _get(explore, "game")
    if game is None:
        return None
    if _get(explore_state(game), "abilities") is None:
        return None
    return game


def store_explore_game(player_data, game):
    """Keep the run of the player, or drop it when it is over."""
    mainline = player_data["mainline"]
    if "explore" not in mainline:
        mainline["explore"] = {}
    mainline["explore"]["game"] = game


def explore_run_events():
    """The events of every stage of a run.

    The official tables give the number of the events of every stage but not
    the events themselves: the map of the official server decides which event
    shows up on which node. The events of the stage come first, the events of
    the story chains fill the rest and the events of the stages that a run
    never reaches are used last.
    """
    table = explore_table()
    stages = table["exploreStageData"]
    events = table["exploreEventData"]
    by_number = {int(stage["stageNum"]): stage for stage in stages.values()}

    story = sorted(name for name in events if name.startswith("eventSerial_"))
    spare = []
    for name in sorted(events):
        if not name.startswith("event_"):
            continue
        number = int(name.split("_")[1])
        stage = by_number.get(number)
        if stage is None or int(stage["eventCount"]) == 0:
            spare.append(name)

    assignment = {}
    story_index = 0
    spare_index = 0
    for stage_id in sorted(stages, key=lambda key: int(stages[key]["stageNum"])):
        count = int(stages[stage_id]["eventCount"])
        if count <= 0:
            assignment[stage_id] = []
            continue
        number = int(stages[stage_id]["stageNum"])
        picked = sorted(
            name for name in events if name.startswith(f"event_{number}_")
        )[:count]
        while len(picked) < count and story_index < len(story):
            picked.append(story[story_index])
            story_index += 1
        while len(picked) < count and spare_index < len(spare):
            picked.append(spare[spare_index])
            spare_index += 1
        assignment[stage_id] = picked[:count]
    return assignment


def explore_steps():
    """The nodes of a run: the events and the checkpoints of every stage.

    The official stage data counts the nodes of every stage and the count of
    the nodes lines up with the checkpoints: the checkpoint of a stage comes
    before the events of that stage, so the run of a stage starts with the
    checkpoint that opens it.
    """
    table = explore_table()
    stages = table["exploreStageData"]
    targets = table["exploreTargetData"]
    events = explore_run_events()

    steps = []
    for stage_id in sorted(stages, key=lambda key: int(stages[key]["stageNum"])):
        target_ids = sorted(
            target_id
            for target_id in targets
            if targets[target_id]["linkStageId"] == stage_id
        )
        if target_ids:
            kind = NODE_END if targets[target_ids[0]]["isEnd"] else NODE_CHECK
            steps.append({"kind": kind, "stageId": stage_id, "targetIds": target_ids})
        for event_id in events.get(stage_id, []):
            steps.append(
                {"kind": NODE_EVENT, "stageId": stage_id, "eventId": event_id}
            )
    return steps


def explore_node_index(game):
    """The number of the node the run has to resolve next."""
    return int(_get(explore_state(game), "stageNodeIndex", 0))


def explore_current_step(game):
    """The node the run has to resolve next."""
    steps = explore_steps()
    index = explore_node_index(game)
    if index < 0 or index >= len(steps):
        return None
    return steps[index]


def explore_choice_style(choice):
    """The style of a choice, from the tag of its official name."""
    match = re.match(r"\[(.+?)\]", choice.get("name", ""))
    if match:
        return CHOICE_STYLES.get(match.group(1), PLAIN_STYLE)
    if "eventSerialChoice" in choice.get("id", ""):
        return STORY_STYLE
    return PLAIN_STYLE


def explore_choice_value_type(choice_id):
    """The ability a choice gives, from the last number of its identifier."""
    digits = [char for char in choice_id.rsplit("_", 1)[-1] if char.isdigit()]
    if not digits:
        return VALUE_TYPES[0]
    index = int(digits[-1]) - 1
    if 0 <= index < len(VALUE_TYPES):
        return VALUE_TYPES[index]
    return VALUE_TYPES[0]


def explore_group(group_id):
    """The squad of the official tables."""
    return explore_table()["exploreGroupData"].get(group_id)


def explore_group_by_code(code):
    """The squad of the official tables that carries the given code."""
    if code.endswith(GROUP_CODE_SUFFIX):
        code = code[: -len(GROUP_CODE_SUFFIX)]
    for group_id in sorted(explore_table()["exploreGroupData"]):
        group = explore_group(group_id)
        if group is not None and group.get("code") == code:
            return group_id
    return None


def explore_first_group():
    """The squad the player gets when none is picked."""
    groups = explore_table()["exploreGroupData"]
    return groups[sorted(groups)[0]]


def explore_initial_values(group):
    """The abilities a squad starts a run with."""
    values = {}
    initial = group.get("initialValues") or {}
    for value_type in VALUE_TYPES:
        values[value_type] = int(initial.get(value_type, 0))
    return values


def explore_heritage_type(state):
    """The ability the squad of the run is good at."""
    group = explore_group(_get(state, "groupId"))
    if group is None:
        return VALUE_TYPES[0]
    return group.get("heritageValueType") or VALUE_TYPES[0]


def explore_history(player_data):
    """What the last runs of the player gathered."""
    extra = getattr(player_data, "extra_save", None)
    save_obj = getattr(extra, "save_obj", None)
    if not isinstance(save_obj, dict):
        return []
    history = save_obj.get("explore_history")
    if not isinstance(history, list):
        return []
    return history


def explore_remember_run(player_data, gains):
    """Keep what a run gathered, so that the next run inherits it."""
    extra = getattr(player_data, "extra_save", None)
    save_obj = getattr(extra, "save_obj", None)
    if not isinstance(save_obj, dict):
        return
    history = save_obj.get("explore_history")
    if not isinstance(history, list):
        history = []
    history.append({value_type: int(gains.get(value_type, 0)) for value_type in VALUE_TYPES})
    save_obj["explore_history"] = history[-explore_record_limit():]


def explore_heritage(player_data):
    """The abilities that the last runs of the player leave behind."""
    heritage = {value_type: 0 for value_type in VALUE_TYPES}
    for record in explore_history(player_data):
        for value_type, value in _items(record):
            if value_type in heritage:
                heritage[value_type] += int(value)
    return heritage


def explore_baseline(player_data, game):
    """The abilities the squad of the run had when the run started.

    The heritage the run inherited is the one the last result carries, so
    the baseline of the run can be read at any time.
    """
    state = explore_state(game)
    group = explore_group(_get(state, "groupId"))
    baseline = {value_type: 0 for value_type in VALUE_TYPES}
    if group is None:
        return baseline
    initial = explore_initial_values(group)
    heritage = explore_inherited(player_data)
    for value_type in VALUE_TYPES:
        baseline[value_type] = initial[value_type] + heritage[value_type]
    return baseline


def explore_inherited(player_data):
    """The abilities the last result leaves to the next run."""
    outer = explore_outer(player_data)
    heritage = {value_type: 0 for value_type in VALUE_TYPES}
    for value_type, value in _items(
        _get(_get(outer, "lastGameResult"), "heritageAbilities")
    ):
        if value_type in VALUE_TYPES:
            heritage[value_type] = int(value)
    return heritage


def explore_run_gains(player_data, game):
    """The abilities that the running itself has gathered."""
    state = explore_state(game)
    baseline = explore_baseline(player_data, game)
    abilities = _get(state, "abilities") or {}
    gains = {}
    for value_type in VALUE_TYPES:
        gains[value_type] = max(
            0, int(_get(abilities, value_type, 0)) - baseline[value_type]
        )
    return gains


def explore_current_abilities(player_data, game=None):
    """The abilities of the squad right now."""
    if game is None:
        game = explore_game(player_data)
    if game is not None:
        abilities = _get(explore_state(game), "abilities") or {}
        return {
            value_type: int(_get(abilities, value_type, 0)) for value_type in VALUE_TYPES
        }
    # Without a run the squad still keeps what the last runs left behind.
    group = explore_first_group()
    initial = explore_initial_values(group)
    heritage = explore_heritage(player_data)
    return {
        value_type: initial[value_type] + heritage[value_type]
        for value_type in VALUE_TYPES
    }


def _mission_state(node):
    """The state of a mission, however the save keeps it."""
    if isinstance(node, int):
        return node
    return int(_get(node, "state", MISSION_ACTIVE))


def _mission_finished(state):
    """The mission reached the goal the official table gives it."""
    if _mission_state(state) == MISSION_CLAIMED:
        return True
    progress = _elements(_get(state, "progress"))
    if len(progress) < 2:
        return False
    return int(progress[0]) >= int(progress[1])


def _abilities_reached(abilities, value_types, values):
    """The squad has the abilities a mission asks for."""
    for value_type, value in zip(value_types, values):
        if int(_get(abilities, value_type, 0)) < int(value):
            return False
    return True


def refresh_explore_missions(player_data, targets=(), stages=(), events=(), games=0):
    """Move the missions of the hidden front forward.

    The missions count what the player has done, so they move forward when
    something happens. The progress itself is kept in the save, because the
    client reads the missions of the run.
    """
    table = explore_table()
    states = explore_outer(player_data)["mission"]
    abilities = explore_current_abilities(player_data)
    for mission_id in sorted(table["missionData"]):
        mission = table["missionData"][mission_id]
        limit = int(mission.get("progressUpLimit", 1))
        state = {}
        if mission_id in states:
            state = _get(states, mission_id) or {}
        if _mission_state(state) == MISSION_CLAIMED:
            continue
        progress = _elements(_get(state, "progress"))
        current = int(progress[0]) if progress else 0
        template = mission.get("template")
        params = mission.get("param") or []
        if template == "PassTargetX" and params and params[0] in targets:
            current += 1
        elif template == "PassStageX" and params and params[0] in stages:
            current += 1
        elif template == "FinishEventX" and params and params[0] in events:
            current += 1
        elif template == "FinishGameNTimes":
            current += games
        elif template == "FinishEventNTimes":
            current += len(events)
        elif template == "ReachAbility" and len(params) >= 6:
            current = 1 if _abilities_reached(
                abilities, params[:3], params[3:6]
            ) else 0
        states[mission_id] = {
            "state": MISSION_ACTIVE,
            "progress": [min(current, limit), limit],
        }
    return states


def completed_explore_missions(player_data):
    """The number of the finished missions of the hidden front."""
    states = refresh_explore_missions(player_data)
    finished = 0
    for _, state in _items(states):
        if _mission_finished(state):
            finished += 1
    return finished


def explore_claim_missions(player_data, mission_ids):
    """Pay out the rewards of the finished missions."""
    table = explore_table()
    missions = table["missionData"]
    states = refresh_explore_missions(player_data)
    items = []
    for mission_id in mission_ids:
        if mission_id not in states:
            continue
        state = _get(states, mission_id)
        if _mission_state(state) == MISSION_CLAIMED:
            continue
        if not _mission_finished(state):
            continue
        for reward in missions[mission_id]["rewards"]:
            grant_mission_reward(player_data, reward, items)
        limit = int(missions[mission_id].get("progressUpLimit", 1))
        states[mission_id] = {
            "state": MISSION_CLAIMED,
            "progress": [limit, limit],
        }
    return items


def explore_choice_outcome(game, event_id, choice_id):
    """What a choice gives and whether the squad is able to take it."""
    table = explore_table()
    choice = table["exploreChoiceData"].get(choice_id)
    if choice is None:
        return None
    state = explore_state(game)
    style = explore_choice_style(choice)
    value_type = explore_choice_value_type(choice_id)
    heritage_type = explore_heritage_type(state)
    abilities = _get(state, "abilities") or {}
    condition = int(style["condition"])
    success = int(_get(abilities, heritage_type, 0)) >= condition
    delta = {}
    for other_type in VALUE_TYPES:
        if success:
            delta[other_type] = int(
                style["own"] if other_type == value_type else style["others"]
            )
        else:
            delta[other_type] = 2
    return {
        "success": success,
        "delta": delta,
        "condition": {heritage_type: condition},
        "successRate": 1.0 if success else 0.0,
    }


def explore_event_node(game, event_id):
    """The event of a node with the condition of every choice."""
    table = explore_table()
    event = table["exploreEventData"].get(event_id)
    if event is None:
        return None
    choices = []
    for choice_id in event.get("choiceIds", []):
        outcome = explore_choice_outcome(game, event_id, choice_id)
        if outcome is None:
            continue
        choices.append(
            {
                "eventId": event_id,
                "choiceId": choice_id,
                "abilitiesDelta": outcome["delta"],
                "abilitiesCondition": outcome["condition"],
                "successRate": outcome["successRate"],
            }
        )
    return {
        "type": NODE_EVENT,
        "nodeEvent": {"events": [event_id], "choices": choices},
    }


def explore_target_node(step):
    """The checkpoint of a node.

    The targets of the checkpoint are in the state of the run, because the
    client reads them from there.
    """
    return {"type": NODE_CHECK, "nodeEvent": None}


def explore_choice_at(player_data, index):
    """The choice of the current node at the given place.

    The client asks for a choice by its place in the node, not by its name.
    """
    game = explore_game(player_data)
    if game is None or not isinstance(index, int) or isinstance(index, bool):
        return None
    node = _get(game, "node") or {}
    choices = _elements(_get(_get(node, "nodeEvent") or {}, "choices"))
    if index < 0 or index >= len(choices):
        return None
    choice_id = _get(choices[index], "choiceId")
    return choice_id if isinstance(choice_id, str) else None


def explore_target_at(player_data, index):
    """The target of the current node at the given place.

    The client asks for a target by its place in the node, not by its name.
    """
    game = explore_game(player_data)
    if game is None or not isinstance(index, int) or isinstance(index, bool):
        return None
    targets = _elements(_get(explore_state(game), "targets"))
    if index < 0 or index >= len(targets):
        return None
    return str(targets[index])


def explore_target_met(player_data, target, abilities, events=None):
    """The squad is able to pass the target when it meets its goal."""
    for value_type, required in target["targetValues"].items():
        if int(_get(abilities, value_type, 0)) < int(required):
            return False
    locked = target.get("lockedLevelId")
    if locked and not has_cleared_opening_stage(player_data, locked, 2):
        return False
    required_event = target.get("requireEventId")
    if required_event and events is not None and required_event not in events:
        return False
    return True


def explore_next_stage(stage_id):
    """The stage that follows the given one."""
    stage = explore_table()["exploreStageData"].get(stage_id)
    if stage is None:
        return None
    return stage.get("nextStageId")


def explore_broadcasts(steps, index):
    """The broadcasts the player has heard up to the given node."""
    table = explore_table()
    broadcasts = table.get("broadcastData") or {}
    heard = {}
    for position, step in enumerate(steps):
        if position >= index:
            break
        stage_id = step["stageId"]
        if step["kind"] == NODE_EVENT:
            heard[stage_id] = heard.get(stage_id, 0) + 1
        else:
            heard.setdefault(stage_id, 0)
    result = []
    for broadcast_id in sorted(broadcasts):
        broadcast = broadcasts[broadcast_id]
        stage_id = broadcast.get("stageId")
        if stage_id not in heard:
            continue
        if int(broadcast.get("eventCount", 0)) <= heard[stage_id]:
            result.append(broadcast_id)
    return result


def explore_map_display(steps):
    """The map of the run, as the client draws it."""
    stages = []
    for step in steps:
        if step["stageId"] not in stages:
            stages.append(step["stageId"])
    control_points = []
    for index, stage_id in enumerate(stages):
        control_points.append(
            {
                "stageId": stage_id,
                "pos": {"x": float(index * 100), "y": 0.0},
            }
        )
    return {
        "nodeSeed": random.randint(1, 2**31 - 1),
        "pathSeed": random.randint(1, 2**31 - 1),
        "controlPoints": control_points,
    }


def sync_explore_node(game):
    """Move the run onto the node it has to resolve next."""
    state = explore_state(game)
    steps = explore_steps()
    step = explore_current_step(game)
    if step is None:
        state["state"] = STATE_WIN
        state["targets"] = []
        game["node"] = None
        return
    state["state"] = STATE_WAIT_CONFIRM
    state["blockStageId"] = None
    state["stageId"] = step["stageId"]
    state["nextStageId"] = explore_next_stage(step["stageId"])
    state["broadCast"] = explore_broadcasts(steps, explore_node_index(game))
    if step["kind"] == NODE_EVENT:
        state["targets"] = []
        game["node"] = explore_event_node(game, step["eventId"])
    else:
        state["targets"] = list(step["targetIds"])
        game["node"] = explore_target_node(step)


def explore_select_init_group(player_data, group_id, heritage=None):
    """Start a run with the squad the player picked."""
    group = explore_group(group_id)
    if group is None:
        return None

    outer = explore_outer(player_data)
    inherited = {}
    inherit = True
    if isinstance(heritage, dict):
        inherited = {
            value_type: int(value)
            for value_type, value in heritage.items()
            if value_type in VALUE_TYPES
        }
    elif heritage is False:
        # The player starts without the heritage of the last runs.
        inherit = False
    if inherit:
        inherited = explore_inherited(player_data)
    else:
        # The run inherits nothing, so the last result keeps no heritage
        # either and the baseline of the run stays readable.
        last = _get(outer, "lastGameResult")
        if last is not None:
            last["heritageAbilities"] = {value_type: 0 for value_type in VALUE_TYPES}

    initial = explore_initial_values(group)
    abilities = {}
    for value_type in VALUE_TYPES:
        abilities[value_type] = initial[value_type] + inherited.get(value_type, 0)

    steps = explore_steps()
    game = {
        "state": {
            "abilities": abilities,
            "groupId": group_id,
            "groupCode": f"{group['code']}{GROUP_CODE_SUFFIX}",
            "state": STATE_WAIT_CONFIRM,
            "targets": [],
            "stageId": None,
            "nextStageId": None,
            "stageNodeIndex": 0,
            "blockStageId": None,
            "broadCast": [],
            "startTs": int(time.time()),
        },
        "node": None,
        "map": {"display": explore_map_display(steps)},
        "log": {"passEvents": [], "passTargets": []},
    }
    sync_explore_node(game)
    store_explore_game(player_data, game)
    refresh_explore_missions(player_data)
    return game


def explore_apply_gains(player_data, game, delta):
    """Add the abilities of a decision to the run."""
    state = explore_state(game)
    abilities = _get(state, "abilities") or {}
    gains = explore_run_gains(player_data, game)
    baseline = explore_baseline(player_data, game)
    limit = explore_value_max()
    applied = {}
    for value_type in VALUE_TYPES:
        gained = max(
            0, min(limit, gains[value_type] + int(delta.get(value_type, 0)))
        )
        applied[value_type] = gained - gains[value_type]
        gains[value_type] = gained
        abilities[value_type] = baseline[value_type] + gained
    return applied


def explore_select_event_option(player_data, choice_id):
    """Resolve the event of the current node."""
    game = explore_game(player_data)
    if game is None:
        return None
    step = explore_current_step(game)
    if step is None or step["kind"] != NODE_EVENT:
        return None

    table = explore_table()
    event = table["exploreEventData"].get(step["eventId"])
    if event is None or choice_id not in event.get("choiceIds", []):
        return None

    outcome = explore_choice_outcome(game, step["eventId"], choice_id)
    if outcome is None:
        return None
    applied = explore_apply_gains(player_data, game, outcome["delta"])

    state = explore_state(game)
    log = _get(game, "log") or {}
    log["passEvents"] = _elements(_get(log, "passEvents")) + [step["eventId"]]
    state["stageNodeIndex"] = explore_node_index(game) + 1
    sync_explore_node(game)
    refresh_explore_missions(player_data, events=[step["eventId"]])
    return {
        "abilitiesDelta": applied,
        "choiceChose": choice_id,
        "success": outcome["success"],
    }


def explore_confirm_pass_target(player_data, target_id=None):
    """Try to pass the checkpoint of the current node."""
    game = explore_game(player_data)
    if game is None:
        return None
    step = explore_current_step(game)
    if step is None or step["kind"] == NODE_EVENT:
        return None

    state = explore_state(game)
    targets = [str(target) for target in _elements(_get(state, "targets"))]
    if target_id is None:
        target_id = targets[0] if targets else None
    if target_id is None or target_id not in targets:
        return None

    table = explore_table()
    target = table["exploreTargetData"].get(target_id)
    if target is None:
        return None

    abilities = _get(state, "abilities") or {}
    if not explore_target_met(player_data, target, abilities):
        state["state"] = STATE_BLOCKING
        state["blockStageId"] = step["stageId"]
        return {
            "passed": False,
            "required": dict(target["targetValues"]),
            "targetId": target_id,
        }

    log = _get(game, "log") or {}
    log["passTargets"] = _elements(_get(log, "passTargets")) + [target_id]
    state["targets"] = []
    state["state"] = STATE_FINISH_NODE
    state["stageNodeIndex"] = explore_node_index(game) + 1
    sync_explore_node(game)
    refresh_explore_missions(
        player_data, targets=[target_id], stages=[step["stageId"]]
    )
    return {"passed": True, "targetId": target_id}


def explore_select_target_option(player_data, target_id):
    """Pick the ending of the run."""
    game = explore_game(player_data)
    if game is None:
        return None
    step = explore_current_step(game)
    if step is None or step["kind"] == NODE_EVENT:
        return None
    return explore_confirm_pass_target(player_data, target_id)


def _explore_finish(player_data, game, success):
    """Keep the run as a record and hand the abilities to the next one."""
    outer = explore_outer(player_data)
    state = explore_state(game)
    record = {
        "success": bool(success),
        "path": _plain(_get(_get(game, "map") or {}, "display") or {}),
    }
    outer["historyPaths"] = _elements(_get(outer, "historyPaths")) + [record]
    gains = explore_run_gains(player_data, game)
    explore_remember_run(player_data, gains)
    outer["lastGameResult"] = {
        "groupId": _get(state, "groupId"),
        "groupCode": _get(state, "groupCode"),
        "heritageAbilities": explore_heritage(player_data),
    }
    store_explore_game(player_data, None)
    refresh_explore_missions(player_data, games=1 if success else 0)
    return record


def explore_settle_game(player_data):
    """Finish the run and keep its result as the heritage of the next one."""
    game = explore_game(player_data)
    if game is None:
        return None
    state = explore_state(game)
    success = _get(state, "state") == STATE_WIN
    return _explore_finish(player_data, game, success)


def explore_give_up_game(player_data):
    """Abandon the run that is going on."""
    game = explore_game(player_data)
    if game is None:
        return None
    return _explore_finish(player_data, game, False)


def explore_migrate_legacy_run(player_data):
    """Drop a run that the client cannot read.

    Earlier saves kept the state of the run as a plain string and the record
    of a run as a set of names the client never looks at. The client reads
    the run into its own classes and refuses a member that does not fit, so
    such a run is dropped and such a record is rewritten.
    """
    explore = _get(player_data["mainline"], "explore")
    if explore is None:
        return False
    changed = False

    game = _get(explore, "game")
    if game is not None and isinstance(_get(game, "state"), str):
        explore["game"] = None
        changed = True

    outer = explore_outer(player_data)
    records = _elements(_get(outer, "historyPaths"))
    if not records:
        return changed
    rewritten = []
    for record in records:
        if "success" in record and "path" in record:
            rewritten.append(record)
            continue
        abilities = _get(record, "abilities") or {}
        explore_remember_run(
            player_data,
            {
                value_type: int(_get(abilities, value_type, 0))
                for value_type in VALUE_TYPES
            },
        )
        rewritten.append(
            {
                "success": _get(record, "result") == RESULT_WIN,
                "path": {"nodeSeed": 0, "pathSeed": 0, "controlPoints": []},
            }
        )
        changed = True
    outer["historyPaths"] = rewritten
    return changed
