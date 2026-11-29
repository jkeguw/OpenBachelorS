from .opening_roguelike import (
    NORMAL_ENDING_TIMES,
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
    queue_opening_roguelike_settlement,
    record_opening_roguelike_visit,
)
from .opening_roguelike_items import apply_run_resource
from .opening_roguelike_scene import INCIDENT
from .opening_roguelike_yan_body import (
    yan_body_after_battle,
    yan_body_choice,
    yan_body_hidden_group,
    yan_body_route,
    yan_body_sky_ready,
)
from .opening_roguelike_yan_candle import (
    YAN_CANDLE_TICKET,
    YAN_SCOUT_CHOICE,
    yan_candle_available,
    yan_candle_candidates,
    yan_candle_depart,
    yan_candle_mark,
    yan_candle_return,
    yan_candle_ticket,
)
from .opening_roguelike_yan_clarity import (
    yan_clarity_choice,
    yan_clarity_claim,
    yan_clarity_finish,
    yan_clarity_reward,
    yan_clarity_route,
    yan_clarity_sky,
    yan_clarity_squad,
)
from .opening_roguelike_yan_memory import (
    YAN_MOJI,
    YAN_RECORDING,
    YAN_SCOPE,
    yan_memory_choice,
    yan_memory_claim,
    yan_memory_draw,
    yan_memory_recording_reward,
    yan_memory_route,
)
from .opening_roguelike_yan_seventh_floor import (
    yan_fifth_choice,
    yan_fifth_destination,
    yan_fifth_finish,
    yan_fifth_restore,
    yan_fifth_squad,
)
from .opening_roguelike_yan_copper import (
    confirm_yan_sky_draw,
    put_back_yan_sky_copper,
    start_yan_sky_draw,
)


THEME = "rogue_5"
ROUTE = "yanRoute"
PORTAL = "scene_ro5_portal1_enter"
PORTAL_READY = "scene_ro5_portal1_1"
MOTH = "scene_ro5_heaven3_enter"
MOTH_PAID = "scene_ro5_heaven3_1"
SHRINE = "scene_ro5_end1_enter"
SHRINE_RITUAL = "scene_ro5_end1_1"
SHRINE_DEFAULT = "scene_ro5_end1_2"
INK = "rogue_5_relic_final_3"
TABLET = "rogue_5_relic_final_4"
MOTH_PAY = "choice_ro5_heaven3_1"
SHRINE_OFFER = "choice_ro5_end1_1"
SHRINE_CONTINUE = "choice_ro5_end1_2"
INK_PRICE = 30
BODY_BOSS = "ro5_b_5"
BODY_ENDING = "ro5_ending_2"
SCOUT = "scene_ro5_scout_enter"
SCOUT_SENT = "scene_ro5_scout_3"
SMOKE = "rogue_5_relic_legacy_151"
CANDLE_CAMP = "scene_ro5_camp1_enter"
CANDLE_CAMP_DONE = "scene_ro5_camp1_1"
CANDLE_BORROW = "choice_ro5_camp1_3"
BOARD = "scene_ro5_bosslokk_enter"
BOARD_OPEN = "scene_ro5_bosslokk_1"
BOARD_TAKEN = "scene_ro5_bosslokk_2"
BOARD_FLIP = "choice_ro5_bosslokk_1"
BOARD_TAKE = "choice_ro5_bosslokk_2"
CLARITY_CAMP = "scene_ro5_camp2_enter"
CLARITY_START = "choice_ro5_camp2_5"
CLARITY_STAGE = "ro5_dv_5"
CLOUD = "rogue_5_relic_final_1"
BRUSH = "scene_ro5_end2_enter"
BRUSH_DONE = "scene_ro5_end2_1"
BRUSH_CLOSE = "choice_ro5_end2_1"
CLARITY_BOSS = "ro5_b_6"
CLARITY_ACTIONS = (BOARD_FLIP, BOARD_TAKE, CLARITY_START, BRUSH_CLOSE)
CLARITY_SCENE_ORIGINS = {
    SCOUT_SENT: SCOUT, CANDLE_CAMP: CANDLE_CAMP, CANDLE_CAMP_DONE: CANDLE_CAMP,
    BOARD: BOARD, BOARD_OPEN: BOARD, BOARD_TAKEN: BOARD, CLARITY_CAMP: CLARITY_CAMP,
    BRUSH: BRUSH, BRUSH_DONE: BRUSH,
}
MEMORY_MARKET = "scene_ro5_market_enter"
MEMORY_PROMPT = "scene_ro5_market_19"
MEMORY_PAID = "scene_ro5_market_20"
MEMORY_GAZE = "scene_ro5_portal5_enter"
MEMORY_FACE = "scene_ro5_portal5_4"
FIFTH_PLAN = "scene_ro5_end4_enter"
FIFTH_SHADE = "scene_ro5_end4_1"
FIFTH_DEFAULT = "scene_ro5_end4_2"
FIFTH_VARIANT = "scene_ro5_end4_3"
MEMORY_ACTIONS = ("choice_ro5_market_31", "choice_ro5_market_32", "choice_ro5_portal5_7", "choice_ro5_portal5_8")
FIFTH_ACTIONS = tuple(f"choice_ro5_end4_{number}" for number in range(1, 11))
FIFTH_STAGES = ("ro5_b_10", "ro5_b_10_b", *(f"ro5_b_9_{suffix}" for suffix in "abcde"))
MEMORY_SCENES = {
    MEMORY_MARKET: MEMORY_MARKET, MEMORY_PROMPT: MEMORY_MARKET, MEMORY_PAID: MEMORY_MARKET,
    MEMORY_GAZE: MEMORY_GAZE, MEMORY_FACE: MEMORY_GAZE,
}
FIFTH_SCENES = (FIFTH_PLAN, FIFTH_SHADE, FIFTH_DEFAULT, FIFTH_VARIANT)
SCROLL = "scene_ro5_scout_4"
SCROLL_READY = "scene_ro5_scout_5"
HUNT = "scene_ro5_end3_enter"
HUNT_READY = "scene_ro5_end3_1"
SKY_ZONE = "zone_sky_1"
SKY_SHOP = "zone_sky_1_shop"
EMBERS = "rogue_5_sky_ap"
BOX = "rogue_5_relic_final_5"
SCROLL_RELIC = "rogue_5_relic_final_6"
BOX_HP_COST = 5
SKY_EMBER_COST = 1
DEFAULT_BOSS = "ro5_b_4"
ALTERED_BOSS = "ro5_b_4_b"
HUNT_BOSS = "ro5_b_7"
HUNT_ENDING = "ro5_ending_4"
SCENE_CHOICES = {
    PORTAL: ("choice_ro5_portal1_1", "choice_leave"),
    PORTAL_READY: ("choice_ro5_portal1_2", "choice_leave"),
    MEMORY_MARKET: (MEMORY_ACTIONS[0], "choice_leave"),
    MEMORY_PROMPT: (MEMORY_ACTIONS[1], "choice_ro5_market_34", "choice_leave"),
    MEMORY_PAID: ("choice_ro5_market_33", "choice_leave"),
    MEMORY_GAZE: (MEMORY_ACTIONS[2], "choice_leave"),
    MEMORY_FACE: (MEMORY_ACTIONS[3], "choice_leave"),
    FIFTH_PLAN: ("choice_ro5_end4_1", "choice_ro5_end4_2"),
    FIFTH_SHADE: tuple(f"choice_ro5_end4_{number}" for number in (4, 5, 7, 6, 10, 8)),
    FIFTH_DEFAULT: ("choice_ro5_end4_3",),
    FIFTH_VARIANT: ("choice_ro5_end4_9",),
    MOTH: (MOTH_PAY, "choice_leave"),
    MOTH_PAID: ("choice_leave",),
    SHRINE: (SHRINE_OFFER, SHRINE_CONTINUE),
    SHRINE_RITUAL: ("choice_leave",),
    SHRINE_DEFAULT: ("choice_leave",),
    SCOUT: ("choice_ro5_scout_4", YAN_SCOUT_CHOICE, "choice_leave"),
    SCOUT_SENT: ("choice_leave",),
    CANDLE_CAMP: (CANDLE_BORROW, "choice_leave"),
    CANDLE_CAMP_DONE: ("choice_leave",),
    BOARD: (BOARD_FLIP, "choice_leave"),
    BOARD_OPEN: (BOARD_TAKE, "choice_leave"),
    BOARD_TAKEN: ("choice_leave",),
    CLARITY_CAMP: (CLARITY_START, "choice_leave"),
    BRUSH: (BRUSH_CLOSE,),
    BRUSH_DONE: ("choice_leave",),
    SCROLL: ("choice_ro5_scout_6",),
    SCROLL_READY: ("choice_leave",),
    HUNT: ("choice_ro5_end3_1",),
    HUNT_READY: ("choice_leave",),
}


def add_yan_node(nodes, node_index, x, y, kind, **content):
    position = {"x": x, "y": y}
    key = node_index(x, y)
    nodes[key] = {"index": key, "pos": position, "type": kind, "next": [], **content}
    return nodes[key]


def add_sky_detour(nodes, node_index, shop_type, *, offer_moth=False):
    if offer_moth:
        ordinary_exit = next(node for node in nodes.values() if node.get("zone_end"))
    portal = add_yan_node(nodes, node_index, 3, 2, INCIDENT, realContent={"scene": PORTAL})
    merchant = add_yan_node(nodes, node_index, 4, 2, shop_type, realContent={"shop": SKY_SHOP})
    scout = add_yan_node(nodes, node_index, 5, 2, INCIDENT, realContent={"scene": SCOUT})
    exit_node = add_yan_node(nodes, node_index, 6, 2, shop_type, zone_end=True)
    portal["next"] = [merchant["pos"], exit_node["pos"]]
    if offer_moth:
        moth = add_yan_node(nodes, node_index, 4, 1, INCIDENT, realContent={"scene": MOTH})
        portal["next"].append(moth["pos"])
        moth["next"] = [merchant["pos"], ordinary_exit["pos"]]
    merchant["next"] = [scout["pos"]]
    scout["next"] = [exit_node["pos"]]
    for node in nodes.values():
        if node["pos"]["x"] == 2:
            node["next"].append(portal["pos"])


def add_yan_candle_scout(nodes, node_index, floor):
    if floor == 3:
        onward = next(node for node in nodes.values() if node["pos"] == {"x": 3, "y": 0})
    else:
        onward = next(node for node in nodes.values() if node.get("zone_end"))
    scout = add_yan_node(nodes, node_index, 3, 1, INCIDENT, realContent={"scene": SCOUT})
    scout["next"] = [onward["pos"]]
    for node in nodes.values():
        if node["pos"]["x"] == 2:
            node["next"].append(scout["pos"])


def add_yan_clarity_detour(nodes, node_index):
    portal = nodes[node_index(3, 2)]
    exit_pos = nodes[node_index(6, 2)]["pos"]
    camp = add_yan_node(nodes, node_index, 3, 1, INCIDENT, realContent={"scene": CANDLE_CAMP})
    board = add_yan_node(nodes, node_index, 4, 3, INCIDENT, realContent={"scene": BOARD})
    clarity = add_yan_node(nodes, node_index, 5, 3, INCIDENT, realContent={"scene": CLARITY_CAMP})
    for node in nodes.values():
        if node["pos"]["x"] == 2:
            node["next"].append(camp["pos"])
    camp["next"] = [portal["pos"]]
    portal["next"].append(board["pos"])
    board["next"] = [clarity["pos"]]
    clarity["next"] = [exit_pos]


def set_yan_finale(nodes, node_index, boss_type, floor, scrolled, *, body=None, clarity=False):
    kept = {key: node for key, node in nodes.items() if node["pos"]["x"] < 3}
    if floor == 5 and body is not None:
        target = add_yan_node(kept, node_index, 3, 0, INCIDENT, realContent={"scene": SHRINE})
        boss = add_yan_node(kept, node_index, 4, 0, boss_type, stage=DEFAULT_BOSS)
        target["next"] = [boss["pos"]]
        elite = next(node for node in kept.values() if node.get("stage", "").startswith("ro5_e_5_"))
        normal = next(
            node for node in kept.values()
            if node.get("stage", "").startswith("ro5_n_5_") and elite["pos"] in node["next"]
        )
        body["encounters"] = [
            {"nodeId": node["index"], "stageId": node["stage"]} for node in (normal, elite)
        ]
    elif floor == 5:
        target = add_yan_node(kept, node_index, 3, 0, boss_type,
                              stage=ALTERED_BOSS if scrolled else DEFAULT_BOSS)
        if scrolled:
            target["zone_end"] = True
    else:
        target = add_yan_node(
            kept, node_index, 3, 0, INCIDENT, realContent={"scene": BRUSH if clarity else HUNT},
        )
        boss = add_yan_node(kept, node_index, 4, 0, boss_type, stage=CLARITY_BOSS if clarity else HUNT_BOSS)
        target["next"] = [boss["pos"]]
    for node in kept.values():
        if node["pos"]["x"] == 2:
            node["next"] = [target["pos"]]
    return kept


def add_yan_memory_market(nodes, node_index, state):
    boss = nodes[node_index(3, 0)]
    portal = add_yan_node(nodes, node_index, 3, 2, INCIDENT, realContent={"scene": PORTAL})
    market = add_yan_node(nodes, node_index, 4, 2, INCIDENT, realContent={"scene": MEMORY_MARKET})
    for node in nodes.values():
        if node["pos"]["x"] == 2 or node.get("realContent", {}).get("scene") == SCOUT:
            node["next"].append(portal["pos"])
    portal["next"] = [market["pos"], boss["pos"]]
    market["next"] = [boss["pos"]]
    state.update(portalNodeId=portal["index"], marketNodeId=market["index"])


def add_yan_recording_gate(nodes, node_index, state):
    onward = nodes[node_index(3, 0)]["pos"]
    gate = add_yan_node(nodes, node_index, 3, 1, INCIDENT, realContent={"scene": MEMORY_GAZE})
    for node in nodes.values():
        if node["pos"]["x"] == 2:
            node["next"].append(gate["pos"])
    gate["next"] = [onward]
    state["gazeNodeId"] = gate["index"]


def build_yan_fifth_zone(zone, node_index, boss_type, state):
    nodes = {}
    prophecy = add_yan_node(nodes, node_index, 0, 0, INCIDENT, realContent={"scene": FIFTH_PLAN})
    boss = add_yan_node(nodes, node_index, 1, 0, boss_type, stage=state["stageId"])
    prophecy["next"] = [boss["pos"]]
    state.update(prophecyNodeId=prophecy["index"], bossNodeId=boss["index"])
    zone.update(id=state["zoneId"], nodes=nodes)
    return zone


class YanOpeningRoute:
    def yan_route(self):
        if self.procedural_seed() is not None:
            return self.player_data.extra_save.save_obj[RUN_PROGRESS].get(ROUTE)

    def rlv2_finishEvent(self):
        current = self.player_data["rlv2"]["current"]
        if (
            self.procedural_seed() is not None and not len(current["map"]["zones"])
            and current["game"]["mode"] == "NORMAL" and current["game"]["predefined"] is None
        ):
            record = self.player_data["rlv2"]["outer"][THEME]["record"].copy()
            history = record.get("endingCnt", {}).get("NORMAL", {})
            endings = opening_roguelike_theme(THEME)["endings"]
            route = {
                "unlocked": any(history.get(ending, 0) > 0 for ending, _ in endings),
                "embers": 0, "skyEntered": False, "enrolled": [], "released": False,
            }
            game = {**current["game"].copy(), "theme": THEME}
            if body := yan_body_route(game, record):
                route["body"] = body
            if clarity := yan_clarity_route(game, record):
                route["clarity"] = clarity
                route["candle"] = {}
            extra = self.player_data.extra_save.save_obj
            times = extra.get(NORMAL_ENDING_TIMES, {}).get(THEME, {})
            if memory := yan_memory_route(game, times):
                route["memory"] = memory
            extra[RUN_PROGRESS][ROUTE] = route
        return super().rlv2_finishEvent()

    def prepare_procedural_floor(self, zone, floor, types):
        route = self.yan_route()
        if route is None:
            return zone
        fifth = route.get("fifth")
        if fifth is not None and fifth["phase"] == "prophecy" and fifth["floor"] == floor:
            return build_yan_fifth_zone(zone, self.get_node_idx, types["boss"], fifth)
        memory = route.get("memory")
        scrolled = self.yan_scroll_ready(route)
        body = route.get("body")
        clarity = route.get("clarity")
        clarity_finale = floor == 6 and clarity is not None and clarity["phase"] == "finale"
        if floor in (1, 2, 3) and clarity is not None:
            add_yan_candle_scout(zone["nodes"], self.get_node_idx, floor)
        elif floor == 4 and route["unlocked"]:
            add_sky_detour(zone["nodes"], self.get_node_idx, types["shop"], offer_moth=body is not None)
            if clarity is not None:
                add_yan_clarity_detour(zone["nodes"], self.get_node_idx)
        elif floor == 5 or (floor == 6 and scrolled) or clarity_finale:
            body_finale = (
                body if floor == 5 and self.yan_body_committed(route)
                and self.yan_has_relic(INK) and not self.yan_e4_committed(route) else None
            )
            zone["nodes"] = set_yan_finale(
                zone["nodes"], self.get_node_idx, types["boss"], floor, scrolled,
                body=body_finale, clarity=clarity_finale,
            )
            if floor == 6 and scrolled and not clarity_finale:
                zone["id"] = "zone_7"
        if memory is not None:
            if floor == 3 and memory["phase"] == "offered":
                add_yan_memory_market(zone["nodes"], self.get_node_idx, memory)
            elif floor == 5 and memory["phase"] == "scope_owned" and self.yan_has_relic(YAN_SCOPE):
                add_yan_recording_gate(zone["nodes"], self.get_node_idx, memory)
        return zone

    def yan_has_relic(self, item_id):
        current = self.player_data["rlv2"]["current"]
        return any(item["id"] == item_id for _, item in current["inventory"]["relic"])

    def yan_scroll_ready(self, route):
        return bool(route["enrolled"]) and self.yan_has_relic(SCROLL_RELIC)

    def yan_e4_committed(self, route):
        return bool(route["enrolled"]) or self.yan_has_relic(BOX) or self.yan_has_relic(SCROLL_RELIC)

    def yan_body_committed(self, route):
        return (route.get("body") or {}).get("phase") in ("ink", "tablet", "ritual")

    def yan_clarity_committed(self, route):
        return (route.get("clarity") or {}).get("phase") in ("claimed", "finale", "ritual")

    def yan_floor(self):
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        return cursor["zone"] - self.get_zone_idx(0) + 1

    def can_move(self, position, stage_id=None):
        if not super().can_move(position, stage_id):
            return False
        route = self.yan_route()
        if route is None:
            return True
        current = self.player_data["rlv2"]["current"]
        node_id = self.get_node_idx(position["x"], position["y"])
        target = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"][node_id]
        if stage_id is not None:
            verdict = self.yan_fifth_battle_permission(current, route, target)
            if verdict is not None:
                return verdict or self.movement_error()
            if stage_id in FIFTH_STAGES or (
                stage_id == YAN_RECORDING and not self.yan_recording_is_ready(current, route, target)
            ):
                return self.movement_error()
            if stage_id == HUNT_BOSS and self.yan_has_earned_moji(route):
                actors = set(self.yan_squad_ids() or ())
                if actors.intersection(current["troop"]["expedition"].copy()):
                    return self.movement_error()
        body = route.get("body")
        if stage_id == BODY_BOSS and body is not None and (
            body["phase"] != "ritual" or not self.yan_has_relic(TABLET) or self.yan_e4_committed(route)
        ):
            return self.movement_error()
        if stage_id is not None and route.get("clarity") is not None:
            if not self.yan_candle_squad_can_battle(route, stage_id):
                return self.movement_error()
        if stage_id is not None and route["enrolled"]:
            return self.yan_squad_can_battle(route, stage_id)
        content = target["realContent"] if "realContent" in target else {}
        if "scene" in content and content["scene"] == MEMORY_MARKET:
            state = route.get("memory")
            return (
                state is not None and state["phase"] == "sky_ready" and self.yan_floor() == 3
                and state["marketNodeId"] == node_id and route["skyEntered"]
            ) or self.movement_error()
        if "shop" in content:
            return (
                route["skyEntered"] and not self.yan_body_committed(route) and not self.yan_clarity_committed(route)
            ) or self.movement_error()
        if "scene" in content and content["scene"] == BOARD:
            clarity = route.get("clarity")
            return (
                clarity is not None and clarity["phase"] == "sky_ready" and route["skyEntered"]
                and not self.yan_other_clarity_ending(route)
            ) or self.movement_error()
        if "scene" in content and content["scene"] == MOTH:
            return (
                body is not None and body["phase"] == "sky_ready"
                and self.yan_floor() == 4 and route["skyEntered"] and not self.yan_e4_committed(route)
            ) or self.movement_error()
        return True

    def rlv2_moveTo(self):
        super().rlv2_moveTo()
        route = self.yan_route()
        if route is None or self.replay_delta is not None or self.response.get("result") == 1:
            return
        node = self.get_current_node()
        self.yan_put_back_memory_coins_if_left(route, node)
        if "realContent" not in node or "scene" not in node["realContent"]:
            return
        scene_id = node["realContent"]["scene"]
        if (
            scene_id == SCOUT and not self.yan_early_candle_scout(route)
            and (not self.yan_has_relic(BOX) or self.yan_body_committed(route))
        ):
            return
        self.show_yan_scene(scene_id)

    def show_yan_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        choices = {}
        additional = {}
        route = self.yan_route()
        for choice in SCENE_CHOICES[scene_id]:
            if scene_id == SCOUT:
                early_scout = self.yan_early_candle_scout(route)
                if choice == YAN_SCOUT_CHOICE and not early_scout:
                    continue
                if choice == "choice_ro5_scout_4" and early_scout:
                    continue
            choices[choice] = int(
                choice != "choice_ro5_scout_4" or len(current["troop"]["chars"]) > 0
            )
            costs, rewards = [], []
            if choice == "choice_ro5_portal1_2":
                costs = [self.yan_item(EMBERS, SKY_EMBER_COST)]
            elif choice == "choice_ro5_scout_6":
                rewards = [self.yan_item(SCROLL_RELIC, 1)]
            elif choice == MOTH_PAY:
                costs = [self.yan_item("rogue_5_gold", INK_PRICE)]
                rewards = [self.yan_item(INK, 1)]
            if choice in (MOTH_PAY, SHRINE_OFFER):
                choices[choice] = int(self.yan_body_action(current, route, scene_id, choice) is not None)
            elif choice == YAN_SCOUT_CHOICE:
                choices[choice] = int(
                    current["player"]["property"]["hp"]["current"] >= 2
                    and str(self.yan_floor()) not in route["candle"].get("departures", {})
                    and bool(yan_candle_candidates(route["candle"], **self.yan_candle_roster(current)))
                )
                costs = [self.yan_item("rogue_5_hp", 1)]
            elif choice == CANDLE_BORROW:
                choices[choice] = int(self.yan_candle_offer(current, route, "camp") is not None)
                rewards = [self.yan_item(YAN_CANDLE_TICKET, 1)]
            elif choice in CLARITY_ACTIONS:
                choices[choice] = int(self.yan_clarity_action(current, route, scene_id, choice) is not None)
            elif choice in MEMORY_ACTIONS:
                action = self.yan_memory_action(current, route, scene_id, choice)
                choices[choice] = int(action is not None)
                if action is not None and action["relicId"] is not None:
                    rewards = [self.yan_item(action["relicId"], 1)]
                    costs = self.yan_memory_payment_preview(current, action["resources"])
            elif choice in FIFTH_ACTIONS:
                choices[choice] = int(self.yan_fifth_action(current, route, scene_id, choice) is not None)
            additional[choice] = {"costs": costs, "rewards": rewards}
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [{
            "index": "e_7", "type": "SCENE",
            "content": {"scene": {"id": scene_id, "choices": choices, "choiceAdditional": additional}},
        }]

    def yan_item(self, item_id, count):
        kind = opening_roguelike_theme(THEME)["items"][item_id]["type"]
        return {"id": item_id, "count": count, "type": kind}

    def yan_record_item(self, kind, item_id, count, source):
        self.record_node_fact(kind, itemId=item_id, count=count, source=source)

    def rlv2_selectChoice(self):
        route = self.yan_route()
        if route is None:
            return super().rlv2_selectChoice()
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "SCENE")
        if pending is None:
            return self.yan_denied_choice()
        scene = pending["content"]["scene"]
        scene_id = scene["id"]
        if scene_id not in SCENE_CHOICES:
            return super().rlv2_selectChoice()
        choice = self.request_json.get("choice")
        if choice not in scene["choices"] or not scene["choices"][choice]:
            return self.yan_denied_choice()

        if scene_id in (MOTH, MOTH_PAID, SHRINE, SHRINE_RITUAL, SHRINE_DEFAULT):
            body = route.get("body")
            node = self.get_current_node()
            original = MOTH if scene_id in (MOTH, MOTH_PAID) else SHRINE
            if (
                body is None or "realContent" not in node or node["realContent"]["scene"] != original
                or self.yan_floor() != (4 if original == MOTH else 5)
            ):
                return self.yan_denied_choice()
            if scene_id == MOTH and (body["phase"] != "sky_ready" or not route["skyEntered"]):
                return self.yan_denied_choice()

        if scene_id in MEMORY_SCENES:
            return self.yan_select_memory(current, route, scene_id, choice)
        if scene_id in FIFTH_SCENES:
            return self.yan_select_fifth(current, route, scene_id, choice)
        if scene_id in CLARITY_SCENE_ORIGINS and not self.yan_valid_clarity_scene(route, scene_id):
            return self.yan_denied_choice()
        if choice == YAN_SCOUT_CHOICE:
            if not self.yan_early_candle_scout(route):
                return self.yan_denied_choice()
            return self.yan_start_candle_expedition(current, scene_id)
        if choice == CANDLE_BORROW:
            if not (offer := self.yan_candle_offer(current, route, "camp")):
                return self.yan_denied_choice()
            self.show_yan_scene(CANDLE_CAMP_DONE)
            self.yan_issue_candle_ticket(current, route, offer)
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            return
        if choice in CLARITY_ACTIONS:
            outcome = self.yan_clarity_action(current, route, scene_id, choice)
            if outcome is None:
                return self.yan_denied_choice()
            return self.apply_yan_clarity_choice(current, route, scene_id, choice, outcome)

        if choice in (MOTH_PAY, SHRINE_OFFER, SHRINE_CONTINUE):
            if not self.apply_yan_body_choice(current, route, scene_id, choice):
                return self.yan_denied_choice()
        elif choice == "choice_ro5_portal1_1":
            # The local detour represents one movement in the published Sky route.
            route["embers"] += SKY_EMBER_COST
            self.response["items"] = [self.yan_item(EMBERS, SKY_EMBER_COST)]
            self.yan_record_item("item_gain", EMBERS, SKY_EMBER_COST, "yan_sky")
        elif choice == "choice_ro5_portal1_2":
            if route["skyEntered"] or route["embers"] < SKY_EMBER_COST:
                return self.yan_denied_choice()
            route["embers"] -= SKY_EMBER_COST
            route["skyEntered"] = True
            start_yan_sky_draw(current, self.procedural_seed())
            self.yan_record_item("item_spend", EMBERS, SKY_EMBER_COST, "yan_sky")
        elif choice == "choice_ro5_scout_4":
            if self.yan_body_committed(route) or self.yan_clarity_committed(route):
                return self.yan_denied_choice()
            self.yan_start_expedition(current)
        elif choice == "choice_ro5_scout_6":
            if (
                self.yan_body_committed(route) or self.yan_clarity_committed(route)
                or not route["enrolled"] or self.yan_has_relic(SCROLL_RELIC)
            ):
                return self.yan_denied_choice()
            self.add_run_relic(SCROLL_RELIC)
            self.response["items"] = [self.yan_item(SCROLL_RELIC, 1)]
            self.yan_record_item("item_gain", SCROLL_RELIC, 1, "yan_expedition")
            current["player"]["toEnding"] = HUNT_ENDING
            current["player"]["chgEnding"] = True
        elif choice == "choice_ro5_end3_1":
            if not self.yan_scroll_ready(route) or route["released"]:
                return self.yan_denied_choice()
            route["released"] = True
            if self.yan_has_earned_moji(route):
                self.yan_apply_fifth_altar(current, route, route["enrolled"], from_scroll=True)
            else:
                current["troop"]["expedition"] = [
                    char_id for char_id, _ in current["troop"]["chars"] if char_id not in route["enrolled"]
                ]
        if choice in ("choice_ro5_portal1_1", "choice_ro5_portal1_2"):
            for state in (route.get("body"), route.get("clarity")):
                self.record_yan_portal_choice(state, choice)
            self.record_yan_portal_choice(route.get("memory"), choice, floor=3)
        elif scene_id == MOTH and choice == "choice_leave":
            route["body"]["phase"] = "offered"
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        if choice in ("choice_ro5_scout_4", "choice_ro5_portal1_2"):
            return
        next_scene = opening_roguelike_theme(THEME)["choices"][choice]["nextSceneId"]
        if next_scene is not None:
            self.show_yan_scene(next_scene)
        else:
            self.yan_finish_node(current)

    def record_yan_portal_choice(self, state, choice, *, floor=4):
        if state is None or state["phase"] != "offered" or self.yan_floor() != floor:
            return
        node = self.get_current_node()
        if "realContent" not in node or node["realContent"]["scene"] != PORTAL:
            return
        entry = [node["index"], "choice_ro5_portal1_1"]
        if choice == "choice_ro5_portal1_1" or state.get("portalEntry") == entry:
            state["portalEntry"] = [node["index"], choice]

    def yan_body_action(self, current, route, scene_id, choice):
        return yan_body_choice(
            route.get("body"), scene_id=scene_id, choice_id=choice,
            gold=current["player"]["property"]["gold"], has_tablet=self.yan_has_relic(TABLET),
            e4_committed=self.yan_e4_committed(route) or self.yan_clarity_committed(route),
        )

    def apply_yan_body_choice(self, current, route, scene_id, choice):
        body = route.get("body")
        action = self.yan_body_action(current, route, scene_id, choice)
        if action is None:
            return choice == SHRINE_CONTINUE and body is not None and body["phase"] in ("ink", "tablet")

        node = self.get_current_node()
        nodes = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"]
        children = [nodes[self.get_node_idx(pos["x"], pos["y"])] for _, pos in node["next"]]
        if choice == MOTH_PAY:
            if not route["skyEntered"] or self.yan_has_relic(INK) or self.yan_has_relic(TABLET):
                return False
            exit_node = next((child for child in children if "zone_end" in child), None)
            if exit_node is None:
                return False
            apply_run_resource(current["player"]["property"], "GOLD", -action["goldCost"])
            self.add_run_relic(action["relicId"])
            self.response["items"] = [self.yan_item(action["relicId"], 1)]
            node["next"] = [exit_node["pos"].copy()]
            body["remaining"] = 100
            self.yan_record_item("item_spend", "rogue_5_gold", action["goldCost"], "yan_body")
            self.yan_record_item("item_gain", action["relicId"], 1, "yan_body")
        elif action["bossStage"] is not None:
            boss = next((child for child in children if "stage" in child and child["stage"] == DEFAULT_BOSS), None)
            if boss is None:
                return False
            boss["stage"] = action["bossStage"]
            current["player"]["toEnding"] = BODY_ENDING
            current["player"]["chgEnding"] = True
        body["phase"] = action["phase"]
        return True

    def yan_denied_choice(self):
        self.response.update(result=1, error="Unavailable Yan route choice")

    def yan_finish_node(self, current):
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        record_opening_roguelike_visit(self.player_data)
        self.leave_node()

    def yan_start_expedition(self, current):
        current["player"]["pending"] = [{
            "index": "e_7", "type": "EXPEDITION",
            "content": {"expedition": {
                "type": "GUIDED", "cost": 0, "priceId": None, "_choiceId": "choice_ro5_scout_4",
            }},
        }]

    def rlv2_expeditionChoice(self):
        route = self.yan_route()
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "EXPEDITION")
        if pending is not None:
            expedition = pending["content"]["expedition"]
            if "_choiceId" in expedition and expedition["_choiceId"] == YAN_SCOUT_CHOICE:
                return self.yan_depart_candle(current, route)
        if (
            route is None or pending is None or not self.yan_has_relic(BOX)
            or route["enrolled"] or self.yan_body_committed(route) or self.yan_clarity_committed(route)
        ):
            return self.yan_denied_choice()
        if self.request_json.get("leave"):
            self.yan_finish_node(current)
            return
        choice = str(self.request_json.get("choice"))
        if choice not in current["troop"]["chars"]:
            return self.yan_denied_choice()
        route["enrolled"] = [choice]
        current["troop"]["expedition"] = [choice]
        self.record_node_fact("yan_enroll", charInstId=choice)
        self.show_yan_scene(SCROLL)

    def move_to_shop(self):
        route = self.yan_route()
        node = self.get_current_node()
        if route is None or "realContent" not in node or "shop" not in node["realContent"]:
            return super().move_to_shop()
        current = self.player_data["rlv2"]["current"]
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [{
            "index": "e_3", "type": "SHOP",
            "content": {"shop": {
                "bank": {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1},
                "id": SKY_SHOP, "_done": False, "goods": [{
                    "index": "0", "itemId": BOX, "count": 1,
                    "priceId": opening_roguelike_theme(THEME)["gameConst"]["hpItemId"],
                    "priceCount": BOX_HP_COST, "origCost": BOX_HP_COST,
                    "displayPriceChg": False, "_retainDiscount": 1,
                }],
            }},
        }]
        self.record_node_fact("yan_sky_enter", zoneId=SKY_ZONE)

    def rlv2_confirmYanSkyDraw(self):
        route = self.yan_route()
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "DRAW_COPPER")
        if route is None or not route["skyEntered"] or pending is None:
            return self.yan_denied_choice()
        gained = confirm_yan_sky_draw(current, pending)
        body = route.get("body")
        if body is not None:
            node = self.get_current_node()
            portal_entry = body.pop("portalEntry", None)
            if yan_body_sky_ready(
                body, floor=self.yan_floor(), confirmed_portal_draw=(
                    portal_entry == [node["index"], "choice_ro5_portal1_2"]
                    and "realContent" in node and node["realContent"]["scene"] == PORTAL
                ), e4_committed=self.yan_e4_committed(route),
            ):
                body["phase"] = "sky_ready"
        clarity = route.get("clarity")
        if clarity is not None and self.yan_floor() == 4:
            node = self.get_current_node()
            marker = clarity.pop("portalEntry", None)
            if (
                marker == [node["index"], "choice_ro5_portal1_2"]
                and "realContent" in node and node["realContent"]["scene"] == PORTAL
            ):
                result = yan_clarity_sky(
                    clarity, floor=4, node_id=node["index"], accepted_portal_choice=marker[1],
                    sky_entered=route["skyEntered"], other_committed=self.yan_other_clarity_ending(route),
                )
                if result is not None:
                    clarity.update(result)
        memory = route.get("memory")
        if memory is not None and self.yan_floor() == 3:
            node = self.get_current_node()
            marker = memory.pop("portalEntry", None)
            if marker == [node["index"], "choice_ro5_portal1_2"]:
                outcome = yan_memory_draw(
                    memory, at=self.yan_at(current, node), accepted_portal_choice=marker[1],
                    sky_entered=route["skyEntered"],
                )
                if outcome is not None:
                    memory.update(outcome)
        self.record_node_fact("yan_copper_draw", copper=pending["content"]["drawCopper"]["copper"].copy())
        self.response["items"] = gained
        for reward in gained:
            self.yan_record_item("item_gain", reward["id"], reward["count"], "yan_copper")
        self.yan_finish_node(current)

    def rlv2_shopAction(self):
        route = self.yan_route()
        if route is not None and route["skyEntered"] and self.request_json["leave"]:
            current = self.player_data["rlv2"]["current"]
            shop = opening_roguelike_pending(current, "SHOP")
            if shop is not None and (
                shop["content"]["shop"]["id"] == SKY_SHOP or "zone_end" in self.get_current_node()
            ):
                put_back_yan_sky_copper(current)
                route["skyEntered"] = False
        return super().rlv2_shopAction()

    def buy_opening_goods(self):
        route = self.yan_route()
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "SHOP")
        if route is None or pending is None or pending["content"]["shop"]["id"] != SKY_SHOP:
            return self.yan_buy_normal_goods(current, route, pending)
        if self.yan_body_committed(route) or self.yan_clarity_committed(route):
            return self.yan_denied_choice()
        events = current["player"]["pending"].copy()
        good, = events[0]["content"]["shop"]["goods"]
        if not good["count"] or "0" not in {str(index) for index in self.request_json.get("buy", ())}:
            return
        prop = current["player"]["property"]
        if prop["hp"]["current"] <= BOX_HP_COST:
            self.response.update(result=1, error="Not enough Life Points")
            return
        apply_run_resource(prop, "HP", -BOX_HP_COST)
        self.add_run_relic(BOX)
        good.update(count=0, _sold=True)
        current["player"]["pending"] = events
        self.record_node_fact("shop_purchase", itemId=BOX, count=1, hpCost=BOX_HP_COST)
        self.yan_record_item("item_gain", BOX, 1, "yan_sky_shop")

    def yan_squad_can_battle(self, route, stage_id):
        actors = self.yan_squad_ids()
        if actors is None:
            return self.movement_error()
        chars = set(actors)
        if stage_id == HUNT_BOSS:
            return (
                route["released"] and bool(chars) and chars.issubset(route["enrolled"])
            ) or self.movement_error()
        return not chars.intersection(route["enrolled"]) or self.movement_error()

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        route = self.yan_route()
        body = route.get("body") if route is not None else None
        if route is not None and self.yan_has_earned_moji(route):
            buffs.extend(opening_roguelike_theme(THEME)["relics"][YAN_MOJI]["buffs"].copy())
        if body is None or body["phase"] != "ink":
            return buffs
        node = self.get_current_node()
        if yan_body_hidden_group(
            body, floor=self.yan_floor(), node_id=node["index"], stage_id=node["stage"],
            has_ink=self.yan_has_relic(INK),
        ):
            buffs.extend(opening_roguelike_theme(THEME)["relics"][INK]["buffs"].copy())
        return buffs

    def rlv2_battleFinish(self):
        route = self.yan_route()
        body = route.get("body") if route is not None else None
        clarity = route.get("clarity") if route is not None else None
        memory = route.get("memory") if route is not None else None
        if (
            (body is None or body["phase"] != "ink")
            and (clarity is None or clarity["phase"] != "clarity_battle")
            and (memory is None or memory["phase"] != "recording")
        ):
            return super().rlv2_battleFinish()
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        previous = len(progress.get("facts", ()))
        super().rlv2_battleFinish()
        accepted = next(
            (fact for fact in progress.get("facts", ())[previous:] if fact["kind"] == "battle_finish"),
            None,
        )
        if accepted is None:
            return
        if memory is not None and memory["phase"] == "recording":
            self.yan_queue_memory_reward(memory, accepted)
        if clarity is not None and clarity["phase"] == "clarity_battle":
            self.yan_queue_clarity_reward(route, accepted)
        if body is None or body["phase"] != "ink":
            return
        node = self.get_current_node()
        outcome = yan_body_after_battle(
            body, floor=self.yan_floor(), node_id=node["index"], stage_id=node["stage"],
            accepted_battle=accepted, has_ink=self.yan_has_relic(INK),
        )
        if outcome is None:
            return
        if outcome["grantRelic"] is not None:
            relics = self.player_data["rlv2"]["current"]["inventory"]["relic"]
            ink_slot = next(slot for slot, relic in relics if relic["id"] == outcome["removeRelic"])
            if not self.yan_has_relic(outcome["grantRelic"]):
                self.add_run_relic(outcome["grantRelic"])
                self.yan_record_item("item_gain", outcome["grantRelic"], 1, "yan_body")
            del relics[ink_slot]
            self.yan_record_item("item_spend", outcome["removeRelic"], 1, "yan_body")
        body.update(phase=outcome["phase"], remaining=outcome["remaining"])

    def rlv2_finishBattleReward(self):
        route = self.yan_route()
        if route is not None and (
            self.yan_finish_fifth_reward(route) or self.yan_finish_clarity_reward(route)
        ):
            return
        if route is not None and self.yan_scroll_ready(route):
            current = self.player_data["rlv2"]["current"]
            reward = opening_roguelike_pending(current, "BATTLE_REWARD")
            if reward is not None and self.get_current_node()["stage"] == ALTERED_BOSS:
                current["player"]["state"] = "WAIT_MOVE"
                current["player"]["pending"] = []
                self.leave_node()
                return
        return super().rlv2_finishBattleReward()


    def yan_candle_roster(self, current):
        troop = current["troop"]
        return {
            "recruited_ids": tuple(inst for inst, _ in troop["chars"]),
            "away_ids": troop["expedition"].copy(),
        }

    def yan_early_candle_scout(self, route):
        return route.get("candle") is not None and self.yan_floor() in (1, 2, 3)

    def yan_candle_offer(self, current, route, source):
        return yan_candle_ticket(
            route.get("candle"), source=source, floor=self.yan_floor(), **self.yan_candle_roster(current),
        )

    def get_good_lst(self):
        goods = super().get_good_lst()
        route = self.yan_route()
        candle = route.get("candle") if route is not None else None
        if candle is not None and self.yan_floor() == 1 and not candle.get("smokeOffered"):
            candle["smokeOffered"] = True
            goods.append({
                "index": str(len(goods)), "itemId": SMOKE, "count": 1, "priceId": "rogue_5_gold",
                "priceCount": 8, "origCost": 8, "displayPriceChg": False, "_retainDiscount": 1,
            })
        return goods

    def yan_buy_normal_goods(self, current, route, pending):
        if route is None or route.get("candle") is None or pending is None:
            return super().buy_opening_goods()
        indices = {str(index) for index in self.request_json.get("buy", ())}
        buying_smoke = any(
            good["itemId"] == SMOKE and good["count"] and good["index"] in indices
            for _, good in pending["content"]["shop"]["goods"]
        )
        if not buying_smoke:
            return super().buy_opening_goods()
        offer = self.yan_candle_offer(current, route, "smoke")
        if offer is None or self.yan_has_relic(SMOKE):
            return self.yan_denied_choice()
        super().buy_opening_goods()
        if self.yan_has_relic(SMOKE):
            self.yan_issue_candle_ticket(current, route, offer)

    def yan_issue_candle_ticket(self, current, route, offer):
        source = offer["source"]
        slot = self.add_run_ticket(offer["ticketId"], source)
        troop = current["troop"]["chars"]
        ticket = current["inventory"]["recruit"][slot]
        ticket["list"] = [{**troop[inst].copy(), "instId": inst} for inst in offer["eligibleIds"]]
        ticket["state"] = 1
        state = route["candle"]
        state.setdefault("issuedSources", []).append(source)
        player = current["player"]
        event = {"index": f"recruit_{slot}", "type": "RECRUIT", "content": {"recruit": {"ticket": slot}}}
        player["pending"] = [event, *player["pending"].copy()]

    def rlv2_recruitChar(self):
        route = self.yan_route()
        if route is None or route.get("candle") is None:
            return super().rlv2_recruitChar()
        current = self.player_data["rlv2"]["current"]
        slot = str(self.request_json.get("ticketIndex"))
        tickets = current["inventory"]["recruit"]
        if slot not in tickets or tickets[slot]["id"] != YAN_CANDLE_TICKET:
            return super().rlv2_recruitChar()

        ticket = tickets[slot]
        if ticket["state"] == 2:
            if ticket["result"] is not None:
                self.response["chars"] = [ticket["result"].copy()]
            return
        pending = opening_roguelike_pending(current, "RECRUIT")
        option = str(self.request_json.get("optionId"))
        if (
            pending is None or pending["content"]["recruit"]["ticket"] != slot
            or ticket["state"] != 1 or not option.isdecimal() or int(option) >= len(ticket["list"])
        ):
            return self.yan_denied_choice()
        actor = yan_candle_mark(
            route["candle"], source=ticket["from"], char_inst_id=ticket["list"][int(option)]["instId"],
            **self.yan_candle_roster(current),
        )
        if actor is None:
            return self.yan_denied_choice()
        route["candle"].setdefault("litIds", []).append(actor)
        actor_data = current["troop"]["chars"][actor].copy()
        ticket["state"] = 2
        ticket["list"] = []
        ticket["result"] = actor_data
        player = current["player"]
        player["pending"] = player["pending"].copy()[1:]
        self.record_node_fact("yan_candle", charInstId=actor, source=ticket["from"])
        self.response["chars"] = [actor_data]

    def yan_start_candle_expedition(self, current, scene_id):
        current["player"]["pending"] = [{
            "index": "e_7", "type": "EXPEDITION", "content": {"expedition": {
                "type": "GUIDED", "cost": 1, "priceId": "rogue_5_hp", "_choiceId": YAN_SCOUT_CHOICE,
            }},
        }]
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=YAN_SCOUT_CHOICE)

    def yan_depart_candle(self, current, route):
        if route is None or not self.yan_early_candle_scout(route):
            return self.yan_denied_choice()
        node = self.get_current_node()
        if "realContent" not in node or node["realContent"]["scene"] != SCOUT:
            return self.yan_denied_choice()
        if self.request_json.get("leave"):
            self.show_yan_scene(SCOUT)
            return
        hp = current["player"]["property"]
        roster = self.yan_candle_roster(current)
        result = yan_candle_depart(
            route["candle"], floor=self.yan_floor(), node_id=node["index"], hp=hp["hp"]["current"],
            char_inst_id=str(self.request_json.get("choice")), **roster,
        )
        if result is None:
            return self.yan_denied_choice()
        apply_run_resource(hp, "HP", -result["hpCost"])
        actor = result["charInstId"]
        current["troop"]["expedition"] = [*roster["away_ids"], actor]
        route["candle"].setdefault("departures", {})[str(result["departureFloor"])] = {
            **result, "returned": False,
        }
        self.record_node_fact("expedition_depart", charInstId=actor, hpCost=result["hpCost"])
        self.show_yan_scene(SCOUT_SENT)

    def leave_node(self, *, advance_floor=False):
        route = self.yan_route()
        state = route.get("candle") if route is not None else None
        if state is None:
            return super().leave_node(advance_floor=advance_floor)
        old_floor = self.yan_floor()
        super().leave_node(advance_floor=advance_floor)
        floor = self.yan_floor()
        if floor != old_floor + 1:
            return
        current = self.player_data["rlv2"]["current"]
        roster = self.yan_candle_roster(current)
        result = yan_candle_return(state, floor=floor, **roster)
        if result is None:
            return
        actor = result["charInstId"]
        troop = current["troop"]
        troop["expedition"] = [inst for inst in roster["away_ids"] if inst != actor]
        troop["expeditionReturn"] = {
            "charList": [{"instId": actor, "isCandle": result["isCandle"], "isCure": False, "isUpgrade": False}],
            "rewards": [],
        }
        troop["hasExpeditionReturn"] = True
        state["departures"][str(result["departureFloor"])]["returned"] = True
        lit = state.setdefault("litIds", [])
        if actor not in lit:
            lit.append(actor)
            self.record_node_fact("yan_candle", charInstId=actor, source="scout_return")
        state["returnInstId"] = actor

    def rlv2_confirmExpeditonReturn(self):
        route = self.yan_route()
        state = route.get("candle") if route is not None else None
        if state is None or "returnInstId" not in state:
            return
        troop = self.player_data["rlv2"]["current"]["troop"]
        report = troop["expeditionReturn"]
        if not troop["hasExpeditionReturn"] or report is None:
            return
        entries = report["charList"]
        if len(entries) == 1 and entries[0]["instId"] == state["returnInstId"] and entries[0]["isCandle"]:
            troop["hasExpeditionReturn"] = False
            troop["expeditionReturn"] = None
            state.pop("returnInstId")

    def yan_other_clarity_ending(self, route):
        return self.yan_body_committed(route) or self.yan_e4_committed(route)

    def yan_valid_clarity_scene(self, route, scene_id):
        if route.get("clarity") is None:
            return False
        node = self.get_current_node()
        return (
            "realContent" in node and "scene" in node["realContent"]
            and node["realContent"]["scene"] == CLARITY_SCENE_ORIGINS[scene_id]
        )

    def yan_current_relic_ids(self, current):
        return tuple(item["id"] for _, item in current["inventory"]["relic"])

    def yan_clarity_action(self, current, route, scene_id, choice):
        node = self.get_current_node()
        candles = yan_candle_available(route.get("candle"), **self.yan_candle_roster(current))
        return yan_clarity_choice(
            route.get("clarity"), floor=self.yan_floor(), node_id=node["index"], scene_id=scene_id,
            choice_id=choice, sky_entered=route["skyEntered"], candle_count=len(candles),
            relic_ids=self.yan_current_relic_ids(current), other_committed=self.yan_other_clarity_ending(route),
        )

    def apply_yan_clarity_choice(self, current, route, scene_id, choice, outcome):
        route["clarity"]["phase"] = outcome["phase"]
        if choice == BRUSH_CLOSE and self.yan_has_earned_moji(route):
            candles = yan_candle_available(route.get("candle"), **self.yan_candle_roster(current))
            self.yan_apply_fifth_altar(current, route, candles)
        if outcome["relicId"] is not None:
            self.add_run_relic(outcome["relicId"])
            self.response["items"] = [self.yan_item(outcome["relicId"], 1)]
            self.yan_record_item("item_gain", outcome["relicId"], 1, "yan_clarity")
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        if outcome["stageId"] is not None:
            self.get_current_node()["stage"] = outcome["stageId"]
            current["player"]["state"] = "WAIT_MOVE"
            current["player"]["pending"] = []
            self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
        else:
            self.show_yan_scene(outcome["nextSceneId"])

    def yan_queue_clarity_reward(self, route, accepted):
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "BATTLE_REWARD")
        if pending is None:
            return
        node = self.get_current_node()
        reward_id = yan_clarity_reward(
            route["clarity"], floor=self.yan_floor(), node_id=node["index"], stage_id=node["stage"],
            accepted_battle=accepted, relic_ids=self.yan_current_relic_ids(current),
            other_committed=self.yan_other_clarity_ending(route),
        )
        if reward_id is None:
            return
        events = current["player"]["pending"].copy()
        groups = events[0]["content"]["battleReward"]["rewards"]
        index = len(groups)
        groups.append({"index": index, "done": False, "items": [{"sub": 0, "id": reward_id, "count": 1}]})
        current["player"]["pending"] = events
        route["clarity"].update(phase="reward", rewardIndex=index)

    def rlv2_chooseBattleReward(self):
        route = self.yan_route()
        memory = route.get("memory") if route is not None else None
        if memory is not None and memory["phase"] == "reward" and self.yan_claim_memory_reward(memory):
            return
        state = route.get("clarity") if route is not None else None
        if state is None or state["phase"] != "reward":
            return super().rlv2_chooseBattleReward()
        index = str(state["rewardIndex"])
        selected_cloud = str(self.request_json.get("index")) == index and str(self.request_json.get("sub")) == "0"
        if not selected_cloud:
            return super().rlv2_chooseBattleReward()
        current = self.player_data["rlv2"]["current"]
        before = self.yan_has_relic(CLOUD)
        super().rlv2_chooseBattleReward()
        if before or not self.yan_has_relic(CLOUD):
            return
        node = self.get_current_node()
        claimed = yan_clarity_claim(
            state, floor=self.yan_floor(), node_id=node["index"], stage_id=node["stage"], item_id=CLOUD,
        )
        if claimed is not None:
            state.update(claimed)
            current["player"]["toEnding"] = "ro5_ending_3"
            current["player"]["chgEnding"] = True

    def yan_squad_ids(self):
        squad = self.request_json.get("squad", [])
        slots = squad.get("slots") if isinstance(squad, dict) else squad
        if not isinstance(slots, list) or any(slot is not None and not isinstance(slot, dict) for slot in slots):
            return None
        return tuple(str(slot["charInstId"]) for slot in slots if slot and slot.get("charInstId"))

    def yan_candle_squad_can_battle(self, route, stage_id):
        current = self.player_data["rlv2"]["current"]
        roster = self.yan_candle_roster(current)
        actors = self.yan_squad_ids()
        if actors is None or set(actors).intersection(roster["away_ids"]):
            return False
        if stage_id != CLARITY_BOSS:
            return True
        return (
            route["clarity"]["phase"] == "ritual" and self.yan_floor() == 6
            and not self.yan_other_clarity_ending(route) and self.yan_has_relic(CLOUD)
            and yan_clarity_squad(actors, yan_candle_available(route["candle"], **roster))
        )

    def rlv2_moveAndBattleStart(self):
        super().rlv2_moveAndBattleStart()
        if not self.response.get("battleId") or self.replay_delta is not None:
            return
        route = self.yan_route()
        if route is not None and route.get("memory") is not None:
            node = self.get_current_node()
            self.yan_put_back_memory_coins_if_left(route, node)
            if node["stage"] == HUNT_BOSS and self.yan_has_earned_moji(route):
                route["memory"]["huntSquad"] = list(self.yan_squad_ids())
            elif route.get("fifth") is not None and node["index"] == route["fifth"]["bossNodeId"]:
                route["fifth"]["finalSquad"] = list(self.yan_squad_ids())
        if (
            route is not None and route.get("clarity") is not None
            and self.request_json.get("stageId") == CLARITY_BOSS
        ):
            route["clarity"]["finalSquad"] = list(self.yan_squad_ids())

    def yan_finish_clarity_reward(self, route):
        current = self.player_data["rlv2"]["current"]
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            return False
        node = self.get_current_node()
        state = route.get("clarity")
        if node["stage"] != CLARITY_BOSS and (state is None or state["phase"] != "claimed"):
            return False

        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        latest = next((fact for fact in reversed(facts) if fact["kind"] == "battle_finish"), None)
        player = current["player"]
        zone_id = current["map"]["zones"][str(player["cursor"]["zone"])]["id"]
        roster = self.yan_candle_roster(current)
        ready = state is not None and yan_clarity_squad(
            state.get("finalSquad", ()), yan_candle_available(route.get("candle"), **roster),
        )
        result = yan_clarity_finish(
            state, floor=self.yan_floor(), zone_id=zone_id, node_id=node["index"], stage_id=node["stage"],
            accepted_battle=latest, relic_ids=self.yan_current_relic_ids(current),
            other_committed=self.yan_other_clarity_ending(route), valid_final_squad=ready,
        )
        if result is not None and result["kind"] == "advance":
            state.update(result["state"])
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node(advance_floor=True)
            return True
        if node["stage"] == CLARITY_BOSS:
            queue_opening_roguelike_settlement(self.player_data, result["endingId"] if result is not None else None)
            return True
        return False


    def yan_at(self, current, node=None):
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        return {
            "floor": self.yan_floor(), "zoneId": zone["id"],
            "nodeId": node["index"] if node is not None else None,
            "stageId": node["stage"] if node is not None and "stage" in node else None,
        }

    def yan_has_earned_moji(self, route):
        state = route.get("memory")
        return state is not None and state["phase"] == "moji_claimed" and self.yan_has_relic(YAN_MOJI)

    def yan_memory_action(self, current, route, scene_id, choice):
        return yan_memory_choice(
            route.get("memory"), at=self.yan_at(current, self.get_current_node()), scene_id=scene_id,
            choice_id=choice, held_ids=self.yan_current_relic_ids(current),
            resources=current["player"]["property"].copy(),
        )

    def yan_memory_payment_preview(self, current, paid):
        prop = current["player"]["property"]
        costs = (
            ("rogue_5_hpmax", prop["hp"]["max"] - paid["hp"]["max"]),
            ("rogue_5_gold", prop["gold"] - paid["gold"]),
            ("rogue_5_population", prop["population"]["max"] - paid["population"]["max"]),
        )
        return [self.yan_item(resource, cost) for resource, cost in costs if cost]

    def yan_select_memory(self, current, route, scene_id, choice):
        memory = route.get("memory")
        node = self.get_current_node()
        origin = MEMORY_SCENES[scene_id]
        floor, key = (3, "marketNodeId") if origin == MEMORY_MARKET else (5, "gazeNodeId")
        if (
            memory is None or self.yan_floor() != floor or memory.get(key) != node["index"]
            or "realContent" not in node or "scene" not in node["realContent"]
            or node["realContent"]["scene"] != origin
        ):
            return self.yan_denied_choice()
        if floor == 3 and not route["skyEntered"]:
            return self.yan_denied_choice()

        if choice not in MEMORY_ACTIONS:
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            if floor == 3:
                self.yan_close_memory_detour(current, route)
            self.yan_finish_node(current)
            return

        outcome = self.yan_memory_action(current, route, scene_id, choice)
        if outcome is None:
            return self.yan_denied_choice()
        if outcome["relicId"] is not None:
            for item in self.yan_memory_payment_preview(current, outcome["resources"]):
                self.yan_record_item("item_spend", item["id"], item["count"], "yan_memory")
            prop = current["player"]["property"]
            paid = outcome["resources"]
            prop["hp"] = paid["hp"]
            prop["gold"] = paid["gold"]
            prop["population"]["max"] = paid["population"]["max"]
            self.add_run_relic(outcome["relicId"])
            self.response["items"] = [self.yan_item(outcome["relicId"], 1)]
            self.yan_record_item("item_gain", outcome["relicId"], 1, "yan_memory")

        memory["phase"] = outcome["phase"]
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        if outcome["stageId"] is not None:
            node["stage"] = outcome["stageId"]
            current["player"]["state"] = "WAIT_MOVE"
            current["player"]["pending"] = []
            self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
        else:
            self.show_yan_scene(outcome["nextSceneId"])

    def yan_close_memory_detour(self, current, route):
        put_back_yan_sky_copper(current)
        route["skyEntered"] = False

    def yan_put_back_memory_coins_if_left(self, route, node):
        memory = route.get("memory")
        if (
            memory is not None and self.yan_floor() == 3 and route["skyEntered"]
            and node["index"] not in (memory.get("portalNodeId"), memory.get("marketNodeId"))
        ):
            self.yan_close_memory_detour(self.player_data["rlv2"]["current"], route)

    def yan_recording_is_ready(self, current, route, node):
        memory = route.get("memory")
        at = self.yan_at(current, node)
        return (
            memory is not None and memory["phase"] == "recording"
            and (at["floor"], at["zoneId"], at["stageId"]) == (5, "zone_5", YAN_RECORDING)
            and memory.get("gazeNodeId") == at["nodeId"] and self.yan_has_relic(YAN_SCOPE)
        )

    def yan_queue_memory_reward(self, memory, accepted):
        current = self.player_data["rlv2"]["current"]
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            return
        reward = yan_memory_recording_reward(
            memory, at=self.yan_at(current, self.get_current_node()), accepted_battle=accepted,
            held_ids=self.yan_current_relic_ids(current),
        )
        if reward is None:
            return
        player = current["player"]
        events = player["pending"].copy()
        groups = events[0]["content"]["battleReward"]["rewards"]
        index = len(groups)
        groups.append({"index": index, "done": False, "items": [{"sub": 0, "id": reward, "count": 1}]})
        player["pending"] = events
        memory.update(phase="reward", rewardIndex=index, rewardSub=0)

    def yan_claim_memory_reward(self, memory):
        index, sub = memory["rewardIndex"], memory["rewardSub"]
        if (
            str(self.request_json.get("index")) != str(index)
            or str(self.request_json.get("sub")) != str(sub)
        ):
            return False
        current = self.player_data["rlv2"]["current"]
        had_moji = self.yan_has_relic(YAN_MOJI)
        super().rlv2_chooseBattleReward()
        if self.yan_has_relic(YAN_MOJI) and not had_moji:
            outcome = yan_memory_claim(
                memory, at=self.yan_at(current, self.get_current_node()),
                accepted_claim={"index": index, "sub": sub, "itemId": YAN_MOJI},
            )
            if outcome is not None:
                memory.update(outcome)
        return True

    def yan_active_departures(self, route):
        return {
            row["charInstId"] for row in (route.get("candle") or {}).get("departures", {}).values()
            if not row["returned"]
        }

    def yan_apply_fifth_altar(self, current, route, available, *, from_scroll=False):
        troop = current["troop"]
        roster = self.yan_candle_roster(current)
        active = self.yan_active_departures(route)
        still_away = [
            inst for inst in roster["away_ids"]
            if not from_scroll or inst not in route["enrolled"] or inst in active
        ]
        blocked = [inst for inst in roster["recruited_ids"] if inst not in available and inst not in still_away]
        route["memory"]["altarAdded"] = blocked
        troop["expedition"] = [*still_away, *blocked]

    def yan_fifth_context_boss(self, current, route, node):
        state = route.get("fifth")
        if (
            state is None or "realContent" not in node or "scene" not in node["realContent"]
            or node["realContent"]["scene"] != FIFTH_PLAN
        ):
            return None
        if len(node["next"]) != 1:
            return None
        pos = node["next"][0]
        nodes = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"]
        boss_id = self.get_node_idx(pos["x"], pos["y"])
        if boss_id in nodes and "stage" in nodes[boss_id] and nodes[boss_id]["stage"] == state["stageId"]:
            return nodes[boss_id]
        return None

    def yan_fifth_action(self, current, route, scene_id, choice):
        node = self.get_current_node()
        boss = self.yan_fifth_context_boss(current, route, node)
        if boss is None:
            return None
        return yan_fifth_choice(
            route["fifth"], at=self.yan_at(current, node), scene_id=scene_id, choice_id=choice,
            connected_boss_id=boss["index"], held_ids=self.yan_current_relic_ids(current),
        )

    def yan_select_fifth(self, current, route, scene_id, choice):
        outcome = self.yan_fifth_action(current, route, scene_id, choice)
        if outcome is None:
            return self.yan_denied_choice()
        state = route["fifth"]
        if outcome["bossStage"] is not None:
            boss = self.yan_fifth_context_boss(current, route, self.get_current_node())
            boss["stage"] = outcome["bossStage"]
            state["stageId"] = outcome["bossStage"]
        state["phase"] = outcome["phase"]
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        if outcome["nextSceneId"] is not None:
            self.show_yan_scene(outcome["nextSceneId"])
        else:
            self.yan_finish_node(current)

    def yan_fifth_battle_permission(self, current, route, target, actors=None):
        state = route.get("fifth")
        if state is None:
            return None
        if actors is None:
            actors = self.yan_squad_ids()
        roster = self.yan_candle_roster(current)
        return yan_fifth_squad(
            state, at=self.yan_at(current, target), squad_ids=actors or (),
            recruited_ids=roster["recruited_ids"], current_away_ids=roster["away_ids"],
            held_ids=self.yan_current_relic_ids(current),
        )

    def yan_fifth_precursor(self, current, route, at):
        floor, stage = at["floor"], at["stageId"]
        if floor == 5 and stage == DEFAULT_BOSS:
            return "ro5_ending_1"
        if floor == 5 and stage == BODY_BOSS:
            body = route.get("body")
            if body is not None and body["phase"] == "ritual" and self.yan_has_relic(TABLET):
                return BODY_ENDING
        if floor != 6:
            return None
        roster = self.yan_candle_roster(current)
        if stage == CLARITY_BOSS:
            clarity = route.get("clarity")
            if (
                clarity is not None and clarity["phase"] == "ritual"
                and not self.yan_other_clarity_ending(route) and self.yan_has_relic(CLOUD)
                and yan_clarity_squad(
                    clarity.get("finalSquad", ()), yan_candle_available(route.get("candle"), **roster),
                )
            ):
                return "ro5_ending_3"
        if stage == HUNT_BOSS and route["released"] and self.yan_scroll_ready(route):
            actors = set(route["memory"].get("huntSquad", ()))
            if actors and actors.issubset(route["enrolled"]) and actors.issubset(roster["recruited_ids"]):
                if actors.isdisjoint(roster["away_ids"]):
                    return HUNT_ENDING
        return None

    def yan_finish_fifth_reward(self, route):
        if not self.yan_has_earned_moji(route):
            return False
        current = self.player_data["rlv2"]["current"]
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            return False
        node = self.get_current_node()
        at = self.yan_at(current, node)
        if at["stageId"] not in (DEFAULT_BOSS, BODY_BOSS, CLARITY_BOSS, HUNT_BOSS) and route.get("fifth") is None:
            return False
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        accepted = next((fact for fact in reversed(facts) if fact["kind"] == "battle_finish"), None)
        held = self.yan_current_relic_ids(current)

        fifth = route.get("fifth")
        if fifth is not None:
            valid = self.yan_fifth_battle_permission(current, route, node, fifth.get("finalSquad", ()))
            ending = yan_fifth_finish(fifth, at=at, accepted_battle=accepted, held_ids=held, valid_final_squad=valid)
            queue_opening_roguelike_settlement(self.player_data, ending)
            return True

        precursor = self.yan_fifth_precursor(current, route, at)
        if precursor is None:
            return False
        clarity = route.get("clarity")
        existing = at["floor"] == 5 and yan_clarity_finish(
            clarity, floor=at["floor"], zone_id=at["zoneId"], node_id=at["nodeId"], stage_id=at["stageId"],
            accepted_battle=accepted, relic_ids=held, other_committed=self.yan_other_clarity_ending(route),
        ) is not None
        destination = yan_fifth_destination(
            route["memory"], at=at, accepted_battle=accepted, held_ids=held,
            precursor_ending=precursor, existing_continuation=existing,
        )
        if destination is None:
            return False

        route["fifth"] = destination
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        self.leave_node(advance_floor=True)
        troop = current["troop"]
        restored = yan_fifth_restore(
            destination, at=self.yan_at(current), current_away_ids=troop["expedition"].copy(),
            altar_added_ids=route["memory"].get("altarAdded", ()),
            active_departure_ids=self.yan_active_departures(route),
        )
        if restored is not None:
            troop["expedition"] = list(restored)
        return True
