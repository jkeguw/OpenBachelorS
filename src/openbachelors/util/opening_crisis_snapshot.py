from .opening_crisis import opening_crisis_catalog


CRISIS_BEST_SNAPSHOTS = "opening_crisis_best_snapshots"


def record_opening_crisis_comments(detail, progress, response):
    rules = detail["commentDataMap"]
    if not len(rules):
        return
    prior = progress["comment"].copy()
    obtained = set(prior)
    current_score = response["scoreCurrent"]
    for comment_id, rule in sorted(rules, key=lambda item: item[1]["sortId"]):
        if comment_id in obtained or rule["condition"] != "PassWithDimensionScoreMore":
            continue
        dimensions, threshold = rule["paramList"].copy()
        if sum(current_score[int(index)] for index in dimensions.split(";")) < int(threshold):
            continue
        response["commentNew"].append(comment_id)
    if response["commentNew"]:
        progress["comment"] = [*prior, *response["commentNew"]]


def opening_crisis_squad_snapshot(player_data, squad, assist):
    roster = player_data["troop"]["chars"]
    squad = squad if isinstance(squad, dict) else {}
    members = []
    for slot in squad.get("slots") or ():
        if not slot:
            continue
        inst_id = str(slot.get("charInstId", ""))
        if inst_id not in roster:
            continue
        char = roster[inst_id]
        tmpl_id = slot.get("currentTmpl") or slot.get("tmplId")
        if not tmpl_id and "currentTmpl" in char:
            tmpl_id = char["currentTmpl"]
        members.append({"charId": char["charId"], "currTmplId": tmpl_id or char["charId"]})
    assist = assist if isinstance(assist, dict) else {}
    if "assistCharList" in assist:
        operators = assist["assistCharList"] or ()
        index = assist.get("assistSlotIndex", 0)
        assist_char = operators[index] if isinstance(index, int) and 0 <= index < len(operators) else None
    else:
        assist_char = assist.get("assistChar")
    return {
        "squadCharList": members,
        "assistSkinId": (assist_char.get("skinId") or "") if isinstance(assist_char, dict) else "",
    }


def opening_crisis_snapshots(player_data):
    simple, detail = {}, {}
    if "crisisV2" not in player_data or "seasons" not in player_data["crisisV2"]:
        return {"simple": simple, "detail": detail}
    saved = player_data.extra_save.save_obj.get(CRISIS_BEST_SNAPSHOTS, {})
    for season_id, season in player_data["crisisV2"]["seasons"]:
        catalog = opening_crisis_catalog(season_id)
        if catalog is None or "permanent" not in season:
            continue
        main_map = next(
            map_id for map_id, stage in catalog["mapStageDataMap"]
            if stage["stageType"] == "PERMANENT"
        )
        progress = season["permanent"]
        snapshot = saved.get(season_id, {}).get(main_map, {})
        maxima = progress["scoreTotal"].copy() if "scoreTotal" in progress else [0] * 6
        single = progress["scoreSingle"].copy() if "scoreSingle" in progress else [0] * 6
        if not snapshot and not (any(maxima) or any(single)):
            continue

        base = {
            "scoreCurrent": snapshot.get("scoreCurrent", single),
            "oldCommentIdList": snapshot.get("oldCommentIdList", []),
            "newCommentIdList": snapshot.get("newCommentIdList", []),
            "runeIdList": snapshot.get("runeIdList", []),
            "ts": snapshot.get("ts", 0),
        }
        squad = snapshot.get("squad")
        assist = snapshot.get("assistFriend")
        group = {key: snapshot[key] for key in ("squadCharList", "assistSkinId") if key in snapshot}
        if len(group) < 2:
            group = {**opening_crisis_squad_snapshot(player_data, squad, assist), **group}
        simple[season_id] = {**base, **group}
        detail[season_id] = {
            **base,
            "scoreRecord": maxima,
            "squad": squad if squad is not None else {"slots": []},
            "assistFriend": assist,
        }
        if "leftHp" in snapshot:
            detail[season_id]["leftHp"] = snapshot["leftHp"]
    return {"simple": simple, "detail": detail}
