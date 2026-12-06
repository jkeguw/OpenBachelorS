"""Mainline special story stages and the extra conditions that unlock them.

A ``SPECIAL_STORY`` stage (``spst_*``) hangs off an ordinary stage and only opens
once every entry of its ``extraCondition`` list holds. The battle statistics the
client sends with ``battleFinish`` carry what those templates ask for, so the
relevant facts are remembered per source stage and replayed on later checks.
"""

import json
import logging
import os

from ..const.filepath import STAGE_TABLE, STORY_TABLE, TMPL_JSON
from .const_json_loader import const_json_loader
from .opening_equipment import opening_battle_stats
from .opening_mission import grant_mission_reward


logger = logging.getLogger(__name__)

HIDDEN_STAGE_FACTS = "opening_hidden_stage_facts"
HIDDEN_STAGE_REWARDS = "opening_hidden_stage_rewards"
PASSED = 2

# ``Torappu.Battle.CounterType`` for enemies and for characters. The request
# encodes them either by name or by their ordinal.
ENEMY_COUNTERS = {"HP_ZERO": 0, "FALLDOWN": 1, "REACH_EXIT": 2, "ENCOUNTER": 3, "DEADLIKE_REACH_EXIT": 4}
CHAR_COUNTERS = {"SPAWN": 0, "DEAD": 1, "WITHDRAW": 2}

EMPTY_FACT = {
    "state": 0,
    "chars": [],
    "aliveChars": [],
    "deadChars": [],
    "aliveEnemies": [],
    "killedEnemies": [],
    "enemyHp": {},
    "entityIds": [],
}


def _values(node):
    """Plain values of a list that may be a plain list or a const/overlay view."""
    if isinstance(node, list):
        return list(node)
    if isinstance(node, dict):
        return list(node.values())
    return [value for _, value in node]


def _decoded(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return None
    return value


def _counter_names(counters, name):
    return {name, counters[name]}


def _counter_total(rows, id_field, entity_id, counters, name):
    """Sum the statistics entries of one entity for one counter type."""
    wanted = _counter_names(counters, name)
    total = 0
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("Key"), dict):
            continue
        key, value = row["Key"], row.get("Value")
        if key.get(id_field) != entity_id or key.get("counterType") not in wanted:
            continue
        if type(value) is int:
            total += value
    return total


def _entity_ids(rows, id_field):
    ids = set()
    for row in rows:
        if isinstance(row, dict) and isinstance(row.get("Key"), dict):
            entity_id = row["Key"].get(id_field)
            if isinstance(entity_id, str):
                ids.add(entity_id)
    return ids


def _snapshot_ratio(snapshot):
    """The ``hp / maxHp`` ratio one enemy snapshot reports."""
    if not isinstance(snapshot, dict):
        return None
    attributes = snapshot.get("attributes")
    source = attributes if isinstance(attributes, dict) else snapshot
    hp, max_hp = source.get("hp"), source.get("maxHp")
    if not isinstance(hp, (int, float)) or not isinstance(max_hp, (int, float)) or max_hp <= 0:
        return None
    return hp / max_hp


def _enemy_snapshots(stats, enemy_id):
    """Every logged snapshot of one enemy, oldest first."""
    advanced = _decoded(stats.get("enemyAdvancedStats"))
    if not isinstance(advanced, dict):
        return []
    snapshots = _decoded(advanced.get("snapshots"))
    collected = []
    if isinstance(snapshots, dict):
        entries = snapshots.get(enemy_id)
        if isinstance(entries, list):
            collected = entries
    elif isinstance(snapshots, list):
        for row in snapshots:
            if not isinstance(row, dict) or not isinstance(row.get("Key"), dict):
                continue
            if row["Key"].get("enemyId") != enemy_id:
                continue
            value = _decoded(row.get("Value"))
            if isinstance(value, list):
                collected = value
    return [entry for entry in collected if isinstance(entry, dict)]


def _enemy_hp_ratio(stats, enemy_id):
    """The health ratio an enemy had when the battle ended.

    A real battle reports it through ``extraBattleInfo`` as an
    ``ATTRIBUTE,<enemyId>,HP_RATIO,<ratio>`` key; the snapshot list of
    ``enemyAdvancedStats`` is only a fallback for battles that fill it in.
    """
    info = _decoded(stats.get("extraBattleInfo"))
    if isinstance(info, dict):
        prefix = "ATTRIBUTE,%s,HP_RATIO," % enemy_id
        reported = [key[len(prefix):] for key in info if isinstance(key, str) and key.startswith(prefix)]
        for text in reversed(reported):
            try:
                return float(text)
            except ValueError:
                continue
    snapshots = _enemy_snapshots(stats, enemy_id)
    if not snapshots:
        return None
    ordered = sorted(
        snapshots,
        key=lambda entry: entry.get("ts") if isinstance(entry.get("ts"), (int, float)) else 0,
    )
    for snapshot in reversed(ordered):
        ratio = _snapshot_ratio(snapshot)
        if ratio is not None:
            return ratio
    return None


def _battle_entity_ids(stats):
    """Every character entity the battle reported.

    The operators the player deployed show up in ``charStats``, but an entity
    that belongs to the map - a scripted character or a trap of the stage - is
    only reported through the skills it used or through the ``SIMPLE`` counters
    of ``extraBattleInfo``.
    """
    ids = set()
    triggered = _decoded(stats.get("skillTrigStats"))
    if isinstance(triggered, list):
        for row in triggered:
            key = row.get("Key") if isinstance(row, dict) else None
            if isinstance(key, dict) and isinstance(key.get("charId"), str):
                ids.add(key["charId"])
    info = _decoded(stats.get("extraBattleInfo"))
    if isinstance(info, dict):
        for key in info:
            if not isinstance(key, str) or not key.startswith("SIMPLE,"):
                continue
            parts = key.split(",")
            if len(parts) > 1 and parts[1]:
                ids.add(parts[1])
    return ids


def _facts(player_data):
    store = player_data.extra_save.save_obj.setdefault(HIDDEN_STAGE_FACTS, {})
    return store if isinstance(store, dict) else {}


STATS_DUMP_DIR = "diagnostics/hidden-stage-stats"


def _dump_stats(stage_id, stats):
    """Keep the raw statistics of a hidden stage source battle for verification.

    One file per stage, so that replaying several source stages keeps every
    sample instead of only the most recent one.
    """
    name = "".join(char if char.isalnum() or char in "-_." else "_" for char in stage_id)
    path = os.path.join(STATS_DUMP_DIR, name + ".json")
    try:
        os.makedirs(STATS_DUMP_DIR, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"stageId": stage_id, "stats": stats}, handle, ensure_ascii=False)
    except OSError:
        logger.warning("Could not write %s", path)


def _fact(player_data, stage_id):
    entry = _facts(player_data).get(stage_id)
    if not isinstance(entry, dict):
        return dict(EMPTY_FACT, enemyHp={})
    merged = dict(EMPTY_FACT, enemyHp={})
    merged.update({key: value for key, value in entry.items() if key in EMPTY_FACT})
    return merged


def record_hidden_stage_facts(player_data, stage_id, complete_state, summary):
    """Remember what one cleared battle proves about a stage's hidden conditions."""
    if complete_state < PASSED:
        return
    stats = opening_battle_stats(summary)
    if not stats:
        return
    if stage_id in _special_story_source_stages():
        _dump_stats(stage_id, stats)
    enemy_rows = _decoded(stats.get("enemyStats"))
    char_rows = _decoded(stats.get("charStats"))
    enemy_rows = enemy_rows if isinstance(enemy_rows, list) else []
    char_rows = char_rows if isinstance(char_rows, list) else []

    chars = set(_entity_ids(char_rows, "charId"))
    deployed = _decoded(stats.get("charList"))
    if isinstance(deployed, dict):
        # ``charList`` is keyed by instance id, which is a plain number, while
        # only the entries that already carry an entity id are of any use here.
        chars.update(key for key in deployed if isinstance(key, str) and "_" in key)

    # Traps and tokens are counted as characters, and a trap that was never
    # destroyed is not reported at all, so only a death disproves survival.
    dead_chars = {
        char_id for char_id in chars
        if _counter_total(char_rows, "charId", char_id, CHAR_COUNTERS, "DEAD") > 0
    }
    alive_chars = chars - dead_chars
    enemy_ids = _entity_ids(enemy_rows, "enemyId")
    killed = {
        enemy_id for enemy_id in enemy_ids
        if _counter_total(enemy_rows, "enemyId", enemy_id, ENEMY_COUNTERS, "HP_ZERO") > 0
    }
    alive_enemies = {
        enemy_id for enemy_id in enemy_ids
        if _counter_total(enemy_rows, "enemyId", enemy_id, ENEMY_COUNTERS, "ENCOUNTER") > 0
        and enemy_id not in killed
    }
    enemy_hp = {}
    for enemy_id in enemy_ids:
        ratio = _enemy_hp_ratio(stats, enemy_id)
        if ratio is not None:
            enemy_hp[enemy_id] = ratio

    entity_ids = set(chars) | _battle_entity_ids(stats)
    entry = _fact(player_data, stage_id)
    if complete_state < entry["state"]:
        return
    _facts(player_data)[stage_id] = {
        "state": complete_state,
        "chars": sorted(chars),
        "aliveChars": sorted(alive_chars),
        "deadChars": sorted(dead_chars),
        "aliveEnemies": sorted(alive_enemies),
        "killedEnemies": sorted(killed),
        "enemyHp": enemy_hp,
        "entityIds": sorted(entity_ids),
    }


def _replay_char_id(skin_id):
    """The plain operator id behind a replay skin id such as ``char_002_amiya#2``."""
    return skin_id.split("@", 1)[0].split("#", 1)[0]


def recover_hidden_stage_facts(player_data):
    """Fill in the operator facts of stages cleared before this feature existed.

    Only the saved battle replay is available for those runs, which records the
    squad and the deployments but no enemy state.
    """
    store = _facts(player_data)
    manager = getattr(player_data, "battle_replay_manager", None)
    if manager is None or not hasattr(manager, "get_battle_replay_filepath"):
        return
    stages = player_data["dungeon"]["stages"]
    for stage_id in _special_story_source_stages():
        if stage_id not in stages or stages[stage_id]["state"] < PASSED:
            continue
        if isinstance(store.get(stage_id), dict) and store[stage_id].get("state"):
            continue
        try:
            with open(manager.get_battle_replay_filepath(stage_id), encoding="utf-8") as handle:
                replay = json.load(handle)
        except (OSError, ValueError):
            continue
        journal = replay.get("journal") if isinstance(replay, dict) else None
        if not isinstance(journal, dict):
            continue
        chars = set()
        for entry in journal.get("logs") or ():
            if not isinstance(entry, dict):
                continue
            signature = entry.get("signiture")
            if isinstance(signature, dict) and isinstance(signature.get("charId"), str):
                chars.add(_replay_char_id(signature["charId"]))
        for member in journal.get("squad") or ():
            if not isinstance(member, dict):
                continue
            skin_id = member.get("skinId")
            if isinstance(skin_id, str) and skin_id:
                chars.add(_replay_char_id(skin_id))
        if not chars:
            continue
        store[stage_id] = {
            "state": stages[stage_id]["state"],
            "chars": sorted(chars),
            "aliveChars": sorted(chars),
            "deadChars": [],
            "aliveEnemies": [],
            "killedEnemies": [],
            "enemyHp": {},
        }


_SOURCE_STAGES = None


def _special_story_source_stages():
    """Every stage an ``extraCondition`` of a special story stage refers to."""
    global _SOURCE_STAGES
    if _SOURCE_STAGES is not None:
        return _SOURCE_STAGES
    stages = const_json_loader[STAGE_TABLE]["stages"]
    sources = set()
    for _, config in stages:
        if config["stageType"] != "SPECIAL_STORY":
            continue
        for _, condition in config["extraCondition"] or ():
            for param in _values(condition["unlockParam"]):
                if not isinstance(param, str):
                    continue
                for part in param.replace(";", ",").split(","):
                    if part in stages:
                        sources.add(part)
    _SOURCE_STAGES = sorted(sources)
    return _SOURCE_STAGES


_STORY_IDS = None


def _read_story_stage_ids():
    """Every stage a ``ReadStorySome`` condition asks about."""
    stages = const_json_loader[STAGE_TABLE]["stages"]
    wanted = set()
    for _, config in stages:
        if config["stageType"] != "SPECIAL_STORY":
            continue
        for _, condition in config["extraCondition"] or ():
            if condition["template"] != "ReadStorySome":
                continue
            params = [param for param in _values(condition["unlockParam"])]
            if params and isinstance(params[0], str):
                wanted.update(part for part in params[0].split(";") if part)
    return sorted(wanted)


def sync_special_story_flags(player_data):
    """Commit the story flags the hidden stage conditions read.

    The client checks the ``ReadStorySome`` template itself, so the flags of a
    story that played before its stage has to be there even when the story can
    no longer be replayed.
    """
    flags = player_data["status"]["flags"]
    stages = player_data["dungeon"]["stages"]
    for stage_id in _read_story_stage_ids():
        if stage_id not in stages or stages[stage_id]["state"] < PASSED:
            continue
        for story_id in _story_ids(stage_id):
            if not (story_id in flags and flags[story_id]):
                flags[story_id] = 1


def _story_ids(stage_id):
    """The story entries that play for one stage."""
    global _STORY_IDS
    if _STORY_IDS is None:
        mapping = {}
        for story_id, story in const_json_loader[STORY_TABLE]:
            trigger = story["trigger"] if "trigger" in story else None
            key = trigger["key"] if trigger is not None and "key" in trigger else None
            if isinstance(key, str):
                mapping.setdefault(key, []).append(story_id)
        _STORY_IDS = mapping
    return _STORY_IDS.get(stage_id, [])


def _story_read(player_data, stage_id):
    flags = player_data["status"]["flags"]
    for story_id in _story_ids(stage_id):
        if story_id in flags and flags[story_id]:
            return True
    # The story of a stage plays before its first battle and cannot be replayed,
    # so a cleared stage proves it was shown even when the client never committed
    # the read flag.
    stages = player_data["dungeon"]["stages"]
    return stage_id in stages and stages[stage_id]["state"] >= PASSED


def _has_item(player_data, item_id):
    inventory = player_data["inventory"]
    return item_id in inventory and inventory[item_id] > 0


def _pass_stage_with_enemy_alive(player_data, params):
    fact = _fact(player_data, params[1])
    return fact["state"] >= int(params[0]) and params[2] in fact["aliveEnemies"]


def _pass_stage_with_char_alive(player_data, params):
    """A stage cleared while every listed operator, trap or token survived.

    Only a death disproves survival: a trap that is never destroyed is not
    reported in ``charStats`` at all. An entity that belongs to the map is not
    reported there either, but it shows up through the skills it used.
    """
    fact = _fact(player_data, params[1])
    if fact["state"] < int(params[0]):
        return False
    for entity_id in params[2:]:
        if entity_id in fact["deadChars"]:
            return False
        if entity_id not in fact["entityIds"]:
            return False
    return True


def _pass_stage_with_enemy_hp(player_data, params):
    """A stage cleared while one enemy still had a health ratio to report.

    The ratio is the only criterion: an enemy can be counted as ``HP_ZERO`` and
    still carry the ratio the client reports for it, as a scripted death does.
    """
    fact = _fact(player_data, params[1])
    if fact["state"] < int(params[0]):
        return False
    ratio = fact["enemyHp"].get(params[2])
    return ratio is not None and ratio >= float(params[3])


def _pass_stage_with_template(player_data, params):
    fact = _fact(player_data, params[1])
    return fact["state"] >= int(params[0]) and params[2] in fact["chars"]


def _pass_stage_with_char(player_data, params):
    required, char_id = int(params[0]), params[2]
    for stage_id in params[1].split(","):
        if not stage_id:
            continue
        fact = _fact(player_data, stage_id)
        if fact["state"] >= required and char_id in fact["chars"]:
            return True
    return False


def _read_story_some(player_data, params):
    stage_ids = [stage_id for stage_id in params[0].split(";") if stage_id]
    return sum(1 for stage_id in stage_ids if _story_read(player_data, stage_id)) >= int(params[1])


TEMPLATES = {
    "PassStageWithEnemyAlive": _pass_stage_with_enemy_alive,
    "PassStageWithCharAlive": _pass_stage_with_char_alive,
    "PassStageWithEnemyHp": _pass_stage_with_enemy_hp,
    "PassStageWithTemplate": _pass_stage_with_template,
    "PassStageWithChar": _pass_stage_with_char,
    "ReadStorySome": _read_story_some,
}


def opening_special_story_ready(player_data, config):
    """Whether every extra condition and key item of a special story stage holds."""
    for _, condition in config["extraCondition"] or ():
        handler = TEMPLATES.get(condition["template"])
        params = [param for param in _values(condition["unlockParam"])]
        if handler is None or len(params) < 2:
            logger.warning("Unknown special story condition %s", condition["template"])
            return False
        if not handler(player_data, params):
            return False
    for _, info in config["extraInfo"] or ():
        key_item = info["keyItemId"] if "keyItemId" in info else None
        if key_item is not None and not _has_item(player_data, key_item):
            return False
    return True


def special_story_rewards(stage_id):
    """The reward a hidden stage pays out, read from the official table."""
    config = _special_story_stages().get(stage_id)
    if config is None:
        return None
    rewards = []
    for _, info in config["extraInfo"] or ():
        for _, reward in info["rewards"] or ():
            rewards.append(reward.copy())
    return rewards


def claim_special_story_reward(player_data, stage_id):
    """Pay out the reward of a hidden stage.

    The client asks for it once the stage has been played, and the official
    table marks the reward as payable a single time.
    """
    rewards = special_story_rewards(stage_id)
    if rewards is None:
        return None
    stages = player_data["dungeon"]["stages"]
    if stage_id not in stages or stages[stage_id]["state"] < PASSED:
        return None

    claimed = player_data.extra_save.save_obj.setdefault(HIDDEN_STAGE_REWARDS, {})
    if stage_id in claimed:
        return []
    items = []
    for reward in rewards:
        grant_mission_reward(player_data, reward, items)
    claimed[stage_id] = 1
    return items


def _special_story_stages():
    """Every special story stage of the stage table."""
    stages = const_json_loader[STAGE_TABLE]["stages"]
    return {
        stage_id: config
        for stage_id, config in stages
        if config["stageType"] == "SPECIAL_STORY"
    }


_OFFICIAL_LEVELS = None


def _official_levels():
    """The records the official template ships for the special story stages."""
    global _OFFICIAL_LEVELS
    if _OFFICIAL_LEVELS is None:
        template = const_json_loader[TMPL_JSON].copy()
        levels = template.get("dungeon", {}).get("cowLevel") or {}
        _OFFICIAL_LEVELS = {
            stage_id: record
            for stage_id, record in levels.items()
            if isinstance(record, dict)
        }
    return _OFFICIAL_LEVELS


def _unmet_value(condition):
    """The progress of a condition that does not hold yet."""
    if condition["template"] == "ReadStorySome":
        params = [param for param in _values(condition["unlockParam"])]
        target = int(params[1]) if len(params) > 1 else 1
        return [0, target]
    return False


def special_story_levels_template():
    """The special story records a fresh account starts out with.

    The client reads the unlock progress of a hidden stage from
    ``dungeon.cowLevel``. It only shows the stage at all when the record of the
    stage is there, so every special story stage needs one.
    """
    official = _official_levels()
    levels = {}
    for stage_id, config in _special_story_stages().items():
        base = official.get(stage_id) or {}
        levels[stage_id] = {
            "id": stage_id,
            "type": "STAGE",
            "val": [
                _unmet_value(condition)
                for _, condition in config["extraCondition"] or ()
            ],
            "fts": base.get("fts", 0),
            "rts": base.get("rts", 0),
        }
    return levels


def _condition_progress(player_data, condition):
    """The progress of one unlock condition, in the shape the client reads.

    A condition that counts something reports ``[value, target]``, every other
    one reports whether it holds.
    """
    template = condition["template"]
    params = [param for param in _values(condition["unlockParam"])]
    if template == "ReadStorySome":
        if len(params) < 2:
            return False
        stage_ids = [stage_id for stage_id in params[0].split(";") if stage_id]
        target = int(params[1])
        value = sum(1 for stage_id in stage_ids if _story_read(player_data, stage_id))
        return [min(value, target), target]
    handler = TEMPLATES.get(template)
    if handler is None or len(params) < 2:
        logger.warning("Unknown special story condition %s", template)
        return False
    return bool(handler(player_data, params))


def sync_special_story_levels(player_data):
    """Keep the unlock progress of the special story stages up to date.

    The client shows a hidden stage only when ``dungeon.cowLevel`` holds the
    record of the stage, and it reads how far the unlock conditions came from
    the same record.
    """
    dungeon = player_data["dungeon"]
    if "cowLevel" not in dungeon:
        dungeon["cowLevel"] = {}
    levels = dungeon["cowLevel"]
    official = _official_levels()
    for stage_id, config in _special_story_stages().items():
        if stage_id not in levels:
            base = official.get(stage_id) or {}
            levels[stage_id] = {
                "id": stage_id,
                "type": "STAGE",
                "val": [],
                "fts": base.get("fts", 0),
                "rts": base.get("rts", 0),
            }
        record = levels[stage_id]
        record["id"] = stage_id
        record["type"] = "STAGE"
        record["val"] = [
            _condition_progress(player_data, condition)
            for _, condition in config["extraCondition"] or ()
        ]
