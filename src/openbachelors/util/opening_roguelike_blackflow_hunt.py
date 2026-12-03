_LOCATION_KEYS = ("floor", "zoneIndex", "zoneId", "originNodeId")
_HUNT_STAGES = {
    (1, 1000, "zone_1"): "ro6_c_1_c",
    (2, 1001, "zone_2"): "ro6_c_2",
}


def _same_location(hunt, location):
    return location is not None and all(hunt[key] == location.get(key) for key in _LOCATION_KEYS)


def blackflow_hunt_offer(hunt, *, location, grid, eligible, idle):
    if not eligible or not idle or grid["stepRemain"] != 0 or grid["needConfirmStepZero"]:
        return None
    floor = location["floor"]
    stage_id = _HUNT_STAGES.get((floor, location["zoneIndex"], location["zoneId"]))
    if stage_id is None or not location["originNodeId"]:
        return None
    if hunt and (hunt["phase"] != "escaped" or hunt["floor"] >= floor):
        return None
    return {**location, "stageId": stage_id, "phase": "offered"}


def blackflow_hunt_start(hunt, *, location, stage_id=None):
    if not hunt or hunt["phase"] != "offered" or not _same_location(hunt, location):
        return None
    if stage_id not in (None, "", hunt["stageId"]):
        return None
    return {**hunt, "phase": "active"}


def blackflow_hunt_after_battle(hunt, *, result):
    if not hunt or hunt["phase"] != "active" or not _same_location(hunt, result):
        return None
    report_id = result.get("reportId")
    won = result.get("won")
    if result.get("stageId") != hunt["stageId"] or not report_id or type(won) is not bool:
        return None
    return {
        "hunt": {**hunt, "phase": "reward_pending" if won else "lost", "reportId": report_id},
        "ticketId": "rogue_6_recruit_ticket_pioneer" if won else None,
    }


def blackflow_hunt_after_reward(hunt, *, location, next_base_steps):
    if not hunt or hunt["phase"] != "reward_pending" or not _same_location(hunt, location):
        return None
    fact = {key: hunt[key] for key in (*_LOCATION_KEYS, "stageId", "reportId")}
    return {
        "hunt": {**hunt, "phase": "escaped"},
        "relicId": "rogue_6_relic_fight_30",
        "nextFloor": hunt["floor"] + 1,
        "stepRemain": next_base_steps - 1,
        "fact": {**fact, "count": 1},
    }
