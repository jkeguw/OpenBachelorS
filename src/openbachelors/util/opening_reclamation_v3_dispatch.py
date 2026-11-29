_RA4 = "sandbox_2_node_04"
_RA5 = "sandbox_2_node_05"
_SCENES = {
    _RA4: ("scene_afterparty_1_enter", 2, 20, 30),
    _RA5: ("scene_tree_insect_1_enter", 2, 10, 30),
    "sandbox_2_node_06": ("scene_treasure_bird_1_enter", 2, 10, 30),
    "sandbox_2_node_25": ("scene_lofty_character_1_enter", 2, 10, 30),
    "sandbox_2_node_20": ("scene_wander_tamer_2_enter", 3, 20, 55),
    "sandbox_2_node_12": ("scene_war_anxiety_1_enter", 2, 10, 30),
    "sandbox_2_node_28": ("scene_no_where_2_enter", 3, 30, 50),
    "sandbox_2_node_19": ("scene_wanted_research_2_enter", 3, 30, 80),
    "sandbox_2_node_16": ("scene_young_teacher_1_enter", 2, 10, 50),
    "sandbox_2_node_09": ("scene_weird_prank_2_enter", 3, 30, 50),
    "sandbox_2_node_14": ("scene_unfair_distribution_2_enter", 3, 60, 100),
    "sandbox_2_node_07": ("scene_liasion_sos_1_enter", 2, 10, 20),
}
_RESOURCE_POOL = "expedition_resource_pool"
_NORMAL_FOOD_POOL = "expedition_normal_food_pool"
_ADVANCE_RESOURCE_POOL = "expedition_advance_resource_pool"
_ADVANCE_TACTICAL_POOL = "expedition_advance_tactical_pool"
_LOCAL_REWARDS = {
    "choice_afterparty_1_1": (_RESOURCE_POOL, "sandbox_2_wood", "BUILDINGMAT"),
    "choice_afterparty_1_2": (_RESOURCE_POOL, "sandbox_2_stone", "BUILDINGMAT"),
    "choice_tree_insect_1_1": (_RESOURCE_POOL, "sandbox_2_wood", "BUILDINGMAT"),
    "choice_tree_insect_1_2": (_NORMAL_FOOD_POOL, "sandbox_2_venison", "FOODMAT"),
    "choice_treasure_bird_1_1": ("expedition_normal_tactical_pool", "sandbox_2_tactical_1", "TACTICAL"),
    "choice_treasure_bird_1_2": (_RESOURCE_POOL, "sandbox_2_iron", "BUILDINGMAT"),
    "choice_lofty_character_1_1": (_NORMAL_FOOD_POOL, "sandbox_2_poultry", "FOODMAT"),
    "choice_lofty_character_1_2": ("expedition_ultra_food_pool", "sandbox_2_supermeat", "FOODMAT"),
    "choice_wander_tamer_2_1": (_NORMAL_FOOD_POOL, "sandbox_2_beef", "FOODMAT"),
    "choice_wander_tamer_2_2": ("expedition_advance_food_pool", "sandbox_2_supermeat", "FOODMAT"),
    "choice_war_anxiety_1_1": (_RESOURCE_POOL, "sandbox_2_stone", "BUILDINGMAT"),
    "choice_war_anxiety_1_2": (_RESOURCE_POOL, "sandbox_2_wood", "BUILDINGMAT"),
    "choice_no_where_2_1": (_NORMAL_FOOD_POOL, "sandbox_2_crab", "FOODMAT"),
    "choice_no_where_2_2": (_NORMAL_FOOD_POOL, "sandbox_2_wheat", "FOODMAT"),
    "choice_wanted_research_2_1": (_ADVANCE_TACTICAL_POOL, "sandbox_2_tactical_4", "TACTICAL"),
    "choice_wanted_research_2_2": (_ADVANCE_TACTICAL_POOL, "sandbox_2_tactical_8", "TACTICAL"),
    "choice_young_teacher_1_1": (_NORMAL_FOOD_POOL, "sandbox_2_beef", "FOODMAT"),
    "choice_young_teacher_1_2": (_ADVANCE_RESOURCE_POOL, "sandbox_2_plank", "BUILDINGMAT"),
    "choice_weird_prank_2_1": (_RESOURCE_POOL, "sandbox_2_iron", "BUILDINGMAT"),
    "choice_weird_prank_2_2": ("expedition_normal_tactical_pool", "sandbox_2_tactical_2", "TACTICAL"),
    "choice_unfair_distribution_2_1": ("expedition_ultra_food_pool", "sandbox_2_supermeat", "FOODMAT"),
    "choice_unfair_distribution_2_2": (_ADVANCE_RESOURCE_POOL, "sandbox_2_brick", "BUILDINGMAT"),
    "choice_liasion_sos_1_1": (_ADVANCE_RESOURCE_POOL, "sandbox_2_steel", "BUILDINGMAT"),
    "choice_liasion_sos_1_2": (_ADVANCE_TACTICAL_POOL, "sandbox_2_tactical_7", "TACTICAL"),
}


def dispatch_day(node_id, day, power, previous):
    if node_id not in _SCENES:
        return False
    _, rest_day, minimum_power, target_power = _SCENES[node_id]
    return (
        day == rest_day and minimum_power <= power < target_power
        and previous is not None and previous.get("day") == day - 1
        and previous.get("terminal") is False and previous.get("success") is False
    )


def dispatch_candidates(owned, characters, *, hired_char_ids, garrison_ids, dispatched_ids):
    hired = set(hired_char_ids)
    occupied = {str(instance) for instance in garrison_ids}
    occupied.update(str(instance) for instance in dispatched_ids)
    candidates = {}
    for instance, operator in owned.items():
        owner_id = str(instance)
        char_id = operator["charId"]
        if owner_id in occupied or char_id in hired or char_id not in characters:
            continue
        candidates[owner_id] = {
            "profession": characters[char_id]["profession"],
            "elite": operator["evolvePhase"],
        }
    return candidates


def _dispatch_offer(config, choice_id):
    expedition_id = config["eventChoiceData"][choice_id]["expeditionId"]
    if expedition_id is None:
        return None, []
    requirement = config["eventExpeditionData"][expedition_id].copy()
    # The item rows are fixed. Their assignment to these choices is the local rule.
    pool_id, reward_id, item_type = _LOCAL_REWARDS[choice_id]
    pool = config["itemRandomPoolData"][pool_id]["normalItemList"].copy()
    item = next(row for row in pool if row["itemId"] == reward_id)
    return requirement, [{"id": item["itemId"], "count": item["count"], "type": item_type}]


def _matches(candidate, requirement):
    return (
        candidate["profession"] == requirement["requiredProfession"]
        and candidate["elite"] >= requirement["minEliteRank"]
    )


def dispatch_event(config, candidates, *, node_id=_RA4):
    if node_id not in _SCENES:
        return None
    scene_id = _SCENES[node_id][0]
    choices = []
    feasible = False
    for choice_id in config["eventSceneData"][scene_id]["choiceIdList"].copy():
        requirement, items = _dispatch_offer(config, choice_id)
        available = requirement is None or (
            sum(_matches(candidate, requirement) for candidate in candidates.values())
            >= requirement["charCount"]
        )
        if requirement is not None and available:
            feasible = True
        choices.append({
            "choiceId": choice_id,
            "available": available,
            "expeditionModel": requirement,
            "rewardItemList": items,
        })
    if feasible:
        return {"sceneId": scene_id, "choices": choices}
    return None


def dispatch_choice(config, candidates, choice_id, char_list, *, node_id=_RA4):
    if not isinstance(choice_id, str) or not isinstance(char_list, list) or node_id not in _SCENES:
        return None
    scene_id = _SCENES[node_id][0]
    if choice_id not in config["eventSceneData"][scene_id]["choiceIdList"].copy():
        return None

    requirement, items = _dispatch_offer(config, choice_id)
    if requirement is None:
        return {"charInstIds": [], "items": []} if not char_list else None
    selected = [str(instance) for instance in char_list]
    if len(selected) != requirement["charCount"] or len(set(selected)) != len(selected):
        return None
    if any(key not in candidates or not _matches(candidates[key], requirement) for key in selected):
        return None
    return {"charInstIds": selected, "items": items}
