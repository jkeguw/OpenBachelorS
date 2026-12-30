from datetime import UTC, datetime
import random
from uuid import uuid4

from .. import content, features
from ..const.filepath import GAMEDATA_CONST, RETRO_TABLE, STAGE_TABLE, TMPL_JSON, ZONE_TABLE
from ..gacha import progression
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..user.full_open import full_open_today, settle_full_open
from .hand_table import fixed_gold_row_present, hand_section
from ..user.operator_reward import award_opening_operator
from ..medals.award import refresh_opening_medals
from ..char_build.char_template import repair_unlocked_patch_forms
from .drops import (
    grant_battle_item,
    load_stage_drop_multiplier,
    repeatable_battle_drops,
    scaled_drop_count,
)
from ..util.opening_hidden_stage import (
    opening_special_story_ready,
    record_hidden_stage_facts,
    sync_special_story_flags,
    sync_special_story_levels,
)
from ..mission.missions import grant_mission_reward
from ..user.profile_cosmetics import COSMETIC_TYPES
from ..retro.unlock import (
    available_retro_stages,
    opened_retro_stage,
    opened_retro_stages,
    unlock_mainline_retro_blocks,
)
from ..side_story.events import (
    CURRENT_ACTIVITY,
    RETRO_STAGE_FIRST_COMPLETES,
    battle_reward_activity,
    current_side_story_battle_end,
    is_side_story_stage,
    is_side_story_token,
    refresh_side_story_entry,
    side_story_battle_token,
    side_story_can_enter,
    side_story_rewards_open,
    side_story_stage_activity,
    side_story_stage_is_open,
    transferred_battle,
)
from .six_star import (
    finished_rune_levels,
    parse_six_star_tags,
    six_star_normal_stage,
)
from ..storyreview.review import refresh_opening_story_review
from .weekly_supply import zone_is_open
from ..resource.stock_base import log_off


BATTLE_ATTEMPT_KEY = "opening_battle"
# A stored attempt only counts as a newer battle when its timestamp is a real
# time. The client does not always send the time of the battle, and a leftover
# attempt with a far away timestamp must not block the next battle.
BATTLE_ATTEMPT_FRESH_SECONDS = 3600
STORY_STAGE_EXTRAS_KEY = "opening_story_stage_extras"
FAILED = 1
PASSED = 2
COMPLETE = 3
# Root stage prerequisites and first-clear counts that the client tables lack.
STAGE_RULES_DATA = "data/opening_stage_rules.json"
WEEKLY_STAGE_UNLOCK = "main_00-10"
# The client hard-codes the chip zone lock at 1-10; open_server_table resFullOpenDesc says the same.
CHIP_STAGE_UNLOCK = "main_01-10"
# PRTS 博士等级: the official cap is playerApMap + 75 (+45 揭幕者们, +30 相变临界).
AP_CAP_BONUS = 75


def _side_story_activity(stage_id, timestamp):
    activity_id = side_story_stage_activity(stage_id, timestamp)
    if activity_id is not None and stage_id in const_json_loader[RETRO_TABLE]["stageList"]:
        # The claim window keeps the event open, but no longer owns permanent battles.
        if not side_story_rewards_open(timestamp, activity_id) or timestamp > current_side_story_battle_end(activity_id):
            return None
    return activity_id


def _stage_source(player_data, stage_id, timestamp, *, side_story_end=None):
    stages = player_data["dungeon"]["stages"]
    stage_table = const_json_loader[STAGE_TABLE]
    configs = stage_table["stages"]
    if stage_id not in stages or stage_id not in configs or not content.stage_playable(player_data, stage_id):
        return None, None
    config = configs[stage_id]
    retro_table = const_json_loader[RETRO_TABLE]
    in_retro = stage_id in retro_table["stageList"]
    if side_story_end is not None or _side_story_activity(stage_id, timestamp) is not None:
        if side_story_can_enter(player_data) and side_story_stage_is_open(config, timestamp, battle_end=side_story_end):
            return config, None
        return None, None
    if config["stageType"] != "ACTIVITY" or not in_retro:
        return config, None

    windows = stage_table["stageValidInfo"]
    if stage_id in windows:
        window = windows[stage_id]
        start, end = window["startTs"], window["endTs"]
        if (start < 0 or start <= timestamp) and (end < 0 or timestamp <= end):
            return config, None
    stage = opened_retro_stage(player_data, stage_id, timestamp)
    return (stage, retro_table["zoneToRetro"][stage["zoneId"]]) if stage is not None else (None, None)


def get_opening_stage(player_data, stage_id, timestamp=None, *, side_story_end=None):
    now = int(faketime()) if timestamp is None else timestamp
    stage, _ = _stage_source(player_data, stage_id, now, side_story_end=side_story_end)
    return stage


def has_cleared_opening_stage(player_data, stage_id, min_state=PASSED):
    stages = player_data["dungeon"]["stages"]
    return stage_id in stages and stages[stage_id]["state"] >= min_state


def _opening_six_star_compatible(stage):
    """The official compatible record of a six-star stage, if it has one.

    A six-star variant covers its normal stage: the record keeps that stage
    free of charge and pays its rewards out on a complete clear only.
    """
    if stage["difficulty"] != "SIX_STAR":
        return None
    stage_id = stage["stageId"]
    base_id = stage_id[:-2] if stage_id.endswith("#s") else stage_id
    compatible = const_json_loader[STAGE_TABLE]["sixStarCompatibleInfo"]
    if base_id not in compatible:
        return None
    return compatible[base_id]


def _lower_difficulty_stages(stage):
    difficulty = stage["diffGroup"]
    stage_table = const_json_loader[STAGE_TABLE]
    configs = stage_table["stages"]
    stage_id = stage["stageId"]
    if stage["difficulty"] == "SIX_STAR":
        compatible = _opening_six_star_compatible(stage)
        if compatible is None:
            return None, None
        normal_id = compatible["stageId"]
        return (configs[normal_id] if normal_id in configs else None), None
    if difficulty not in ("NORMAL", "TOUGH"):
        return None, None
    group_key = "toughId" if difficulty == "TOUGH" else "normalId"
    for _, group in stage_table["diffGroupTable"]:
        if group[group_key] == stage_id:
            normal_id = group["normalId"] if difficulty == "TOUGH" else None
            easy_id = group["easyId"]
            return (
                configs[normal_id] if normal_id is not None and normal_id in configs else None,
                configs[easy_id] if easy_id is not None and easy_id in configs else None,
            )
    return None, None


def unlock_conditions(stage_id, config, zone_table):
    if stage_id == "guide_02":
        return [("guide_01", "PASS")]

    zone_id = config["zoneId"]
    conditions = config["unlockCondition"]
    if is_side_story_stage(stage_id) or config["stageType"] == "SPECIAL_STORY":
        return [
            (condition["stageId"], condition["completeState"])
            for _, condition in conditions
        ]
    zones = zone_table["mainlineAdditionInfo"]
    if zone_id in zones and config["stageType"] in ("MAIN", "SUB"):
        if conditions:
            return [
                (condition["stageId"], condition["completeState"])
                for _, condition in conditions
            ]
        zone = zones[zone_id]
        predecessor = zone["preposedZoneId"]
        if predecessor and stage_id == zone["startStageId"]:
            return [(zones[predecessor]["endStageId"], "PASS")]
        roots = const_json_loader[STAGE_RULES_DATA]["rootPrerequisites"]
        if stage_id in roots:
            return [(roots[stage_id], "PASS")]
    weekly = zone_table["weeklyAdditionInfo"]
    if zone_id in weekly:
        gate = (
            CHIP_STAGE_UNLOCK if weekly[zone_id]["type"] == "EVOLVE"
            else WEEKLY_STAGE_UNLOCK
        )
        return [(gate, "PASS")] + [
            (condition["stageId"], condition["completeState"])
            for _, condition in conditions
        ]
    return []


def stage_requirements(stage_id, config, stage_table, zone_table):
    conditions = unlock_conditions(stage_id, config, zone_table)
    if not conditions:
        return []
    story_groups = stage_table["storyStageShowGroup"]
    if stage_id not in story_groups:
        return [((predecessor,), state) for predecessor, state in conditions]

    display_stages = tuple(
        row["accordingStageId"]
        for _, row in story_groups[stage_id]
        if row["accordingStageId"] is not None
    )
    requirements = []
    for predecessor, state in conditions:
        alternatives = (predecessor,)
        if predecessor in display_stages:
            for _, group in stage_table["diffGroupTable"]:
                variants = (group["easyId"], group["normalId"], group["toughId"])
                if predecessor in variants:
                    alternatives = tuple(
                        stage for stage in display_stages if stage in variants
                    )
                    break
        requirements.append((alternatives, state))
    return requirements


def six_star_milestone_gates(stage_table):
    return {
        milestone["unlockStageId"]: (group_id, milestone["nodePoint"])
        for group_id, group in stage_table["sixStarMilestoneInfo"]
        for _, milestone in group["milestoneDataList"]
        if milestone["unlockStageId"] is not None
    }


SIX_STAR_MILESTONE_UNLOCK = 0
SIX_STAR_MILESTONE_FINISH = 1
SIX_STAR_MILESTONE_CONFIRMED = 2

# ``PlayerSixStarTagFinishState``. The client derives both rune groups from this
# single value, so a finished second group also counts as a finished first one.
SIX_STAR_TAG_FINISH_NONE = 0
SIX_STAR_TAG_FINISH_LEVEL1 = 1
SIX_STAR_TAG_FINISH_LEVEL2 = 2

# ``advancedRuneIdList1`` / ``advancedRuneIdList2`` of a six-star stage.
SIX_STAR_RUNE_FIELDS = (
    ("advancedRuneIdList1", SIX_STAR_TAG_FINISH_LEVEL1),
    ("advancedRuneIdList2", SIX_STAR_TAG_FINISH_LEVEL2),
)


def _opening_six_star_values(node):
    """Plain values of a list that may be a plain list or a const/overlay view."""
    if isinstance(node, list):
        return list(node)
    return [value for _, value in node]


def opening_six_star_milestones(group_id):
    """The official milestones of one six-star (sandbox simulation) group."""
    groups = const_json_loader[STAGE_TABLE]["sixStarMilestoneInfo"]
    return groups[group_id]["milestoneDataList"] if group_id in groups else None


def opening_six_star_group_of_stage(stage_id):
    """The milestone group a six-star stage scores into, if it belongs to one."""
    groups = const_json_loader[STAGE_TABLE]["sixStarMilestoneInfo"]
    for group_id, group in groups:
        for member in _opening_six_star_values(group["stageIdList"]):
            if member == stage_id:
                return group_id
    return None


def opening_six_star_rune_level(stage, runes):
    """The highest rune level a selection asks a six-star stage for."""
    level = SIX_STAR_TAG_FINISH_NONE
    for field, value in SIX_STAR_RUNE_FIELDS:
        allowed = set(_opening_six_star_values(stage[field]))
        if any(rune in allowed for rune in runes):
            level = max(level, value)
    return level


def opening_six_star_allowed_runes(stage):
    """Every rune id a six-star stage offers."""
    allowed = set()
    for field, _ in SIX_STAR_RUNE_FIELDS:
        allowed.update(_opening_six_star_values(stage[field]))
    return allowed


def opening_six_star_default_runes(stage):
    """The runes a cleared six-star stage carries in the official data.

    The official account data holds the first rune of both groups for every
    stage it cleared, so a stage without a selection of the player falls back
    to them.
    """
    runes = []
    for field, _ in SIX_STAR_RUNE_FIELDS:
        values = _opening_six_star_values(stage[field])
        if values:
            runes.append(values[0])
    return runes


def refresh_opening_six_star_points(player_data):
    """Recompute every six-star group score from the finished rune levels.

    The official tables carry no score per stage, so the group score is the sum
    of the finished rune levels over the stages the group lists.
    """
    groups = player_data["dungeon"]["sixStar"]["groups"]
    records = player_data["dungeon"]["sixStar"]["stages"]
    for group_id, group in const_json_loader[STAGE_TABLE]["sixStarMilestoneInfo"]:
        if group_id not in groups:
            continue
        point = 0
        for stage_id in _opening_six_star_values(group["stageIdList"]):
            if stage_id in records:
                point += int(records[stage_id]["tagFinish"])
        groups[group_id]["point"] = point


def refresh_opening_six_star_milestones(player_data):
    """Mark the milestones the player already reached as ready to claim.

    The client only offers a milestone once its state says ``FINISH``, so the
    state has to follow the stored score even when nothing was claimed yet.
    """
    refresh_opening_six_star_points(player_data)
    groups = player_data["dungeon"]["sixStar"]["groups"]
    for group_id, group in groups:
        milestones = opening_six_star_milestones(group_id)
        if milestones is None:
            continue
        point = int(group["point"])
        rewards = group["rewards"]
        for _, milestone in milestones:
            reward_id = milestone["id"]
            if reward_id not in rewards or point < int(milestone["nodePoint"]):
                continue
            entry = rewards[reward_id]
            state = int(entry["state"]) if "state" in entry else SIX_STAR_MILESTONE_UNLOCK
            if state < SIX_STAR_MILESTONE_FINISH:
                entry["state"] = SIX_STAR_MILESTONE_FINISH


def confirm_opening_six_star_reward(player_data, group_id, reward_ids):
    """Pay out the milestones of a six-star group the player already reached.

    Returns ``None`` when the group does not exist, otherwise the granted items.
    """
    from ..mission.missions import grant_mission_reward

    milestones = opening_six_star_milestones(group_id)
    if milestones is None:
        return None
    groups = player_data["dungeon"]["sixStar"]["groups"]
    if group_id not in groups:
        return None
    group = groups[group_id]
    rewards = group["rewards"]
    by_id = {milestone["id"]: milestone for _, milestone in milestones}
    refresh_opening_six_star_milestones(player_data)
    items = []
    for reward_id in reward_ids or ():
        if reward_id not in by_id or reward_id not in rewards:
            continue
        milestone = by_id[reward_id]
        entry = rewards[reward_id]
        state = int(entry["state"]) if "state" in entry else SIX_STAR_MILESTONE_UNLOCK
        if state >= SIX_STAR_MILESTONE_CONFIRMED:
            continue
        if int(group["point"]) < int(milestone["nodePoint"]):
            continue
        if "rewardList" in milestone:
            for _, reward in milestone["rewardList"]:
                grant_mission_reward(player_data, reward, items)
        entry["state"] = SIX_STAR_MILESTONE_CONFIRMED
        if milestone["unlockStageId"] is not None:
            # The unlocked stage is a normal record gated by the score, not a rune stage.
            unlock_opening_stages(player_data, advance_main_progress=False)
    return items


def unlock_six_star_stage(player_data, stage_id):
    records = player_data["dungeon"]["sixStar"]["stages"]
    if stage_id not in records:
        records[stage_id] = {"tagFinish": 0, "tagSelected": []}


def is_mainline_progress_stage(stage_id, config):
    return (
        config["stageType"] in ("MAIN", "SUB")
        and config["difficulty"] == "NORMAL"
        and config["diffGroup"] not in ("EASY", "TOUGH")
        and not stage_id.startswith("hard_")
    )


def _new_opening_stage_record(stage_id):
    return {
        "stageId": stage_id,
        "completeTimes": 0,
        "startTimes": 0,
        "practiceTimes": 0,
        "state": 0,
        "hasBattleReplay": 0,
        "noCostCnt": 0,
    }


def unlock_opening_stages(
    player_data, cleared_stage_id=None, *, first_clear=False,
    linked_stage_ids=(), advance_main_progress=True,
):
    stages = player_data["dungeon"]["stages"]
    stage_table = const_json_loader[STAGE_TABLE]
    zone_table = const_json_loader[ZONE_TABLE]
    milestone_gates = six_star_milestone_gates(stage_table)
    now = int(faketime())
    sync_special_story_flags(player_data)
    sync_special_story_levels(player_data)
    refresh_opening_six_star_milestones(player_data)
    refresh_side_story_entry(player_data, now)
    unlock_mainline_retro_blocks(player_data)
    opened_stages = opened_retro_stages(player_data)
    # The client reads a zone as unlocked once it holds a record, so entry stages exist before the block is bought.
    retro_stages = {**available_retro_stages(player_data), **opened_stages}
    unlocked = []
    main_progress = None
    cleared_stage_ids = {cleared_stage_id, *linked_stage_ids}
    for stage_id, config in stage_table["stages"]:
        if stage_id in stages:
            continue
        side_story = _side_story_activity(stage_id, now) is not None
        if side_story and (not side_story_can_enter(player_data) or not side_story_stage_is_open(config, now)):
            continue
        special_story = config["stageType"] == "SPECIAL_STORY"
        if special_story:
            # A hidden stage hangs off its source stage and adds its own conditions.
            conditions = [
                ((condition["stageId"],), condition["completeState"])
                for _, condition in config["unlockCondition"]
            ]
            if not conditions or not opening_special_story_ready(player_data, config):
                continue
        elif stage_id in retro_stages and not side_story:
            config = retro_stages[stage_id]
            conditions = [
                ((condition["stageId"],), condition["completeState"])
                for _, condition in config["unlockCondition"]
            ]
        else:
            conditions = stage_requirements(
                stage_id, config, stage_table, zone_table
            )
            if not conditions:
                continue
        if (
            not special_story
            and stage_id not in milestone_gates
            and cleared_stage_id is not None
            and conditions
            and not any(
                cleared_stage_ids.intersection(predecessors) for predecessors, _ in conditions
            )
        ):
            continue
        if not all(
            any(
                has_cleared_opening_stage(
                    player_data, predecessor,
                    COMPLETE if state == "COMPLETE" else PASSED,
                )
                for predecessor in predecessors
            )
            for predecessors, state in conditions
        ):
            continue
        if stage_id in milestone_gates:
            group_id, points = milestone_gates[stage_id]
            groups = player_data["dungeon"]["sixStar"]["groups"]
            if group_id not in groups or groups[group_id]["point"] < points:
                continue
        if not content.stage_unlockable(player_data, stage_id):
            continue
        stages[stage_id] = _new_opening_stage_record(stage_id)
        if side_story or stage_id not in retro_stages or stage_id in opened_stages:
            unlocked.append(stage_id)
        if config["difficulty"] == "SIX_STAR":
            unlock_six_star_stage(player_data, stage_id)
        if (
            main_progress is None
            and config["stageType"] == "MAIN"
            and is_mainline_progress_stage(stage_id, config)
        ):
            main_progress = stage_id
    if main_progress and advance_main_progress:
        status = player_data["status"]
        progress_stage_id = next((
            stage_id for stage_id in (*linked_stage_ids, cleared_stage_id)
            if stage_id is not None and is_mainline_progress_stage(
                stage_id, stage_table["stages"][stage_id]
            )
        ), None)
        if cleared_stage_id is None or (
            progress_stage_id is not None
            and (first_clear or status["mainStageProgress"] == progress_stage_id)
        ):
            status["mainStageProgress"] = main_progress
    return unlocked


def stage_start_error(player_data, stage_id, request_json):
    all_conditions = const_json_loader[STAGE_TABLE]["stageStartConds"]
    if stage_id not in all_conditions:
        return None
    condition = all_conditions[stage_id]
    if condition["isNotPass"] and has_cleared_opening_stage(player_data, stage_id):
        return None
    chars = player_data["troop"]["chars"]
    for _, required in condition["requireChars"]:
        phase = int(required["evolvePhase"].rsplit("_", 1)[-1])
        if not any(
            char["charId"] == required["charId"] and char["evolvePhase"] >= phase
            for _, char in chars
        ):
            return "Required operator or promotion is missing"

    assist = request_json.get("assistFriend")
    if assist:
        slots = assist.get("assistCharList") or []
        slot_index = assist.get("assistSlotIndex", 0)
        if (
            isinstance(slot_index, int)
            and 0 <= slot_index < len(slots)
            and slots[slot_index]
        ):
            char_id = slots[slot_index].get("charId")
            if any(char_id == excluded for _, excluded in condition["excludeAssists"]):
                return "This support operator is unavailable for this stage"
    return None


def edit_opening_stage_runes(player_data, stage_id, selected):
    stage = get_opening_stage(player_data, stage_id)
    if not stage or stage["difficulty"] != "SIX_STAR":
        return battle_error("Rune stage is unavailable")
    groups = [
        {tag for _, tag in stage[field]} for field in (
            "advancedRuneIdList1", "advancedRuneIdList2"
        )
    ]
    allowed = groups[0] | groups[1]
    if any(tag not in allowed for tag in selected) or any(
        sum(tag in group for tag in selected) > 1 for group in groups
    ):
        return battle_error("Rune selection is unavailable")
    unlock_six_star_stage(player_data, stage_id)
    player_data["dungeon"]["sixStar"]["stages"][stage_id]["tagSelected"] = selected
    return {}


def is_weekly_stage_open(stage, timestamp, player_data=None):
    weekly = const_json_loader[ZONE_TABLE]["weeklyAdditionInfo"]
    zone_id = stage["zoneId"]
    if zone_id not in weekly:
        return True
    if zone_is_open(zone_id, timestamp):
        return True
    if player_data is not None and full_open_today(player_data, timestamp):
        return True
    # CN's 04:00 reset is four hours before UTC midnight.
    game_day = datetime.fromtimestamp(timestamp + 4 * 3600, UTC).isoweekday()
    return any(day == game_day for _, day in weekly[zone_id]["daysOfWeek"])


def level_max_ap(level):
    return const_json_loader[GAMEDATA_CONST]["playerApMap"][level - 1] + AP_CAP_BONUS


def sync_opening_max_ap(status, timestamp):
    max_ap = level_max_ap(status["level"])
    if status["maxAp"] == max_ap:
        return
    # Regen under the raised cap starts now, with no credit for the time the old cap held it.
    if status["maxAp"] <= status["ap"] < max_ap:
        status["lastApAddTime"] = timestamp
    status["maxAp"] = max_ap


def refresh_opening_ap(status, timestamp):
    ap = status["ap"]
    if ap >= status["maxAp"] or timestamp <= status["lastApAddTime"]:
        return
    interval = const_json_loader[GAMEDATA_CONST]["playerApRegenSpeed"] * 60
    last_added = status["lastApAddTime"]
    recovered = (timestamp - last_added) // interval
    if recovered:
        next_ap = min(ap + recovered, status["maxAp"])
        status["ap"] = next_ap
        status["lastApAddTime"] = (
            timestamp
            if next_ap == status["maxAp"]
            else last_added + recovered * interval
        )


def _refundable_auto_deploy_ap(attempt):
    battle_times = attempt.get("battleTimes", 1)
    if battle_times == 1:
        return 0
    # The attempt's stored amount is the full multi-deploy reservation.
    prepaid_ap = attempt["apFailReturn"]
    return prepaid_ap - prepaid_ap // battle_times - attempt.get("excessApRecovery", 0)


def refresh_player_opening_ap(player_data, timestamp):
    status = player_data["status"]
    before = status["ap"]
    refresh_opening_ap(status, timestamp)
    recovered = status["ap"] - before
    if not recovered:
        return status
    attempt = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY)
    if not attempt or "completeState" in attempt:
        return status
    # A single-battle balance would have less room to recover while the hold is active.
    single_ap = before + _refundable_auto_deploy_ap(attempt)
    extra_recovery = recovered - max(0, status["maxAp"] - single_ap)
    if extra_recovery > 0:
        attempt["excessApRecovery"] = attempt.get("excessApRecovery", 0) + extra_recovery
    return status


def battle_error(message):
    return {"result": 1, "error": message}


def start_response(attempt):
    refund = attempt["apFailReturn"]
    if attempt.get("battleTimes", 1) > 1 and "singleApFailReturn" in attempt:
        refund += attempt["singleApFailReturn"] - attempt["apCost"]
    return {
        "result": 0,
        "battleId": attempt["battleId"],
        "apFailReturn": refund,
        "isApProtect": 0,
        "inApProtectPeriod": False,
        "notifyPowerScoreNotEnoughIfFailed": False,
    }


def start_opening_battle(player_data, request_json):
    from ..activities import SIDE_STORIES

    stage_id = request_json.get("stageId")
    start_ts = request_json.get("startTs")
    practice = request_json.get("usePracticeTicket") == 1
    battle_times = 1
    multiple = request_json.get("multiple")
    if multiple is not None:
        constants = const_json_loader[GAMEDATA_CONST]
        battle_times = multiple.get("battleTimes") if isinstance(multiple, dict) else None
        if type(battle_times) is not int or not (
            constants["defaultMinMultipleBattleTimes"]
            <= battle_times
            <= constants["defaultMaxMultipleBattleTimes"]
        ):
            return battle_error("Invalid auto-deploy multiplier")
        if battle_times > 1 and (practice or not request_json.get("isReplay")):
            return battle_error("Multiple rewards require auto-deploy")

    # A hidden stage is a story only battle. The client starts it through the
    # same route as an ordinary battle, but it plays a story instead of a fight,
    # so the answer carries the result of the stage. It never holds a battle
    # attempt, so it must not reuse one either.
    stage = get_opening_stage(player_data, stage_id)
    if stage is not None and stage["isStoryOnly"]:
        response = settle_story_only_battle(player_data, stage_id)
        if response is None:
            return battle_error("Stage is unavailable for battle")
        return response

    extra = player_data.extra_save.save_obj
    previous = extra.get(BATTLE_ATTEMPT_KEY)
    timestamp = int(faketime())
    if (
        previous
        and previous["stageId"] == stage_id
        and previous["practice"] == practice
        and previous["startTs"] == start_ts
        and (start_ts is not None or "completeState" not in previous)
    ):
        if previous.get("battleTimes", 1) != battle_times:
            return battle_error("Battle already started with a different multiplier")
        return start_response(previous)

    previous_ts = previous["startTs"] if previous else None
    if (
        isinstance(start_ts, int)
        and isinstance(previous_ts, int)
        and start_ts < previous_ts
        and abs(previous_ts - timestamp) <= BATTLE_ATTEMPT_FRESH_SECONDS
    ):
        return battle_error("A newer battle has already started")

    timestamp = int(faketime())
    activity_id = _side_story_activity(stage_id, timestamp) if isinstance(stage_id, str) else None
    side_story_end = (
        current_side_story_battle_end(activity_id)
        if activity_id is not None and side_story_rewards_open(timestamp, activity_id) else None
    )
    stage, retro_id = _stage_source(player_data, stage_id, timestamp, side_story_end=side_story_end)
    if stage is None or stage["isStoryOnly"]:
        return battle_error("Stage is unavailable for battle")
    stage_record = player_data["dungeon"]["stages"][stage_id]
    if battle_times > 1 and (
        not stage["canBattleReplay"]
        or not stage["canMultipleBattle"]
        or stage_record["state"] < COMPLETE
    ):
        return battle_error("Stage is unavailable for multiple auto-deploy rewards")
    start_error = stage_start_error(player_data, stage_id, request_json)
    for hook in features.FEATURES.hooks("battle_start_error"):
        if start_error:
            break
        start_error = hook(player_data, stage_id, request_json)
    if start_error:
        return battle_error(start_error)

    if not is_weekly_stage_open(stage, timestamp, player_data):
        return battle_error("Resource stage is closed")
    practice_cost = stage["practiceTicketCost"] if practice else 0
    if practice and not stage["canPractice"]:
        return battle_error("Practice is unavailable for this stage")

    status = refresh_player_opening_ap(player_data, timestamp)
    ap_cost = max(0, stage["apCost"]) if not practice else 0
    single_ap_fail_return = max(0, min(ap_cost, stage["apFailReturn"]))
    six_star_tags = None
    if not practice and stage["difficulty"] == "SIX_STAR":
        six_star_tags = parse_six_star_tags(request_json)
        if six_star_tags is not None and not finished_rune_levels(stage, six_star_tags):
            six_star_tags = None
        if six_star_tags is not None:
            # Advance mode is free (client GetApCost); no rune selected sends no tags and pays as Base.
            ap_cost = single_ap_fail_return = 0
        else:
            normal_stage = six_star_normal_stage(stage)
            if normal_stage is not None and not has_cleared_opening_stage(
                player_data, normal_stage["stageId"], COMPLETE
            ):
                linked = const_json_loader[STAGE_TABLE]["sixStarCompatibleInfo"][normal_stage["stageId"]]
                ap_cost += max(0, linked["apCost"])
                single_ap_fail_return += min(max(0, linked["apCost"]), linked["apFailReturn"])
    compatibility_stage_id = None
    if not practice and battle_times == 1:
        normal_stage, _ = _lower_difficulty_stages(stage)
        if normal_stage is not None and not has_cleared_opening_stage(
            player_data, normal_stage["stageId"], COMPLETE
        ):
            if _opening_six_star_compatible(stage) is None:
                # The merged battle pays for the normal stage as well.
                compatibility_stage_id = normal_stage["stageId"]
                normal_ap_cost = max(0, normal_stage["apCost"])
                ap_cost += normal_ap_cost
                single_ap_fail_return += min(normal_ap_cost, normal_stage["apFailReturn"])
            # A six-star compatible stage is free: only the harder stage costs sanity.

    cost = ap_cost * battle_times
    ap = status["ap"]
    if previous and "completeState" not in previous:
        ap += previous["apFailReturn"]
    if practice and status["practiceTicket"] < practice_cost:
        return battle_error("Not enough practice tickets")
    if ap < cost:
        return battle_error("Not enough sanity")
    for reserve in SIDE_STORIES.hooks("reserve_battle"):
        if error := reserve(player_data, previous, stage, activity_id, practice):
            return battle_error(error)

    if status["ap"] != ap - cost:
        if status["ap"] >= status["maxAp"] > ap - cost:
            status["lastApAddTime"] = timestamp
        status["ap"] = ap - cost
    if practice:
        status["practiceTicket"] -= practice_cost
        stage_record["practiceTimes"] += 1
    else:
        stage_record["startTimes"] += 1

    attempt = {
        "battleId": str(uuid4()),
        "startTs": start_ts,
        "stageConfigTs": timestamp,
        "stageId": stage_id,
        "practice": practice,
        "apCost": ap_cost,
        "apFailReturn": cost if battle_times > 1 else single_ap_fail_return,
        "singleApFailReturn": single_ap_fail_return,
        "battleTimes": battle_times,
        "usedAssist": request_json.get("assistFriend") is not None,
    }
    if compatibility_stage_id is not None:
        attempt["compatibilityStageId"] = compatibility_stage_id
    six_star_tags = parse_six_star_tags(request_json)
    if six_star_tags is not None:
        attempt["sixStarTags"] = six_star_tags
    if side_story_end is not None:
        # Preserve the authorized battle window when its administrator changes it during a run.
        attempt["sideStoryBattleEnd"] = side_story_end
        attempt["sideStoryActivityId"] = activity_id
    if retro_id is not None and not practice:
        attempt["openedRetro"] = {"retroId": retro_id, "levelId": stage["levelId"]}
    extra[BATTLE_ATTEMPT_KEY] = attempt
    extra["cur_stage_id"] = stage_id
    return start_response(attempt)


def finish_response():
    return {
        "result": 0,
        "apFailReturn": 0,
        "expScale": 1,
        "goldScale": 1,
        "rewards": [],
        "firstRewards": [],
        "unlockStages": [],
        "unusualRewards": [],
        "additionalRewards": [],
        "furnitureRewards": [],
        "overrideRewards": [],
        "alert": [],
        "suggestFriend": False,
        "pryResult": [],
        "itemReturn": [],
        "extra": {},
    }


def settle_story_only_battle(player_data, stage_id):
    """Clear a hidden stage.

    A hidden stage is a story only battle: the client plays its story and
    reports it with the battle start request, so the answer carries the result
    of the stage instead of the data of a battle.
    """
    timestamp = int(faketime())
    stage = get_opening_stage(player_data, stage_id, timestamp)
    if stage is None or not stage["isStoryOnly"]:
        return None
    stages = player_data["dungeon"]["stages"]
    if stage_id not in stages:
        return None

    record = stages[stage_id]
    response = finish_response()
    first_clear = record["state"] < COMPLETE
    if first_clear:
        record["state"] = COMPLETE
        record["completeTimes"] += 1
        record["noCostCnt"] += 1
    response["unlockStages"] = unlock_opening_stages(
        player_data, stage_id, first_clear=first_clear
    )
    refresh_opening_story_review(player_data, timestamp, stage_id=stage_id)
    return response


def add_battle_exp(status, gain, timestamp):
    constants = const_json_loader[GAMEDATA_CONST]
    exp_map = constants["playerExpMap"]
    ap_map = constants["playerApMap"]
    level = status["level"]
    exp = status["exp"] + gain
    while level < len(ap_map) and exp >= exp_map[level - 1]:
        exp -= exp_map[level - 1]
        level += 1
        status["level"] = level
        status["maxAp"] = level_max_ap(level)
        status["ap"] += ap_map[level - 1]
        if status["ap"] >= status["maxAp"]:
            status["lastApAddTime"] = max(timestamp, status["lastApAddTime"])
    status["exp"] = exp if level < len(ap_map) else 0


def fixed_stage_gold(stage, gold_per_battle):
    if not fixed_gold_row_present(stage):
        return None

    gold = hand_section("stageGold")
    entries = gold["stages"]
    if stage["stageId"] in entries:
        entry = entries[stage["stageId"]]
        if "zoneId" not in entry or entry["zoneId"] == stage["zoneId"]:
            return entry["total"]
    if stage["stageType"] in ("MAIN", "SUB"):
        rule = gold["rule"]
        if stage["goldGain"] == 0:
            by_ap = rule["byApCost"]
            return by_ap[str(stage["apCost"])] if str(stage["apCost"]) in by_ap else None
        bonus = rule["goldGainBonus"]
        if str(stage["goldGain"]) in bonus:
            return gold_per_battle + bonus[str(stage["goldGain"])]
    return None


def award_battle_rewards(
    player_data, stage, complete_state, response, timestamp, battle_times, activity_id=CURRENT_ACTIVITY
):
    scale = 1.2 if complete_state == COMPLETE else 1
    response["expScale"] = response["goldScale"] = scale * battle_times
    multiplier = load_stage_drop_multiplier()
    status = player_data["status"]
    if stage["expGain"]:
        add_battle_exp(status, int(stage["expGain"] * scale) * battle_times, timestamp)
    gold_per_battle = int(stage["goldGain"] * scale)
    fixed_gold = fixed_stage_gold(stage, gold_per_battle) if complete_state == COMPLETE else None
    if fixed_gold is not None:
        gold_per_battle = fixed_gold
    gold = sum(
        scaled_drop_count(gold_per_battle, multiplier, random) for _ in range(battle_times)
    )
    if gold:
        status["gold"] += gold
        response["rewards"].append({"type": "GOLD", "id": "4001", "count": gold})
    for response_key, item in repeatable_battle_drops(
        stage, complete_state == COMPLETE, random, multiplier, battle_times, activity_id
    ):
        # The calibrated total already includes the normal display reward.
        if (
            fixed_gold is not None and response_key == "rewards"
            and item["type"] == "GOLD" and item["id"] == "4001"
        ):
            continue
        if grant_battle_item(player_data, item, activity_id=activity_id):
            key = "furnitureRewards" if item["type"] == "FURN" else response_key
            response[key].append({**item, "count": 1} if item["type"] in COSMETIC_TYPES else item)


def _first_clear_count(stage_id, item_id):
    counts = const_json_loader[STAGE_RULES_DATA]["firstClearCounts"]
    return counts[stage_id][item_id] if stage_id in counts and item_id in counts[stage_id] else 1


def first_battle_rewards(stage, category, activity_id=CURRENT_ACTIVITY):
    drop_info = stage["stageDropInfo"]
    rewards = []
    if drop_info:
        reward_key = (
            "firstPassRewards" if category == "ONCE" else "firstCompleteRewards"
        )
        if reward_key in drop_info and drop_info[reward_key] is not None:
            rewards = drop_info[reward_key].copy()
        else:
            rewards = [
                {
                    "type": reward["type"],
                    "id": reward["id"],
                    "count": _first_clear_count(stage["stageId"], reward["id"]),
                }
                for _, reward in drop_info["displayDetailRewards"] or ()
                if reward["dropType"] == category
            ]
    rewards = [reward for reward in rewards if not is_side_story_token(stage, reward, activity_id)]
    if category == "COMPLETE" and not rewards and stage["diamondOnceDrop"]:
        rewards = [{"type": "DIAMOND", "id": "4002", "count": stage["diamondOnceDrop"]}]
    if token := side_story_battle_token(stage, category, activity_id):
        rewards.append(token)
    return rewards


def award_first_battle_rewards(
    player_data, rewards, response, timestamp, reward_key="firstRewards", activity_id=CURRENT_ACTIVITY
):
    for reward in rewards:
        if reward["type"] == "CHAR":
            response["charGet"] = award_opening_operator(
                player_data, reward["id"], timestamp
            )
        elif grant_battle_item(player_data, reward, activity_id=activity_id):
            response[reward_key].append(
                {**reward, "count": 1} if reward["type"] in COSMETIC_TYPES else reward
            )


def _credit_opening_linked_clear(player_data, stage_config, complete_state, response, timestamp):
    stage_id = stage_config["stageId"]
    stages = player_data["dungeon"]["stages"]
    if stage_id not in stages:
        stages[stage_id] = _new_opening_stage_record(stage_id)
    stage = stages[stage_id]
    if stage["state"] >= complete_state:
        return False

    first_pass = stage["completeTimes"] == 0
    stage["state"] = complete_state
    stage["completeTimes"] = max(1, stage["completeTimes"])
    if first_pass:
        rewards = first_battle_rewards(stage_config, "ONCE")
        award_first_battle_rewards(player_data, rewards, response, timestamp)
    if complete_state == COMPLETE:
        rewards = first_battle_rewards(stage_config, "COMPLETE")
        award_first_battle_rewards(player_data, rewards, response, timestamp)
    return first_pass


def sync_opening_linked_stage_clears(player_data, timestamp):
    stage_table = const_json_loader[STAGE_TABLE]
    configs = stage_table["stages"]
    stages = player_data["dungeon"]["stages"]
    response = {"firstRewards": []}
    updated = False
    for _, group in stage_table["diffGroupTable"]:
        normal_id, tough_id, easy_id = group["normalId"], group["toughId"], group["easyId"]
        tough_state = stages[tough_id]["state"] if tough_id is not None and tough_id in stages else 0
        if (
            tough_state >= PASSED and normal_id is not None and normal_id in configs
            and not has_cleared_opening_stage(player_data, normal_id, COMPLETE)
        ):
            _credit_opening_linked_clear(player_data, configs[normal_id], COMPLETE, response, timestamp)
            updated = True
        if (
            easy_id is not None and easy_id in configs
            and (tough_state >= COMPLETE or has_cleared_opening_stage(player_data, normal_id, COMPLETE))
            and not has_cleared_opening_stage(player_data, easy_id, COMPLETE)
        ):
            _credit_opening_linked_clear(player_data, configs[easy_id], COMPLETE, response, timestamp)
            updated = True
    # A six-star variant covers its normal stage, so repair that link as well.
    for normal_id, _ in stage_table["sixStarCompatibleInfo"]:
        six_star_id = configs[normal_id]["sixStarStageId"] if normal_id in configs else None
        if six_star_id is None or six_star_id not in configs:
            log_off(f"six_star_catch_up:{normal_id}", "stage or its six-star stage is missing from stage_table")
            continue
        six_star_state = stages[six_star_id]["state"] if six_star_id in stages else 0
        if (
            six_star_state >= PASSED
            and not has_cleared_opening_stage(player_data, normal_id, COMPLETE)
        ):
            _credit_opening_linked_clear(player_data, configs[normal_id], COMPLETE, response, timestamp)
            updated = True
    if updated:
        # Repairing earlier stages can open their next nodes after the player has progressed elsewhere.
        unlock_opening_stages(player_data, advance_main_progress=False)
    return response


def _single_battle_failure_refund(player_data, attempt, ap_cost):
    if "singleApFailReturn" in attempt:
        return attempt["singleApFailReturn"]
    # Resolve the original stage for reservations written before its refund was saved.
    stage_id = attempt["stageId"]
    stage = get_opening_stage(
        player_data, stage_id, attempt.get("stageConfigTs"), side_story_end=attempt.get("sideStoryBattleEnd"),
    )
    if stage is None:
        stages = const_json_loader[STAGE_TABLE]["stages"]
        stage = stages[stage_id] if stage_id in stages else None
    return min(ap_cost, stage["apFailReturn"]) if stage is not None else ap_cost


def settle_opening_six_star(player_data, stage_config, complete_state, attempt):
    """Score a cleared six-star stage and report the group total it changed.

    Returns ``None`` when the stage does not score into a six-star group.
    """
    if stage_config["difficulty"] != "SIX_STAR" or complete_state == FAILED:
        return None
    stage_id = stage_config["stageId"]
    group_id = opening_six_star_group_of_stage(stage_id)
    if group_id is None:
        return None
    groups = player_data["dungeon"]["sixStar"]["groups"]
    if group_id not in groups:
        return None
    before = int(groups[group_id]["point"])
    unlock_six_star_stage(player_data, stage_id)
    record = player_data["dungeon"]["sixStar"]["stages"][stage_id]
    # Keep the runes of the battle for the stage view, but never drop the
    # selection of the player because the client sent an empty list.
    runes = attempt.get("sixStarTags")
    if runes:
        allowed = opening_six_star_allowed_runes(stage_config)
        selected = [rune for rune in runes if rune in allowed]
        if selected:
            record["tagSelected"] = selected
    if "tagSelected" not in record or not record["tagSelected"]:
        record["tagSelected"] = opening_six_star_default_runes(stage_config)
    # A cleared six-star stage is worth the full score of its group. The
    # official account data holds two points for every stage it cleared, and
    # the milestones of the chapters are built on that score.
    level = SIX_STAR_TAG_FINISH_LEVEL2 if complete_state == COMPLETE else SIX_STAR_TAG_FINISH_LEVEL1
    level = max(
        level,
        opening_six_star_rune_level(stage_config, _opening_six_star_values(record["tagSelected"])),
    )
    if level > int(record["tagFinish"]):
        record["tagFinish"] = level
    refresh_opening_six_star_points(player_data)
    return {"groupId": group_id, "before": before, "after": int(groups[group_id]["point"])}


def backfill_opening_six_star_scores(player_data):
    """Give the six-star stages the player already cleared their score.

    The score of a six-star stage was never written, so every stage the player
    had beaten counted as nothing and no milestone of the chapter could be
    reached.
    """
    stages = player_data["dungeon"]["stages"]
    records = player_data["dungeon"]["sixStar"]["stages"]
    stage_table = const_json_loader[STAGE_TABLE]["stages"]
    changed = False
    for stage_id, record in stages:
        if stage_id not in stage_table:
            continue
        config = stage_table[stage_id]
        if config["difficulty"] != "SIX_STAR":
            continue
        state = int(record["state"]) if "state" in record else 0
        if state < PASSED:
            continue
        if opening_six_star_group_of_stage(stage_id) is None:
            continue
        unlock_six_star_stage(player_data, stage_id)
        six_star = records[stage_id]
        level = SIX_STAR_TAG_FINISH_LEVEL2 if state >= COMPLETE else SIX_STAR_TAG_FINISH_LEVEL1
        if int(six_star["tagFinish"]) < level:
            six_star["tagFinish"] = level
            changed = True
        if "tagSelected" not in six_star or not six_star["tagSelected"]:
            six_star["tagSelected"] = opening_six_star_default_runes(config)
            changed = True
    if changed:
        refresh_opening_six_star_milestones(player_data)
    return changed


def settle_opening_battle(player_data, summary):
    attempt = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY)
    if not isinstance(summary, dict) or summary.get("completeState") not in (
        FAILED,
        PASSED,
        COMPLETE,
    ):
        return battle_error("Invalid battle result")
    if (
        not attempt
        or summary.get("battleId") != attempt["battleId"]
        or "completeState" in attempt
    ):
        return battle_error("Battle is no longer active")

    complete_state = summary["completeState"]
    stage_id = attempt["stageId"]
    if complete_state != FAILED and not attempt["practice"]:
        if "openedRetro" in attempt:
            stage_config = const_json_loader[RETRO_TABLE]["stageList"][stage_id]
        elif transferred_battle(attempt):
            stage_config = const_json_loader[STAGE_TABLE]["stages"][stage_id]
        else:
            stage_config = get_opening_stage(
                player_data, stage_id, attempt.get("stageConfigTs"), side_story_end=attempt.get("sideStoryBattleEnd"),
            )
        if stage_config is None:
            return battle_error("Stage is unavailable for battle")
    response = finish_response()
    attempt["completeState"] = complete_state
    if attempt["practice"]:
        return response

    battle_times = attempt.get("battleTimes", 1)
    ap_cost = attempt.get("apCost")
    if ap_cost is None:
        # Old multi-battle attempts recorded their full prepaid cost as the failure refund.
        stages = const_json_loader[STAGE_TABLE]["stages"]
        if battle_times > 1:
            ap_cost = attempt["apFailReturn"] // battle_times
        else:
            ap_cost = max(0, stages[stage_id]["apCost"]) if stage_id in stages else attempt["apFailReturn"]

    timestamp = int(faketime())
    if complete_state == FAILED:
        if battle_times > 1:
            refund = _single_battle_failure_refund(player_data, attempt, ap_cost)
            # Send the corrected balance in the player delta so the batch refund is applied once.
            status = player_data["status"]
            status["ap"] += _refundable_auto_deploy_ap(attempt)
        else:
            refund = attempt["apFailReturn"]
            # A single failure uses the client's existing additive refund.
            status = player_data.json_with_delta["status"]
            response["apFailReturn"] = refund
        attempt["netAp"] = max(0, ap_cost - refund)
        refresh_opening_ap(status, timestamp)
        if refund:
            status["ap"] += refund
            if status["ap"] >= status["maxAp"]:
                status["lastApAddTime"] = timestamp
        return response

    status = player_data["status"]
    if complete_state == PASSED and battle_times > 1:
        refund = _refundable_auto_deploy_ap(attempt)
        if refund:
            status["ap"] += refund
        battle_times = 1
    refresh_opening_ap(status, timestamp)

    normal_stage, easy_stage = _lower_difficulty_stages(stage_config)
    if stage_config["difficulty"] == "SIX_STAR":
        normal_stage = six_star_normal_stage(stage_config)
    before = progression.snapshot_before_clear(
        player_data, timestamp, stage_id,
        normal_stage["stageId"] if normal_stage is not None else None,
        easy_stage["stageId"] if easy_stage is not None else None,
    )
    stage = player_data["dungeon"]["stages"][stage_id]
    first_pass = stage["completeTimes"] == 0
    first_complete = stage["state"] < COMPLETE and complete_state == COMPLETE
    reward_activity = battle_reward_activity(attempt)
    if first_complete and "openedRetro" in attempt:
        # Legacy activity backfill otherwise attributes the shared stage record to a later replay.
        player_data.extra_save.save_obj.setdefault(RETRO_STAGE_FIRST_COMPLETES, {})[stage_id] = timestamp
    stage["state"] = max(stage["state"], complete_state)
    stage["completeTimes"] += battle_times
    attempt.update(
        firstClear=first_pass,
        completeTimes=stage["completeTimes"],
        settledBattleTimes=battle_times,
        netAp=ap_cost * battle_times,
        killCnt=summary.get("killCnt", 0),
    )
    # The hidden stages of a source stage read what this battle proved.
    record_hidden_stage_facts(player_data, stage_id, complete_state, summary)
    if "sixStarTags" not in attempt:
        award_battle_rewards(
            player_data, stage_config, complete_state, response, timestamp, battle_times, reward_activity
        )
    if first_pass:
        rewards = first_battle_rewards(stage_config, "ONCE", reward_activity)
        award_first_battle_rewards(player_data, rewards, response, timestamp, activity_id=reward_activity)
    if first_complete:
        rewards = first_battle_rewards(stage_config, "COMPLETE", reward_activity)
        award_first_battle_rewards(player_data, rewards, response, timestamp, activity_id=reward_activity)
    for hook in content.REGISTRY.hooks("battle_paid"):
        hook(player_data, attempt, stage_config, battle_times)

    linked_stage_ids = []
    # The six-star score follows the clear, not the runes: the client sends no
    # runes in base mode, and the milestones of the chapter are built on it.
    six_star = settle_opening_six_star(player_data, stage_config, complete_state, attempt)
    if six_star is not None:
        response["extra"]["sixStar"] = six_star
    # Clearing a harder variant clears its normal counterpart with three stars,
    # which is what the merged rewards of the official mode expect.
    for linked_stage, linked_state in ((normal_stage, COMPLETE), (easy_stage, COMPLETE)):
        if linked_stage is None or (linked_stage is easy_stage and complete_state != COMPLETE):
            continue
        linked_stage_id = linked_stage["stageId"]
        paid_for_stage = attempt.get("compatibilityStageId") == linked_stage_id
        if not paid_for_stage and has_cleared_opening_stage(
            player_data, linked_stage_id, linked_state
        ):
            continue
        linked_stage_ids.append(linked_stage_id)
        linked_rewards = {
            "pryStage": linked_stage_id,
            "expScale": 0,
            "goldScale": 0,
            "rewards": [],
            "overrideRewards": [],
            "unusualRewards": [],
            "additionalRewards": [],
            "furnitureRewards": [],
            "firstRewards": [],
        }
        linked_first_pass = _credit_opening_linked_clear(
            player_data, linked_stage, linked_state, linked_rewards, timestamp
        )
        if linked_stage is normal_stage:
            first_pass = linked_first_pass
        if paid_for_stage:
            award_battle_rewards(
                player_data, linked_stage, linked_state, linked_rewards, timestamp, 1, reward_activity
            )
        response["pryResult"].append(linked_rewards)
    response["unlockStages"] = unlock_opening_stages(
        player_data, stage_id, first_clear=first_pass, linked_stage_ids=linked_stage_ids
    )
    if six_star is not None and six_star["after"] > six_star["before"]:
        # A higher point can open a fog-locked hard stage whose predecessor is not the cleared stage.
        response["unlockStages"] += [
            opened for opened in unlock_opening_stages(player_data, advance_main_progress=False)
            if opened not in response["unlockStages"]
        ]
    for linked_stage_id in linked_stage_ids:
        refresh_opening_story_review(player_data, timestamp, stage_id=linked_stage_id)
    refresh_opening_story_review(player_data, timestamp, stage_id=stage_id)
    # The chapter records of the tough stages ask for a mission of their own.
    from .mainline_record import sync_opening_record_missions

    sync_opening_record_missions(player_data, stage_id, complete_state, summary)
    settle_full_open(player_data, stage_id, attempt["firstClear"], timestamp)
    repair_unlocked_patch_forms(player_data, timestamp, response=response if first_pass else None)
    progression.notify_newly_eligible(player_data, before, timestamp)
    return response


def _story_extras_paid(player_data, stage_id):
    cow_level = player_data["dungeon"]["cowLevel"]
    return stage_id in cow_level and cow_level[stage_id]["rts"] > 0


def write_story_card(player_data, stage_id, found_at, paid_at):
    """The cowLevel record: with found_at the client shows the reward card, with paid_at the story's own button."""
    record = {"id": stage_id, "type": "STAGE"}
    template = const_json_loader[TMPL_JSON]["dungeon"]["cowLevel"]
    if stage_id in template:
        record["val"] = template[stage_id]["val"].copy()
    record.update(fts=found_at, rts=paid_at)
    player_data["dungeon"]["cowLevel"][stage_id] = record


def _record_story_extras_paid(player_data, stage_id, timestamp):
    cow_level = player_data["dungeon"]["cowLevel"]
    unlocked_at = cow_level[stage_id]["fts"] if stage_id in cow_level else 0
    write_story_card(player_data, stage_id, unlocked_at if unlocked_at > 0 else timestamp, timestamp)


def award_story_stage_extras(player_data, stage_config, items, timestamp):
    stage_id = stage_config["stageId"]
    if not stage_config["extraInfo"] or _story_extras_paid(player_data, stage_id):
        return False
    for _, info in stage_config["extraInfo"]:
        for _, reward in info["rewards"] or ():
            grant_mission_reward(player_data, reward, items)
    _record_story_extras_paid(player_data, stage_id, timestamp)
    return True


def repair_story_stage_extras(player_data, timestamp):
    """Pays the special-story rewards of completed stages whose cowLevel record is unpaid."""
    stages = player_data["dungeon"]["stages"]
    extra = player_data.extra_save.save_obj
    repaired = False
    # Profiles written before the cowLevel record kept a private list of paid stages.
    for stage_id in extra.pop(STORY_STAGE_EXTRAS_KEY, ()):
        if not _story_extras_paid(player_data, stage_id):
            _record_story_extras_paid(player_data, stage_id, timestamp)
        repaired = True
    for stage_id, config in const_json_loader[STAGE_TABLE]["stages"]:
        if stage_id in stages and stages[stage_id]["state"] >= COMPLETE and config["isStoryOnly"]:
            repaired |= award_story_stage_extras(player_data, config, [], timestamp)
    return repaired


def finish_opening_story_stage(player_data, stage_id):
    timestamp = int(faketime())
    stage_config, retro_id = _stage_source(player_data, stage_id, timestamp)
    if stage_config is None or not stage_config["isStoryOnly"]:
        return battle_error("Story stage is unavailable")

    response = {"result": 0, "rewards": [], "unlockStages": [], "alert": []}
    stage = player_data["dungeon"]["stages"][stage_id]
    if stage["state"] < COMPLETE:
        before = progression.snapshot_before_clear(player_data, timestamp, stage_id)
        first_clear = stage["completeTimes"] == 0
        stage["state"] = COMPLETE
        stage["completeTimes"] += 1
        rewards = first_battle_rewards(stage_config, "COMPLETE")
        award_first_battle_rewards(
            player_data, rewards, response, timestamp, reward_key="rewards"
        )
        award_story_stage_extras(player_data, stage_config, response["rewards"], timestamp)
        response["unlockStages"] = unlock_opening_stages(
            player_data, stage_id, first_clear=first_clear
        )
        refresh_opening_story_review(player_data, timestamp, stage_id=stage_id)
        refresh_opening_medals(player_data, timestamp, templates={"PassStoryStageSome"})
        progression.notify_newly_eligible(player_data, before, timestamp)
    for hook in content.REGISTRY.hooks("story_finished"):
        hook(player_data, stage_id, response, timestamp)
    if retro_id is not None:
        for hook in features.FEATURES.hooks("retro_story_finished"):
            hook(player_data, retro_id, stage_id, timestamp)
        features.notify_retro_progress(player_data, retro_id, timestamp)
    return response
