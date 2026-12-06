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
"""

import random
import re

from ..const.filepath import ACTIVITY_TABLE
from .const_json_loader import const_json_loader
from .opening_mission import grant_mission_reward
from .opening_quest import has_cleared_opening_stage


VALUE_TYPES = ("TEAMVALUE_1", "TEAMVALUE_2", "TEAMVALUE_3")
NODE_EVENT = "EVENT"
NODE_CHECK = "CHECK"
NODE_END = "END"
STATE_WIN = "WIN"
STATE_FINISH_NODE = "FINISH_NODE"
STATE_BLOCKING = "BLOCKING"
STATE_WAIT_CONFIRM = "WAIT_CONFIRM"
# The state of a mission of the hidden front, as the official template keeps
# it: an open mission carries its progress, a claimed one is done.
MISSION_ACTIVE = 2
MISSION_CLAIMED = 3
# The suffix the official template puts behind the code of a squad.
GROUP_CODE_SUFFIX = "-001"
RESULT_WIN = "WIN"
RESULT_FAIL = "FAIL"
RESULT_GIVE_UP = "GIVE_UP"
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
    """The elements of a player data list, as plain data."""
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


def explore_game(player_data):
    """The run of the player, if there is one."""
    explore = _get(player_data["mainline"], "explore")
    game = _get(explore, "game")
    if game is None or _get(game, "abilities") is None:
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


def explore_current_step(game):
    """The node the run has to resolve next."""
    steps = explore_steps()
    index = int(_get(game, "stageNodeIndex", 0))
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


def explore_initial_values(group):
    """The abilities a squad starts a run with."""
    values = {}
    initial = group.get("initialValues") or {}
    for value_type in VALUE_TYPES:
        values[value_type] = int(initial.get(value_type, 0))
    return values


def explore_heritage(player_data):
    """The abilities that the last runs of the player leave behind."""
    outer = explore_outer(player_data)
    limit = explore_record_limit()
    heritage = {value_type: 0 for value_type in VALUE_TYPES}
    records = _elements(_get(outer, "historyPaths"))
    for record in records[-limit:]:
        for value_type, value in _items(_get(record, "abilities")):
            if value_type in heritage:
                heritage[value_type] += int(value)
    return heritage


def explore_run_gains(game):
    """The abilities that the running itself has gathered."""
    group = explore_group(_get(game, "groupId"))
    gains = {value_type: 0 for value_type in VALUE_TYPES}
    if group is None:
        return gains
    initial = explore_initial_values(group)
    heritage = _get(game, "heritageAbilities") or {}
    abilities = _get(game, "abilities") or {}
    for value_type in VALUE_TYPES:
        total = int(_get(abilities, value_type, 0))
        gains[value_type] = total - initial[value_type] - int(
            _get(heritage, value_type, 0)
        )
    return gains


def explore_total_abilities(game):
    """The abilities of the squad, the ones of the past runs included."""
    group = explore_group(_get(game, "groupId"))
    total = {value_type: 0 for value_type in VALUE_TYPES}
    if group is None:
        return total
    initial = explore_initial_values(group)
    heritage = _get(game, "heritageAbilities") or {}
    for value_type in VALUE_TYPES:
        total[value_type] = initial[value_type] + int(_get(heritage, value_type, 0))
    return total


def explore_records(player_data):
    """Everything the player has done in the hidden front."""
    outer = explore_outer(player_data)
    records = []
    decisions = 0
    completed = 0
    targets = set()
    events = set()
    for record in _elements(_get(outer, "historyPaths")):
        records.append(record)
        decisions += len(_elements(_get(record, "passEvents")))
        targets.update(_elements(_get(record, "passTargets")))
        events.update(_elements(_get(record, "passEvents")))
        if _get(record, "result") == RESULT_WIN:
            completed += 1

    game = explore_game(player_data)
    if game is not None:
        log = _get(game, "log") or {}
        decisions += len(_elements(_get(log, "passEvents")))
        targets.update(_elements(_get(game, "targets")))
        events.update(_elements(_get(log, "passEvents")))

    stages = set()
    table = explore_table()
    for target_id in targets:
        target = table["exploreTargetData"].get(target_id)
        if target is not None:
            stages.add(target["linkStageId"])

    abilities = {}
    if game is not None:
        abilities = explore_total_abilities(game)
    else:
        # Without a run the squad still keeps what the last runs left behind.
        group_id = None
        for record in reversed(records):
            group_id = _get(record, "groupId")
            if group_id:
                break
        group = explore_group(group_id) if group_id else None
        if group is None:
            groups = explore_table()["exploreGroupData"]
            group = groups[sorted(groups)[0]]
        initial = explore_initial_values(group)
        heritage = explore_heritage(player_data)
        for value_type in VALUE_TYPES:
            abilities[value_type] = initial[value_type] + heritage[value_type]
    return {
        "records": records,
        "runs": len(records),
        "completed": completed,
        "decisions": decisions,
        "targets": targets,
        "events": events,
        "stages": stages,
        "abilities": abilities,
    }


def explore_mission_progress(mission, records):
    """The progress and the completion of a mission of the hidden front."""
    template = mission.get("template")
    params = mission.get("param") or []
    limit = int(mission.get("progressUpLimit", 1))
    if template == "PassTargetX" and params:
        done = params[0] in records["targets"]
        return (1 if done else 0), limit, done
    if template == "PassStageX" and params:
        done = params[0] in records["stages"]
        return (1 if done else 0), limit, done
    if template == "FinishEventX" and params:
        done = params[0] in records["events"]
        return (1 if done else 0), limit, done
    if template == "FinishGameNTimes" and params:
        current = records["completed"]
        return current, limit, current >= limit
    if template == "FinishEventNTimes" and params:
        current = records["decisions"]
        return current, limit, current >= limit
    if template == "ReachAbility" and len(params) >= 6:
        types = params[:3]
        values = [int(value) for value in params[3:6]]
        done = all(
            int(records["abilities"].get(value_type, 0)) >= required
            for value_type, required in zip(types, values)
        )
        return (1 if done else 0), limit, done
    return 0, limit, False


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


def refresh_explore_missions(player_data):
    """Recompute the state of the missions of the hidden front."""
    table = explore_table()
    records = explore_records(player_data)
    states = explore_outer(player_data)["mission"]
    for mission_id in sorted(table["missionData"]):
        mission = table["missionData"][mission_id]
        current, limit, _ = explore_mission_progress(mission, records)
        if mission_id in states:
            if _mission_state(states[mission_id]) == MISSION_CLAIMED:
                continue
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
        mission = missions.get(mission_id)
        if mission is None or mission_id not in states:
            continue
        state = states[mission_id]
        if _mission_state(state) == MISSION_CLAIMED:
            continue
        if not _mission_finished(state):
            continue
        for reward in mission["rewards"]:
            grant_mission_reward(player_data, reward, items)
        limit = int(mission.get("progressUpLimit", 1))
        states[mission_id] = {
            "state": MISSION_CLAIMED,
            "progress": [limit, limit],
        }
    return items


def explore_event_node(game, event_id):
    """The event of a node with the condition of every choice."""
    table = explore_table()
    event = table["exploreEventData"].get(event_id)
    if event is None:
        return None
    heritage_type = _get(game, "heritageValueType")
    choices = []
    for choice_id in event["choiceIds"]:
        choice = table["exploreChoiceData"].get(choice_id)
        if choice is None:
            continue
        style = explore_choice_style(choice)
        choices.append(
            {
                "id": choice_id,
                "name": choice["name"],
                "desc": choice["desc"],
                "successDesc": choice["successDesc"],
                "failureDesc": choice["failureDesc"],
                "abilitiesCondition": {heritage_type: int(style["condition"])},
            }
        )
    return {
        "type": NODE_EVENT,
        "nodeEvent": {
            "eventId": event_id,
            "name": event["name"],
            "desc": event["desc"],
            "typeName": event["typeName"],
            "iconId": event["iconId"],
            "choices": choices,
        },
        "targets": None,
    }


def explore_target_node(step):
    """The checkpoint of a node with the goal of every target."""
    table = explore_table()
    targets = table["exploreTargetData"]
    options = []
    for target_id in step["targetIds"]:
        target = targets.get(target_id)
        if target is None:
            continue
        options.append(
            {
                "id": target_id,
                "name": target["name"],
                "desc": target["desc"],
                "targetValues": dict(target["targetValues"]),
                "isEnd": bool(target["isEnd"]),
            }
        )
    return {"type": step["kind"], "nodeEvent": None, "targets": options}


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


def explore_map_display(steps):
    """The map of the run, as the client draws it."""
    control_points = []
    for index, step in enumerate(steps):
        control_points.append(
            {
                "index": index,
                "stageId": step["stageId"],
                "type": step["kind"],
                "position": {"x": index * 100.0, "y": 0.0, "z": 0.0},
            }
        )
    return {
        "nodeSeed": random.randint(1, 2**31 - 1),
        "pathSeed": random.randint(1, 2**31 - 1),
        "controlPoints": control_points,
    }


def sync_explore_node(game):
    """Move the run onto the node it has to resolve next."""
    step = explore_current_step(game)
    if step is None:
        game["state"] = STATE_WIN
        game["node"] = None
        return
    game["state"] = STATE_WAIT_CONFIRM
    game["blockStageId"] = None
    if step["kind"] == NODE_EVENT:
        game["node"] = explore_event_node(game, step["eventId"])
    else:
        game["node"] = explore_target_node(step)


def explore_select_init_group(player_data, group_id, heritage=None):
    """Start a run with the squad the player picked."""
    group = explore_group(group_id)
    if group is None:
        return None

    outer = explore_outer(player_data)
    inherited = {}
    if isinstance(heritage, dict):
        inherited = {
            value_type: int(value)
            for value_type, value in heritage.items()
            if value_type in VALUE_TYPES
        }
    else:
        last = _get(outer, "lastGameResult")
        last_abilities = _get(last, "heritageAbilities")
        if last_abilities is not None:
            for value_type, value in _items(last_abilities):
                if value_type in VALUE_TYPES:
                    inherited[value_type] = int(value)

    heritage_type = group["heritageValueType"]
    initial = explore_initial_values(group)
    heritage_total = explore_heritage(player_data)
    for value_type in VALUE_TYPES:
        inherited[value_type] = max(
            int(inherited.get(value_type, 0)), int(heritage_total.get(value_type, 0))
        )

    abilities = {}
    for value_type in VALUE_TYPES:
        abilities[value_type] = initial[value_type] + inherited[value_type]

    steps = explore_steps()
    game = {
        "state": STATE_WAIT_CONFIRM,
        "abilities": abilities,
        "heritageAbilities": dict(inherited),
        "groupId": group_id,
        "groupCode": f"{group['code']}{GROUP_CODE_SUFFIX}",
        "heritageValueType": heritage_type,
        "targets": [],
        "nextStageId": None,
        "stageNodeIndex": 0,
        "blockStageId": None,
        "broadCast": None,
        "node": None,
        "map": {"display": explore_map_display(steps)},
        "log": {"passEvents": [], "passTargets": []},
    }
    sync_explore_node(game)
    store_explore_game(player_data, game)
    refresh_explore_missions(player_data)
    return game


def explore_apply_gains(game, delta):
    """Add the abilities of a decision to the run."""
    group = explore_group(_get(game, "groupId"))
    if group is None:
        return {value_type: 0 for value_type in VALUE_TYPES}
    initial = explore_initial_values(group)
    heritage = _get(game, "heritageAbilities") or {}
    gains = explore_run_gains(game)
    limit = explore_value_max()
    applied = {}
    for value_type in VALUE_TYPES:
        gained = max(0, min(limit, gains[value_type] + int(delta.get(value_type, 0))))
        applied[value_type] = gained - gains[value_type]
        gains[value_type] = gained
    abilities = _get(game, "abilities")
    for value_type in VALUE_TYPES:
        abilities[value_type] = (
            initial[value_type] + int(_get(heritage, value_type, 0)) + gains[value_type]
        )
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
    if event is None or choice_id not in event["choiceIds"]:
        return None
    choice = table["exploreChoiceData"].get(choice_id)
    if choice is None:
        return None

    heritage_type = _get(game, "heritageValueType")
    style = explore_choice_style(choice)
    value_type = explore_choice_value_type(choice_id)
    abilities = _get(game, "abilities")
    success = int(_get(abilities, heritage_type, 0)) >= int(style["condition"])

    delta = {value_type: 0 for value_type in VALUE_TYPES}
    for other_type in VALUE_TYPES:
        if success:
            delta[other_type] = int(
                style["own"] if other_type == value_type else style["others"]
            )
        else:
            delta[other_type] = 2
    applied = explore_apply_gains(game, delta)

    log = _get(game, "log")
    log["passEvents"] = _elements(_get(log, "passEvents")) + [step["eventId"]]
    game["stageNodeIndex"] = int(_get(game, "stageNodeIndex", 0)) + 1
    sync_explore_node(game)
    refresh_explore_missions(player_data)
    return {
        "abilitiesDelta": applied,
        "choiceChose": choice_id,
        "success": success,
    }


def explore_confirm_pass_target(player_data, target_id=None):
    """Try to pass the checkpoint of the current node."""
    game = explore_game(player_data)
    if game is None:
        return None
    step = explore_current_step(game)
    if step is None or step["kind"] != NODE_CHECK:
        return None
    if target_id is None:
        target_id = step["targetIds"][0]
    if target_id not in step["targetIds"]:
        return None

    table = explore_table()
    target = table["exploreTargetData"].get(target_id)
    if target is None:
        return None
    if not explore_target_met(player_data, target, _get(game, "abilities")):
        game["state"] = STATE_BLOCKING
        game["blockStageId"] = step["stageId"]
        return {
            "passed": False,
            "required": dict(target["targetValues"]),
            "targetId": target_id,
        }

    log = _get(game, "log")
    game["targets"] = _elements(_get(game, "targets")) + [target_id]
    log["passTargets"] = _elements(_get(log, "passTargets")) + [target_id]
    game["state"] = STATE_FINISH_NODE
    game["stageNodeIndex"] = int(_get(game, "stageNodeIndex", 0)) + 1
    sync_explore_node(game)
    refresh_explore_missions(player_data)
    return {"passed": True, "targetId": target_id}


def explore_select_target_option(player_data, target_id):
    """Pick the ending of the run."""
    game = explore_game(player_data)
    if game is None:
        return None
    step = explore_current_step(game)
    if step is None or step["kind"] != NODE_END:
        return None
    if target_id not in step["targetIds"]:
        return None

    table = explore_table()
    target = table["exploreTargetData"].get(target_id)
    if target is None:
        return None
    log = _get(game, "log")
    events = set(_elements(_get(log, "passEvents")))
    if not explore_target_met(player_data, target, _get(game, "abilities"), events):
        game["state"] = STATE_BLOCKING
        game["blockStageId"] = step["stageId"]
        return {
            "passed": False,
            "required": dict(target["targetValues"]),
            "targetId": target_id,
        }

    game["targets"] = _elements(_get(game, "targets")) + [target_id]
    log["passTargets"] = _elements(_get(log, "passTargets")) + [target_id]
    game["state"] = STATE_WIN
    game["stageNodeIndex"] = int(_get(game, "stageNodeIndex", 0)) + 1
    game["node"] = None
    refresh_explore_missions(player_data)
    return {"passed": True, "targetId": target_id}


def _explore_record(game, result):
    """The record of a run that is over."""
    log = _get(game, "log")
    return {
        "groupId": _get(game, "groupId"),
        "groupCode": _get(game, "groupCode"),
        "abilities": explore_run_gains(game),
        "targets": _elements(_get(game, "targets")),
        "passEvents": _elements(_get(log, "passEvents")),
        "passTargets": _elements(_get(log, "passTargets")),
        "result": result,
    }


def _explore_finish(player_data, game, result):
    """Keep the run as a record and hand the abilities to the next one."""
    outer = explore_outer(player_data)
    record = _explore_record(game, result)
    outer["historyPaths"] = _elements(_get(outer, "historyPaths")) + [record]
    outer["lastGameResult"] = {
        "groupId": _get(game, "groupId"),
        "groupCode": _get(game, "groupCode"),
        "heritageAbilities": explore_heritage(player_data),
    }
    store_explore_game(player_data, None)
    refresh_explore_missions(player_data)
    return record


def explore_settle_game(player_data):
    """Finish the run and keep its result as the heritage of the next one."""
    game = explore_game(player_data)
    if game is None:
        return None
    result = RESULT_WIN if _get(game, "state") == STATE_WIN else RESULT_FAIL
    return _explore_finish(player_data, game, result)


def explore_give_up_game(player_data):
    """Abandon the run that is going on."""
    game = explore_game(player_data)
    if game is None:
        return None
    return _explore_finish(player_data, game, RESULT_GIVE_UP)
