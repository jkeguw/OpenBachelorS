from enum import Enum
from copy import deepcopy
from random import randint, sample
from uuid import uuid4

from fastapi import APIRouter
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import (
    CONFIG_JSON,
    VERSION_JSON,
    ROGUELIKE_TOPIC_TABLE,
    CHARACTER_TABLE,
    RLV2_DATA,
)
from ..util.const_json_loader import const_json_loader, ConstJson
from ..util.player_data import player_data_decorator, char_id_lst, player_data_template
from ..util.faketime import faketime
from ..util.opening_modes import initialize_opening_roguelike, opening_roguelike_available
from ..util.opening_roguelike import (
    NORMAL_ENDING_TIMES,
    RUN_PROGRESS,
    SAMI_LATE_ENDINGS,
    SARKAZ_ANGEL,
    SARKAZ_IMPECCABLE,
    SARKAZ_LOTUS,
    begin_opening_roguelike_progress,
    claim_opening_roguelike_rewards,
    opening_roguelike_battle_result,
    opening_roguelike_boss_ending,
    opening_roguelike_pending,
    opening_roguelike_theme,
    queue_opening_roguelike_settlement,
    record_opening_roguelike_fact,
    record_opening_roguelike_visit,
    settle_opening_roguelike,
)
from ..util.opening_roguelike_blackflow_hunt import (
    blackflow_hunt_after_battle,
    blackflow_hunt_after_reward,
    blackflow_hunt_offer,
    blackflow_hunt_start,
)
from ..util.opening_roguelike_blackflow_scrap import (
    BLACKFLOW_WHEEL,
    BLACKFLOW_WHEEL_PRICE,
    add_blackflow_wheel,
    blackflow_scrap_progress,
    change_blackflow_vehicle,
    current_blackflow_scrap,
    discard_blackflow_scrap,
    new_blackflow_scrap,
    walk_blackflow_vehicle,
)
from ..util.opening_roguelike_blackflow_scrap_sale import quote_blackflow_scrap_sale
from ..util.opening_roguelike_blackflow_vehicle import (
    blackflow_vehicle_landing,
    blackflow_vehicle_spend,
)
from ..util.opening_roguelike_blackflow_weather import (
    warehouse_sale_quote,
    warehouse_shop_effect,
    warehouse_shop_stock,
)
from ..util.opening_roguelike_blackflow_expedition import (
    EXPEDITION_CHOICE,
    EXPEDITION_FLOOR,
    EXPEDITION_RELIC,
    blackflow_expedition_depart,
    blackflow_expedition_pending,
    blackflow_expedition_return,
    blackflow_expedition_route,
)
from ..util import opening_roguelike_blackflow_sun as sun_route
from ..util.opening_roguelike_blackflow import (
    BLACKFLOW_ALT_CHOICE,
    BLACKFLOW_ALT_ENDING,
    BLACKFLOW_ALT_STAGE,
    BLACKFLOW_BETA,
    BLACKFLOW_CHOICES,
    BLACKFLOW_DEFAULT_ENDING,
    BLACKFLOW_EXPEDITION,
    BLACKFLOW_RULES,
    BLACKFLOW_SCENES,
    BLACKFLOW_SCOUT,
    BLACKFLOW_SCOUT_CHOICES,
    BLACKFLOW_SCOUT_CLOSE,
    BLACKFLOW_SCOUT_REST,
    BLACKFLOW_STEPS,
    BLACKFLOW_STORY,
    SUN_BUTTON_SCENES,
    SUN_FINAL_SCENES,
    SUN_PRAYER_CHOICES,
    add_blackflow_scout,
    add_blackflow_sun_exit,
    add_blackflow_sun_island,
    blackflow_choice_pending,
    blackflow_route_unlocked,
    has_blackflow_beta,
    prepare_blackflow_floor,
)
from ..util.opening_roguelike_challenge import (
    CHALLENGE_STARTING_RELICS,
    PHANTOM_ENCOUNTERS,
    SAMI_GUARD,
    SAMI_INVESTIGATION_MARKERS,
    SAMI_MERCHANT,
    SAMI_MERCHANT_GOBLET,
    SAMI_MERCHANT_LANCE,
    SAMI_TRAVELER,
    SARKAZ_CURSES,
    WATER_PERCEPTION,
    YAN_COPPERS,
    opening_challenge_experience,
    opening_challenge_init,
    opening_challenge_is_unlocked,
    opening_challenge_levels,
    opening_challenge_node_rewards,
    opening_challenge_variant,
)
from ..util.opening_roguelike_challenge_map import (
    REST,
    SACRIFICE,
    SAMI_GUARD_BOSS,
    SAMI_INVESTIGATION_ENDING,
    apply_investigation_floor,
    investigation_scene,
    investigation_scene_choices,
)
from ..util.opening_roguelike_items import (
    RECRUIT_COST,
    STARTING_PROFESSIONS,
    apply_immediate_relic,
    apply_run_resource,
    available_run_relics,
    opening_battle_rewards,
    run_relic_buffs,
    starting_roguelike_property,
)
from ..util import opening_roguelike_sami as sami_route
from ..util.opening_roguelike_sami_merchant import (
    SAMI_MERCHANT_WISH,
    sami_merchant_chest_gold,
    sami_merchant_wish_relic,
)
from ..util.opening_roguelike_sami_traveler import SAMI_TRAVELER_START_GROUP, SAMI_TRAVELER_TICKET
from ..util import opening_roguelike_sami_eternity as eternity_route
from ..util import opening_roguelike_sarkaz as sarkaz_route
from ..util import opening_roguelike_sarkaz_angel as angel_route
from ..util import opening_roguelike_sarkaz_impeccable as impeccable_route
from ..util import opening_roguelike_sarkaz_lotus as lotus_route
from ..util.opening_roguelike_sami_abyss import (
    sami_abyss_after_urgent,
    sami_abyss_choice,
    sami_abyss_choices,
    sami_abyss_eligible,
    sami_abyss_floor,
    sami_abyss_ready,
    sami_abyss_reduce_chaos,
    sami_abyss_roadnet_group,
)
from ..util.opening_roguelike_sami_endings import sami_ending_destination, sami_eternity_eligible
from ..util.opening_roguelike_blackflow_endings import (
    BLACKFLOW_ENDINGS,
    BLACKFLOW_ENDING_DESTINATIONS,
    BLACKFLOW_ENDING_FLOOR,
    BLACKFLOW_ENDING_STEPS,
    blackflow_ending_destination,
    blackflow_ending_floor,
    select_blackflow_ending_marker,
)
from ..util.opening_mission import copy_mission_state
from ..util.opening_roguelike_map import GRID_EMPTY, build_opening_floor, opening_grid_floor
from ..util.opening_roguelike_mizuki_endings import (
    MEMORIES,
    MIZUKI_ASCENSION,
    mizuki_ascension_continues,
    mizuki_ascension_effect,
    mizuki_ascension_floor,
    mizuki_ascension_lamp_gain,
    mizuki_ascension_route,
)
from ..util.opening_roguelike_mizuki_knight import (
    GRACE83,
    KNIGHT_JOIN_CHOICE,
    KNIGHT_JOIN_SCENE,
    KNIGHT_SCENE,
    MIZUKI_KNIGHT,
    mizuki_knight_acknowledge,
    mizuki_knight_activation,
    mizuki_knight_bind,
    mizuki_knight_choices,
    mizuki_knight_route,
)
from ..util.opening_roguelike_phantom_ending import (
    PHANTOM_SILENCE,
    PHANTOM_SILENCE_STAGE_FLOORS,
    phantom_silence_battle,
    phantom_silence_choices,
    phantom_silence_continues,
    phantom_silence_eligible,
    phantom_silence_floor,
    phantom_silence_reward,
)
from ..util.opening_roguelike_route import STORY, THEME_ROUTE, put_scene, route_scene
from ..util.opening_roguelike_scene import (
    DOLL_CHOICE,
    INCIDENT,
    PHANTOM_DEFAULT_STAGE,
    PHANTOM_DOLL_STAGE,
    PHANTOM_FINALE,
    SCENE_CHOICES,
    build_opening_scene,
)
from ..util.opening_roguelike_month_team import (
    MONTH_TEAM,
    install_opening_month_team_chars,
    opening_month_team_init,
    opening_month_team_pending,
    opening_month_team_promotion_slot,
    opening_month_team_promotions,
    opening_month_team_relic,
    opening_month_team_tickets,
    record_opening_month_team_battle,
)
from ..util.opening_roguelike_theme_routes import (
    BISHOP,
    HEART,
    INVITATION,
    STAND_IN,
    THEME_ROUTES,
    WATER_ASCENSION_SCENES,
    WATER_RESEARCH_SCENE,
    WATER_REROLL_AVAILABLE,
    WATER_SELF_REVIEW,
    apply_water_mutation,
    build_mizuki_ascension_scene,
    can_continue_ending,
    change_water_lamp,
    has_route_relic,
    initialize_theme_route,
    initialize_water,
    mizuki_ascension_state,
    settle_water_perception_lamp,
    theme_floor_route,
    water_battle_dice_buffs,
    water_dice_definition,
    water_dice_result,
    water_mutation,
)
from ..util.opening_roguelike_meta import (
    BLACKFLOW_EYE,
    BLACKFLOW_FOREHEAD,
    BLACKFLOW_LIFE_GAME,
    BLACKFLOW_WINGS,
    apply_opening_roguelike_talents,
    has_opening_blackflow_life_game_node,
    has_opening_roguelike_talents,
    opening_blackflow_life_game_snapshot,
    opening_roguelike_shop_bank,
    opening_roguelike_talent_buffs,
)
from ..util.opening_roguelike_month_mission import start_opening_roguelike_month_missions
from ..util.opening_roguelike_yan import YanOpeningRoute
from ..util.opening_roguelike_yan_copper import INVESTIGATION_BAG, initialize_yan_copper_bag
from ..util.opening_roguelike_progress import (
    opening_roguelike_band,
    opening_roguelike_grade_available,
    opening_roguelike_init,
)
from ..util.helper import (
    get_char_num_id,
)
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.assist_ext import profession_lst

router = APIRouter()
BATTLE_ID = "00000000-0000-0000-0000-000000000000"
BLACKFLOW_STORAGE_WEATHER = "blackflowStorageWeather"
BLACKFLOW_HUNT = "blackflowHunt"
SAMI_MERCHANT_WISH_BINDING = "samiMerchantWish"
THEME_ROUTE_HANDLERS = {route.THEME: route for route in (sami_route, sarkaz_route)}


def build_profession_char_id_lst_dict():
    profession_char_id_lst_dict = {}

    for i, profession in profession_lst:
        profession_char_id_lst_dict[profession] = []

    character_table = const_json_loader[CHARACTER_TABLE]

    for i, char_id in char_id_lst:
        profession = character_table[char_id]["profession"]

        profession_char_id_lst_dict[profession].append(char_id)

    return ConstJson(profession_char_id_lst_dict)


profession_char_id_lst_dict = build_profession_char_id_lst_dict()


class Rlv2BasicManager:
    def __init__(self, player_data, theme_id, request_json, response):
        self.player_data = player_data
        self.theme_id = theme_id
        self.request_json = request_json
        self.response = response
        self.grid_path = ()
        self.replay_delta = None

    def rlv2_createGame(self):
        mode = self.request_json["mode"]
        mode_grade = self.request_json["modeGrade"]

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        detail = roguelike_topic_table["details"][self.theme_id]
        predefined_id = self.request_json.get("predefinedId") or None
        team = None
        if self.player_data.is_opening:
            if mode == MONTH_TEAM:
                team = detail["monthSquad"][predefined_id]
                init_obj = opening_month_team_init(detail, predefined_id, mode_grade)
            elif mode == "CHALLENGE":
                init_obj = opening_challenge_init(detail, mode_grade, predefined_id)
            else:
                init_obj = opening_roguelike_init(detail, mode, mode_grade)
        else:
            init_obj = next(
                (row for _, row in detail["init"]
                 if row["modeId"] == mode and row["modeGrade"] == mode_grade),
                detail["init"][0],
            )

        init_band_relic_lst = init_obj["initialBandRelic"].copy()
        init_band_relic_dict = {}

        for i, init_band_relic in enumerate(init_band_relic_lst):
            init_band_relic_dict[str(i)] = {"id": init_band_relic, "count": 1}

        init_groups = init_obj["initialRecruitGroup"]
        init_recruit_group_lst = init_groups.copy() if init_groups is not None else []

        for ending_id, ending_obj in roguelike_topic_table["details"][self.theme_id][
            "endings"
        ]:
            break

        rlv2_obj = {
            "player": {
                "state": "INIT",
                "property": {
                    "exp": 0,
                    "level": 10,
                    "maxLevel": 10,
                    "hp": {"current": 1, "max": 1},
                    "gold": 99999,
                    "shield": 99999,
                    "capacity": 13,
                    "population": {"cost": 0, "max": 99999},
                    "conPerfectBattle": 0,
                    "hpShowState": "NORMAL",
                },
                "cursor": {"zone": 0, "position": null},
                "trace": [],
                "pending": [
                    {
                        "index": "e_0",
                        "type": "GAME_INIT_RELIC",
                        "content": {
                            "initRelic": {
                                "step": [1, 3],
                                "items": init_band_relic_dict,
                            }
                        },
                    },
                    {
                        "index": "e_1",
                        "type": "GAME_INIT_RECRUIT_SET",
                        "content": {
                            "initRecruitSet": {
                                "step": [2, 3],
                                "option": init_recruit_group_lst,
                            }
                        },
                    },
                    {
                        "index": "e_2",
                        "type": "GAME_INIT_RECRUIT",
                        "content": {
                            "initRecruit": {
                                "step": [3, 3],
                                "tickets": [],
                                "showChar": [],
                                "team": null,
                            }
                        },
                    },
                ],
                "status": {"bankPut": 0},
                "toEnding": ending_id,
                "chgEnding": false,
            },
            "map": {"zones": {}},
            "troop": {
                "chars": {},
                "expedition": [],
                "expeditionDetails": {},
                "expeditionReturn": null,
                "hasExpeditionReturn": false,
            },
            "inventory": {
                "relic": {},
                "recruit": {},
                "trap": null,
                "consumable": {},
                "exploreTool": {},
            },
            "game": {
                "mode": mode,
                "predefined": null,
                "outer": {"support": false},
                "start": 1700000000,
                "modeGrade": mode_grade,
                "equivalentGrade": mode_grade,
            },
            "buff": {"tmpHP": 99999, "capsule": null, "squadBuff": []},
            "record": {"brief": null},
            "module": {},
        }

        if self.player_data.is_opening:
            rlv2_obj["game"]["start"] = int(faketime())
            game = rlv2_obj["game"]
            game["predefined"] = predefined_id
            progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
            if mode == "CHALLENGE" and predefined_id in (SAMI_MERCHANT, SAMI_TRAVELER):
                key, version = SAMI_INVESTIGATION_MARKERS[predefined_id]
                progress[key] = version
            levels = opening_challenge_levels(detail, {**game, "theme": self.theme_id}, progress)
            rlv2_obj["player"]["property"] = starting_roguelike_property(
                init_obj, levels or detail["detailConst"]["playerLevelTable"]
            )
            rlv2_obj["buff"]["tmpHP"] = 0
            apply_opening_roguelike_talents(self.player_data, self.theme_id, rlv2_obj)
            seed = uuid4().hex
            if mode == "CHALLENGE":
                seed = f"{seed}:{predefined_id}:{init_obj['predefinedStyle'] or ''}"
            progress["map_seed"] = seed
            if self.theme_id == "rogue_1":
                record = self.player_data["rlv2"]["outer"][self.theme_id]["record"]
                endings = record["endingCnt"]
                normal = {ending: count for ending, count in endings["NORMAL"]} if "NORMAL" in endings else {}
                history = {"endingCnt": {"NORMAL": normal}}
                if phantom_silence_eligible({**game, "theme": self.theme_id}, history):
                    progress[PHANTOM_SILENCE] = True
            if self.theme_id == "rogue_2":
                record = self.player_data["rlv2"]["outer"][self.theme_id]["record"]
                mode_config = {**game, "theme": self.theme_id}
                if ascension := mizuki_ascension_route(mode_config, record):
                    progress[MIZUKI_ASCENSION] = ascension
                if knight := mizuki_knight_route(mode_config, record):
                    progress[MIZUKI_KNIGHT] = knight
            if self.theme_id == "rogue_6" and mode == "NORMAL" and predefined_id is None:
                if mode_grade == 0:
                    progress[BLACKFLOW_HUNT] = {"version": 1}
                if mode_grade == 2:
                    progress[BLACKFLOW_STORAGE_WEATHER] = {"version": 1}
                outer = self.player_data["rlv2"]["outer"][self.theme_id]
                progress[BLACKFLOW_LIFE_GAME] = opening_blackflow_life_game_snapshot(outer["buff"]["unlocked"])
                endings = outer["record"]["endingCnt"]
                normal = endings["NORMAL"] if "NORMAL" in endings else {}
                cleared_default = BLACKFLOW_DEFAULT_ENDING in normal and normal[BLACKFLOW_DEFAULT_ENDING] > 0
                expedition = blackflow_expedition_route(
                    {**game, "theme": self.theme_id}, cleared_default=cleared_default,
                    has_eye=has_opening_blackflow_life_game_node(progress, BLACKFLOW_EYE),
                )
                if expedition is not None:
                    progress[BLACKFLOW_EXPEDITION] = expedition
                times = self.player_data.extra_save.save_obj.get(NORMAL_ENDING_TIMES, {}).get(self.theme_id, {})
                sun = sun_route.blackflow_sun_route(
                    {**game, "theme": self.theme_id}, times,
                    enroll_time=detail["enrolls"]["rogue_6_enroll_1"]["enrollTime"],
                )
                if sun is not None:
                    progress[sun_route.BLACKFLOW_SUN] = sun
            if team is not None:
                rlv2_obj["player"]["pending"] = opening_month_team_pending(
                    self.theme_id, team, init_obj, init_band_relic_dict
                )
            if (
                self.theme_id in THEME_ROUTE_HANDLERS and mode == "NORMAL" and mode_grade == 0
                and not game["predefined"]
            ):
                route = THEME_ROUTE_HANDLERS[self.theme_id]
                outer = self.player_data["rlv2"]["outer"][self.theme_id]
                record = outer["record"]
                endings = record["endingCnt"] if "endingCnt" in record else {}
                normal = endings["NORMAL"] if "NORMAL" in endings else {}
                available = route.DEFAULT_ENDING in normal and normal[route.DEFAULT_ENDING] > 0
                if route is sami_route:
                    talents = outer["buff"]["unlocked"]
                    available = available and route.TALENT in talents and bool(talents[route.TALENT])
                progress[THEME_ROUTE] = available
                route.initialize(rlv2_obj)

        self.player_data["rlv2"]["current"] = rlv2_obj
        if self.player_data.is_opening and mode == "CHALLENGE":
            current = self.player_data["rlv2"]["current"]
            for relic_id in CHALLENGE_STARTING_RELICS[predefined_id]:
                self.add_run_relic(relic_id)
            if predefined_id == SARKAZ_CURSES:
                sarkaz_route.initialize(current)
            elif predefined_id == YAN_COPPERS:
                initialize_yan_copper_bag(current, INVESTIGATION_BAG)

    def rlv2_giveUpGame(self):
        if self.player_data.is_opening:
            queue_opening_roguelike_settlement(self.player_data)
            return

        self.player_data["rlv2"]["current"] = {
            "player": null,
            "map": null,
            "troop": null,
            "inventory": null,
            "game": null,
            "buff": null,
            "module": null,
            "record": null,
        }

    def rlv2_chooseInitialRelic(self):
        init_band_relic_idx = str(self.request_json["select"])

        pending_lst = self.player_data["rlv2"]["current"]["player"]["pending"].copy()
        if self.player_data.is_opening and (
            not pending_lst or pending_lst[0]["type"] != "GAME_INIT_RELIC"
            or init_band_relic_idx not in pending_lst[0]["content"]["initRelic"]["items"]
        ):
            return
        init_band_relic = pending_lst[0]["content"]["initRelic"]["items"][
            init_band_relic_idx
        ]["id"]
        self.add_run_relic(init_band_relic)
        if self.player_data.is_opening:
            progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
            theme = opening_roguelike_theme(self.theme_id)
            progress["band"] = opening_roguelike_band(theme, init_band_relic)

        pending_lst.pop(0)
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and current["game"]["mode"] == MONTH_TEAM and pending_lst:
            pending_lst[0]["content"]["initRecruit"]["tickets"] = [
                self.add_run_ticket(ticket, "initial")
                for ticket in opening_month_team_tickets(self.theme_id)
            ]
        current["player"]["pending"] = pending_lst

    def rlv2_chooseInitialRecruitSet(self):
        init_recruit_group = self.request_json["select"]

        pending_lst = self.player_data["rlv2"]["current"]["player"]["pending"].copy()
        if self.player_data.is_opening:
            if not pending_lst or pending_lst[0]["type"] != "GAME_INIT_RECRUIT_SET":
                return
            groups = pending_lst[0]["content"]["initRecruitSet"]["option"]
            key = str(init_recruit_group)
            if key.isdecimal() and int(key) < len(groups):
                key = groups[int(key)]
            if key not in groups:
                self.response.update(result=1, error="Unknown initial recruit set")
                return
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
            if key == SAMI_TRAVELER_START_GROUP and opening_challenge_variant(current["game"], progress) == SAMI_TRAVELER:
                tickets = (SAMI_TRAVELER_TICKET, SAMI_TRAVELER_TICKET)
            else:
                professions = STARTING_PROFESSIONS.get(key)
                if professions is None:
                    valid = [profession.lower() for _, profession in profession_lst]
                    professions = sample(valid, 2 if key.startswith("recruit_group_m") else 3)
                tickets = tuple(f"{self.theme_id}_recruit_ticket_{profession}" for profession in professions)
            pending_lst[1]["content"]["initRecruit"]["tickets"] = [
                self.add_run_ticket(ticket_id, "initial") for ticket_id in tickets
            ]

        pending_lst.pop(0)
        self.player_data["rlv2"]["current"]["player"]["pending"] = pending_lst

    class NodeType(Enum):
        BATTLE = 1
        ELITE_BATTLE = 2
        BOSS_BATTLE = 4
        SHOP = 8
        DUEL = 262144

    theme_id_node_type_dict = ConstJson(
        {
            "rogue_1": {
                NodeType.BATTLE: 1,
                NodeType.ELITE_BATTLE: 2,
                NodeType.BOSS_BATTLE: 4,
                NodeType.SHOP: 8,
            },
            "rogue_2": {
                NodeType.BATTLE: 1,
                NodeType.ELITE_BATTLE: 2,
                NodeType.BOSS_BATTLE: 4,
                NodeType.SHOP: 4096,
            },
            "rogue_3": {
                NodeType.BATTLE: 1,
                NodeType.ELITE_BATTLE: 2,
                NodeType.BOSS_BATTLE: 4,
                NodeType.SHOP: 4096,
            },
            "rogue_4": {
                NodeType.BATTLE: 1,
                NodeType.ELITE_BATTLE: 2,
                NodeType.BOSS_BATTLE: 4,
                NodeType.SHOP: 4096,
                NodeType.DUEL: 262144,
            },
        }
    )

    def get_node_type_int(self, theme_id, node_type):
        if theme_id not in self.theme_id_node_type_dict:
            theme_id = "rogue_4"

        if node_type not in self.theme_id_node_type_dict[theme_id]:
            return -1

        return self.theme_id_node_type_dict[theme_id][node_type]

    MAX_NODE_POS_X = 10
    MAX_NODE_POS_Y = 4

    def get_zone_idx(self, zone_num_idx):
        return 1000 + zone_num_idx

    def get_node_idx(self, node_pos_x, node_pos_y):
        if not node_pos_x:
            return f"{node_pos_y}"
        return f"{node_pos_x}0{node_pos_y}"

    def create_simple_zone_obj(self, zone_num_idx):
        zone_obj = {
            "id": f"zone_{zone_num_idx + 1}",
            "index": self.get_zone_idx(zone_num_idx),
            "nodes": {},
            "variation": [],
        }

        node_type_int = self.get_node_type_int(self.theme_id, self.NodeType.SHOP)

        first_node_pos_x, first_node_pos_y = 0, 0
        first_node_idx = self.get_node_idx(first_node_pos_x, first_node_pos_y)
        first_node_obj = {
            "index": first_node_idx,
            "pos": {"x": first_node_pos_x, "y": first_node_pos_y},
            "next": [],
            "type": node_type_int,
        }
        zone_obj["nodes"][first_node_idx] = first_node_obj

        node_pos_x, node_pos_y = 1, 0
        node_idx = self.get_node_idx(node_pos_x, node_pos_y)
        node_obj = {
            "index": node_idx,
            "pos": {"x": node_pos_x, "y": node_pos_y},
            "next": [],
            "type": node_type_int,
        }
        zone_obj["nodes"][node_idx] = node_obj

        zone_obj["nodes"][first_node_idx]["next"].append(
            {"x": node_pos_x, "y": node_pos_y}
        )

        return zone_obj

    def add_zone_obj_last_node(self, zone_obj, last_node_pos_x):
        node_type_int = self.get_node_type_int(self.theme_id, self.NodeType.SHOP)

        last_node_pos_y = 0
        last_node_idx = self.get_node_idx(last_node_pos_x, last_node_pos_y)
        last_node_obj = {
            "index": last_node_idx,
            "pos": {"x": last_node_pos_x, "y": last_node_pos_y},
            "next": [],
            "type": node_type_int,
            "zone_end": true,
        }
        zone_obj["nodes"][last_node_idx] = last_node_obj

        first_node_pos_x, first_node_pos_y = 0, 0
        first_node_idx = self.get_node_idx(first_node_pos_x, first_node_pos_y)
        zone_obj["nodes"][first_node_idx]["next"].append(
            {"x": last_node_pos_x, "y": last_node_pos_y}
        )

    def create_simple_map(self):
        zone_dict = {}

        first_node_pos_x, first_node_pos_y = 0, 0
        first_node_idx = self.get_node_idx(first_node_pos_x, first_node_pos_y)

        zone_num_idx = 0
        zone_idx = self.get_zone_idx(zone_num_idx)
        zone_obj = self.create_simple_zone_obj(zone_num_idx)

        node_pos_x, node_pos_y = 1, 1

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        for stage_id, stage_obj in roguelike_topic_table["details"][self.theme_id][
            "stages"
        ]:
            if node_pos_y >= self.MAX_NODE_POS_Y:
                node_pos_y = 0
                node_pos_x += 1
            if node_pos_x >= self.MAX_NODE_POS_X - 1:
                self.add_zone_obj_last_node(zone_obj, node_pos_x)
                zone_dict[str(zone_idx)] = zone_obj

                zone_num_idx += 1
                zone_idx = self.get_zone_idx(zone_num_idx)
                zone_obj = self.create_simple_zone_obj(zone_num_idx)

                node_pos_x, node_pos_y = 1, 1

            node_type = self.NodeType.BATTLE
            if stage_obj["isElite"]:
                node_type = self.NodeType.ELITE_BATTLE
            if stage_obj["isBoss"]:
                node_type = self.NodeType.BOSS_BATTLE
            if "_duel_" in stage_id:
                node_type = self.NodeType.DUEL

            node_type_int = self.get_node_type_int(self.theme_id, node_type)

            node_idx = self.get_node_idx(node_pos_x, node_pos_y)
            node_obj = {
                "index": node_idx,
                "pos": {"x": node_pos_x, "y": node_pos_y},
                "next": [],
                "type": node_type_int,
                "stage": stage_id,
            }
            zone_obj["nodes"][node_idx] = node_obj

            zone_obj["nodes"][first_node_idx]["next"].append(
                {"x": node_pos_x, "y": node_pos_y}
            )

            node_pos_y += 1

        self.add_zone_obj_last_node(zone_obj, node_pos_x + 1)
        zone_dict[str(zone_idx)] = zone_obj

        return zone_dict

    def procedural_seed(self):
        if self.player_data.is_opening:
            return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get("map_seed")

    def active_theme_route(self):
        if self.procedural_seed() is not None:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            if THEME_ROUTE in progress:
                return THEME_ROUTE_HANDLERS.get(self.theme_id)

    def add_procedural_floor(self, floor, seed):
        index = self.get_zone_idx(floor - 1)
        current = self.player_data["rlv2"]["current"]
        types = {
            name: self.get_node_type_int(self.theme_id, kind)
            for name, kind in (
                ("shop", self.NodeType.SHOP), ("battle", self.NodeType.BATTLE),
                ("elite", self.NodeType.ELITE_BATTLE), ("boss", self.NodeType.BOSS_BATTLE),
            )
        }
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        finale = self.phantom_finale(current) if PHANTOM_FINALE in progress else None
        floor_route = theme_floor_route(current, progress, floor, finale)
        zone = build_opening_floor(
            self.theme_id, index, floor, seed, self.get_node_idx, types,
            finale=finale, doll_scene=progress.get(PHANTOM_FINALE, False),
            route=floor_route,
        )
        if floor_route and "zoneId" in floor_route:
            zone["id"] = floor_route["zoneId"]
        if route := self.active_theme_route():
            route.shape_floor(zone, floor, self.get_node_idx, types["boss"], progress[THEME_ROUTE])
        if current["game"]["mode"] == "CHALLENGE":
            types["empty"] = GRID_EMPTY
            apply_investigation_floor(
                self.theme_id, current["game"], zone, floor, seed, self.get_node_idx, types, progress=progress,
            )
        zone = self.prepare_procedural_floor(zone, floor, types)
        current["map"]["zones"][str(index)] = zone
        if self.theme_id == "rogue_6" and "gridZone" in current["module"]:
            grid = current["module"]["gridZone"]
            grid["zones"][zone["id"]] = opening_grid_floor(zone["nodes"])
            if BLACKFLOW_RULES in progress:
                if floor == BLACKFLOW_ENDING_FLOOR and blackflow_ending_destination(progress):
                    grid["stepRemain"] = BLACKFLOW_ENDING_STEPS
                else:
                    grid["stepRemain"] = BLACKFLOW_STEPS[floor]
                grid["needConfirmStepZero"] = false

    def prepare_procedural_floor(self, zone, floor, types):
        return zone

    def rlv2_finishEvent(self):
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and len(current["map"]["zones"]):
            return False
        if (
            self.player_data.is_opening and current["game"]["mode"] == MONTH_TEAM
            and not self.finish_opening_month_team_setup(current)
        ):
            return False
        if self.player_data.is_opening and current["game"]["mode"] == "CHALLENGE":
            pending = current["player"]["pending"]
            if len(pending) and pending[0]["type"] in ("GAME_INIT_RELIC", "GAME_INIT_RECRUIT_SET"):
                self.response.update(result=1, error="Finish the investigation setup first")
                return False
        if seed := self.procedural_seed():
            if self.theme_id in ("rogue_1", "rogue_2"):
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                record = self.player_data["rlv2"]["outer"][self.theme_id]["record"].copy()
                if self.theme_id == "rogue_1":
                    normal = record.get("endingCnt", {}).get("NORMAL", {})
                    progress[PHANTOM_FINALE] = (
                        opening_challenge_variant(current["game"]) != PHANTOM_ENCOUNTERS
                        and normal.get("ro_ending_1", 0) > 0
                    )
                initialize_theme_route(self.theme_id, current, record, progress)
            self.add_procedural_floor(1, seed)
        else:
            current["map"]["zones"] = self.create_simple_map()

        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        current["player"]["cursor"]["zone"] = self.get_zone_idx(0)
        if self.player_data.is_opening:
            record_opening_roguelike_fact(self.player_data, "floor_enter", floor=1)
        return True

    def phantom_finale(self, current):
        if current["player"]["toEnding"] == "ro_ending_2":
            item_id = opening_roguelike_theme(self.theme_id)["choices"][DOLL_CHOICE][
                "displayData"
            ]["itemId"]
            if any(item["id"] == item_id for _, item in current["inventory"]["relic"]):
                return PHANTOM_DOLL_STAGE
        return PHANTOM_DEFAULT_STAGE

    def finish_opening_month_team_setup(self, current):
        if len(current["map"]["zones"]):
            return False
        pending = current["player"]["pending"].copy()
        if not pending or pending[0]["type"] == "GAME_INIT_RECRUIT":
            return True
        head = pending[0]
        if head["type"] == "GAME_INIT_TEAM":
            install_opening_month_team_chars(
                current, player_data_template["troop"]["chars"],
                head["content"]["initTeam"]["chars"], self.degrade_char_obj_if_necessary,
            )
        elif head["type"] == "GAME_INIT_MODE_RELIC":
            for item_id in head["content"]["initModeRelic"]["items"]:
                self.add_run_relic(item_id)
        else:
            return False
        current["player"]["pending"] = pending[1:]
        return False

    def get_good_lst(self):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            theme = opening_roguelike_theme(self.theme_id)
            relics = available_run_relics(theme, current["inventory"])
            characters = const_json_loader[CHARACTER_TABLE]
            recruited = {char["charId"] for _, char in current["troop"]["chars"]}
            available_professions = {
                characters[char["charId"]]["profession"].lower()
                for _, char in self.player_data["troop"]["chars"] if char["charId"] not in recruited
            }
            tickets = [
                (f"{self.theme_id}_recruit_ticket_{profession}", 3)
                for profession in sorted(available_professions)
            ]
            relic_price = {"NORMAL": 4, "RARE": 6, "SUPER_RARE": 8}
            offers = sample(tickets, min(3, len(tickets))) + [
                (item_id, relic_price[rarity])
                for item_id, rarity in sample(relics, min(4, len(relics)))
            ]
            wheel_sold = False
            if self.theme_id == "rogue_6":
                progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
                floor = current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1
                rules = progress.get(BLACKFLOW_RULES, {})
                if rules.get("betaUnlocked") and floor <= 3 and not has_blackflow_beta(
                    current["inventory"]
                ):
                    offers.append((BLACKFLOW_BETA, 1))
                cursor = current["player"]["cursor"]["position"]
                spare_wheel = (
                    floor == 3 and sun_route.BLACKFLOW_SUN in progress
                    and has_route_relic(current, sun_route.PRAYER_RELIC)
                    and not has_route_relic(current, sun_route.PACT_RELIC)
                )
                if (
                    blackflow_scrap_progress(self.player_data) is not None and (floor == 1 or spare_wheel)
                    and cursor is not None and cursor.copy() == {"x": 2, "y": 0}
                ):
                    offers.append((BLACKFLOW_WHEEL, BLACKFLOW_WHEEL_PRICE))
                    node_id = self.get_node_idx(cursor["x"], cursor["y"])
                    wheel_sold = any(
                        fact["kind"] == "shop_purchase" and fact["itemId"] == BLACKFLOW_WHEEL
                        and fact["floor"] == floor and fact["nodeId"] == node_id
                        for fact in progress.get("facts", ())
                    )
            goods = [
                {
                    "index": str(index), "itemId": item_id, "count": 1,
                    "priceId": theme["gameConst"]["goldItemId"], "priceCount": price,
                    "origCost": price, "displayPriceChg": false, "_retainDiscount": 1,
                }
                for index, (item_id, price) in enumerate(offers)
            ]
            if wheel_sold:
                goods[-1].update(count=0, _sold=true)
            return goods
        good_lst = []
        good_idx = 0

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        gold_id = roguelike_topic_table["details"][self.theme_id]["gameConst"][
            "goldItemId"
        ]

        for i, profession in profession_lst:
            profession = profession.lower()

            item_id_lst = [
                f"{self.theme_id}_recruit_ticket_{profession}",
                f"{self.theme_id}_recruit_ticket_{profession}_sp",
            ]

            for item_id in item_id_lst:
                good_lst.append(
                    {
                        "index": str(good_idx),
                        "itemId": item_id,
                        "count": 1,
                        "priceId": gold_id,
                        "priceCount": 0,
                        "origCost": 0,
                        "displayPriceChg": false,
                        "_retainDiscount": 1,
                    }
                )

                good_idx += 1

        for item_id, item_obj in roguelike_topic_table["details"][self.theme_id][
            "items"
        ]:
            item_type = item_obj["type"]
            if item_type != "RELIC" and item_type != "ACTIVE_TOOL":
                continue

            good_lst.append(
                {
                    "index": str(good_idx),
                    "itemId": item_id,
                    "count": 1,
                    "priceId": gold_id,
                    "priceCount": 0,
                    "origCost": 0,
                    "displayPriceChg": false,
                    "_retainDiscount": 1,
                }
            )

            good_idx += 1

        return good_lst

    def get_current_node(self):
        cursor_obj = self.player_data["rlv2"]["current"]["player"]["cursor"]

        node_pos_x = cursor_obj["position"]["x"]
        node_pos_y = cursor_obj["position"]["y"]

        node_idx = self.get_node_idx(node_pos_x, node_pos_y)

        zone_idx = cursor_obj["zone"]

        return self.player_data["rlv2"]["current"]["map"]["zones"][str(zone_idx)][
            "nodes"
        ][node_idx]

    def record_node_fact(self, kind, **values):
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        position = cursor["position"]
        node_id = self.get_node_idx(position["x"], position["y"]) if position is not None else "0"
        record_opening_roguelike_fact(
            self.player_data, kind, floor=self.logical_floor(cursor["zone"]),
            nodeId=node_id, **values,
        )

    def logical_floor(self, zone_index):
        return zone_index - self.get_zone_idx(0) + 1

    def node_type_name(self, node):
        if node["type"] == GRID_EMPTY:
            return "EMPTY"
        if node["type"] == INCIDENT:
            return "INCIDENT"
        if node["type"] == REST:
            return "REST"
        if node["type"] == SACRIFICE:
            return "SACRIFICE"
        if self.active_theme_route() is not None:
            special = {STORY: "STORY", sarkaz_route.ALCHEMY: "ALCHEMY"}
            if node["type"] in special:
                return special[node["type"]]
        for kind, name in (
            (self.NodeType.BATTLE, "BATTLE_NORMAL"),
            (self.NodeType.ELITE_BATTLE, "BATTLE_ELITE"),
            (self.NodeType.BOSS_BATTLE, "BATTLE_BOSS"),
            (self.NodeType.DUEL, "DUEL"),
            (self.NodeType.SHOP, "SHOP"),
        ):
            if node["type"] == self.get_node_type_int(self.theme_id, kind):
                return name
        return "UNKNOWN"

    def movement_error(self):
        self.response.update(result=1, error="Integrated Strategies node is not reachable")
        return False

    def movement_response(self, *, deleted=None):
        if self.replay_delta is not None or self.response.get("result") == 1:
            # An explicit response bypasses the decorator's save.
            return JSONResponse({
                **self.response,
                "playerDataDelta": {"modified": self.replay_delta or {}, "deleted": deleted or {}},
            })
        return self.response

    def replay_player_pending(self, player, position):
        self.replay_delta = {"rlv2": {"current": {"player": {
            "cursor": {"zone": player["cursor"]["zone"], "position": position},
            "state": player["state"],
            "pending": player["pending"].copy(),
        }}}}

    def node_requires_battle(self, node):
        return "stage" in node

    def can_move(self, position, stage_id=None):
        if self.procedural_seed() is None:
            return True
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        if player["state"] != "WAIT_MOVE" or position is None:
            return self.movement_error()
        zones = current["map"]["zones"]
        zone_id = str(cursor["zone"])
        if zone_id not in zones:
            return self.movement_error()
        nodes = zones[zone_id]["nodes"]
        target = self.get_node_idx(position["x"], position["y"])
        if target not in nodes:
            return self.movement_error()
        node = nodes[target]
        if stage_id is not None and (not self.node_requires_battle(node) or node["stage"] != stage_id):
            return self.movement_error()
        source = cursor["position"].copy() if cursor["position"] is not None else {"x": 0, "y": 0}
        if self.player_data.extra_save.save_obj[RUN_PROGRESS].get("awaiting_battle"):
            return position == source or self.movement_error()
        if position == source:
            return cursor["position"] is None or self.movement_error()
        if self.grid_path:
            return True
        origin = self.get_node_idx(source["x"], source["y"])
        return position in nodes[origin]["next"].copy() or self.movement_error()

    def move_cursor(self, position):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        source = cursor["position"]
        moved = source is None or source.copy() != position
        if self.procedural_seed() is not None:
            if not moved:
                return False
            trace = player["trace"].copy()
            trace.append({"zone": cursor["zone"], "position": position})
            player["trace"] = trace
            if self.theme_id == "rogue_6" and self.grid_path:
                zone = current["map"]["zones"][str(cursor["zone"])]
                grid_nodes = current["module"]["gridZone"]["zones"][zone["id"]]["nodes"]
                for node_id in self.grid_path[:-1]:
                    if zone["nodes"][node_id]["type"] == GRID_EMPTY:
                        grid_nodes[node_id]["state"] = 2
        cursor["position"] = position
        if self.player_data.is_opening and moved:
            node_type = self.node_type_name(self.get_current_node())
            self.record_node_fact("node_enter", nodeType=node_type)
            if current["game"]["mode"] == "CHALLENGE":
                theme = opening_roguelike_theme(self.theme_id)
                for item_id, count, source in opening_challenge_node_rewards(theme, current, node_type):
                    resource = theme["items"][item_id]["type"]
                    if resource == "FRAGMENT":
                        sarkaz_route.add_fragment(current, item_id, int(faketime()))
                    else:
                        apply_run_resource(player["property"], resource, count)
                    record_opening_roguelike_fact(
                        self.player_data, "item_gain", itemId=item_id, count=count, source=source,
                    )
        return True

    def move_to_shop(self):
        good_lst = self.get_good_lst()
        bank = (
            opening_roguelike_shop_bank(self.player_data, self.theme_id)
            if self.player_data.is_opening else
            {"open": true, "canPut": true, "canWithdraw": true, "withdraw": 0, "cost": 1}
        )

        self.player_data["rlv2"]["current"]["player"]["state"] = "PENDING"
        self.player_data["rlv2"]["current"]["player"]["pending"] = [
            {
                "index": "e_3",
                "type": "SHOP",
                "content": {
                    "shop": {
                        "bank": bank,
                        "id": "zone_1_shop",
                        "goods": good_lst,
                        "_done": false,
                    }
                },
            }
        ]

    def get_theme_num_id(self):
        return int(self.theme_id.rpartition("_")[-1])

    def move_to_duel(self):
        theme_num_id = self.get_theme_num_id()

        self.player_data["rlv2"]["current"]["player"]["state"] = "PENDING"
        self.player_data["rlv2"]["current"]["player"]["pending"] = [
            {
                "index": "e_7",
                "type": "SCENE",
                "content": {
                    "scene": {
                        "id": f"scene_ro{theme_num_id}_sala1_enter",
                        "choices": {
                            f"choice_ro{theme_num_id}_sala1_1": 1,
                        },
                        "choiceAdditional": {
                            f"choice_ro{theme_num_id}_sala1_1": {
                                "rewards": [],
                                "costs": [],
                            },
                        },
                    }
                },
            }
        ]

    def rlv2_moveTo(self):
        cursor_pos = self.request_json["to"]
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            player = current["player"]
            position = player["cursor"]["position"]
            if position is not None and position.copy() == cursor_pos and any(
                event["type"] in ("SCENE", "SHOP", "BATTLE_SHOP", "ALCHEMY", "ALCHEMY_REWARD")
                for event in player["pending"].copy()
            ):
                self.replay_player_pending(player, cursor_pos)
                return
        if not self.can_move(cursor_pos):
            return
        if not self.move_cursor(cursor_pos):
            self.replay_delta = {}
            return

        node = self.get_current_node()
        node_type_int = node["type"]
        if node_type_int == self.get_node_type_int(self.theme_id, self.NodeType.SHOP):
            self.move_to_shop()
        elif (
            "realContent" in node and "scene" in node["realContent"]
            and self.is_opening_scene(node["realContent"]["scene"])
        ):
            self.show_opening_scene(node["realContent"]["scene"])
        elif self.active_theme_route() is sarkaz_route and node_type_int == sarkaz_route.ALCHEMY:
            current["player"]["state"] = "PENDING"
            current["player"]["pending"] = [sarkaz_route.alchemy_pending(current)]
        elif node_type_int == self.get_node_type_int(self.theme_id, self.NodeType.DUEL):
            self.move_to_duel()
        elif self.procedural_seed() is not None:
            if self.node_requires_battle(node):
                self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
            elif node_type_int == GRID_EMPTY:
                self.leave_node()

    def rlv2_selectChoice(self):
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening:
            pending = opening_roguelike_pending(current, "SCENE")
            if pending is not None:
                scene = pending["content"]["scene"]
                progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
                if opening_challenge_variant(current["game"], progress) in (SAMI_MERCHANT, SAMI_TRAVELER):
                    node = self.get_current_node()
                    choice = self.request_json.get("choice")
                    if (
                        node["type"] != REST or "realContent" not in node
                        or node["realContent"]["scene"] != scene["id"]
                        or choice not in scene["choices"] or not scene["choices"][choice]
                    ):
                        self.unavailable_theme_action()
                        return
                if self.is_opening_scene(scene["id"]):
                    self.select_opening_scene(scene["id"])
                    return
            elif self.procedural_seed() is not None:
                return

        self.player_data["rlv2"]["current"]["player"]["pending"] = [
            {
                "index": "e_8",
                "type": "BATTLE",
                "content": {
                    "battle": {
                        "state": 0,
                    },
                },
            }
        ]

    def current_mizuki_ascension(self, current):
        if self.theme_id == "rogue_2":
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            return mizuki_ascension_state(current, progress)

    def is_opening_scene(self, scene_id):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
            if investigation_scene_choices(current["game"], scene_id, progress=progress) is not None:
                return True
            if scene_id in WATER_ASCENSION_SCENES and self.current_mizuki_ascension(current):
                return True
        if route := self.active_theme_route():
            return scene_id in route.SCENES
        return (
            self.player_data.is_opening and self.theme_id in ("rogue_1", "rogue_2")
            and scene_id in SCENE_CHOICES
        )

    def opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        theme = opening_roguelike_theme(self.theme_id)
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
        counts = investigation_scene_choices(current["game"], scene_id, progress=progress)
        if counts is not None:
            return investigation_scene(theme, scene_id, counts)
        if route := self.active_theme_route():
            return route.scene(current, scene_id)
        population = current["player"]["property"]["population"]
        module = current["module"]
        lamp = module["san"]["sanity"] if "san" in module else 0
        if scene_id in WATER_ASCENSION_SCENES:
            return build_mizuki_ascension_scene(scene_id, lamp, self.current_mizuki_ascension(current))
        pending = build_opening_scene(theme, scene_id, population["max"] - population["cost"], lamp)
        if scene_id == WATER_RESEARCH_SCENE and (ascension := self.current_mizuki_ascension(current)):
            extra = build_mizuki_ascension_scene(scene_id, lamp, ascension)["content"]["scene"]
            scene = pending["content"]["scene"]
            scene["choices"].update(extra["choices"])
            scene["choiceAdditional"].update(extra["choiceAdditional"])
        return pending

    def show_opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [self.opening_scene(scene_id)]

    def select_opening_scene(self, scene_id):
        choice_id = self.request_json.get("choice")
        current = self.player_data["rlv2"]["current"]
        scene = self.opening_scene(scene_id)["content"]["scene"]
        _, _, ascension_phase = mizuki_ascension_effect(choice_id)
        allowed = scene["choices"].get(choice_id)
        if allowed and ascension_phase:
            pending_choices = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
            allowed = choice_id in pending_choices and pending_choices[choice_id]
        if not allowed:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        player = current["player"]
        prop = player["property"]
        theme = opening_roguelike_theme(self.theme_id)
        choice = theme["choices"][choice_id]
        additional = scene["choiceAdditional"][choice_id]
        route = self.active_theme_route()
        for item in additional["costs"]:
            if route is sami_route and item["type"] == "CHAOS":
                sami_route.add_collapse(current, item["count"])
                self.record_node_fact("chaos_gain", count=item["count"])
            elif item["type"] == "SAN_POINT":
                change_water_lamp(current, -item["count"])
            else:
                apply_run_resource(prop, item["type"], -item["count"])
        for item in additional["rewards"]:
            if item["type"] == "RELIC":
                self.add_run_relic(item["id"])
                if item["id"] == HEART:
                    change_water_lamp(current, -50)
                if item["id"] in (HEART, MEMORIES):
                    apply_water_mutation(current, water_mutation(current, 1))
                if item["id"] == BISHOP:
                    self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).pop(MIZUKI_ASCENSION, None)
            elif item["type"] == "SAN_POINT":
                item["count"] = change_water_lamp(current, item["count"])
            elif route is sami_route and item["type"] == "TOTEM":
                item["instId"] = sami_route.add_sigil(current, item["id"], int(faketime()))
            elif route is sarkaz_route and item["type"] == "FRAGMENT":
                item["instId"] = sarkaz_route.add_fragment(current, item["id"], int(faketime()))
            else:
                apply_run_resource(prop, item["type"], item["count"])
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        if ascension_phase:
            self.player_data.extra_save.save_obj[RUN_PROGRESS][MIZUKI_ASCENSION]["phase"] = ascension_phase
            if ascension_phase == "ascended":
                player["toEnding"] = "ro2_ending_4"
                player["chgEnding"] = true
        if choice_id == DOLL_CHOICE:
            player["toEnding"] = "ro_ending_2"
            player["chgEnding"] = true
        elif route is not None and choice_id == route.ALT_CHOICE:
            story = self.get_current_node()
            pos = story["next"][0]
            zone = current["map"]["zones"][str(player["cursor"]["zone"])]
            zone["nodes"][self.get_node_idx(pos["x"], pos["y"])]["stage"] = route.ALTERNATE_STAGE
            player["toEnding"] = route.ALTERNATE_ENDING
            player["chgEnding"] = true
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = additional["rewards"]
        if choice["nextSceneId"] is not None:
            self.show_opening_scene(choice["nextSceneId"])
            return

        self.finish_opening_scene()

    def finish_opening_scene(self):
        player = self.player_data["rlv2"]["current"]["player"]
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        record_opening_roguelike_visit(self.player_data)
        self.leave_node()

    def queue_water_dice(self, current):
        result, can_reroll = water_dice_result(current, opening_roguelike_theme(self.theme_id))
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        available = (
            can_reroll and progress.get(WATER_REROLL_AVAILABLE, False)
            and current["module"]["dice"]["count"] > 0
        )
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [{
            "index": "e_10", "type": "DICE",
            "content": {"dice": {"result": result, "rerollCount": int(available)}},
        }]

    def rlv2_diceChoice(self):
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "DICE")
        if pending is None:
            return
        dice = pending["content"]["dice"]
        action = self.request_json.get("choice")
        if action == "REROLL":
            stash = current["module"]["dice"]
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            if not dice["rerollCount"] or not stash["count"] or not progress.get(WATER_REROLL_AVAILABLE):
                self.response.update(result=1, error="Unavailable Integrated Strategies reroll")
                return
            stash["count"] -= 1
            progress[WATER_REROLL_AVAILABLE] = False
            self.queue_water_dice(current)
            return

        if action != "LEAVE":
            self.response.update(result=1, error="Unknown Integrated Strategies dice action")
            return

        result = dice["result"]
        if "mutation" in result:
            apply_water_mutation(current, result["mutation"])
        if "virtue" in result:
            buffs = current["buff"]["squadBuff"]
            current["buff"]["squadBuff"] = [
                *buffs.copy(), *({"buffId": buff_id} for _, buff_id in result["virtue"]),
            ]
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        cursor = current["player"]["cursor"]
        record_opening_roguelike_fact(
            self.player_data, "dice_resolve", floor=cursor["zone"] - self.get_zone_idx(0) + 1,
            roll=result["diceRoll"], groupId=result["diceRuleGroupId"], eventId=result["diceEventId"],
        )

    def rlv2_useTotem(self):
        if self.active_theme_route() is not sami_route:
            return self.unavailable_theme_action()
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        indices = self.request_json.get("totemIndex", [])
        targets = self.request_json.get("nodeIndex", [])
        if (
            player["state"] != "WAIT_MOVE" or cursor["position"] is None
            or progress.get("awaiting_battle") or len(targets) != 1
        ):
            return self.unavailable_theme_action()
        found = sami_route.pair(current, indices)
        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        target_id = targets[0]
        if found is None or target_id not in nodes:
            return self.unavailable_theme_action()
        source = self.get_current_node()
        target = nodes[target_id]
        node_type = self.node_type_name(target)
        if node_type == "SHOP":
            node_type = "BATTLE_SHOP"
        if (
            "zone_end" in target or "realContent" in target
            or not sami_route.valid_target(source, target, node_type)
        ):
            return self.unavailable_theme_action()
        pieces, selected = found
        for piece in selected:
            piece["used"] = True
        current["module"]["totem"]["totemPiece"] = pieces
        put_scene(target, STORY, sami_route.PREMONITION)
        self.record_node_fact("totem_use", totemIds=list(sami_route.SIGILS), targetNodeId=target_id)
        self.response["nodeIndex"] = targets

    def unavailable_theme_action(self):
        self.response.update(result=1, error="Unavailable Integrated Strategies theme action")

    def rlv2_alchemy(self):
        current = self.player_data["rlv2"]["current"]
        if self.active_theme_route() is not sarkaz_route or opening_roguelike_pending(current, "ALCHEMY") is None:
            return self.unavailable_theme_action()
        if self.request_json.get("leave"):
            self.finish_opening_scene()
            return
        indices = self.request_json.get("fragmentIndex", [])
        selected = sarkaz_route.ingredients(current, indices)
        if selected is None:
            return self.unavailable_theme_action()
        fragment = current["module"]["fragment"]
        for piece in selected:
            piece["used"] = True
            fragment["totalWeight"] -= piece["weight"]
        current["player"]["pending"] = [
            sarkaz_route.alchemy_reward(), sarkaz_route.alchemy_pending(current),
        ]
        self.record_node_fact("alchemy", fragmentIds=[piece["id"] for piece in selected])

    def rlv2_alchemyReward(self):
        current = self.player_data["rlv2"]["current"]
        if (
            self.active_theme_route() is not sarkaz_route
            or opening_roguelike_pending(current, "ALCHEMY_REWARD") is None
            or self.request_json.get("index") != 0
        ):
            return self.unavailable_theme_action()
        recipe = sarkaz_route.formula()
        self.add_run_relic(recipe["rewardId"])
        current["player"]["pending"] = [sarkaz_route.alchemy_pending(current)]
        record_opening_roguelike_fact(
            self.player_data, "item_gain", itemId=recipe["rewardId"], count=recipe["rewardCount"],
            source="alchemy",
        )

    def leave_node(self, *, advance_floor=False):
        if seed := self.procedural_seed():
            current = self.player_data["rlv2"]["current"]
            cursor = current["player"]["cursor"]
            node = self.get_current_node()
            if self.theme_id == "rogue_6":
                zone = current["map"]["zones"][str(cursor["zone"])]
                grid = current["module"]["gridZone"]["zones"][zone["id"]]
                grid["nodes"][node["index"]]["state"] = 2
            if advance_floor or "zone_end" in node:
                zone_index = cursor["zone"] + 1
                floor = zone_index - self.get_zone_idx(0) + 1
                self.add_procedural_floor(floor, seed)
                cursor["zone"] = zone_index
                cursor["position"] = null
                record_opening_roguelike_fact(self.player_data, "floor_enter", floor=floor)
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                if (
                    self.theme_id == "rogue_2"
                    and (opening_challenge_variant(current["game"]) == WATER_PERCEPTION
                         or (progress.get(THEME_ROUTES) and has_route_relic(current, BISHOP)))
                ):
                    self.queue_water_dice(current)
            return

        zone_idx = self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"]
        cursor_pos = self.player_data["rlv2"]["current"]["player"]["cursor"][
            "position"
        ].copy()

        node_pos_x, node_pos_y = cursor_pos["x"], cursor_pos["y"]
        node_idx = self.get_node_idx(node_pos_x, node_pos_y)

        if (
            "zone_end"
            in self.player_data["rlv2"]["current"]["map"]["zones"][str(zone_idx)][
                "nodes"
            ][node_idx]
        ):
            zone_idx += 1
            if str(zone_idx) not in self.player_data["rlv2"]["current"]["map"]["zones"]:
                zone_idx = self.get_zone_idx(0)
            self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"] = zone_idx
            self.player_data["rlv2"]["current"]["player"]["cursor"]["position"] = null
            if self.player_data.is_opening:
                record_opening_roguelike_fact(
                    self.player_data, "floor_enter", floor=zone_idx - self.get_zone_idx(0) + 1,
                )
        else:
            self.player_data["rlv2"]["current"]["player"]["cursor"]["position"] = {
                "x": 0,
                "y": 0,
            }

    def get_next_relic_id(self):
        relic_idx = 0
        while True:
            relic_id = f"r_{relic_idx}"
            if (
                relic_id
                not in self.player_data["rlv2"]["current"]["inventory"]["relic"]
            ):
                break
            relic_idx += 1
        return relic_id

    def get_next_ticket_id(self):
        ticket_idx = 1
        while True:
            ticket_id = f"t_{ticket_idx}"
            if (
                ticket_id
                not in self.player_data["rlv2"]["current"]["inventory"]["recruit"]
            ):
                break
            ticket_idx += 1
        return ticket_id

    def add_run_relic(self, item_id):
        current = self.player_data["rlv2"]["current"]
        slot = self.get_next_relic_id() if self.player_data.is_opening else "r_0"
        current["inventory"]["relic"][slot] = {
            "index": slot, "id": item_id, "count": 1,
            "ts": int(faketime()) if self.player_data.is_opening else 1700000000,
        }
        if self.player_data.is_opening:
            apply_immediate_relic(
                opening_roguelike_theme(self.theme_id), current["player"]["property"], item_id
            )
        return slot

    def add_run_ticket(self, item_id, source):
        ticket = self.get_next_ticket_id()
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket] = {
            "index": ticket, "id": item_id, "state": 0, "list": [],
            "result": null, "ts": int(faketime()), "from": source,
            "mustExtra": 0, "needAssist": false,
        }
        return ticket

    def rlv2_activeRecruitTicket(self):
        ticket_id = str(self.request_json["id"])
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        pending = player["pending"].copy()
        tickets = current["inventory"]["recruit"]
        if (
            not pending or pending[0]["type"] not in ("GAME_INIT_RECRUIT", "SHOP", "BATTLE_SHOP", "BATTLE_REWARD")
            or ticket_id not in tickets or tickets[ticket_id]["state"] != 0
        ):
            return
        player["pending"] = [self.open_run_ticket(ticket_id), *pending]

    def open_run_ticket(self, ticket_id):
        current = self.player_data["rlv2"]["current"]
        ticket = current["inventory"]["recruit"][ticket_id]
        ticket["list"] = self.get_ticket_char_obj_lst(ticket["id"])
        ticket["state"] = 1
        return {
            "index": f"recruit_{ticket_id}", "type": "RECRUIT",
            "content": {"recruit": {"ticket": ticket_id}},
        }

    def get_ticket_info(self, ticket_item_id):
        sp_suffix = "_sp"
        if ticket_item_id.endswith(sp_suffix):
            upgrade_limited = False
            ticket_item_id = ticket_item_id[: -len(sp_suffix)]
        else:
            upgrade_limited = True
        profession = ticket_item_id.rpartition("_")[-1].upper()
        return profession, upgrade_limited

    def get_degraded_char_max_level(self, char_id):
        character_table = const_json_loader[CHARACTER_TABLE]

        char_rarity = character_table[char_id]["rarity"]

        if char_rarity == "TIER_6":
            return 80

        if char_rarity == "TIER_5":
            return 70

        return 60

    def degrade_char_obj_if_necessary(self, char_obj):
        if char_obj["evolvePhase"] < 2:
            return

        char_obj["evolvePhase"] = 1

        char_id = char_obj["charId"]
        degraded_char_max_level = self.get_degraded_char_max_level(char_id)
        char_obj["level"] = degraded_char_max_level

        if "tmpl" in char_obj:
            for tmpl_id in char_obj["tmpl"]:
                tmpl_obj = char_obj["tmpl"][tmpl_id]
                if tmpl_obj["defaultSkillIndex"] == 2:
                    tmpl_obj["defaultSkillIndex"] = 1
                if len(tmpl_obj["skills"]) == 3:
                    tmpl_obj["skills"][2]["unlock"] = 0
                for skill_obj in tmpl_obj["skills"]:
                    skill_obj["specializeLevel"] = 0
        else:
            if char_obj["defaultSkillIndex"] == 2:
                char_obj["defaultSkillIndex"] = 1
            if len(char_obj["skills"]) == 3:
                char_obj["skills"][2]["unlock"] = 0
            for skill_obj in char_obj["skills"]:
                skill_obj["specializeLevel"] = 0

    def get_ticket_char_obj_lst(self, ticket_item_id):
        profession, upgrade_limited = self.get_ticket_info(ticket_item_id)
        ticket_char_obj_lst = []

        char_idx = 0
        recruited = set()
        if self.player_data.is_opening:
            recruited = {
                char["charId"]
                for _, char in self.player_data["rlv2"]["current"]["troop"]["chars"]
            }
        characters = const_json_loader[CHARACTER_TABLE]
        professions = (profession,)
        if self.player_data.is_opening and ticket_item_id == SAMI_TRAVELER_TICKET:
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS)
            if opening_challenge_variant(current["game"], progress) != SAMI_TRAVELER:
                return []
            ticket = opening_roguelike_theme(self.theme_id)["recruitTickets"][ticket_item_id]
            professions = ticket["professionList"].copy()
        candidates = (
            char_id for category in professions
            for _, char_id in profession_char_id_lst_dict[category]
        )
        for char_id in candidates:
            char_num_id = get_char_num_id(char_id)
            if (
                self.player_data.is_opening
                and (str(char_num_id) not in self.player_data["troop"]["chars"] or char_id in recruited)
            ):
                continue
            char_obj = self.player_data["troop"]["chars"][str(char_num_id)].copy()

            if upgrade_limited:
                self.degrade_char_obj_if_necessary(char_obj)

            char_obj.update(
                {
                    "type": "NORMAL",
                    "upgradeLimited": upgrade_limited,
                    "upgradePhase": int(not upgrade_limited),
                    "isUpgrade": false,
                    "isCure": false,
                    "population": 0,
                    "charBuff": [],
                    "troopInstId": "0",
                }
            )
            if self.player_data.is_opening:
                rarity = characters[char_id]["rarity"]
                char_obj["population"] = RECRUIT_COST[int(rarity.rpartition("_")[-1]) - 1]

            if "tmpl" in char_obj:
                for tmpl_id in char_obj["tmpl"]:
                    dup_char_obj = deepcopy(char_obj)
                    dup_char_obj["currentTmpl"] = tmpl_id

                    dup_char_obj["instId"] = str(char_idx)
                    ticket_char_obj_lst.append(dup_char_obj)
                    char_idx += 1
            else:
                char_obj["instId"] = str(char_idx)
                ticket_char_obj_lst.append(char_obj)
                char_idx += 1

        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            for character in opening_month_team_promotions(
                current, player_data_template["troop"]["chars"], profession
            ):
                character["instId"] = str(len(ticket_char_obj_lst))
                ticket_char_obj_lst.append(character)

        if self.player_data.is_opening and not ticket_char_obj_lst:
            ticket = opening_roguelike_theme(self.theme_id)["recruitTickets"][ticket_item_id]
            for _, reserve in ticket["extraCharIds"]:
                if reserve in recruited:
                    continue
                inst_id = str(get_char_num_id(reserve))
                char_obj = player_data_template["troop"]["chars"][inst_id].copy()
                char_obj.update(
                    instId=str(len(ticket_char_obj_lst)), type="NORMAL",
                    upgradeLimited=True, upgradePhase=0, isUpgrade=false, isCure=false,
                    population=0, charBuff=[], troopInstId="0",
                )
                ticket_char_obj_lst.append(char_obj)
        return ticket_char_obj_lst

    def rlv2_shopAction(self):
        if self.request_json["leave"]:
            if self.player_data.is_opening:
                current = self.player_data["rlv2"]["current"]
                if opening_roguelike_pending(current, "SHOP") is None:
                    return
                record_opening_roguelike_visit(self.player_data)
            self.player_data["rlv2"]["current"]["player"]["state"] = "WAIT_MOVE"
            self.player_data["rlv2"]["current"]["player"]["pending"] = []

            self.leave_node()
            return

        if self.player_data.is_opening:
            self.buy_opening_goods()
            return

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        for good_idx in self.request_json["buy"]:
            good_idx = int(good_idx)

            good_id = self.player_data["rlv2"]["current"]["player"]["pending"][0][
                "content"
            ]["shop"]["goods"][good_idx]["itemId"]

            good_type = roguelike_topic_table["details"][self.theme_id]["items"][
                good_id
            ]["type"]
            if good_type == "RECRUIT_TICKET":
                ticket_id = self.get_next_ticket_id()

                ticket_char_obj_lst = self.get_ticket_char_obj_lst(good_id)

                self.player_data["rlv2"]["current"]["inventory"]["recruit"][
                    ticket_id
                ] = {
                    "index": ticket_id,
                    "id": good_id,
                    "state": 1,
                    "list": ticket_char_obj_lst,
                    "result": null,
                    "ts": 1700000000,
                    "from": "shop",
                    "mustExtra": 0,
                    "needAssist": false,
                }

                pending_lst = self.player_data["rlv2"]["current"]["player"][
                    "pending"
                ].copy()

                pending_lst.insert(
                    0,
                    {
                        "index": "e_6",
                        "type": "RECRUIT",
                        "content": {"recruit": {"ticket": ticket_id}},
                    },
                )

                self.player_data["rlv2"]["current"]["player"]["pending"] = pending_lst
            elif good_type == "RELIC":
                relic_id = self.get_next_relic_id()
                self.player_data["rlv2"]["current"]["inventory"]["relic"][relic_id] = {
                    "index": relic_id,
                    "id": good_id,
                    "count": 1,
                    "ts": 1700000000,
                }

            elif good_type == "ACTIVE_TOOL":
                self.player_data["rlv2"]["current"]["inventory"]["trap"] = {
                    "index": good_id,
                    "id": good_id,
                    "count": 1,
                    "ts": 1700000000,
                }

    def accept_opening_shop_goods(self, current, goods):
        return True

    def buy_opening_goods(self):
        current = self.player_data["rlv2"]["current"]
        pending = current["player"]["pending"].copy()
        if not pending or pending[0]["type"] not in ("SHOP", "BATTLE_SHOP"):
            return
        shop = pending[0]["content"]["shop"]
        selected = {str(index) for index in self.request_json.get("buy", ())}
        goods = [
            good for good in shop["goods"]
            if good["index"] in selected and good["count"] > 0 and not good.get("_sold")
        ]
        if not goods:
            return
        prop = current["player"]["property"]
        price = sum(good["priceCount"] for good in goods)
        if price > prop["gold"]:
            self.response.update(result=1, error="Not enough Originium Ingots")
            return
        wheel_count = sum(good["itemId"] == BLACKFLOW_WHEEL for good in goods)
        if wheel_count:
            progress = blackflow_scrap_progress(self.player_data)
            if progress is None or "scrap" not in current["module"]:
                self.response.update(result=1, error="Unavailable Blackflow scrap")
                return
            scrap = current["module"]["scrap"]
            if len(scrap["inventory"]) + wheel_count > scrap["limit"]:
                self.response.update(result=1, error="Blackflow scrap inventory is full")
                return
        if not self.accept_opening_shop_goods(current, goods):
            return
        theme = opening_roguelike_theme(self.theme_id)
        prop["gold"] -= price
        recruit_events = []
        for good in goods:
            item_id = good["itemId"]
            kind = theme["items"][item_id]["type"]
            if kind == "RECRUIT_TICKET":
                ticket = self.add_run_ticket(item_id, "shop")
                recruit_events.append(self.open_run_ticket(ticket))
            elif kind == "RELIC":
                self.add_run_relic(item_id)
            elif kind == "ACTIVE_TOOL":
                current["inventory"]["trap"] = {
                    "index": item_id, "id": item_id, "count": 1, "ts": int(faketime()),
                }
            elif item_id == BLACKFLOW_WHEEL:
                add_blackflow_wheel(scrap, progress)
            good["count"] = 0
            good["_sold"] = true
            self.record_node_fact(
                "shop_purchase", itemId=item_id, count=1, goldCost=good["priceCount"],
            )
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="shop",
            )
        shop["bank"] = opening_roguelike_shop_bank(self.player_data, self.theme_id)
        current["player"]["pending"] = recruit_events + pending

    def get_floor_difficulty(self, mode, mode_grade):
        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        floor_difficulty = 0

        for i, difficulty_obj in roguelike_topic_table["details"][self.theme_id][
            "difficulties"
        ]:
            if (
                difficulty_obj["modeDifficulty"] == mode
                and difficulty_obj["grade"] == mode_grade
            ):
                floor_difficulty = difficulty_obj["bossValue"]
                break

        return floor_difficulty

    def get_stage_floor(self, stage_id):
        rlv2_data = const_json_loader[RLV2_DATA]

        if stage_id in rlv2_data["stage_floor"]:
            stage_floor = rlv2_data["stage_floor"][stage_id]
            return stage_floor

        return 5

    def get_stage_buff_lst(self, floor_difficulty):
        stage_id = self.request_json["stageId"]

        stage_floor = self.get_stage_floor(stage_id)

        stage_buff_lst = []

        floor_difficulty_rate = 1 + 0.01 * floor_difficulty

        stage_buff_lst += [
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_atk_down"},
                    {"key": "atk", "value": floor_difficulty_rate},
                ],
            },
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_max_hp_down"},
                    {"key": "max_hp", "value": floor_difficulty_rate},
                ],
            },
        ]

        for i in range(stage_floor):
            stage_buff_lst += [
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_atk_down"},
                        {"key": "atk", "value": floor_difficulty_rate},
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": floor_difficulty_rate},
                    ],
                },
            ]
        return stage_buff_lst

    def get_difficulty_buff_lst(self, mode_grade):
        difficulty_buff_lst = []

        rlv2_data = const_json_loader[RLV2_DATA]

        if self.theme_id in rlv2_data["difficulty_buff_lst"]:
            while (
                str(mode_grade) not in rlv2_data["difficulty_buff_lst"][self.theme_id]
            ):
                mode_grade -= 1
            for i, child_mode_grade in rlv2_data["difficulty_buff_lst"][self.theme_id][
                str(mode_grade)
            ]["child_mode_grade_lst"]:
                difficulty_buff_lst += rlv2_data["difficulty_buff_lst"][self.theme_id][
                    str(child_mode_grade)
                ]["buff_lst"].copy()
            difficulty_buff_lst += rlv2_data["difficulty_buff_lst"][self.theme_id][
                str(mode_grade)
            ]["buff_lst"].copy()

        return difficulty_buff_lst

    def get_unkeep_buff(self):
        unkeep_buff = []
        use_talents = self.player_data.is_opening and has_opening_roguelike_talents(self.player_data)

        mode = self.player_data["rlv2"]["current"]["game"]["mode"]
        mode_grade = self.player_data["rlv2"]["current"]["game"]["modeGrade"]

        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        rlv2_data = const_json_loader[RLV2_DATA]

        if self.theme_id in rlv2_data["init_buff_lst"]:
            init_buff_lst = rlv2_data["init_buff_lst"][self.theme_id].copy()
            if use_talents:
                init_buff_lst = [
                    buff for buff in init_buff_lst
                    if buff["key"] not in ("char_attribute_mul", "level_char_limit_add")
                ]
                unkeep_buff += opening_roguelike_talent_buffs(self.player_data, self.theme_id)
            unkeep_buff += init_buff_lst

        if not use_talents and self.theme_id in rlv2_data["conditional_init_buff_lst"]:
            for src_mode_grade, src_obj in rlv2_data["conditional_init_buff_lst"][
                self.theme_id
            ]:
                if mode_grade >= int(src_mode_grade):
                    conditional_init_buff_lst = src_obj.copy()
                    unkeep_buff += conditional_init_buff_lst

        if self.player_data.is_opening:
            inventory = self.player_data["rlv2"]["current"]["inventory"]
            unkeep_buff += run_relic_buffs(opening_roguelike_theme(self.theme_id), inventory)

        if self.player_data["rlv2"]["current"]["inventory"]["trap"] is not None:
            active_tool_id = self.player_data["rlv2"]["current"]["inventory"]["trap"][
                "id"
            ]
            active_tool_buff_lst = roguelike_topic_table["details"][self.theme_id][
                "relics"
            ][active_tool_id]["buffs"].copy()
            unkeep_buff += active_tool_buff_lst

        difficulty_buff_lst = self.get_difficulty_buff_lst(mode_grade)
        unkeep_buff += difficulty_buff_lst

        floor_difficulty = self.get_floor_difficulty(mode, mode_grade)
        if floor_difficulty:
            stage_buff_lst = self.get_stage_buff_lst(floor_difficulty)
            unkeep_buff += stage_buff_lst

        return unkeep_buff

    def rlv2_moveAndBattleStart(self):
        cursor_pos = self.request_json["to"]
        stage_id = self.request_json.get("stageId") or ""
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            player = current["player"]
            cursor = player["cursor"]
            source = cursor["position"]
            if source is not None and (cursor_pos is None or cursor_pos == source.copy()):
                cursor_pos = source.copy()
                battle = opening_roguelike_pending(current, "BATTLE")
                if battle is not None and battle["content"]["battle"]["state"] == 1:
                    active = battle["content"]["battle"]
                    if "stageId" in active:
                        current_stage = active["stageId"]
                    else:
                        node = self.get_current_node()
                        current_stage = node["stage"] if "stage" in node else None
                    if stage_id == current_stage:
                        self.response["battleId"] = BATTLE_ID
                        self.replay_player_pending(player, cursor_pos)
                        return
        if not self.can_move(cursor_pos, stage_id):
            return
        if cursor_pos is not None:
            self.move_cursor(cursor_pos)
        self.start_battle_pending()

    def start_battle_pending(self, *, bound_stage_id=None):
        self.response["battleId"] = BATTLE_ID
        current = self.player_data["rlv2"]["current"]
        roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

        box_info = {}
        bad_box_id = roguelike_topic_table["details"][self.theme_id]["gameConst"][
            "badBoxTrapId"
        ]
        if bad_box_id is not None:
            box_info[bad_box_id] = 999

        dice_roll_lst = [12] * 99
        battle_seed = 0
        if self.player_data.is_opening:
            sides = 6
            if opening_challenge_variant(current["game"]) == WATER_PERCEPTION:
                sides = water_dice_definition(current)["diceFaceCount"]
            dice_roll_lst = [randint(1, sides) for _ in dice_roll_lst]
            battle_seed = randint(1, 2**31 - 1)

        unkeep_buff = self.get_unkeep_buff()
        module = current["module"]
        sanity = module["san"]["sanity"] if "san" in module else 0

        if self.procedural_seed() is not None:
            self.player_data.extra_save.save_obj[RUN_PROGRESS].pop("awaiting_battle", None)
        battle = {
            "state": 1, "chestCnt": 999, "goldTrapCnt": 999, "diceRoll": dice_roll_lst,
            "boxInfo": box_info, "tmpChar": [], "sanity": sanity, "unKeepBuff": unkeep_buff,
            "seed": battle_seed, "enemyHpInfo": {},
        }
        if bound_stage_id is not None:
            battle["stageId"] = bound_stage_id
        player = current["player"]
        player["state"] = "PENDING"
        player["pending"] = [{"index": "e_4", "type": "BATTLE", "content": {"battle": battle}}]

    def read_opening_battle_result(self, current, pending, stage_id):
        return opening_roguelike_battle_result(self.player_data, self.request_json, stage_id), None

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        return None

    def rlv2_battleFinish(self):
        reward = {
            "earn": {
                "damage": 0, "hp": 0, "shield": 0, "exp": 0, "populationMax": 0,
                "squadCapacity": 0, "maxHpUp": 0,
            },
            "rewards": [], "show": "1", "state": 0, "isPerfect": 1,
        }
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            pending = opening_roguelike_pending(current, "BATTLE")
            if pending is None or pending["content"]["battle"]["state"] != 1:
                return
            stage_id = self.get_current_node()["stage"]
            result, special = self.read_opening_battle_result(current, pending, stage_id)
            if result is None:
                self.response.update(result=1, error="Invalid Integrated Strategies battle result")
                return
            won, killed, remaining_hp, report_id, _ = result
            progress = self.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
            reports = progress.setdefault("acceptedBattleReports", [])
            if report_id in reports:
                self.response.update(result=1, error="Integrated Strategies battle report already used")
                return
            reports.append(report_id)
            preset = opening_challenge_variant(current["game"], progress)
            if preset == WATER_PERCEPTION:
                remaining_hp = settle_water_perception_lamp(current, remaining_hp)
            theme = opening_roguelike_theme(self.theme_id)
            stage = theme["stages"][stage_id]
            battle_type = "cntBattleNormal"
            if stage["isBoss"]:
                battle_type = "cntBattleBoss"
            elif stage["isElite"]:
                battle_type = "cntBattleElite"
            record_opening_roguelike_visit(self.player_data, battle_type, killed)
            self.record_node_fact(
                "battle_finish", stageId=stage_id, won=won, kills=killed, remainingLife=remaining_hp,
            )
            if special is not None:
                if won:
                    cleared = progress.setdefault("clearedStages", {})
                    cleared[stage_id] = cleared.get(stage_id, 0) + 1
                self.apply_special_opening_battle(special, reward)
                return
            if current["game"]["mode"] == MONTH_TEAM:
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                record_opening_month_team_battle(current, theme, progress, stage_id, self.request_json)
            hp = current["player"]["property"]["hp"]
            if ascension := self.current_mizuki_ascension(current):
                if gain := mizuki_ascension_lamp_gain(
                    ascension, won=won, hp_before=hp["current"], remaining_hp=remaining_hp,
                ):
                    change_water_lamp(current, gain)
            damage = max(0, hp["current"] - remaining_hp) if remaining_hp is not None else 0
            if remaining_hp is not None:
                hp["current"] = min(remaining_hp, hp["max"])
            if (
                self.theme_id == "rogue_2" and progress.get(THEME_ROUTES)
                and has_route_relic(current, BISHOP)
            ):
                change_water_lamp(current, -5)
            guard = preset == SAMI_GUARD
            retreat_can_continue = preset in (SAMI_GUARD, SAMI_MERCHANT, SAMI_TRAVELER) and not stage["isBoss"]
            if not won and not retreat_can_continue:
                queue_opening_roguelike_settlement(self.player_data)
                return
            if won:
                cleared = progress.setdefault("clearedStages", {})
                cleared[stage_id] = cleared.get(stage_id, 0) + 1
            else:
                hp["max"] = max(1, hp["max"] - 2)
                hp["current"] = hp["max"]
            challenge_levels = opening_challenge_levels(theme, current["game"], progress)
            experience = (
                opening_challenge_experience(battle_type, killed, guard_lane=guard)
                if challenge_levels else None
            )
            reward = opening_battle_rewards(
                self.player_data, theme, current, battle_type,
                levels=challenge_levels, experience=experience, stage_id=stage_id,
                lotus_petal=(
                    self.theme_id == "rogue_4" and SARKAZ_LOTUS in progress
                    and has_route_relic(current, lotus_route.PETAL)
                ),
            )
            if not won:
                reward["rewards"] = []
            route_reward = self.accepted_battle_route_reward(current, stage_id, result, reward)
            if (
                self.theme_id == "rogue_1" and progress.get(THEME_ROUTES)
                and battle_type == "cntBattleBoss" and current["player"]["cursor"]["zone"] == 1002
                and has_route_relic(current, INVITATION)
            ):
                route_reward = STAND_IN
            if self.theme_id == "rogue_1" and progress.get(PHANTOM_SILENCE):
                floor = current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1
                relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
                route_reward = phantom_silence_reward(stage_id, floor=floor, won=won, relic_ids=relic_ids) or route_reward
            if route_reward is not None:
                reward["rewards"].append({
                    "index": len(reward["rewards"]), "done": False,
                    "items": [{"sub": 0, "id": route_reward, "count": 1}],
                })
            reward["earn"]["damage"] = damage
            reward["isPerfect"] = int(damage == 0)

        self.queue_battle_reward(reward)

    def queue_battle_reward(self, reward):
        self.player_data["rlv2"]["current"]["player"]["pending"] = [
            {
                "index": "e_5",
                "type": "BATTLE_REWARD",
                "content": {"battleReward": reward},
            }
        ]

    def accept_opening_battle_reward(self, current, reward):
        return True

    def rlv2_chooseBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            return
        pending = current["player"]["pending"].copy()
        groups = pending[0]["content"]["battleReward"]["rewards"]
        index = str(self.request_json["index"])
        group = next((row for row in groups if str(row["index"]) == index), None)
        if group is None or group["done"]:
            return
        selected = str(self.request_json["sub"])
        reward = next((item for item in group["items"] if str(item["sub"]) == selected), None)
        if reward is None:
            self.response.update(result=1, error="Unknown battle reward")
            return
        if not self.accept_opening_battle_reward(current, reward):
            return self.unavailable_theme_action()
        theme = opening_roguelike_theme(self.theme_id)
        kind = theme["items"][reward["id"]]["type"]
        if kind == "RELIC":
            self.add_run_relic(reward["id"])
        else:
            apply_run_resource(current["player"]["property"], kind, reward["count"])
        group["done"] = true
        current["player"]["pending"] = pending
        record_opening_roguelike_fact(
            self.player_data, "item_gain", itemId=reward["id"], count=reward["count"], source="battle",
        )

    def rlv2_finishBattleReward(self):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
                return
            stage_id = self.get_current_node()["stage"]
            ending = opening_roguelike_boss_ending(
                self.theme_id, stage_id, current["player"]["toEnding"]
            )
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            preset = opening_challenge_variant(current["game"], progress)
            if preset in (SAMI_MERCHANT, SAMI_TRAVELER):
                floor = self.logical_floor(current["player"]["cursor"]["zone"])
                stages = ("ro3_b_4",) if preset == SAMI_MERCHANT else ("ro3_b_4", "ro3_b_5")
                ending = SAMI_INVESTIGATION_ENDING if floor == 5 and stage_id in stages else None
            elif stage_id == SAMI_GUARD_BOSS and preset == SAMI_GUARD:
                ending = SAMI_INVESTIGATION_ENDING
            if ending and not can_continue_ending(current, progress, stage_id):
                queue_opening_roguelike_settlement(self.player_data, ending)
                return

        self.player_data["rlv2"]["current"]["player"]["state"] = "WAIT_MOVE"
        self.player_data["rlv2"]["current"]["player"]["pending"] = []

        self.leave_node()

    def get_next_char_inst_id(self):
        char_inst_id = 1

        while True:
            if (
                str(char_inst_id)
                not in self.player_data["rlv2"]["current"]["troop"]["chars"]
            ):
                break
            char_inst_id += 1

        return str(char_inst_id)

    def rlv2_recruitChar(self):
        ticket_id = str(self.request_json["ticketIndex"])
        char_idx = int(self.request_json["optionId"])

        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening:
            tickets = current["inventory"]["recruit"]
            if ticket_id not in tickets:
                return
            ticket = tickets[ticket_id]
            if ticket["state"] == 2 and ticket["result"] is not None:
                self.response["chars"] = [ticket["result"].copy()]
                return
            pending = opening_roguelike_pending(current, "RECRUIT")
            if pending is None or pending["content"]["recruit"]["ticket"] != ticket_id:
                return
            if ticket["state"] != 1 or not 0 <= char_idx < len(ticket["list"]):
                self.response.update(result=1, error="Unavailable recruit option")
                return
        char_obj = self.player_data["rlv2"]["current"]["inventory"]["recruit"][
            ticket_id
        ]["list"][char_idx].copy()
        promotion_slot = None
        if self.player_data.is_opening:
            promotion_slot = opening_month_team_promotion_slot(current, char_obj)
            if promotion_slot is None and any(
                owned["charId"] == char_obj["charId"] for _, owned in current["troop"]["chars"]
            ):
                self.response.update(result=1, error="Operator already recruited this run")
                return
            pop = current["player"]["property"]["population"]
            if pop["cost"] + char_obj["population"] > pop["max"]:
                self.response.update(result=1, error="Not enough Hope")
                return
            pop["cost"] += char_obj["population"]

        char_inst_id = promotion_slot or self.get_next_char_inst_id()
        if self.player_data.is_opening:
            char_obj["instId"] = char_inst_id
            char_obj["troopInstId"] = char_inst_id
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "state"
        ] = 2
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "list"
        ] = []
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "result"
        ] = char_obj

        if promotion_slot is not None:
            current["troop"]["chars"][char_inst_id] = {
                **char_obj, "population": current["troop"]["chars"][char_inst_id]["population"],
            }
        else:
            current["troop"]["chars"][char_inst_id] = char_obj
        self.player_data["rlv2"]["current"]["troop"]["chars"][char_inst_id][
            "instId"
        ] = char_inst_id

        pending_lst = self.player_data["rlv2"]["current"]["player"]["pending"].copy()
        pending_lst.pop(0)
        self.player_data["rlv2"]["current"]["player"]["pending"] = pending_lst

        if self.player_data.is_opening:
            record_opening_roguelike_fact(
                self.player_data, "recruit", ticketId=ticket_id, charId=char_obj["charId"],
                isUpgrade=promotion_slot is not None, hopeCost=char_obj["population"],
            )
        self.response.update({"chars": [char_obj]})

    def rlv2_closeRecruitTicket(self):
        ticket_id = str(self.request_json["id"])
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            active = opening_roguelike_pending(current, "RECRUIT")
            tickets = current["inventory"]["recruit"]
            if active is None:
                if (opening_roguelike_pending(current, "GAME_INIT_RECRUIT") is not None
                        and ticket_id in tickets and tickets[ticket_id]["state"] == 0):
                    tickets[ticket_id]["state"] = 2
                return
            if active["content"]["recruit"]["ticket"] != ticket_id:
                return

        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "state"
        ] = 2
        self.player_data["rlv2"]["current"]["inventory"]["recruit"][ticket_id][
            "list"
        ] = []

        pending_lst = self.player_data["rlv2"]["current"]["player"]["pending"].copy()
        pending_lst.pop(0)
        self.player_data["rlv2"]["current"]["player"]["pending"] = pending_lst

    def convert_gridZone_req(self, *, battle=False):
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        route = self.request_json.get("route")
        procedural = self.procedural_seed() is not None
        zones = current["map"]["zones"]
        zone_id = str(cursor["zone"])
        if procedural and (zone_id not in zones or not route):
            return self.movement_error()
        zone = zones[zone_id]
        nodes = zone["nodes"]
        if procedural:
            route = [str(node_id) for node_id in route]
            if any(node_id not in nodes for node_id in route):
                return self.movement_error()
            source = cursor["position"]
            origin = self.get_node_idx(source["x"], source["y"]) if source is not None else "0"
            moving = route[-1] != origin
            if moving and route[0] != origin:
                route.insert(0, origin)
            for before, after in zip(route, route[1:]):
                if nodes[after]["pos"].copy() not in nodes[before]["next"].copy():
                    return self.movement_error()
            if moving:
                grid = current["module"]
                grid_nodes = grid["gridZone"]["zones"][zone["id"]]["nodes"] if "gridZone" in grid else {}
                for intermediate in route[1:-1]:
                    if nodes[intermediate]["type"] != GRID_EMPTY and (
                        intermediate not in grid_nodes or grid_nodes[intermediate]["state"] != 2
                    ):
                        return self.movement_error()
                self.grid_path = route[1:]

        destination = nodes[route[-1]]
        self.request_json["to"] = destination["pos"].copy()
        if battle and not self.request_json.get("stageId") and "stage" in destination:
            self.request_json["stageId"] = destination["stage"]
        return True

    def rlv2_gridZone_moveAndBattleStart(self):
        if self.convert_gridZone_req(battle=True):
            self.rlv2_moveAndBattleStart()

    def rlv2_gridZone_moveTo(self):
        if self.convert_gridZone_req():
            self.rlv2_moveTo()


class Rlv2Theme1BasicManager(Rlv2BasicManager):
    def has_phantom_silence(self):
        return self.procedural_seed() is not None and self.player_data.extra_save.save_obj[
            RUN_PROGRESS
        ].get(PHANTOM_SILENCE)

    def is_opening_scene(self, scene_id):
        if self.has_phantom_silence() and phantom_silence_choices(scene_id) is not None:
            return True
        return super().is_opening_scene(scene_id)

    def opening_scene(self, scene_id):
        if self.has_phantom_silence() and (choices := phantom_silence_choices(scene_id)):
            return route_scene(self.theme_id, scene_id, choices, {})
        return super().opening_scene(scene_id)

    def select_opening_scene(self, scene_id):
        if not self.has_phantom_silence() or phantom_silence_choices(scene_id) is None:
            return super().select_opening_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        choice_id = self.request_json.get("choice")
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]
        if choice_id not in pending["choices"] or not pending["choices"][choice_id]:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        stage_id = None
        if choice["type"] == "TRADE":
            floor = player["cursor"]["zone"] - self.get_zone_idx(0) + 1
            relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
            stage_id = phantom_silence_battle(scene_id, choice_id, floor=floor, relic_ids=relic_ids)
            if stage_id is None:
                self.response.update(result=1, error="Unavailable Integrated Strategies battle")
                return

        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = []
        if next_scene := choice["nextSceneId"]:
            self.show_opening_scene(next_scene)
        elif stage_id is not None:
            node = self.get_current_node()
            node["stage"] = stage_id
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
        else:
            self.finish_opening_scene()

    def replay_phantom_choice(self, choice_id):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        if position is None or not facts:
            return

        last = facts[-1]
        node = self.get_current_node()
        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice_id
            or phantom_silence_choices(last["sceneId"]) is None
            or last["floor"] != floor or last["nodeId"] != node["index"]
        ):
            return

        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        pending = opening_roguelike_pending(current, "SCENE")
        if pending is not None and pending["content"]["scene"]["id"] == choice["nextSceneId"]:
            self.response["items"] = []
            self.replay_player_pending(player, position.copy())
            return self.movement_response()

        battle = opening_roguelike_pending(current, "BATTLE")
        if not (progress.get("awaiting_battle") or battle is not None):
            return
        relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
        stage = phantom_silence_battle(last["sceneId"], choice_id, floor=floor, relic_ids=relic_ids)
        if stage is None or "stage" not in node or node["stage"] != stage:
            return

        self.response["items"] = []
        self.replay_player_pending(player, position.copy())
        zone, node_id = str(cursor["zone"]), node["index"]
        self.replay_delta["rlv2"]["current"]["map"] = {"zones": {zone: {"nodes": {node_id: copy_mission_state(node)}}}}
        return self.movement_response(deleted={"rlv2": {"current": {"map": {"zones": {
            zone: {"nodes": {node_id: ["realContent"]}},
        }}}}})

    def rlv2_selectChoice(self):
        if self.has_phantom_silence():
            replay = self.replay_phantom_choice(self.request_json.get("choice"))
            if replay is not None:
                return replay
        return super().rlv2_selectChoice()

    def rlv2_finishBattleReward(self):
        if not self.has_phantom_silence():
            return super().rlv2_finishBattleReward()

        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            if (
                floor == 6 and cursor["position"] is None
                and player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and (destination := phantom_silence_floor(floor, relic_ids))
            ):
                zone = current["map"]["zones"][str(cursor["zone"])]
                if any(node["stage"] in destination["stages"] for _, node in zone["nodes"] if "stage" in node):
                    self.replay_player_pending(player, None)
                    self.replay_delta["rlv2"]["current"]["map"] = {"zones": {str(cursor["zone"]): copy_mission_state(zone)}}
            return

        if floor == 5:
            node = self.get_current_node()
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            battle = next(
                (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"),
                None,
            )
            if (
                battle and battle["floor"] == floor and battle["nodeId"] == node["index"]
                and battle["stageId"] == node["stage"]
                and phantom_silence_continues(node["stage"], floor=floor, won=battle["won"], relic_ids=relic_ids)
            ):
                player["state"] = "WAIT_MOVE"
                player["pending"] = []
                self.leave_node(advance_floor=True)
                return

        return super().rlv2_finishBattleReward()

    def get_stage_floor(self, stage_id):
        if stage_id in PHANTOM_SILENCE_STAGE_FLOORS and self.has_phantom_silence():
            return PHANTOM_SILENCE_STAGE_FLOORS[stage_id]
        return super().get_stage_floor(stage_id)

    def get_floor_difficulty(self, mode, mode_grade):
        return 0


class Rlv2Theme2BasicManager(Rlv2BasicManager):
    def current_knight_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(MIZUKI_KNIGHT)

    def is_opening_scene(self, scene_id):
        if self.player_data.is_opening and self.current_knight_route() and scene_id in (KNIGHT_SCENE, KNIGHT_JOIN_SCENE):
            return True
        return super().is_opening_scene(scene_id)

    def opening_scene(self, scene_id):
        if not self.current_knight_route() or scene_id not in (KNIGHT_SCENE, KNIGHT_JOIN_SCENE):
            return super().opening_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        population = current["player"]["property"]["population"]
        choices = mizuki_knight_choices(scene_id, population["max"] - population["cost"])
        pending = route_scene(
            self.theme_id, scene_id, choices, {KNIGHT_JOIN_CHOICE: [(GRACE83, 1)]},
            costs={KNIGHT_JOIN_CHOICE: [("rogue_2_population", 2)]},
        )
        pending["content"]["scene"]["choices"] = {choice: int(enabled) for choice, enabled in choices.items()}
        return pending

    def select_opening_scene(self, scene_id):
        if scene_id != KNIGHT_SCENE or self.request_json.get("choice") != KNIGHT_JOIN_CHOICE:
            return super().select_opening_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]
        node = self.get_current_node()
        if (
            not pending["choices"][KNIGHT_JOIN_CHOICE] or cursor["zone"] != self.get_zone_idx(2)
            or "realContent" not in node or node["realContent"]["scene"] != KNIGHT_SCENE
            or len(node["next"]) != 1
        ):
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        position = node["next"][0]
        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        successor = nodes[self.get_node_idx(position["x"], position["y"])]
        bound = mizuki_knight_bind(
            self.current_knight_route(), successor_node_id=successor["index"],
            successor_stage_id=successor["stage"] if "stage" in successor else None,
        )
        if bound is None:
            self.response.update(result=1, error="Unavailable knight escort")
            return

        super().select_opening_scene(scene_id)
        if self.response.get("result") != 1:
            self.player_data.extra_save.save_obj[RUN_PROGRESS][MIZUKI_KNIGHT] = bound

    def knight_battle_context(self, current):
        node = self.get_current_node()
        return {
            "floor": current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1,
            "node_id": node["index"], "stage_id": node["stage"], "has_relic": has_route_relic(current, GRACE83),
        }

    def rlv2_finishBattleReward(self):
        if not self.player_data.is_opening:
            return super().rlv2_finishBattleReward()

        current = self.player_data["rlv2"]["current"]
        if (knight := self.current_knight_route()) and opening_roguelike_pending(current, "BATTLE_REWARD") is not None:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            battle = next(
                (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"),
                None,
            )
            if escorted := mizuki_knight_acknowledge(knight, battle=battle, **self.knight_battle_context(current)):
                progress[MIZUKI_KNIGHT] = escorted

        ascension = self.current_mizuki_ascension(current)
        if ascension is None:
            return super().rlv2_finishBattleReward()

        player = current["player"]
        cursor = player["cursor"]
        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            destination = mizuki_ascension_floor(ascension, floor)
            if (
                destination and "zoneId" in destination
                and player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and cursor["position"] is None and cursor["zone"] == destination["index"]
            ):
                zone = current["map"]["zones"][str(cursor["zone"])]
                if zone["id"] == destination["zoneId"]:
                    self.replay_player_pending(player, None)
                    delta = self.replay_delta["rlv2"]["current"]
                    delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
                    delta["map"] = {"zones": {str(cursor["zone"]): zone.copy()}}
            return

        if floor == 5:
            node = self.get_current_node()
            if mizuki_ascension_continues(ascension, stage_id=node["stage"]):
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                battle = next(
                    (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"),
                    None,
                )
                if (
                    battle and battle["won"] and battle["floor"] == floor
                    and battle["nodeId"] == node["index"] and battle["stageId"] == node["stage"]
                ):
                    player["state"] = "WAIT_MOVE"
                    player["pending"] = []
                    self.leave_node(advance_floor=True)
                    return

        return super().rlv2_finishBattleReward()

    def rlv2_createGame(self):
        super().rlv2_createGame()
        if self.player_data.is_opening:
            talents = self.player_data["rlv2"]["outer"][self.theme_id]["buff"]["unlocked"]
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            progress[WATER_REROLL_AVAILABLE] = (
                WATER_SELF_REVIEW in talents and bool(talents[WATER_SELF_REVIEW])
            )
            current = self.player_data["rlv2"]["current"]
            if opening_challenge_variant(current["game"]) == WATER_PERCEPTION:
                initialize_water(current, 70)

    def get_unkeep_buff(self):
        unkeep_buff = super().get_unkeep_buff()
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            theme = opening_roguelike_theme(self.theme_id)
            if (knight := self.current_knight_route()) and mizuki_knight_activation(
                knight, **self.knight_battle_context(current),
            ):
                unkeep_buff.extend(
                    buff.copy() for _, buff in theme["relics"][GRACE83]["buffs"]
                    if buff["key"] == "level_hidden_group_enable"
                )
            for _, owned in current["buff"]["squadBuff"]:
                buff_id = owned["buffId"]
                if buff_id in theme["squadBuffData"]:
                    unkeep_buff.extend(theme["squadBuffData"][buff_id]["buffs"].copy())
            if opening_challenge_variant(current["game"]) == WATER_PERCEPTION:
                return unkeep_buff + water_battle_dice_buffs(current, theme)

        unkeep_buff.append(
            {
                "key": "misc_insert_token_card",
                "blackboard": [
                    {"key": "token_key", "valueStr": "trap_089_dice3"},
                    {"key": "level", "value": 1},
                    {"key": "skill", "value": 0},
                    {"key": "cnt", "value": 99},
                ],
            }
        )

        return unkeep_buff

    def get_stage_buff_lst(self, floor_difficulty):
        stage_id = self.request_json["stageId"]

        stage_floor = self.get_stage_floor(stage_id)

        stage_buff_lst = []

        if floor_difficulty == 16:
            atk_floor_difficulty_rate = 1 + 0.01 * 20
            hp_floor_difficulty_rate = 1 + 0.01 * 20
        elif floor_difficulty == 17:
            atk_floor_difficulty_rate = 1 + 0.01 * 20
            hp_floor_difficulty_rate = 1 + 0.01 * 25
        elif floor_difficulty == 18:
            atk_floor_difficulty_rate = 1 + 0.01 * 20
            hp_floor_difficulty_rate = 1 + 0.01 * 30
        else:
            atk_floor_difficulty_rate = 1 + 0.01 * floor_difficulty
            hp_floor_difficulty_rate = 1 + 0.01 * floor_difficulty

        stage_buff_lst += [
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_atk_down"},
                    {"key": "atk", "value": atk_floor_difficulty_rate},
                ],
            },
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_max_hp_down"},
                    {"key": "max_hp", "value": hp_floor_difficulty_rate},
                ],
            },
        ]

        for i in range(stage_floor):
            stage_buff_lst += [
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_atk_down"},
                        {"key": "atk", "value": atk_floor_difficulty_rate},
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": hp_floor_difficulty_rate},
                    ],
                },
            ]
        return stage_buff_lst


class Rlv2Theme3BasicManager(Rlv2BasicManager):
    def rlv2_createGame(self):
        super().rlv2_createGame()
        if not self.player_data.is_opening:
            return
        current = self.player_data["rlv2"]["current"]
        game = current["game"]
        if game["mode"] != "NORMAL" or game["modeGrade"] != 0 or game["predefined"]:
            return
        outer = self.player_data["rlv2"]["outer"][self.theme_id]
        talents = outer["buff"]["unlocked"]
        abyss = sami_abyss_eligible(
            game, outer["record"],
            has_talent=sami_route.ABYSS_TALENT in talents and bool(talents[sami_route.ABYSS_TALENT]),
        )
        extra = self.player_data.extra_save.save_obj
        times = extra.get(NORMAL_ENDING_TIMES, {}).get(self.theme_id, {})
        theme = opening_roguelike_theme(self.theme_id)
        eternity = sami_eternity_eligible(times, enroll_time=theme["enrolls"]["rogue_3_enroll_2"]["enrollTime"])
        extra[RUN_PROGRESS][SAMI_LATE_ENDINGS] = {
            "abyssEligible": abyss, "abyss": {"phase": "offered"} if abyss else None,
            "eternityEligible": eternity, "eternity": {"phase": "offered"} if eternity else None,
        }

    def current_sami_endings(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SAMI_LATE_ENDINGS)

    def sami_merchant_wish_location(self, current):
        cursor = current["player"]["cursor"]
        if cursor["zone"] != self.get_zone_idx(0) or cursor["position"] is None:
            return None
        zone = current["map"]["zones"][str(cursor["zone"])]
        node = self.get_current_node()
        if (
            zone["id"] == "zone_1" and node["type"] == SAMI_MERCHANT_WISH
            and "zone_end" in node and "stage" not in node
        ):
            return {"zoneIndex": cursor["zone"], "nodeId": node["index"]}

    def rlv2_moveTo(self):
        if not self.player_data.is_opening:
            return super().rlv2_moveTo()
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if opening_challenge_variant(current["game"], progress) != SAMI_MERCHANT:
            return super().rlv2_moveTo()

        player = current["player"]
        position = player["cursor"]["position"]
        wish = progress.get(SAMI_MERCHANT_WISH_BINDING)
        if (
            wish is not None and position is not None and self.request_json["to"] == position.copy()
            and opening_roguelike_pending(current, "BATTLE_REWARD") is not None
            and self.sami_merchant_wish_location(current) == wish
        ):
            self.replay_player_pending(player, position.copy())
            return

        super().rlv2_moveTo()
        if self.replay_delta is not None or self.response.get("result") == 1:
            return
        if (wish := self.sami_merchant_wish_location(current)) is None:
            return
        theme = opening_roguelike_theme(self.theme_id)
        relic = sami_merchant_wish_relic(available_run_relics(theme, current["inventory"]))
        rewards = [] if relic is None else [
            {"index": 0, "done": False, "items": [{"sub": 0, "id": relic, "count": 1}]},
        ]
        progress[SAMI_MERCHANT_WISH_BINDING] = wish
        player["state"] = "PENDING"
        self.queue_battle_reward({
            "earn": {"damage": 0, "hp": 0, "shield": 0, "exp": 0,
                     "populationMax": 0, "squadCapacity": 0, "maxHpUp": 0},
            "rewards": rewards, "show": "1", "state": 0, "isPerfect": 1,
        })

    def eternity_invitation_offer(self, current):
        endings = self.current_sami_endings()
        route = endings.get("eternity") if endings is not None else None
        if route is None:
            return None
        cursor = current["player"]["cursor"]
        if cursor["position"] is None:
            return None
        node = self.get_current_node()
        if node["type"] != self.get_node_type_int(self.theme_id, self.NodeType.SHOP):
            return None
        zone = current["map"]["zones"][str(cursor["zone"])]
        return eternity_route.sami_eternity_invitation_offer(
            route, node={
                "role": "shop", "nodeId": node["index"], "floor": self.logical_floor(cursor["zone"]),
                "zoneId": zone["id"], "pos": node["pos"].copy(),
            },
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )

    def get_good_lst(self):
        goods = super().get_good_lst()
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            if offer := self.eternity_invitation_offer(current):
                gold_id = opening_roguelike_theme(self.theme_id)["gameConst"]["goldItemId"]
                goods.append({
                    "index": str(len(goods)), "itemId": offer["itemId"], "count": offer["count"],
                    "priceId": gold_id, "priceCount": offer["priceCount"], "origCost": offer["origCost"],
                    "displayPriceChg": false, "_retainDiscount": 1,
                })
        return goods

    def accept_opening_shop_goods(self, current, goods):
        if not any(good["itemId"] == eternity_route.ETERNITY_INVITATION for good in goods):
            return super().accept_opening_shop_goods(current, goods)
        if (offer := self.eternity_invitation_offer(current)) is None:
            self.unavailable_theme_action()
            return False
        self.current_sami_endings()["eternity"] = offer["routeOnPurchase"]
        return True

    def prepare_procedural_floor(self, zone, floor, types):
        endings = self.current_sami_endings()
        if endings is None:
            return zone
        current = self.player_data["rlv2"]["current"]
        destination = endings.get("destination")
        destination_floor = destination is not None and destination["floor"] == floor
        if destination_floor:
            zone["id"] = destination["zoneId"]
        eternity = eternity_route.sami_eternity_floor(
            endings.get("eternity"), floor=floor, zone_id=zone["id"], destination=destination,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if destination_floor:
            finale_scene = eternity["scene"] if eternity and "stageId" in eternity else None
            sami_route.put_route_finale(zone, self.get_node_idx, types["boss"], finale_scene, destination["stageId"])
        if eternity and "pos" in eternity:
            sami_route.add_eternity_change(zone, self.get_node_idx, eternity)
        if destination_floor:
            return zone
        route = endings["abyss"]
        plan = sami_abyss_floor(
            route, floor=floor, relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if plan is None:
            return zone
        if not plan.get("requiresUrgent"):
            sami_route.add_abyss_scout(zone, self.get_node_idx, plan["scene"])
        else:
            for node in zone["nodes"].values():
                if (
                    node["pos"]["x"] == 2 and node["pos"]["y"] > 0
                    and sami_abyss_roadnet_group(floor=floor, stage_id=node.get("stage"), has_roadnet=True)
                ):
                    route["urgent"] = {"nodeId": node["index"], "stageId": node["stage"]}
                    break
        return zone

    def abyss_scene_choices(self, scene_id):
        endings = self.current_sami_endings()
        if endings is not None and endings["abyss"] is not None:
            chaos = self.player_data["rlv2"]["current"]["module"]["chaos"]
            return sami_abyss_choices(endings["abyss"], scene_id, has_active_paradigms=bool(len(chaos["chaosList"])))

    def eternity_scene_context(self, current, scene_id):
        if scene_id not in sami_route.ETERNITY_SCENES:
            return None
        endings = self.current_sami_endings()
        if endings is None or not endings.get("eternity"):
            return None
        cursor = current["player"]["cursor"]
        if cursor["position"] is None:
            return None
        node = self.get_current_node()
        if "realContent" not in node:
            return None
        origin = node["realContent"]["scene"]
        if origin == eternity_route.ETERNITY_CHANGE:
            role = "change"
        elif origin == eternity_route.ETERNITY_RECONSTRUCTION:
            role = "reconstruction"
        else:
            return None
        return {
            "node": {
                "role": role, "nodeId": node["index"], "floor": self.logical_floor(cursor["zone"]),
                "zoneId": current["map"]["zones"][str(cursor["zone"])]["id"],
            },
            "scene_id": scene_id, "destination": endings.get("destination"),
            "relic_ids": {item["id"] for _, item in current["inventory"]["relic"]},
        }

    def eternity_scene(self, current, scene_id):
        if (context := self.eternity_scene_context(current, scene_id)) is None:
            return None
        route = self.current_sami_endings()["eternity"]
        if (choices := eternity_route.sami_eternity_choices(route, **context)) is None:
            return None
        rewards = {}
        for choice in choices:
            effect = eternity_route.sami_eternity_choice(route, choice_id=choice, **context)
            if item_id := effect.get("relicId"):
                rewards[choice] = ((item_id, 1),)
        return route_scene(self.theme_id, scene_id, choices, rewards)

    def is_opening_scene(self, scene_id):
        if scene_id in sami_route.ETERNITY_SCENES:
            current = self.player_data["rlv2"]["current"]
            pending = opening_roguelike_pending(current, "SCENE")
            if pending is not None and pending["content"]["scene"]["id"] == scene_id:
                return self.eternity_scene_context(current, scene_id) is not None
            return self.eternity_scene(current, scene_id) is not None
        return self.abyss_scene_choices(scene_id) is not None or super().is_opening_scene(scene_id)

    def opening_scene(self, scene_id):
        if scene_id in sami_route.ETERNITY_SCENES:
            current = self.player_data["rlv2"]["current"]
            if pending := self.eternity_scene(current, scene_id):
                return pending
        choices = self.abyss_scene_choices(scene_id)
        if choices is not None:
            return sami_route.abyss_scene(scene_id, choices)
        return super().opening_scene(scene_id)

    def select_opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if scene_id in sami_route.ETERNITY_SCENES:
            return self.select_eternity_scene(current, scene_id)
        if self.abyss_scene_choices(scene_id) is None:
            return super().select_opening_scene(scene_id)
        current = self.player_data["rlv2"]["current"]
        route = self.current_sami_endings()["abyss"]
        chaos = current["module"]["chaos"]
        choice_id = self.request_json.get("choice")
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        effect = sami_abyss_choice(
            route, scene_id=scene_id, choice_id=choice_id, has_active_paradigms=bool(len(chaos["chaosList"])),
        )
        if effect is None or choice_id not in pending or not pending[choice_id]:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        route["phase"] = effect["phase"]
        items = []
        if item_id := effect["relicId"]:
            self.add_run_relic(item_id)
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        change = effect["chaosDelta"]
        if change > 0:
            sami_route.add_collapse(current, change)
            self.record_node_fact("chaos_gain", count=change)
        elif change < 0:
            sizes = [sami_route.band_size(level) for level in range(chaos["level"] + 1)]
            for key, value in sami_abyss_reduce_chaos(chaos, band_sizes=sizes).items():
                chaos[key] = value

        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = items
        next_scene = opening_roguelike_theme(self.theme_id)["choices"][choice_id]["nextSceneId"]
        if next_scene:
            self.show_opening_scene(next_scene)
        else:
            self.finish_opening_scene()

    def select_eternity_scene(self, current, scene_id):
        choice = self.request_json.get("choice")
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        context = self.eternity_scene_context(current, scene_id)
        endings = self.current_sami_endings()
        effect = (
            eternity_route.sami_eternity_choice(endings["eternity"], choice_id=choice, **context)
            if context and choice in pending and pending[choice] else None
        )
        if effect is None:
            return self.unavailable_theme_action()
        if "route" in effect:
            endings["eternity"] = effect["route"]
        player = current["player"]
        items = []
        if item_id := effect.get("relicId"):
            self.add_run_relic(item_id)
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        if delta := effect.get("resourceDelta"):
            apply_run_resource(player["property"], delta["kind"], delta["count"])
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        if following := effect.get("sceneId"):
            self.show_opening_scene(following)
        elif stage := effect.get("stageId"):
            node = self.get_current_node()
            node["stage"] = stage
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
        elif effect.get("leaveNode"):
            self.finish_opening_scene()

    def rlv2_selectChoice(self):
        endings = self.current_sami_endings()
        if endings is not None and endings.get("eternity"):
            current = self.player_data["rlv2"]["current"]
            if replay := self.replay_eternity_choice(current):
                return replay
        return super().rlv2_selectChoice()

    def replay_eternity_choice(self, current):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        cursor = current["player"]["cursor"]
        choice = self.request_json.get("choice")
        if not facts or cursor["position"] is None:
            return
        last = facts[-1]
        node = self.get_current_node()
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice or last["nodeId"] != node["index"]
            or last["floor"] != self.logical_floor(cursor["zone"]) or last["sceneId"] not in sami_route.ETERNITY_SCENES
        ):
            return
        player = current["player"]
        pending = opening_roguelike_pending(current, "SCENE")
        expected = opening_roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]
        deleted = None
        if pending is not None:
            if pending["content"]["scene"]["id"] != expected:
                return
            self.replay_player_pending(player, cursor["position"].copy())
            if last["sceneId"].startswith("scene_ro3_ex2"):
                delta = self.replay_delta["rlv2"]["current"]
                delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
                delta["player"]["property"] = {"capacity": player["property"]["capacity"], "hp": player["property"]["hp"].copy()}
        elif player["state"] == "WAIT_MOVE" and not len(player["pending"]):
            if choice == "choice_ro3_ex1_3" and progress.get("awaiting_battle"):
                zone_key, node_id = str(cursor["zone"]), node["index"]
                self.replay_player_pending(player, cursor["position"].copy())
                self.replay_delta["rlv2"]["current"]["map"] = {"zones": {
                    zone_key: {"nodes": {node_id: copy_mission_state(node)}},
                }}
                deleted = {"rlv2": {"current": {"map": {"zones": {
                    zone_key: {"nodes": {node_id: ["realContent"]}},
                }}}}}
            elif choice == "choice_leave" and not progress.get("awaiting_battle"):
                self.replay_player_pending(player, cursor["position"].copy())
        if self.replay_delta is not None:
            self.response["items"] = []
            return self.movement_response(deleted=deleted)

    def read_opening_battle_result(self, current, pending, stage_id):
        decoded, special = super().read_opening_battle_result(current, pending, stage_id)
        endings = self.current_sami_endings()
        if endings is None or not endings.get("eternity") or stage_id != eternity_route.ETERNITY_SPECIAL_STAGE:
            return decoded, special
        if decoded is None:
            return None, None
        floor = self.logical_floor(current["player"]["cursor"]["zone"])
        node_id = self.get_current_node()["index"]
        fact = {"floor": floor, "nodeId": node_id, "stageId": stage_id, "won": decoded[0]}
        plan = eternity_route.sami_eternity_after_battle(
            endings["eternity"], floor=floor, node_id=node_id, stage_id=stage_id, accepted_battle=fact,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        return (decoded, {**plan, "remainingLife": decoded[2]}) if plan is not None else (None, None)

    def apply_special_opening_battle(self, plan, reward):
        self.current_sami_endings()["eternity"] = plan["route"]
        current = self.player_data["rlv2"]["current"]
        hp = current["player"]["property"]["hp"]
        remaining_life = plan["remainingLife"]
        damage = max(0, hp["current"] - remaining_life) if remaining_life is not None else 0
        if remaining_life is not None:
            hp["current"] = min(remaining_life, hp["max"])
        item_id = plan["rewardRelicId"]
        if item_id is None:
            queue_opening_roguelike_settlement(self.player_data)
            return
        reward["rewards"] = [{"index": 0, "done": False, "items": [{"sub": 0, "id": item_id, "count": 1}]}]
        reward["earn"]["damage"] = damage
        reward["isPerfect"] = int(damage == 0)
        self.queue_battle_reward(reward)

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if (
            result[0] and "battleLog" in self.request_json
            and opening_challenge_variant(current["game"], progress) == SAMI_MERCHANT
        ):
            gold = opening_roguelike_theme(self.theme_id)["gameConst"]["goldItemId"]
            groups = reward["rewards"]
            for count in sami_merchant_chest_gold(stage_id, has_route_relic(current, SAMI_MERCHANT_LANCE)):
                groups.append({"index": len(groups), "done": False, "items": [
                    {"sub": 0, "id": gold, "count": count},
                ]})
        return super().accepted_battle_route_reward(current, stage_id, result, reward)

    def accept_opening_battle_reward(self, current, reward):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        wish = progress.get(SAMI_MERCHANT_WISH_BINDING)
        if wish is not None:
            return (
                opening_challenge_variant(current["game"], progress) == SAMI_MERCHANT
                and self.sami_merchant_wish_location(current) == wish
            )
        endings = self.current_sami_endings()
        route = endings.get("eternity") if endings is not None else None
        if route is None or reward["id"] != eternity_route.ETERNITY_FLUID:
            return super().accept_opening_battle_reward(current, reward)
        node = self.get_current_node()
        claimed = eternity_route.sami_eternity_after_claim(
            route, floor=self.logical_floor(current["player"]["cursor"]["zone"]),
            node_id=node["index"], stage_id=node["stage"], claimed_relic_id=reward["id"],
        )
        if claimed is None:
            return False
        endings["eternity"] = claimed
        return True

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            if (
                opening_challenge_variant(current["game"], progress) == SAMI_MERCHANT
                and has_route_relic(current, SAMI_MERCHANT_GOBLET)
            ):
                theme = opening_roguelike_theme(self.theme_id)
                buffs.extend(
                    buff.copy() for _, buff in theme["relics"][SAMI_MERCHANT_GOBLET]["buffs"]
                    if buff["key"] == "layer_char_attribute_add"
                )
        endings = self.current_sami_endings()
        route = endings["abyss"] if endings is not None else None
        if route is None or not route.get("urgent"):
            return buffs
        node = self.get_current_node()
        urgent = route["urgent"]
        if node["index"] != urgent["nodeId"] or "stage" not in node or node["stage"] != urgent["stageId"]:
            return buffs
        current = self.player_data["rlv2"]["current"]
        floor = current["player"]["cursor"]["zone"] - self.get_zone_idx(0) + 1
        if sami_abyss_roadnet_group(
            floor=floor, stage_id=node["stage"], has_roadnet=has_route_relic(current, sami_route.ABYSS_ROADNET),
        ):
            theme = opening_roguelike_theme(self.theme_id)
            buffs.extend(
                buff.copy() for _, buff in theme["relics"][sami_route.ABYSS_ROADNET]["buffs"]
                if buff["key"] == "level_hidden_group_enable"
            )
        return buffs

    def rlv2_finishBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        wish = progress.get(SAMI_MERCHANT_WISH_BINDING)
        if wish is not None and opening_roguelike_pending(current, "BATTLE_REWARD") is not None:
            if (
                opening_challenge_variant(current["game"], progress) != SAMI_MERCHANT
                or self.sami_merchant_wish_location(current) != wish
            ):
                return self.unavailable_theme_action()
            del progress[SAMI_MERCHANT_WISH_BINDING]
            self.finish_opening_scene()
            return
        endings = self.current_sami_endings()
        if endings is None:
            return super().rlv2_finishBattleReward()
        player = current["player"]
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            self.replay_sami_continuation(current, endings)
            return

        node = self.get_current_node()
        cursor = player["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        accepted = next(
            (fact for fact in reversed(progress.get("facts", ())) if fact["kind"] == "battle_finish"), None,
        )
        battle = {"floor": floor, "node_id": node["index"], "stage_id": node["stage"], "accepted_battle": accepted}
        eternity = endings.get("eternity")
        previous_destination = endings.get("destination")
        if eternity and node["stage"] == eternity_route.ETERNITY_SPECIAL_STAGE:
            if eternity["phase"] == "reward_pending":
                if eternity["battle"] != {"floor": floor, "nodeId": node["index"], "stageId": node["stage"]}:
                    return self.unavailable_theme_action()
                endings["eternity"] = {"phase": "spent"}
            return super().rlv2_finishBattleReward()
        if eternity and node["stage"] == eternity_route.ETERNITY_BOSS:
            if (
                eternity["phase"] != "reconstructed" or floor not in (6, 7)
                or previous_destination != {"floor": floor, "zoneId": "zone_7", "stageId": eternity_route.ETERNITY_BOSS}
                or zone["id"] != "zone_7" or not has_route_relic(current, eternity_route.ETERNITY_FLUID)
                or accepted is None or accepted["won"] is not True or accepted["floor"] != floor
                or accepted["nodeId"] != node["index"] or accepted["stageId"] != node["stage"]
            ):
                return self.unavailable_theme_action()
            return super().rlv2_finishBattleReward()

        route = endings["abyss"]
        if captive := sami_abyss_after_urgent(
            route, **battle, has_roadnet=has_route_relic(current, sami_route.ABYSS_ROADNET),
        ):
            endings["abyss"] = captive
            self.show_opening_scene(sami_route.ABYSS_CAPTIVE)
            return

        destination = sami_ending_destination(
            **battle, zone_id=zone["id"],
            abyss_ready=sami_abyss_ready(route, (item["id"] for _, item in current["inventory"]["relic"])),
            eternity_ready=(
                (floor == 5 or previous_destination == {"floor": 6, "zoneId": "zone_6", "stageId": "ro3_b_6"})
                and eternity_route.sami_eternity_ready(
                    eternity, (item["id"] for _, item in current["inventory"]["relic"]),
                )
            ),
        )
        if destination is None:
            return super().rlv2_finishBattleReward()

        endings["destination"] = destination
        player["toEnding"] = "ro3_ending_4" if destination["stageId"] == eternity_route.ETERNITY_BOSS else "ro3_ending_3"
        player["chgEnding"] = true
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True)

    def replay_sami_continuation(self, current, endings):
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        destination = endings.get("destination")
        captive = opening_roguelike_pending(current, "SCENE")
        if position is not None and captive is not None and captive["content"]["scene"]["id"] == sami_route.ABYSS_CAPTIVE:
            self.replay_player_pending(player, position.copy())
            return
        trace = player["trace"]
        if (
            destination is None or cursor["zone"] != self.get_zone_idx(destination["floor"] - 1)
            or position is not None or player["state"] != "WAIT_MOVE" or len(player["pending"])
            or not len(trace) or trace[-1]["zone"] != cursor["zone"] - 1
        ):
            return
        zone_key = str(cursor["zone"])
        zone = current["map"]["zones"][zone_key]
        if zone["id"] != destination["zoneId"]:
            return
        self.replay_player_pending(player, None)
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
        delta["map"] = {"zones": {zone_key: copy_mission_state(zone)}}


class Rlv2Theme4BasicManager(Rlv2BasicManager):
    def __init__(self, player_data, theme_id, request_json, response):
        super().__init__(player_data, theme_id, request_json, response)
        self.shadow_result = None

    def rlv2_createGame(self):
        super().rlv2_createGame()
        if not self.player_data.is_opening:
            return
        current = self.player_data["rlv2"]["current"]
        outer = self.player_data["rlv2"]["outer"][self.theme_id]
        record = outer["record"]["endingCnt"]
        normal = record["NORMAL"] if "NORMAL" in record else {}
        talents = outer["buff"]["unlocked"]
        route = angel_route.sarkaz_angel_route(
            current["game"],
            cleared_default=sarkaz_route.DEFAULT_ENDING in normal and normal[sarkaz_route.DEFAULT_ENDING] > 0,
            has_reality=sarkaz_route.ANGEL_TALENT in talents and bool(talents[sarkaz_route.ANGEL_TALENT]),
        )
        if route is not None:
            self.save_angel_route(route)
        extra = self.player_data.extra_save.save_obj
        times = extra.get(NORMAL_ENDING_TIMES, {}).get(self.theme_id, {})
        lotus = lotus_route.sarkaz_lotus_route(
            current["game"], successful_ending_ts=max(times.values(), default=None),
            has_reality=sarkaz_route.ANGEL_TALENT in talents and bool(talents[sarkaz_route.ANGEL_TALENT]),
        )
        if lotus is not None:
            self.save_lotus_route(lotus)
        if impeccable := impeccable_route.sarkaz_impeccable_route(
            current["game"], successful_ending_ts=max(times.values(), default=None),
        ):
            self.save_impeccable_route(impeccable)

    def current_impeccable_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SARKAZ_IMPECCABLE)

    def save_impeccable_route(self, route):
        self.player_data.extra_save.save_obj[RUN_PROGRESS][SARKAZ_IMPECCABLE] = route

    def current_lotus_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SARKAZ_LOTUS)

    def save_lotus_route(self, route):
        self.player_data.extra_save.save_obj[RUN_PROGRESS][SARKAZ_LOTUS] = route

    def current_angel_route(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SARKAZ_ANGEL)

    def save_angel_route(self, route):
        self.player_data.extra_save.save_obj[RUN_PROGRESS][SARKAZ_ANGEL] = route

    def logical_floor(self, zone_index):
        portal = angel_route.sarkaz_angel_portal_context(self.current_angel_route(), zone_index=zone_index)
        return portal["floor"] if portal is not None else super().logical_floor(zone_index)

    def prepare_procedural_floor(self, zone, floor, types):
        angel, lotus = self.current_angel_route(), self.current_lotus_route()
        impeccable = self.current_impeccable_route()
        if impeccable and impeccable["phase"] == "finale" and impeccable["floor"] == floor:
            zone["id"] = "zone_8"
            sarkaz_route.put_route_finale(zone, self.get_node_idx, types["boss"], None, impeccable_route.FINALE_STAGE)
            return zone
        if floor == 3 and (angel or lotus):
            sarkaz_route.add_angel_sources(zone, self.get_node_idx)
        elif floor == 5 and lotus and lotus["phase"] == "petal":
            current = self.player_data["rlv2"]["current"]
            if has_route_relic(current, lotus_route.PETAL):
                sarkaz_route.put_route_finale(
                    zone, self.get_node_idx, types["boss"], sarkaz_route.EPILOGUE, sarkaz_route.DEFAULT_STAGE,
                )
                sarkaz_route.add_lotus_duel(zone, self.get_node_idx)
        elif floor == 6:
            if lotus and lotus["phase"] == "finale":
                zone["id"] = "zone_7"
                sarkaz_route.put_route_finale(zone, self.get_node_idx, types["boss"], None, lotus_route.FINALE_STAGE)
            elif angel and angel["phase"] == "finale":
                sarkaz_route.put_route_finale(zone, self.get_node_idx, types["boss"], None, angel_route.FINALE_BOSS)
        if impeccable:
            phase = impeccable["phase"]
            if floor == 3 and phase == "offered":
                sarkaz_route.add_impeccable_omen(zone, self.get_node_idx)
            if floor in sarkaz_route.IMPECCABLE_DONORS and phase == "prophecy":
                theme = opening_roguelike_theme(self.theme_id)
                sarkaz_route.add_impeccable_donor(zone, floor, self.get_node_idx, types, theme["stages"])
            if floor == 5 and phase in ("prophecy", "despair"):
                sarkaz_route.add_impeccable_forge(zone, self.get_node_idx)
        return zone

    def lotus_tail_context(self, current, scene_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        oath = sarkaz_route.formula()["rewardId"]
        crown = any(
            fact["kind"] == "choice_resolve" and fact["floor"] == 2 and fact["choiceId"] == sarkaz_route.CROWN_CHOICE
            for fact in facts
        )
        alchemy = (
            any(fact["kind"] == "alchemy" and fact["floor"] == 4 for fact in facts)
            and any(
                fact["kind"] == "item_gain" and fact.get("source") == "alchemy" and fact["itemId"] == oath
                for fact in facts
            )
        )
        return {
            "floor": self.logical_floor(current["player"]["cursor"]["zone"]), "scene_id": scene_id,
            "has_lotus": has_route_relic(current, lotus_route.LOTUS), "oath_confirmed": crown and alchemy,
            "has_oath": has_route_relic(current, oath),
        }

    def lotus_scene_choices(self, current, scene_id):
        lotus = self.current_lotus_route()
        if lotus is None:
            return None
        if scene_id == sarkaz_route.ANGEL_INPUT_SCENES[1]:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            choices = ["choice_leave"]
            if not progress.get(sarkaz_route.SACRIFICE_COMMIT):
                if self.current_angel_route() is not None:
                    choices.insert(0, "choice_ro4_sacrifice1_2")
                if lotus["phase"] == "offered":
                    choices.insert(0, "choice_ro4_sacrifice1_11")
            return choices
        if scene_id == sarkaz_route.LOTUS_DUEL_SCENE:
            return (
                ("choice_ro4_sala1_4", "choice_leave")
                if lotus["phase"] == "petal" and has_route_relic(current, lotus_route.PETAL)
                else ("choice_leave",)
            )
        if scene_id == lotus_route.EPILOGUE:
            return lotus_route.sarkaz_lotus_tail_choices(lotus, **self.lotus_tail_context(current, scene_id)) or None
        return sarkaz_route.LOTUS_SCENES.get(scene_id)

    def uses_angel_scene(self, scene_id):
        return (
            self.current_angel_route() is not None and scene_id in angel_route.SCENE_CHOICES
            or self.current_lotus_route() is not None and scene_id in ("scene_ro4_res5_enter", "scene_ro4_res5_1")
        )

    def is_opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        return (
            self.current_impeccable_route() is not None and scene_id in sarkaz_route.IMPECCABLE_SCENES
            or self.uses_angel_scene(scene_id) or self.lotus_scene_choices(current, scene_id) is not None
            or super().is_opening_scene(scene_id)
        )

    def opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if self.current_impeccable_route() is not None and scene_id in sarkaz_route.IMPECCABLE_SCENES:
            return self.impeccable_scene(current, scene_id)
        if choices := self.lotus_scene_choices(current, scene_id):
            return route_scene(
                self.theme_id, scene_id, choices, {"choice_ro4_sacrifice1_12": ((lotus_route.PETAL, 1),)},
                costs={"choice_ro4_sala1_4": ((lotus_route.IDEA, 2),)},
            )
        if self.uses_angel_scene(scene_id):
            return angel_route.sarkaz_angel_pending(scene_id)
        return super().opening_scene(scene_id)

    def impeccable_location(self, current):
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        return self.logical_floor(cursor["zone"]), zone["id"]

    def impeccable_scene(self, current, scene_id):
        rewards, costs = {}, {}
        if scene_id == sarkaz_route.IMPECCABLE_OMEN:
            choices = ("choice_ro4_fin3_1", "choice_ro4_fin3_2")
            rewards[choices[0]] = ((impeccable_route.PROPHECY, 1),)
        elif scene_id == sarkaz_route.IMPECCABLE_FORGE:
            route = self.current_impeccable_route()
            floor, zone_id = self.impeccable_location(current)
            plan = impeccable_route.sarkaz_impeccable_forge(
                route, floor=floor, zone_id=zone_id, scene_id=scene_id, choice_id="choice_ro4_fin4_1",
                fragments=copy_mission_state(current["module"]["fragment"]["fragments"]),
            )
            choices = ("choice_ro4_fin4_3",)
            if plan is not None:
                choices = ("choice_ro4_fin4_1", "choice_ro4_fin4_2", *choices)
                costs = {choice: ((impeccable_route.DESPAIR, 1),) for choice in choices[:2]}
                rewards[choices[0]] = tuple((item_id, 1) for item_id in plan["relicIds"])
        else:
            choices = ("choice_leave",)
        return route_scene(self.theme_id, scene_id, choices, rewards, costs=costs)

    def select_impeccable_scene(self, current, scene_id):
        choice = self.request_json.get("choice")
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        if choice not in pending or not pending[choice]:
            return self.unavailable_theme_action()
        floor, zone_id = self.impeccable_location(current)
        route = self.current_impeccable_route()
        node = self.get_current_node()
        expected = sarkaz_route.IMPECCABLE_OMEN if scene_id.startswith("scene_ro4_fin3") else sarkaz_route.IMPECCABLE_FORGE
        if "realContent" not in node or node["realContent"]["scene"] != expected:
            return self.unavailable_theme_action()

        fragment = current["module"]["fragment"]
        if choice in ("choice_leave", "choice_ro4_fin4_3"):
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            self.response["items"] = []
            return self.finish_opening_scene()
        if scene_id == sarkaz_route.IMPECCABLE_OMEN:
            plan = impeccable_route.sarkaz_impeccable_omen(
                route, floor=floor, zone_id=zone_id, scene_id=scene_id, choice_id=choice,
            )
        else:
            plan = impeccable_route.sarkaz_impeccable_forge(
                route, floor=floor, zone_id=zone_id, scene_id=scene_id, choice_id=choice,
                fragments=copy_mission_state(fragment["fragments"]),
            )
        if plan is None:
            return self.unavailable_theme_action()
        if plan.get("usedIds"):
            self.spend_sarkaz_fragments(fragment, plan)
        state = plan["state"]
        relic_ids = plan.get("relicIds", [])
        if plan.get("relicId"):
            relic_ids = [plan["relicId"]]
        if plan["randomRelic"]:
            theme = opening_roguelike_theme(self.theme_id)
            candidates = available_run_relics(theme, current["inventory"])
            if candidates:
                relic_ids = [sample(candidates, 1)[0][0]]

        items = []
        for item_id in relic_ids:
            slot = self.add_run_relic(item_id)
            if item_id == impeccable_route.PROPHECY:
                state["prophecyInstId"] = slot
            elif item_id == impeccable_route.FINAL_KEY:
                state["keyInstId"] = slot
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        self.save_impeccable_route(state)
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        self.show_opening_scene(plan["sceneId"])

    def replay_impeccable_choice(self, current):
        choice = self.request_json.get("choice")
        if choice not in ("choice_ro4_fin3_1", "choice_ro4_fin3_2", "choice_ro4_fin4_1", "choice_ro4_fin4_2"):
            return
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        player = current["player"]
        position = player["cursor"]["position"]
        if not facts or position is None:
            return
        last = facts[-1]
        floor = self.logical_floor(player["cursor"]["zone"])
        pending = opening_roguelike_pending(current, "SCENE")
        expected = opening_roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice or last["floor"] != floor
            or last["nodeId"] != self.get_current_node()["index"]
            or pending is None or pending["content"]["scene"]["id"] != expected
        ):
            return
        self.replay_player_pending(player, position.copy())
        delta = self.replay_delta["rlv2"]["current"]
        delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
        if choice in ("choice_ro4_fin4_1", "choice_ro4_fin4_2"):
            delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
        self.response["items"] = []
        return self.movement_response()

    def spend_sarkaz_fragments(self, fragment, order):
        for index in order["usedIds"]:
            fragment["fragments"][index]["used"] = True
        fragment["totalWeight"] -= order["spentWeight"]

    def rlv2_rerollNode(self):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        cursor = player["cursor"]
        node_id = str(self.request_json.get("nodeIndex", ""))
        route = self.current_angel_route()
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if (
            route is None or cursor["zone"] != self.get_zone_idx(angel_route.PORTAL_FLOOR - 1)
            or progress.get(sarkaz_route.SACRIFICE_COMMIT) == "lotus"
        ):
            return self.unavailable_theme_action()
        zone_key = str(cursor["zone"])
        nodes = current["map"]["zones"][zone_key]["nodes"]
        if cursor["position"] is None or node_id not in nodes or not self.can_move(nodes[node_id]["pos"].copy()):
            return self.unavailable_theme_action()

        target = nodes[node_id]
        fragment = current["module"]["fragment"]
        if route["phase"] == "revealed" and node_id == route["nodeId"]:
            self.replay_delta = {"rlv2": {"current": {
                "map": {"zones": {zone_key: {"nodes": {node_id: copy_mission_state(target)}}}},
                "module": {"fragment": {
                    "totalWeight": fragment["totalWeight"],
                    "fragments": copy_mission_state(fragment["fragments"]),
                }},
            }}}
            return self.movement_response(deleted={"rlv2": {"current": {
                "map": {"zones": {zone_key: {"nodes": {node_id: ["stage"]}}}},
            }}})

        valid_target = (
            target["type"] == self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            and "stage" in target and "realContent" not in target
            and not any(
                step["zone"] == cursor["zone"] and step["position"].copy() == target["pos"].copy()
                for _, step in player["trace"]
            )
        )
        order = angel_route.sarkaz_angel_reroll(
            route, floor=self.logical_floor(cursor["zone"]), node_id=node_id, valid_target=valid_target,
            has_horn=has_route_relic(current, angel_route.HORN),
            fragments=copy_mission_state(fragment["fragments"]),
        )
        if order is None:
            return self.unavailable_theme_action()
        self.spend_sarkaz_fragments(fragment, order)
        self.save_angel_route(order["state"])
        # The source table labels this STORY_HIDDEN. The local scene uses the existing story node.
        put_scene(target, STORY, order["sceneId"])
        self.record_node_fact("node_reroll", targetNodeId=node_id, fragmentIds=order["usedIds"])

    def rlv2_selectChoice(self):
        current = self.player_data["rlv2"]["current"]
        if self.current_impeccable_route() is not None and (replay := self.replay_impeccable_choice(current)):
            return replay
        if self.current_lotus_route() is not None and (replay := self.replay_lotus_choice(current)):
            return replay
        route = self.current_angel_route()
        if route is not None:
            current = self.player_data["rlv2"]["current"]
            player = current["player"]
            cursor = player["cursor"]
            choice = self.request_json.get("choice")
            pending = opening_roguelike_pending(current, "SCENE")
            if (
                choice == "choice_ro4_eportal1_1" and route["phase"] == "paid" and pending is not None
                and pending["content"]["scene"]["id"] == "scene_ro4_eportal1_1"
                and cursor["zone"] == self.get_zone_idx(angel_route.PORTAL_FLOOR - 1)
                and cursor["position"] is not None and self.get_current_node()["index"] == route["nodeId"]
            ):
                self.response["items"] = []
                self.replay_player_pending(player, cursor["position"].copy())
                delta = self.replay_delta["rlv2"]["current"]
                delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
                return self.movement_response()
            if (
                choice == "choice_ro4_eportal1_3" and route["phase"] == "in_portal"
                and cursor["zone"] == angel_route.PORTAL_INDEX and cursor["position"] is None
                and player["state"] == "WAIT_MOVE" and not len(player["pending"])
            ):
                self.response["items"] = []
                self.replay_angel_zone(current)
                return self.movement_response()
        return super().rlv2_selectChoice()

    def select_opening_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        if self.current_impeccable_route() is not None and scene_id in sarkaz_route.IMPECCABLE_SCENES:
            return self.select_impeccable_scene(current, scene_id)
        if self.lotus_scene_choices(current, scene_id) is not None:
            return self.select_lotus_scene(current, scene_id)
        if not self.uses_angel_scene(scene_id):
            return super().select_opening_scene(scene_id)
        route = self.current_angel_route()
        player = current["player"]
        cursor = player["cursor"]
        choice = self.request_json.get("choice")
        scene = opening_roguelike_pending(current, "SCENE")["content"]["scene"]
        if choice not in scene["choices"] or not scene["choices"][choice]:
            return self.unavailable_theme_action()
        floor = self.logical_floor(cursor["zone"])
        node_id = self.get_current_node()["index"]
        fragment = current["module"]["fragment"]
        if choice == "choice_ro4_eportal1_1":
            order = angel_route.sarkaz_angel_pay_portal(
                route, floor=floor, node_id=node_id, choice=choice,
                fragments=copy_mission_state(fragment["fragments"]),
            )
            if order is None:
                return self.unavailable_theme_action()
            self.spend_sarkaz_fragments(fragment, order)
            self.save_angel_route(order["state"])
        elif choice == "choice_ro4_eportal1_3":
            node_types = {
                "shop": self.get_node_type_int(self.theme_id, self.NodeType.SHOP),
                "elite": self.get_node_type_int(self.theme_id, self.NodeType.ELITE_BATTLE),
                "boss": self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE),
                "story": STORY,
            }
            plan = angel_route.sarkaz_angel_enter_portal(
                route, floor=floor, node_id=node_id, choice=choice,
                parent_cursor=copy_mission_state(cursor), node_types=node_types,
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            self.response["items"] = []
            self.save_angel_route(plan["state"])
            current["map"]["zones"][str(angel_route.PORTAL_INDEX)] = plan["zone"]
            self.move_angel_cursor(player, plan["cursor"])
            return
        elif scene_id == "scene_ro4_end2_2" and choice == "choice_leave":
            plan = angel_route.sarkaz_angel_exit_portal(route, zone_index=cursor["zone"], node_id=node_id, declined=True)
            if plan is None:
                return self.unavailable_theme_action()
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            self.response["items"] = []
            record_opening_roguelike_visit(self.player_data)
            self.return_from_angel_portal(player, plan)
            return

        items = angel_route.sarkaz_angel_pending(scene_id)["content"]["scene"]["choiceAdditional"][choice]["rewards"]
        for item in items:
            if item["type"] == "FRAGMENT":
                for _ in range(item["count"]):
                    sarkaz_route.add_fragment(current, item["id"], int(faketime()))
            else:
                self.add_run_relic(item["id"])
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        if next_scene := opening_roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]:
            self.show_opening_scene(next_scene)
        else:
            self.finish_opening_scene()

    def select_lotus_scene(self, current, scene_id):
        choice = self.request_json.get("choice")
        player = current["player"]
        cursor = player["cursor"]
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        if choice not in pending or not pending[choice]:
            return self.unavailable_theme_action()
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        route = progress[SARKAZ_LOTUS]
        floor = self.logical_floor(cursor["zone"])
        node = self.get_current_node()
        next_scene = opening_roguelike_theme(self.theme_id)["choices"][choice]["nextSceneId"]
        items = []
        if choice == "choice_ro4_sacrifice1_2":
            if progress.get(sarkaz_route.SACRIFICE_COMMIT) is not None:
                return self.unavailable_theme_action()
            progress[sarkaz_route.SACRIFICE_COMMIT] = "angel"
        elif choice in ("choice_ro4_sacrifice1_11", "choice_ro4_sacrifice1_12"):
            prop = player["property"]
            plan = lotus_route.sarkaz_lotus_petal(
                route, floor=floor, scene_id=scene_id, choice=choice,
                committed=progress.get(sarkaz_route.SACRIFICE_COMMIT), gold=prop["gold"],
            )
            if plan is None:
                return self.unavailable_theme_action()
            progress[sarkaz_route.SACRIFICE_COMMIT] = "lotus"
            self.save_lotus_route(plan["state"])
            prop["gold"] -= plan["goldCost"]
            if item_id := plan["relicId"]:
                self.add_run_relic(item_id)
                items.append({"id": item_id, "count": 1, "type": "RELIC"})
        elif choice == "choice_ro4_sala1_4":
            fragment = current["module"]["fragment"]
            plan = lotus_route.sarkaz_lotus_pay_duel(
                route, floor=floor, scene_id=scene_id, node_id=node["index"], choice=choice,
                has_petal=has_route_relic(current, lotus_route.PETAL), fragments=copy_mission_state(fragment["fragments"]),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.spend_sarkaz_fragments(fragment, plan)
            self.save_lotus_route(plan["state"])
        elif choice == "choice_ro4_sala1_5":
            plan = lotus_route.sarkaz_lotus_open_duel(
                route, floor=floor, scene_id=scene_id, node_id=node["index"], choice=choice,
                has_petal=has_route_relic(current, lotus_route.PETAL),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.save_lotus_route(plan["state"])
            node["stage"] = plan["stageId"]
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.DUEL)
            del node["realContent"]
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            progress["awaiting_battle"] = True
        elif choice in lotus_route.HARD_TAIL:
            zone = current["map"]["zones"][str(cursor["zone"])]
            following = node["next"][0]
            boss = zone["nodes"][self.get_node_idx(following["x"], following["y"])]
            plan = lotus_route.sarkaz_lotus_choose_tail(
                route, choice=choice, boss_stage_id=boss["stage"], **self.lotus_tail_context(current, scene_id),
            )
            if plan is None:
                return self.unavailable_theme_action()
            self.save_lotus_route(plan["state"])
            boss["stage"] = plan["stageId"]
            items.append({"id": plan["featureId"], "count": 1, "type": "FEATURE"})

        for item in items:
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.response["items"] = items
        if choice == "choice_ro4_sala1_5":
            return
        if next_scene:
            self.show_opening_scene(next_scene)
        else:
            self.finish_opening_scene()

    def replay_lotus_choice(self, current):
        choice = self.request_json.get("choice")
        next_scene = sarkaz_route.LOTUS_CHOICE_FOLLOWUP.get(choice)
        if next_scene is None and choice != "choice_ro4_sala1_5":
            return
        player = current["player"]
        cursor = player["cursor"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        if not facts or cursor["position"] is None:
            return
        node = self.get_current_node()
        last = facts[-1]
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice
            or last["floor"] != self.logical_floor(cursor["zone"]) or last["nodeId"] != node["index"]
        ):
            return
        deleted = None
        if next_scene:
            pending = opening_roguelike_pending(current, "SCENE")
            if pending is None or pending["content"]["scene"]["id"] != next_scene:
                return
        else:
            if (
                player["state"] != "WAIT_MOVE" or not progress.get("awaiting_battle")
                or "stage" not in node or node["stage"] != lotus_route.DUEL_STAGE
            ):
                return
            deleted = {"rlv2": {"current": {"map": {"zones": {
                str(cursor["zone"]): {"nodes": {node["index"]: ["realContent"]}},
            }}}}}
        self.replay_angel_zone(current)
        delta = self.replay_delta["rlv2"]["current"]
        if choice == "choice_ro4_sacrifice1_12":
            delta["player"]["property"] = {"gold": player["property"]["gold"]}
            delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
        elif choice == "choice_ro4_sala1_4":
            delta["module"] = {"fragment": copy_mission_state(current["module"]["fragment"])}
        self.response["items"] = []
        return self.movement_response(deleted=deleted)

    def impeccable_battle_context(self, current, stage_id):
        floor, zone_id = self.impeccable_location(current)
        return {"floor": floor, "zoneId": zone_id, "nodeId": self.get_current_node()["index"], "stageId": stage_id}

    def rlv2_moveAndBattleStart(self):
        super().rlv2_moveAndBattleStart()
        route = self.current_impeccable_route()
        if route is None or self.replay_delta is not None or "battleId" not in self.response:
            return
        current = self.player_data["rlv2"]["current"]
        stage_id = self.get_current_node()["stage"]
        context = self.impeccable_battle_context(current, stage_id)
        donor = sarkaz_route.IMPECCABLE_DONORS.get(context["floor"])
        if donor is None or self.get_current_node()["pos"].copy() != donor[1]:
            return
        projection = impeccable_route.sarkaz_impeccable_shadow_start(
            route, floor=context["floor"], zone_id=context["zoneId"], node_id=context["nodeId"], stage_id=stage_id,
            relics=copy_mission_state(current["inventory"]["relic"]),
        )
        if projection is None:
            return
        pending = current["player"]["pending"].copy()
        battle = pending[0]["content"]["battle"]
        binding = projection["binding"]
        battle["shadowHpBp"] = binding["shadowHpBp"]
        theme = opening_roguelike_theme(self.theme_id)
        battle["unKeepBuff"].extend(
            buff.copy() for _, buff in theme["relics"][impeccable_route.PROPHECY]["buffs"]
            if buff["key"] == "level_hidden_group_enable"
        )
        route["battle"] = binding
        current["player"]["pending"] = pending

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        route = self.current_impeccable_route()
        if route and route["phase"] == "finale" and self.request_json.get("stageId") == impeccable_route.FINALE_STAGE:
            current = self.player_data["rlv2"]["current"]
            if has_route_relic(current, impeccable_route.FRAMEWORK):
                theme = opening_roguelike_theme(self.theme_id)
                buffs.extend(
                    buff.copy() for _, buff in theme["relics"][impeccable_route.FRAMEWORK]["buffs"]
                    if buff["key"] == "level_hidden_group_enable"
                )
        return buffs

    def read_opening_battle_result(self, current, pending, stage_id):
        battle = pending["content"]["battle"]
        if "shadowHpBp" in battle:
            route = self.current_impeccable_route()
            binding = route.get("battle") if route is not None else None
            context = self.impeccable_battle_context(current, stage_id)
            if not binding or any(binding[key] != value for key, value in context.items()):
                return None, None
            if binding["shadowHpBp"] != battle["shadowHpBp"]:
                return None, None
            decoded = opening_roguelike_battle_result(
                self.player_data, self.request_json, stage_id, shadow_seed=battle["seed"],
            )
            if decoded is None or decoded[4] is None:
                return decoded, None
            self.shadow_result = impeccable_route.sarkaz_impeccable_shadow_result(
                route, binding=binding, won=decoded[0], observation=decoded[4],
                relics=copy_mission_state(current["inventory"]["relic"]),
            )
            return (decoded, None) if self.shadow_result is not None else (None, None)

        route = self.current_lotus_route()
        if route is None or stage_id != lotus_route.DUEL_STAGE:
            return super().read_opening_battle_result(current, pending, stage_id)
        game = current["game"]
        if (
            game["mode"] != "NORMAL" or game["modeGrade"] != 0 or game["predefined"] is not None
            or route.get("phase") != "duel" or battle["state"] != 1
        ):
            return None, None
        decoded = opening_roguelike_battle_result(
            self.player_data, self.request_json, stage_id, duel_seed=battle["seed"],
        )
        if decoded is None:
            return None, None
        player = current["player"]
        plan = lotus_route.sarkaz_lotus_duel_result(
            route, floor=self.logical_floor(player["cursor"]["zone"]), node_id=self.get_current_node()["index"],
            has_petal=has_route_relic(current, lotus_route.PETAL), won=decoded[0], observation=decoded[4],
        )
        return (decoded, plan) if plan is not None else (None, None)

    def apply_special_opening_battle(self, plan, reward):
        self.save_lotus_route(plan["state"])
        if item := plan["relicId"]:
            reward["rewards"].append({"index": 0, "done": False, "items": [{"sub": 0, "id": item, "count": 1}]})
        self.queue_battle_reward(reward)

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        route = self.current_impeccable_route()
        plan = self.shadow_result
        if route is not None and route.get("battle") and route["phase"] == "prophecy":
            if route["battle"]["stageId"] == stage_id:
                route.pop("battle")
        if plan is None or plan["kind"] == "no_effect":
            return None
        self.save_impeccable_route(plan["state"])
        if plan["kind"] == "defeated":
            del current["inventory"]["relic"][plan["removeRelicInstId"]]
            return plan["rewardItemId"]

        item_id = sarkaz_route.SHADOW_ESCAPE_RELIC
        if has_route_relic(current, item_id):
            return None
        for group in reward["rewards"]:
            group["items"] = [item for item in group["items"] if item["id"] != item_id]
        reward["rewards"] = [group for group in reward["rewards"] if group["items"]]
        return item_id

    def accept_opening_battle_reward(self, current, reward):
        impeccable = self.current_impeccable_route()
        if impeccable is not None and reward["id"] == impeccable_route.DESPAIR:
            node = self.get_current_node()
            battle = self.impeccable_battle_context(current, node["stage"])
            if impeccable["phase"] != "reward_pending" or impeccable["battle"] != battle:
                return False
            instance = sarkaz_route.add_fragment(current, reward["id"], int(faketime()))
            fragment = current["module"]["fragment"]["fragments"][instance].copy()
            claim = impeccable_route.sarkaz_impeccable_claim(impeccable, battle=battle, fragment=fragment)
            if claim is None:
                raise RuntimeError("Sarkaz shadow reward lost its accepted fragment")
            self.save_impeccable_route(claim)
            self.record_node_fact("shadow_despair_claim", stageId=node["stage"], fragmentInstId=instance)
            return True

        route = self.current_lotus_route()
        if route is None or reward["id"] != lotus_route.LOTUS:
            return super().accept_opening_battle_reward(current, reward)
        node = self.get_current_node()
        cursor = current["player"]["cursor"]
        if "stage" not in node or node["stage"] != lotus_route.DUEL_STAGE:
            return False
        claimed = lotus_route.sarkaz_lotus_claim_duel(
            route, floor=self.logical_floor(cursor["zone"]), node_id=node["index"], reward_id=reward["id"],
        )
        if claimed is None:
            return False
        self.save_lotus_route(claimed)
        return True

    def move_angel_cursor(self, player, cursor):
        player["cursor"] = cursor
        player["state"] = "WAIT_MOVE"
        player["pending"] = []

    def return_from_angel_portal(self, player, plan):
        self.save_angel_route({**plan["state"], "parentCursor": plan["cursor"]})
        self.move_angel_cursor(player, plan["cursor"])

    def replay_angel_zone(self, current):
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        self.replay_player_pending(player, position.copy() if position is not None else None)
        zone_key = str(cursor["zone"])
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
        delta["map"] = {"zones": {zone_key: copy_mission_state(current["map"]["zones"][zone_key])}}

    def replay_angel_reward(self, current, route):
        player = current["player"]
        cursor = player["cursor"]
        if player["state"] != "WAIT_MOVE" or len(player["pending"]):
            return
        if (
            route["phase"] == "returned" and copy_mission_state(cursor) == route.get("parentCursor")
            or route["phase"] == "finale" and cursor["zone"] == self.get_zone_idx(5) and cursor["position"] is None
        ):
            self.replay_angel_zone(current)

    def rlv2_finishBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        if (impeccable := self.current_impeccable_route()) is not None:
            if self.finish_impeccable_reward(current, impeccable):
                return
        if (lotus := self.current_lotus_route()) is not None and self.finish_lotus_reward(current, lotus):
            return
        route = self.current_angel_route()
        if route is None:
            return super().rlv2_finishBattleReward()
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            return self.replay_angel_reward(current, route)

        player = current["player"]
        cursor = player["cursor"]
        node = self.get_current_node()
        floor = self.logical_floor(cursor["zone"])
        stage_id = node["stage"]
        won = self.accepted_sarkaz_win(floor, node)
        if cursor["zone"] == angel_route.PORTAL_INDEX and stage_id == angel_route.PORTAL_BOSS:
            returned = angel_route.sarkaz_angel_exit_portal(
                route, zone_index=cursor["zone"], node_id=node["index"], stage_id=stage_id, accepted_win=won,
            )
            if returned is None:
                return self.unavailable_theme_action()
            self.return_from_angel_portal(player, returned)
            return

        marked_finale = route["phase"] == "finale" and stage_id == angel_route.FINALE_BOSS
        if marked_finale:
            zone = current["map"]["zones"][str(cursor["zone"])]
            if floor != 6 or zone["id"] != "zone_6" or not won:
                return self.unavailable_theme_action()
        plan = angel_route.sarkaz_angel_boss_advance(
            route, floor=floor, stage_id=stage_id, accepted_win=won,
            has_time_and_light=has_route_relic(current, angel_route.TIME_AND_LIGHT),
            has_final_key=has_route_relic(current, sarkaz_route.ANGEL_FINAL_KEY),
        )
        if plan is None:
            if not marked_finale:
                return super().rlv2_finishBattleReward()
            if not route.get("fallbackEnding"):
                return self.unavailable_theme_action()
            queue_opening_roguelike_settlement(self.player_data, route["fallbackEnding"])
            return
        if plan["kind"] == "settle":
            queue_opening_roguelike_settlement(self.player_data, plan["endingId"])
            return

        fallback = opening_roguelike_boss_ending(self.theme_id, stage_id, player["toEnding"])
        self.save_angel_route({**plan["state"], "fallbackEnding": fallback})
        player["toEnding"] = plan["endingId"]
        player["chgEnding"] = true
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True)

    def accepted_sarkaz_battle(self):
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        return next((fact for fact in reversed(facts) if fact["kind"] == "battle_finish"), None)

    def accepted_sarkaz_win(self, floor, node):
        latest = self.accepted_sarkaz_battle()
        return bool(
            latest is not None and latest["won"] is True and latest["floor"] == floor
            and latest["nodeId"] == node["index"] and latest["stageId"] == node["stage"]
        )

    def impeccable_predecessor(self, current, floor, zone_id, node, won):
        if floor != 5 or not won:
            return None, None
        stage_id = node["stage"]
        lotus = lotus_route.sarkaz_lotus_boss_advance(
            self.current_lotus_route(), floor=floor, zone_id=zone_id, stage_id=stage_id,
            accepted_win=won, reward_confirmed=True, has_lotus=has_route_relic(current, lotus_route.LOTUS),
            has_final_key=False,
        )
        if lotus and lotus["kind"] == "advance":
            return {"route": "lotus", "stageId": stage_id}, lotus
        if zone_id != "zone_5":
            return None, None
        angel = angel_route.sarkaz_angel_boss_advance(
            self.current_angel_route(), floor=floor, stage_id=stage_id, accepted_win=won,
            has_time_and_light=has_route_relic(current, angel_route.TIME_AND_LIGHT), has_final_key=False,
        )
        if angel and angel["kind"] == "advance":
            return {"route": "angel", "stageId": stage_id}, angel
        return None, None

    def finish_impeccable_reward(self, current, route):
        player = current["player"]
        cursor = player["cursor"]
        pending = opening_roguelike_pending(current, "BATTLE_REWARD")
        if pending is None and route["phase"] not in ("intermediate", "finale"):
            return False
        floor, zone_id = self.impeccable_location(current)
        if pending is None:
            trace = player["trace"]
            expected_zone = route.get("zoneId") if route["phase"] == "intermediate" else "zone_8"
            if (
                route["phase"] in ("intermediate", "finale") and zone_id == expected_zone
                and cursor["position"] is None and player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and len(trace) and trace[-1]["zone"] == cursor["zone"] - 1
            ):
                self.replay_angel_zone(current)
                return True
            return False

        node = self.get_current_node()
        stage_id = node["stage"]
        if route["phase"] == "reward_pending" and route["battle"] == self.impeccable_battle_context(current, stage_id):
            self.save_impeccable_route({"phase": "spent"})
            return False
        relics = current["inventory"]["relic"]
        key_slot = route.get("keyInstId")
        key_held = key_slot is not None and key_slot in relics and relics[key_slot]["id"] == impeccable_route.FINAL_KEY
        predecessor, branch = None, None
        if route["phase"] == "forged" and key_held:
            predecessor, branch = self.impeccable_predecessor(
                current, floor, zone_id, node, self.accepted_sarkaz_win(floor, node),
            )
        plan = impeccable_route.sarkaz_impeccable_boss_advance(
            route, floor=floor, zone_id=zone_id, node_id=node["index"], stage_id=stage_id,
            accepted_battle=self.accepted_sarkaz_battle(), reward_confirmed=True,
            has_final_key=key_held, predecessor=predecessor,
        )
        if plan is None:
            return False
        if plan["kind"] == "blocked":
            self.unavailable_theme_action()
        elif plan["kind"] == "settle":
            queue_opening_roguelike_settlement(self.player_data, plan["endingId"])
        else:
            self.save_impeccable_route({**plan["state"], "keyInstId": key_slot})
            ending = impeccable_route.ENDING
            if plan["kind"] == "intermediate":
                ending = branch["endingId"]
                if plan["predecessor"] == "angel":
                    fallback = opening_roguelike_boss_ending(self.theme_id, stage_id, player["toEnding"])
                    self.save_angel_route({**branch["state"], "fallbackEnding": fallback})
                else:
                    self.save_lotus_route(branch["state"])
            player["toEnding"] = ending
            player["chgEnding"] = true
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node(advance_floor=True)
        return True

    def finish_lotus_reward(self, current, route):
        player = current["player"]
        cursor = player["cursor"]
        floor = self.logical_floor(cursor["zone"])
        if opening_roguelike_pending(current, "BATTLE_REWARD") is None:
            if (
                route["phase"] == "finale" and floor == 6 and cursor["position"] is None
                and player["state"] == "WAIT_MOVE" and not len(player["pending"])
                and current["map"]["zones"][str(cursor["zone"])]["id"] == "zone_7"
            ):
                self.replay_angel_zone(current)
                return True
            return False

        node = self.get_current_node()
        stage_id = node["stage"]
        if (
            stage_id == lotus_route.DUEL_STAGE and floor == 5 and route.get("nodeId") == node["index"]
            and route["phase"] in ("duel_done", "duel_reward", "awarded")
        ):
            if route["phase"] == "duel_reward":
                self.save_lotus_route({"phase": "duel_done", "nodeId": node["index"]})
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node()
            return True

        zone = current["map"]["zones"][str(cursor["zone"])]
        plan = lotus_route.sarkaz_lotus_boss_advance(
            route, floor=floor, zone_id=zone["id"], stage_id=stage_id,
            accepted_win=self.accepted_sarkaz_win(floor, node), reward_confirmed=True,
            has_lotus=has_route_relic(current, lotus_route.LOTUS),
            has_final_key=has_route_relic(current, sarkaz_route.ANGEL_FINAL_KEY),
        )
        if plan is None:
            if route["phase"] == "finale" and stage_id == lotus_route.FINALE_STAGE:
                self.unavailable_theme_action()
                return True
            return False
        if plan["kind"] == "blocked":
            self.unavailable_theme_action()
        elif plan["kind"] == "settle":
            queue_opening_roguelike_settlement(self.player_data, plan["endingId"])
        else:
            self.save_lotus_route(plan["state"])
            player["toEnding"] = plan["endingId"]
            player["chgEnding"] = true
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node(advance_floor=True)
        return True

    def get_stage_buff_lst(self, floor_difficulty):
        stage_id = self.request_json["stageId"]

        stage_floor = self.get_stage_floor(stage_id)

        stage_buff_lst = []

        floor_difficulty_rate = 1 + 0.01 * floor_difficulty

        stage_buff_lst += [
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_atk_down"},
                    {"key": "atk", "value": floor_difficulty_rate},
                ],
            },
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_max_hp_down"},
                    {"key": "max_hp", "value": floor_difficulty_rate},
                    {
                        "key": "selector.enemy_exclude",
                        "valueStr": "enemy_1196_msfyin_2|enemy_1200_msfjin_2|enemy_1202_msfzhi_2|enemy_1208_msfji_2|enemy_1210_msfden_2|enemy_1198_msfshu_2",
                    },
                    {"key": "selector.profession", "valueStr": "none"},
                ],
            },
        ]

        for i in range(stage_floor):
            stage_buff_lst += [
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_atk_down"},
                        {"key": "atk", "value": floor_difficulty_rate},
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": floor_difficulty_rate},
                        {
                            "key": "selector.enemy_exclude",
                            "valueStr": "enemy_1196_msfyin_2|enemy_1200_msfjin_2|enemy_1202_msfzhi_2|enemy_1208_msfji_2|enemy_1210_msfden_2|enemy_1198_msfshu_2",
                        },
                        {"key": "selector.profession", "valueStr": "none"},
                    ],
                },
            ]
        return stage_buff_lst


class Rlv2Theme5BasicManager(YanOpeningRoute, Rlv2BasicManager):
    def rlv2_createGame(self):
        super().rlv2_createGame()
        if not self.player_data.is_opening or self.request_json["mode"] not in (MONTH_TEAM, "CHALLENGE"):
            self.player_data["rlv2"]["current"]["player"]["property"]["gold"] = 500

    def get_raidian_buff_lst(self, stage_floor):
        raidian_buff_lst = []

        if stage_floor > 1:
            stage_floor -= 1

            raidian_buff_lst += [
                {
                    "key": "char_attribute_add",
                    "blackboard": [
                        {"key": "max_deploy_count", "value": 2},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
            ]

        if stage_floor > 1:
            stage_floor -= 1

            raidian_buff_lst += [
                {
                    "key": "char_attribute_add",
                    "blackboard": [
                        {"key": "attack_speed", "value": 35},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
            ]

        if stage_floor > 1:
            stage_floor -= 1

            raidian_buff_lst += [
                {
                    "key": "deck_card_buff",
                    "blackboard": [
                        {"key": "dont_occupy_deploy_cnt", "value": 1},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
                {
                    "key": "char_ability_new_at_root",
                    "blackboard": [
                        {"key": "key", "valueStr": "rogue_2_occupy_zero[token]"},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
            ]

        return raidian_buff_lst

    def get_unkeep_buff(self):
        unkeep_buff = super().get_unkeep_buff()

        stage_id = self.request_json["stageId"]
        stage_floor = self.get_stage_floor(stage_id)

        raidian_buff_lst = self.get_raidian_buff_lst(stage_floor)

        unkeep_buff += raidian_buff_lst

        return unkeep_buff

    def get_stage_buff_lst(self, floor_difficulty):
        stage_id = self.request_json["stageId"]

        stage_floor = self.get_stage_floor(stage_id)

        stage_buff_lst = []

        floor_difficulty_rate = 1 + 0.01 * floor_difficulty

        stage_buff_lst += [
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_atk_down"},
                    {"key": "atk", "value": floor_difficulty_rate},
                    {
                        "key": "selector.enemy_exclude",
                        "valueStr": "enemy_10061_cjglon|enemy_10062_cjblon",
                    },
                ],
            },
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_max_hp_down"},
                    {"key": "max_hp", "value": floor_difficulty_rate},
                    {
                        "key": "selector.enemy_exclude",
                        "valueStr": "enemy_1196_msfyin|enemy_1196_msfyin_2|enemy_1198_msfshu|enemy_1198_msfshu_2|enemy_1200_msfjin|enemy_1200_msfjin_2|enemy_1202_msfzhi|enemy_1202_msfzhi_2|enemy_1204_msfhu|enemy_1204_msfhu_2|enemy_1206_msfpin|enemy_1206_msfpin_2|enemy_1208_msfji|enemy_1208_msfji_2|enemy_1210_msfden|enemy_1210_msfden_2|enemy_10059_cjgfod|enemy_10060_cjbfod|enemy_2121_dyspl2|enemy_2101_dyspll",
                    },
                ],
            },
        ]

        for i in range(stage_floor):
            stage_buff_lst += [
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_atk_down"},
                        {"key": "atk", "value": floor_difficulty_rate},
                        {
                            "key": "selector.enemy_exclude",
                            "valueStr": "enemy_10061_cjglon|enemy_10062_cjblon",
                        },
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": floor_difficulty_rate},
                        {
                            "key": "selector.enemy_exclude",
                            "valueStr": "enemy_1196_msfyin|enemy_1196_msfyin_2|enemy_1198_msfshu|enemy_1198_msfshu_2|enemy_1200_msfjin|enemy_1200_msfjin_2|enemy_1202_msfzhi|enemy_1202_msfzhi_2|enemy_1204_msfhu|enemy_1204_msfhu_2|enemy_1206_msfpin|enemy_1206_msfpin_2|enemy_1208_msfji|enemy_1208_msfji_2|enemy_1210_msfden|enemy_1210_msfden_2|enemy_10059_cjgfod|enemy_10060_cjbfod|enemy_2121_dyspl2|enemy_2101_dyspll",
                        },
                    ],
                },
            ]
        return stage_buff_lst


class Rlv2Theme6BasicManager(Rlv2BasicManager):
    def __init__(self, player_data, theme_id, request_json, response):
        super().__init__(player_data, theme_id, request_json, response)
        self.vehicle_landing = None
        self.vehicle_replay_deleted = None

    def rlv2_finishEvent(self):
        current = self.player_data["rlv2"]["current"]
        if (
            self.procedural_seed() is not None and not len(current["map"]["zones"])
            and current["game"]["mode"] == "NORMAL"
        ):
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            record = self.player_data["rlv2"]["outer"][self.theme_id]["record"].copy()
            progress[BLACKFLOW_RULES] = {"betaUnlocked": blackflow_route_unlocked(record)}
        if not super().rlv2_finishEvent():
            return

        if self.has_blackflow_route() and current["game"]["predefined"] is None:
            current["module"]["scrap"] = new_blackflow_scrap(self.player_data)
        else:
            current["module"]["scrap"] = {
                "activeVehicle": {"isWalk": false, "instId": "s_1"},
                "inventory": {
                    "s_1": {
                        "instId": "s_1",
                        "id": "rogue_6_scrap_M_11",
                        "value": 1,
                        "useCnt": 3,
                        "ts": 1700000000,
                    },
                },
                "limit": 10,
            }

        steps = 999
        if self.has_blackflow_route():
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            wings = has_opening_blackflow_life_game_node(progress, BLACKFLOW_WINGS)
            steps = BLACKFLOW_STEPS[1] + int(wings)
        grid_zone_obj = {"zones": {}, "stepRemain": steps, "needConfirmStepZero": false}
        map_obj = self.player_data["rlv2"]["current"]["map"]["zones"]

        for _, zone_obj in map_obj:
            grid_zone_obj["zones"][zone_obj["id"]] = opening_grid_floor(
                node_id for node_id, _ in zone_obj["nodes"]
            )

        self.player_data["rlv2"]["current"]["module"]["gridZone"] = grid_zone_obj

        self.player_data["rlv2"]["current"]["player"]["cursor"]["position"] = {
            "x": 0,
            "y": 0,
        }

    def prepare_procedural_floor(self, zone, floor, types):
        if self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            if floor == 1 and current["game"]["mode"] == "NORMAL" and not current["game"]["predefined"]:
                progress[BLACKFLOW_ENDINGS] = None
            if floor == BLACKFLOW_ENDING_FLOOR and (destination := blackflow_ending_destination(progress)):
                return blackflow_ending_floor(
                    zone["index"], destination, self.get_node_idx,
                    empty_type=GRID_EMPTY, boss_type=types["boss"],
                )
            prepare_blackflow_floor(
                zone, floor, has_blackflow_beta(current["inventory"]), self.get_node_idx,
            )
            sun = progress.get(sun_route.BLACKFLOW_SUN)
            if floor in (1, 2) and sun and sun["phase"] == "offered":
                add_blackflow_sun_exit(zone)
            if floor == 3 and sun:
                boss = zone["nodes"][self.get_node_idx(4, 0)]
                plan = sun_route.blackflow_sun_floor(
                    sun, floor=floor, middle_stage_id=boss["stage"],
                    relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
                )
                if plan is not None:
                    add_blackflow_sun_island(zone, plan, self.get_node_idx, types["battle"])
            if (
                floor == EXPEDITION_FLOOR and BLACKFLOW_EXPEDITION in progress
                and not self.has_sun_prayer(current)
            ):
                add_blackflow_scout(zone, self.get_node_idx)
            warehouse = progress.get(BLACKFLOW_STORAGE_WEATHER)
            if warehouse is not None and warehouse["version"] == 1:
                if floor == 2 and zone["id"] == "zone_2":
                    merchant_id = self.get_node_idx(2, 0)
                    merchant = zone["nodes"].get(merchant_id)
                    if merchant is not None and merchant["type"] == types["shop"] and "zone_end" not in merchant:
                        warehouse["area"] = {
                            "floor": floor, "zoneIndex": zone["index"], "zoneId": zone["id"], "nodeId": merchant_id,
                        }
                elif floor > 2:
                    warehouse.pop("area", None)
                    warehouse.pop("stock", None)
        return zone

    def current_blackflow_sun(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(sun_route.BLACKFLOW_SUN)

    def has_sun_prayer(self, current):
        return self.current_blackflow_sun() is not None and has_route_relic(current, sun_route.PRAYER_RELIC)

    def has_blackflow_route(self):
        return self.procedural_seed() is not None and BLACKFLOW_RULES in (
            self.player_data.extra_save.save_obj[RUN_PROGRESS]
        )

    def warehouse_shop_context(self, current):
        run = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        warehouse = run.get(BLACKFLOW_STORAGE_WEATHER)
        if warehouse is None or warehouse["version"] != 1 or "area" not in warehouse:
            return None
        cursor = current["player"]["cursor"]
        position = cursor["position"]
        if position is None:
            return None
        zone_index = cursor["zone"]
        zone = current["map"]["zones"][str(zone_index)]
        node = self.get_current_node()
        if "zone_end" in node or self.node_type_name(node) != "SHOP":
            return None
        effect = warehouse_shop_effect(
            warehouse["area"], floor=self.logical_floor(zone_index), zone_index=zone_index,
            zone_id=zone["id"], node_id=node["index"],
        )
        if effect is not None:
            return warehouse, effect

    def get_good_lst(self):
        current = self.player_data["rlv2"]["current"]
        context = self.warehouse_shop_context(current)
        if context is None:
            return super().get_good_lst()
        warehouse, _ = context
        if "stock" in warehouse:
            return deepcopy(warehouse["stock"])

        goods = super().get_good_lst()
        items = opening_roguelike_theme(self.theme_id)["items"]
        kinds = {
            good["itemId"]: items[good["itemId"]]["type"]
            for good in goods if good["itemId"] not in (BLACKFLOW_BETA, BLACKFLOW_WHEEL)
        }
        return warehouse_shop_stock(
            goods,
            {item_id for item_id, kind in kinds.items() if kind == "RELIC"},
            {item_id for item_id, kind in kinds.items() if kind == "RECRUIT_TICKET"},
        )

    def rlv2_shopAction(self):
        if self.player_data.is_opening and self.request_json["leave"]:
            current = self.player_data["rlv2"]["current"]
            pending = opening_roguelike_pending(current, "SHOP")
            if pending is not None and (context := self.warehouse_shop_context(current)) is not None:
                warehouse, _ = context
                warehouse["stock"] = pending["content"]["shop"]["goods"].copy()
        return super().rlv2_shopAction()

    def sell_opening_scrap(self, recycle):
        scrap = current_blackflow_scrap(self.player_data)
        if (
            scrap is None or not self.has_blackflow_route()
            or self.request_json.get("buy") or self.request_json.get("leave")
        ):
            return None

        current = self.player_data["rlv2"]["current"]
        game, player = current["game"], current["player"]
        cursor = player["cursor"]
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if (
            game["mode"] != "NORMAL" or game["predefined"] is not None
            or not has_opening_blackflow_life_game_node(run, BLACKFLOW_FOREHEAD)
            or cursor["position"] is None or cursor["position"].copy() != {"x": 2, "y": 0}
            or player["state"] != "PENDING" or opening_roguelike_pending(current, "SHOP") is None
        ):
            return None
        node = self.get_current_node()
        if "zone_end" in node or self.node_type_name(node) != "SHOP":
            return None
        weather = self.warehouse_shop_context(current)
        if cursor["zone"] != self.get_zone_idx(0) and weather is None:
            return None

        progress = blackflow_scrap_progress(self.player_data)
        receipt = {"zone": cursor["zone"], "nodeId": node["index"], "instIds": recycle}
        prop = player["property"]
        if receipt in progress.get("saleReceipts", ()):
            active = scrap["activeVehicle"].copy()
            deleted = {"inventory": recycle}
            if "instId" not in active:
                deleted["activeVehicle"] = ["instId"]
            modified = {
                "player": {"property": {"gold": prop["gold"]}},
                "module": {"scrap": {"activeVehicle": active}},
            }
            return JSONResponse({"playerDataDelta": {
                "modified": {"rlv2": {"current": modified}},
                "deleted": {"rlv2": {"current": {"module": {"scrap": deleted}}}},
            }})

        quote = quote_blackflow_scrap_sale(scrap, recycle)
        if quote is None:
            return None
        if weather is not None:
            _, effect = weather
            quote = warehouse_sale_quote(quote, effect["salePercent"])
        prop["gold"] += quote["gold"]
        inventory = scrap["inventory"]
        for item in quote["items"]:
            del inventory[item["instId"]]
            self.record_node_fact("scrap_sale", itemType="SCRAP", count=1, **item)
        if quote["clearsActiveVehicle"]:
            walk_blackflow_vehicle(scrap["activeVehicle"])
        progress.setdefault("saleReceipts", []).append({**receipt, "instIds": recycle.copy()})
        return self.response

    def convert_gridZone_req(self, *, battle=False):
        scrap = current_blackflow_scrap(self.player_data) if self.has_blackflow_route() else None
        if scrap is None:
            return super().convert_gridZone_req(battle=battle)

        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        source = cursor["position"]
        route = [str(node_id) for node_id in self.request_json.get("route") or ()]
        if source is None or not route:
            return super().convert_gridZone_req(battle=battle)
        origin_id = self.get_node_idx(source["x"], source["y"])
        destination_id = route[-1]
        progress = blackflow_scrap_progress(self.player_data)
        if self.replay_vehicle_landing(current, scrap, progress.get("lastLanding"), route, battle):
            return False

        active = scrap["activeVehicle"]
        inst_id = active["instId"] if "instId" in active else None
        inventory = scrap["inventory"]
        if (
            destination_id == origin_id or active["isWalk"] or inst_id not in inventory
            or inventory[inst_id]["id"] != BLACKFLOW_WHEEL
        ):
            return super().convert_gridZone_req(battle=battle)

        nodes = current["map"]["zones"][str(cursor["zone"])]["nodes"]
        # The local wheel route omits intervening cells, unlike a walking route.
        if (
            route not in ([destination_id], [origin_id, destination_id])
            or origin_id not in nodes or destination_id not in nodes
        ):
            return self.movement_error()
        destination = nodes[destination_id]
        stage_id = destination["stage"] if "stage" in destination else None
        if battle and (stage_id is None or self.request_json.get("stageId") not in (None, "", stage_id)):
            return self.movement_error()
        landing = blackflow_vehicle_landing(
            scrap,
            origin_id=origin_id, origin_pos=nodes[origin_id]["pos"],
            destination_id=destination_id, destination_pos=destination["pos"],
            target_type=self.node_type_name(destination),
        )
        if landing is None:
            return self.movement_error()
        self.request_json["to"] = destination["pos"].copy()
        if battle:
            self.request_json["stageId"] = stage_id
        self.grid_path = [destination_id]
        self.vehicle_landing = {**landing, "originId": origin_id, "directBattle": battle}
        return True

    def replay_vehicle_landing(self, current, scrap, receipt, route, battle):
        if receipt is None:
            return False
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"].copy()
        destination_id = self.get_node_idx(position["x"], position["y"])
        if (
            receipt["zone"] != cursor["zone"] or receipt["traceLength"] != len(player["trace"])
            or receipt["destinationId"] != destination_id
            or route not in ([destination_id], [receipt["originId"], destination_id])
        ):
            return False
        if battle:
            pending = opening_roguelike_pending(current, "BATTLE")
            node = self.get_current_node()
            if (
                player["state"] != "PENDING" or pending is None or pending["content"]["battle"]["state"] != 1
                or (len(route) == 2 and not receipt["directBattle"])
                or "stage" not in node or self.request_json.get("stageId") not in (None, "", node["stage"])
            ):
                return False
            self.response["battleId"] = BATTLE_ID
        elif (
            player["state"] not in ("WAIT_MOVE", "PENDING")
            or opening_roguelike_pending(current, "GAME_SETTLE") is not None
        ):
            return False

        self.replay_player_pending(player, position)
        zone = current["map"]["zones"][str(cursor["zone"])]["id"]
        grid = current["module"]["gridZone"]
        active = scrap["activeVehicle"].copy()
        self.replay_delta["rlv2"]["current"]["module"] = {
            "gridZone": {
                "stepRemain": grid["stepRemain"], "needConfirmStepZero": grid["needConfirmStepZero"],
                "zones": {zone: {"nodes": {destination_id: grid["zones"][zone]["nodes"][destination_id].copy()}}},
            },
            "scrap": {"activeVehicle": active},
        }
        deleted = {"inventory": [receipt["instId"]]}
        if "instId" not in active:
            deleted["activeVehicle"] = ["instId"]
        self.vehicle_replay_deleted = {"rlv2": {"current": {"module": {"scrap": deleted}}}}
        return True

    def movement_response(self, *, deleted=None):
        return super().movement_response(deleted=self.vehicle_replay_deleted or deleted)

    def blackflow_step_cost(self, position):
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]["position"]
        if cursor is None or cursor.copy() == position:
            return 0
        if self.vehicle_landing is not None:
            return self.vehicle_landing["step"]
        return len(self.grid_path) or 1

    def blackflow_battle_squad_available(self):
        expedition = self.current_blackflow_expedition()
        if not expedition or expedition["phase"] != "away":
            return True
        squad = self.request_json.get("squad", [])
        slots = squad.get("slots") if isinstance(squad, dict) else squad
        return isinstance(slots, list) and all(
            slot is None or (isinstance(slot, dict) and str(slot.get("charInstId")) != expedition["charInstId"])
            for slot in slots
        )

    def can_move(self, position, stage_id=None):
        if not super().can_move(position, stage_id):
            return False
        if self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            if stage_id is not None and not self.blackflow_battle_squad_available():
                return self.movement_error()
            grid = current["module"]["gridZone"]
            if self.blackflow_step_cost(position) > grid["stepRemain"]:
                return self.movement_error()
        return True

    def move_cursor(self, position):
        cost = self.blackflow_step_cost(position) if self.has_blackflow_route() else 0
        moved = super().move_cursor(position)
        if moved and cost:
            current = self.player_data["rlv2"]["current"]
            grid = current["module"]["gridZone"]
            grid["stepRemain"] -= cost
            if grid["stepRemain"] == 0:
                grid["needConfirmStepZero"] = true
            if self.vehicle_landing is not None:
                self.spend_vehicle_landing(current)
        return moved

    def spend_vehicle_landing(self, current):
        landing = self.vehicle_landing
        scrap = current_blackflow_scrap(self.player_data)
        if blackflow_vehicle_spend(scrap, landing) is None:
            raise RuntimeError("Accepted Blackflow landing lost its vehicle")
        player = current["player"]
        destination_id = self.get_current_node()["index"]
        zone = player["cursor"]["zone"]
        progress = blackflow_scrap_progress(self.player_data)
        progress["lastLanding"] = {
            **landing, "destinationId": destination_id, "zone": zone, "traceLength": len(player["trace"]),
        }
        self.record_node_fact(
            "scrap_move", originId=landing["originId"], destinationId=destination_id,
            instId=landing["instId"], step=landing["step"], zone=zone, itemId=BLACKFLOW_WHEEL,
        )

    def blackflow_hunt_state(self):
        if self.has_blackflow_route():
            state = self.player_data.extra_save.save_obj[RUN_PROGRESS].get(BLACKFLOW_HUNT)
            if state is not None and state["version"] == 1:
                return state

    def blackflow_hunt_location(self, current):
        cursor = current["player"]["cursor"]
        position = cursor["position"]
        if position is None:
            return None
        zone_index = cursor["zone"]
        zones = current["map"]["zones"]
        if str(zone_index) not in zones:
            return None
        zone = zones[str(zone_index)]
        node_id = self.get_node_idx(position["x"], position["y"])
        if node_id in zone["nodes"]:
            return {
                "floor": self.logical_floor(zone_index), "zoneIndex": zone_index,
                "zoneId": zone["id"], "originNodeId": node_id,
            }

    def queue_blackflow_hunt(self, current):
        state = self.blackflow_hunt_state()
        if state is None:
            return
        player = current["player"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if player["state"] != "WAIT_MOVE" or len(player["pending"]) or progress.get("awaiting_battle"):
            return
        location = self.blackflow_hunt_location(current)
        if location is None or location["floor"] not in (1, 2) or not len(player["trace"]):
            return
        zone = current["map"]["zones"][str(location["zoneIndex"])]
        nodes = zone["nodes"]
        exit_id = self.get_node_idx(4, 0)
        last = player["trace"][-1]
        cursor = player["cursor"]
        if (
            "zone_end" in nodes[location["originNodeId"]] or exit_id not in nodes
            or "zone_end" not in nodes[exit_id] or self.node_type_name(nodes[exit_id]) != "SHOP"
            or last["zone"] != cursor["zone"] or last["position"].copy() != cursor["position"].copy()
        ):
            return
        hunt = blackflow_hunt_offer(
            state.get("encounter"), location=location, grid=current["module"]["gridZone"], eligible=True, idle=True,
        )
        if hunt is not None:
            state["encounter"] = hunt
            player["state"] = "PENDING"
            player["pending"] = [{"index": "e_4", "type": "BATTLE", "content": {
                "battle": {"state": 0, "stageId": hunt["stageId"]},
            }}]

    def replay_blackflow_hunt(self, current):
        player = current["player"]
        position = player["cursor"]["position"]
        self.replay_player_pending(player, position.copy() if position is not None else None)
        grid = current["module"]["gridZone"]
        self.replay_delta["rlv2"]["current"]["module"] = {"gridZone": {
            "stepRemain": grid["stepRemain"], "needConfirmStepZero": grid["needConfirmStepZero"],
        }}

    def rlv2_gridZone_readStepZero(self):
        if not self.has_blackflow_route():
            return
        current = self.player_data["rlv2"]["current"]
        grid = current["module"]["gridZone"]
        if grid["needConfirmStepZero"]:
            grid["needConfirmStepZero"] = false
            self.queue_blackflow_hunt(current)
        else:
            state = self.blackflow_hunt_state()
            hunt = state.get("encounter") if state is not None else None
            if hunt and hunt["phase"] in ("offered", "active", "reward_pending"):
                self.replay_blackflow_hunt(current)

    def rlv2_gridZone_emptyStep(self):
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if hunt and hunt["phase"] in ("offered", "active", "reward_pending"):
            self.replay_blackflow_hunt(self.player_data["rlv2"]["current"])
        else:
            self.response.update(result=1, error="Unavailable Blackflow pursuit")

    def rlv2_gridZone_moveAndBattleStart(self):
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if not hunt or hunt["phase"] not in ("offered", "active"):
            return super().rlv2_gridZone_moveAndBattleStart()

        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "BATTLE")
        route = self.request_json.get("route")
        stage = self.request_json.get("stageId")
        location = self.blackflow_hunt_location(current)
        if (
            pending is None or not isinstance(route, list) or [str(node) for node in route] != [hunt["originNodeId"]]
            or stage not in (None, "", hunt["stageId"]) or location is None
            or any(hunt[key] != value for key, value in location.items())
            or not self.blackflow_battle_squad_available()
        ):
            return self.movement_error()
        battle = pending["content"]["battle"]
        if "stageId" not in battle or battle["stageId"] != hunt["stageId"]:
            return self.movement_error()
        if hunt["phase"] == "active" and battle["state"] == 1:
            self.response["battleId"] = BATTLE_ID
            return self.replay_blackflow_hunt(current)
        started = blackflow_hunt_start(hunt, location=location, stage_id=stage)
        if started is None or battle["state"] != 0:
            return self.movement_error()
        self.request_json["stageId"] = started["stageId"]
        self.start_battle_pending(bound_stage_id=started["stageId"])
        state["encounter"] = started

    def rlv2_battleFinish(self):
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        if not hunt:
            return super().rlv2_battleFinish()

        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "BATTLE")
        battle = pending["content"]["battle"] if pending is not None else None
        if hunt["phase"] != "active":
            if "reportId" in hunt and (battle is None or battle["state"] != 1):
                result = opening_roguelike_battle_result(self.player_data, self.request_json, hunt["stageId"])
                if result is not None and result[3] == hunt["reportId"]:
                    return self.replay_blackflow_hunt(current)
            return super().rlv2_battleFinish()

        location = self.blackflow_hunt_location(current)
        if (
            location is None or battle is None or battle["state"] != 1
            or "stageId" not in battle or battle["stageId"] != hunt["stageId"]
        ):
            return self.unavailable_theme_action()
        result = opening_roguelike_battle_result(self.player_data, self.request_json, battle["stageId"])
        if result is None:
            return self.unavailable_theme_action()
        won, _, remaining_hp, report_id, _ = result
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        plan = blackflow_hunt_after_battle(hunt, result={
            **location, "stageId": battle["stageId"], "won": won, "reportId": report_id,
        })
        if plan is None or report_id in progress.get("acceptedBattleReports", ()):
            return self.unavailable_theme_action()

        progress.setdefault("acceptedBattleReports", []).append(report_id)
        state["encounter"] = plan["hunt"]
        hp = current["player"]["property"]["hp"]
        damage = 0
        if remaining_hp is not None:
            damage = max(0, hp["current"] - remaining_hp)
            hp["current"] = min(remaining_hp, hp["max"])
        if plan["ticketId"] is None:
            queue_opening_roguelike_settlement(self.player_data)
            return
        self.add_run_ticket(plan["ticketId"], "battle")
        self.queue_battle_reward({
            "earn": {"damage": damage, "hp": 0, "shield": 0, "exp": 0,
                     "populationMax": 0, "squadCapacity": 0, "maxHpUp": 0},
            "rewards": [], "show": "1", "state": 0, "isPerfect": int(damage == 0),
        })

    def blackflow_node_completed(self, node):
        if current_blackflow_scrap(self.player_data) is None:
            return False
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        zone_id = current["map"]["zones"][str(cursor["zone"])]["id"]
        grid = current["module"]["gridZone"]["zones"][zone_id]
        return grid["nodes"][node["index"]]["state"] == 2

    def node_requires_battle(self, node):
        return super().node_requires_battle(node) and not self.blackflow_node_completed(node)

    def node_type_name(self, node):
        if node["type"] == BLACKFLOW_STORY:
            return "STORY"
        return super().node_type_name(node)

    def enter_starting_shop(self):
        start = {"x": 0, "y": 0}
        if self.request_json["to"] != start or self.procedural_seed() is None:
            return False
        current = self.player_data["rlv2"]["current"]
        game, player = current["game"], current["player"]
        cursor = player["cursor"]
        if (
            game["mode"] != "NORMAL" or game["predefined"] is not None
            or player["state"] != "WAIT_MOVE" or len(player["pending"])
            or cursor["zone"] != self.get_zone_idx(0) or cursor["position"] is None
            or cursor["position"].copy() != start
            or self.player_data.extra_save.save_obj[RUN_PROGRESS].get("awaiting_battle")
        ):
            return False
        node = self.get_current_node()
        zone = current["map"]["zones"][str(cursor["zone"])]
        grid = current["module"]["gridZone"]["zones"][zone["id"]]
        if (
            node["type"] != self.get_node_type_int(self.theme_id, self.NodeType.SHOP)
            or "stage" in node or "zone_end" in node or grid["nodes"][node["index"]]["state"] != 0
        ):
            return False
        self.move_to_shop()
        return True

    def rlv2_moveTo(self):
        if self.enter_starting_shop():
            return
        super().rlv2_moveTo()
        if (
            not self.has_blackflow_route() or self.replay_delta is not None
            or self.response.get("result") == 1
        ):
            return
        node = self.get_current_node()
        if node["type"] == BLACKFLOW_STORY and not self.blackflow_node_completed(node):
            scene = node["realContent"]["scene"]
            current = self.player_data["rlv2"]["current"]
            if scene in BLACKFLOW_SCOUT_CHOICES and (
                not self.current_blackflow_expedition() or self.has_sun_prayer(current)
            ):
                return
            pending = self.blackflow_sun_scene(current, scene)
            if pending is None:
                if scene not in BLACKFLOW_SCENES:
                    return
                pending = blackflow_choice_pending(scene)
            current["player"]["state"] = "PENDING"
            current["player"]["pending"] = [pending]

    def blackflow_sun_scene_context(self, current, scene_id):
        if scene_id not in SUN_FINAL_SCENES and scene_id not in SUN_BUTTON_SCENES:
            return None
        cursor = current["player"]["cursor"]
        if cursor["position"] is None:
            return None
        floor = self.logical_floor(cursor["zone"])
        zone = current["map"]["zones"][str(cursor["zone"])]
        node = self.get_current_node()
        if "zone_end" in node:
            role = "final"
        elif node["pos"].copy() == {"x": 3, "y": -2}:
            role = "button"
        else:
            return None
        expedition = self.current_blackflow_expedition()
        committed = (
            expedition is not None and expedition["phase"] in ("away", "returned")
            or has_route_relic(current, EXPEDITION_RELIC)
        )
        return {
            "node": {"nodeId": node["index"], "role": role, "floor": floor, "zoneId": zone["id"]},
            "scene_id": scene_id, "gold": current["player"]["property"]["gold"],
            "relic_ids": (item["id"] for _, item in current["inventory"]["relic"]),
            "expedition_committed": committed,
        }

    def blackflow_sun_scene(self, current, scene_id):
        route = self.current_blackflow_sun()
        if route is None or (context := self.blackflow_sun_scene_context(current, scene_id)) is None:
            return None
        choices = sun_route.blackflow_sun_choices(route, **context)
        if choices is None:
            return None
        return route_scene(
            self.theme_id, scene_id, choices,
            {choice: ((sun_route.PRAYER_RELIC, 1),) for choice in SUN_PRAYER_CHOICES},
            blocked=next((choice for choice, allowed in choices.items() if not allowed), None),
            costs={choice: (("rogue_6_gold", sun_route.PRAYER_COST),) for choice in SUN_PRAYER_CHOICES},
        )

    def select_blackflow_sun_scene(self, current, scene_id, choice_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        pending = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        context = self.blackflow_sun_scene_context(current, scene_id)
        plan = (
            sun_route.blackflow_sun_choice(self.current_blackflow_sun(), choice_id=choice_id, **context)
            if context and choice_id in pending and pending[choice_id] else None
        )
        if plan is None:
            self.unavailable_theme_action()
            return self.movement_response()

        if "route" in plan:
            progress[sun_route.BLACKFLOW_SUN] = plan["route"]
        player = current["player"]
        items = []
        if item_id := plan.get("relicId"):
            player["property"]["gold"] -= plan["goldCost"]
            self.add_run_relic(item_id)
            items.append({"id": item_id, "count": 1, "type": "RELIC"})
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=1, source="scene",
            )
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = items
        if following := plan.get("sceneId"):
            player["pending"] = [self.blackflow_sun_scene(current, following)]
        elif stage := plan.get("stageId"):
            node = self.get_current_node()
            node["stage"] = stage
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BATTLE)
            del node["realContent"]
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            progress["awaiting_battle"] = True
        elif plan.get("leaveNode"):
            self.finish_opening_scene()

    def replay_blackflow_sun_choice(self, current, pending, choice_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        if not facts:
            return
        player = current["player"]
        cursor = player["cursor"]
        floor = self.logical_floor(cursor["zone"])
        latest = facts[-1]
        if choice_id == "choice_leave" and latest["kind"] == "floor_enter" and len(facts) >= 2:
            previous = facts[-2]
            if (
                previous["kind"] == "choice_resolve" and previous["choiceId"] == choice_id
                and previous["sceneId"] in SUN_FINAL_SCENES and previous["floor"] == floor - 1
                and latest["floor"] == floor and self.replay_blackflow_floor_arrival(current)
            ):
                self.response["items"] = []
                return self.movement_response()

        if (
            cursor["position"] is None or latest["kind"] != "choice_resolve" or latest["choiceId"] != choice_id
            or latest["floor"] != floor
            or latest["sceneId"] not in SUN_FINAL_SCENES | SUN_BUTTON_SCENES
        ):
            return
        node = self.get_current_node()
        if latest["nodeId"] != node["index"]:
            return
        expected = opening_roguelike_theme(self.theme_id)["choices"][choice_id]["nextSceneId"]
        if pending is not None:
            if pending["content"]["scene"]["id"] != expected:
                return
            self.replay_player_pending(player, cursor["position"].copy())
            if choice_id in SUN_PRAYER_CHOICES:
                delta = self.replay_delta["rlv2"]["current"]
                delta["player"]["property"] = {"gold": player["property"]["gold"]}
                delta["inventory"] = {"relic": copy_mission_state(current["inventory"]["relic"])}
        elif (
            choice_id == "choice_leave" and latest["sceneId"] == "scene_ro6_end4_2"
            and floor == 3 and node["pos"].copy() == {"x": 3, "y": -2}
            and player["state"] == "WAIT_MOVE" and not len(player["pending"])
            and self.current_blackflow_sun()["phase"] == "resolved" and self.blackflow_node_completed(node)
        ):
            self.replay_player_pending(player, cursor["position"].copy())
            zone_id = current["map"]["zones"][str(cursor["zone"])]["id"]
            grid_node = current["module"]["gridZone"]["zones"][zone_id]["nodes"][node["index"]]
            self.replay_delta["rlv2"]["current"]["module"] = {"gridZone": {
                "zones": {zone_id: {"nodes": {node["index"]: grid_node.copy()}}},
            }}
        elif (
            choice_id == "choice_ro6_end4_3" and player["state"] == "WAIT_MOVE"
            and progress.get("awaiting_battle") and "stage" in node and node["stage"] == sun_route.ASH_PIT_STAGE
        ):
            self.replay_player_pending(player, cursor["position"].copy())
            zone_key = str(cursor["zone"])
            node_id = node["index"]
            self.replay_delta["rlv2"]["current"]["map"] = {"zones": {
                zone_key: {"nodes": {node_id: copy_mission_state(node)}},
            }}
            self.response["items"] = []
            return self.movement_response(deleted={"rlv2": {"current": {"map": {"zones": {
                zone_key: {"nodes": {node_id: ["realContent"]}},
            }}}}})
        else:
            return
        self.response["items"] = []
        return self.movement_response()

    def replay_blackflow_choice(self, current, pending, choice_id):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        facts = progress.get("facts", ())
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        if not facts or position is None:
            return
        # The last accepted choice only belongs to the active floor, grid and phase.
        last = facts[-1]
        zone = cursor["zone"]
        node_id = self.get_node_idx(position["x"], position["y"])
        if (
            last["kind"] != "choice_resolve" or last["choiceId"] != choice_id
            or last["sceneId"] not in BLACKFLOW_SCENES or last["nodeId"] != node_id
            or last["floor"] != zone - self.get_zone_idx(0) + 1
        ):
            return

        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        if choice_id == EXPEDITION_CHOICE and opening_roguelike_pending(current, "EXPEDITION") is not None:
            self.response["items"] = []
            self.replay_player_pending(player, position.copy())
            return self.movement_response()
        if pending is not None:
            if pending["content"]["scene"]["id"] != choice["nextSceneId"]:
                return
            self.response["items"] = []
            self.replay_player_pending(player, position.copy())
            return self.movement_response()
        if player["state"] != "WAIT_MOVE":
            return

        zone_id = str(zone)
        map_zone = current["map"]["zones"][zone_id]
        node = map_zone["nodes"][node_id]
        self.replay_player_pending(player, position.copy())
        delta = self.replay_delta["rlv2"]["current"]
        deleted = {}
        if choice_id == BLACKFLOW_ALT_CHOICE and progress.get("awaiting_battle"):
            delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
            delta["map"] = {"zones": {zone_id: {"nodes": {node_id: node.copy()}}}}
            deleted = {"rlv2": {"current": {"map": {"zones": {
                zone_id: {"nodes": {node_id: ["realContent"]}},
            }}}}}
        elif choice_id in ("choice_leave", BLACKFLOW_SCOUT_CLOSE):
            grid_zone = map_zone["id"]
            grid_node = current["module"]["gridZone"]["zones"][grid_zone]["nodes"][node_id]
            delta["module"] = {"gridZone": {"zones": {grid_zone: {"nodes": {
                node_id: grid_node.copy(),
            }}}}}
        else:
            return
        self.response["items"] = []
        return self.movement_response(deleted=deleted)

    def rlv2_selectChoice(self):
        if not self.has_blackflow_route():
            return super().rlv2_selectChoice()
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "SCENE")
        choice_id = self.request_json.get("choice")
        scene_id = pending["content"]["scene"]["id"] if pending is not None else None
        if self.current_blackflow_sun() is not None:
            if replay := self.replay_blackflow_sun_choice(current, pending, choice_id):
                return replay
            if scene_id in SUN_FINAL_SCENES or scene_id in SUN_BUTTON_SCENES:
                return self.select_blackflow_sun_scene(current, scene_id, choice_id)
            if choice_id in SUN_PRAYER_CHOICES:
                self.unavailable_theme_action()
                return self.movement_response()
        replay = self.replay_blackflow_choice(current, pending, choice_id)
        if replay is not None:
            return replay

        choices = BLACKFLOW_SCENES.get(scene_id)
        if choices is None and choice_id not in BLACKFLOW_CHOICES:
            return super().rlv2_selectChoice()
        if choices is None or choice_id not in choices or (
            scene_id in BLACKFLOW_SCOUT_CHOICES and (
                not self.current_blackflow_expedition() or self.has_sun_prayer(current)
            )
        ):
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return
        self.response["items"] = []
        player = current["player"]
        if choice_id == BLACKFLOW_SCOUT_REST:
            item = {"id": "rogue_6_population", "count": 2, "type": "POPULATION"}
            apply_run_resource(player["property"], item["type"], item["count"])
            self.response["items"] = [item]
            record_opening_roguelike_fact(
                self.player_data, "item_gain", itemId=item["id"], count=item["count"], source="scene",
            )
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        if choice_id == EXPEDITION_CHOICE:
            player["pending"] = [blackflow_expedition_pending()]
            return
        choice = opening_roguelike_theme(self.theme_id)["choices"][choice_id]
        if next_scene := choice["nextSceneId"]:
            player["pending"] = [blackflow_choice_pending(next_scene)]
            return

        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        if choice_id == BLACKFLOW_ALT_CHOICE:
            node = self.get_current_node()
            node["stage"] = BLACKFLOW_ALT_STAGE
            node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE)
            node["next"] = []
            del node["realContent"]
            player["toEnding"] = BLACKFLOW_ALT_ENDING
            player["chgEnding"] = true
            self.player_data.extra_save.save_obj[RUN_PROGRESS]["awaiting_battle"] = True
        else:
            record_opening_roguelike_visit(self.player_data)
            self.leave_node()

    def current_blackflow_expedition(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_EXPEDITION)

    def restore_blackflow_expedition_exit(self, current):
        sun = self.current_blackflow_sun()
        if sun is None or sun["phase"] != "offered":
            return None
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        for node_id, node in zone["nodes"]:
            if (
                "zone_end" in node and "realContent" in node
                and node["realContent"]["scene"] in SUN_FINAL_SCENES
            ):
                node["type"] = self.get_node_type_int(self.theme_id, self.NodeType.SHOP)
                del node["realContent"]
                return node_id

    def rlv2_expeditionChoice(self):
        route = self.current_blackflow_expedition()
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        troop = current["troop"]
        choice = self.request_json.get("choice")
        leave = self.request_json.get("leave", False)
        scene = opening_roguelike_pending(current, "SCENE")
        cursor = player["cursor"]
        if (
            route and route["phase"] == "away" and choice == route["charInstId"] and not leave
            and scene is not None and scene["content"]["scene"]["id"] == "scene_ro6_scout_3"
        ):
            self.replay_player_pending(player, cursor["position"].copy())
            delta = self.replay_delta["rlv2"]["current"]
            delta["troop"] = {"expedition": troop["expedition"].copy()}
            if exit_id := route.get("sunExitNodeId"):
                zone_key = str(cursor["zone"])
                exit_node = current["map"]["zones"][zone_key]["nodes"][exit_id]
                delta["map"] = {"zones": {zone_key: {"nodes": {exit_id: copy_mission_state(exit_node)}}}}
                return self.movement_response(deleted={"rlv2": {"current": {"map": {"zones": {
                    zone_key: {"nodes": {exit_id: ["realContent"]}},
                }}}}})
            return self.movement_response()

        pending = opening_roguelike_pending(current, "EXPEDITION")
        if (
            not route or route["phase"] != "offered" or pending is None
            or pending["content"]["expedition"]["_choiceId"] != EXPEDITION_CHOICE
        ):
            self.response.update(result=1, error="Unavailable Integrated Strategies expedition")
            return
        if leave or choice in (None, ""):
            player["pending"] = [blackflow_choice_pending(BLACKFLOW_SCOUT)]
            return

        floor = cursor["zone"] - self.get_zone_idx(0) + 1
        node = self.get_current_node()
        if "realContent" not in node or node["realContent"]["scene"] != BLACKFLOW_SCOUT:
            self.response.update(result=1, error="Unavailable Integrated Strategies expedition")
            return
        recruited = {inst for inst, char in troop["chars"] if char["type"] == "NORMAL"}
        away = troop["expedition"].copy()
        departure = blackflow_expedition_depart(
            route, floor=floor, node_id=node["index"], choice=choice, leave=leave,
            recruited_ids=recruited, away_ids=away,
        )
        if departure is None:
            self.response.update(result=1, error="Unavailable Integrated Strategies expedition")
            return

        if exit_id := self.restore_blackflow_expedition_exit(current):
            departure["sunExitNodeId"] = exit_id
        self.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_EXPEDITION] = departure
        troop["expedition"] = [*away, departure["charInstId"]]
        self.record_node_fact("expedition_depart", charInstId=departure["charInstId"])
        follow_up = opening_roguelike_theme(self.theme_id)["choices"][EXPEDITION_CHOICE]["nextSceneId"]
        player["pending"] = [blackflow_choice_pending(follow_up)]

    def return_blackflow_expedition(self, current, floor):
        result = blackflow_expedition_return(self.current_blackflow_expedition(), floor=floor)
        if result is None:
            return
        troop = current["troop"]
        actor = result["charInstId"]
        relic_id = result["relicId"]
        relic_slot = self.add_run_relic(relic_id)
        hope_id = opening_roguelike_theme(self.theme_id)["gameConst"]["populationItemId"]
        apply_run_resource(current["player"]["property"], "POPULATION", result["hope"])
        troop["expedition"] = [inst for _, inst in troop["expedition"] if inst != actor]
        troop["expeditionReturn"] = {
            "charList": [{"instId": actor, "isUpgrade": false, "isCure": false, "isCandle": false}],
            "rewards": [
                {"id": hope_id, "count": result["hope"], "instId": ""},
                {"id": relic_id, "count": 1, "instId": relic_slot},
            ],
        }
        troop["hasExpeditionReturn"] = true
        self.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_EXPEDITION] = result
        record_opening_roguelike_fact(self.player_data, "expedition_return", floor=floor, charInstId=actor)
        record_opening_roguelike_fact(
            self.player_data, "item_gain", itemId=hope_id, count=result["hope"], source="expedition",
        )
        record_opening_roguelike_fact(
            self.player_data, "item_gain", itemId=relic_id, count=1, source="expedition",
        )

    def rlv2_confirmExpeditonReturn(self):
        route = self.current_blackflow_expedition()
        if not route or route["phase"] != "returned":
            self.response.update(result=1, error="Unavailable Integrated Strategies expedition")
            return
        troop = self.player_data["rlv2"]["current"]["troop"]
        if troop["hasExpeditionReturn"]:
            troop["expeditionReturn"] = null
            troop["hasExpeditionReturn"] = false

    def blackflow_sun_battle_binding(self, current, stage_id):
        route = self.current_blackflow_sun()
        cursor = current["player"]["cursor"]
        if (
            route is None or self.logical_floor(cursor["zone"]) != 3
            or cursor["position"] is None or not self.has_sun_prayer(current)
            or has_route_relic(current, sun_route.PACT_RELIC)
        ):
            return None
        node = self.get_current_node()
        position = cursor["position"].copy()
        if (
            stage_id == sun_route.ISLAND_BATTLE_STAGE and route["phase"] == "prayer"
            and position == {"x": 2, "y": -2}
        ):
            role = "islandBattle"
        elif (
            stage_id == sun_route.ASH_PIT_STAGE and route["phase"] == "ashPit"
            and position == {"x": 3, "y": -2} and route["ashNodeId"] == node["index"]
        ):
            role = "ashPit"
        else:
            return None
        return {"floor": 3, "nodeId": node["index"], "stageId": stage_id, "role": role}

    def read_opening_battle_result(self, current, pending, stage_id):
        if self.blackflow_sun_battle_binding(current, stage_id) is None:
            return super().read_opening_battle_result(current, pending, stage_id)
        seed = pending["content"]["battle"]["seed"]
        return opening_roguelike_battle_result(self.player_data, self.request_json, stage_id, sun_seed=seed), None

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        if (binding := self.blackflow_sun_battle_binding(current, stage_id)) is None:
            return None
        won, _, _, report_id, observation = result
        fact = {
            "floor": binding["floor"], "nodeId": binding["nodeId"], "stageId": stage_id,
            "won": won, "reportId": report_id, "observation": observation,
        }
        plan = sun_route.blackflow_sun_after_battle(
            self.current_blackflow_sun(), binding=binding, accepted_battle=fact,
            relic_ids=(item["id"] for _, item in current["inventory"]["relic"]),
        )
        if plan is not None:
            self.player_data.extra_save.save_obj[RUN_PROGRESS][sun_route.BLACKFLOW_SUN] = plan["route"]
            return plan["rewardRelicId"]

    def accept_opening_battle_reward(self, current, reward):
        route = self.current_blackflow_sun()
        if route is None or reward["id"] != sun_route.PACT_RELIC:
            return super().accept_opening_battle_reward(current, reward)
        cursor = current["player"]["cursor"]
        node = self.get_current_node()
        if (
            route["phase"] != "resolved" or route.get("pactClaimed")
            or not route.get("reportId") or self.logical_floor(cursor["zone"]) != 3
            or node["pos"].copy() != {"x": 3, "y": -2}
            or "stage" not in node or node["stage"] != sun_route.ASH_PIT_STAGE
        ):
            return False
        route["pactClaimed"] = True
        return True

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        route = self.current_blackflow_sun()
        if route is None:
            return buffs
        current = self.player_data["rlv2"]["current"]
        if route.get("pactClaimed") and has_route_relic(current, sun_route.PACT_RELIC):
            item = sun_route.PACT_RELIC
            keys = ("level_hidden_group_disable", "char_attribute_final_scaler")
        elif self.has_sun_prayer(current):
            item = sun_route.PRAYER_RELIC
            keys = ("level_hidden_group_enable",)
        else:
            return buffs
        theme = opening_roguelike_theme(self.theme_id)
        buffs.extend(buff.copy() for _, buff in theme["relics"][item]["buffs"] if buff["key"] in keys)
        return buffs

    def replay_blackflow_ending_floor(self, current, progress):
        destination = blackflow_ending_destination(progress)
        zone = current["player"]["cursor"]["zone"]
        if (
            destination is not None and zone == self.get_zone_idx(BLACKFLOW_ENDING_FLOOR - 1)
            and current["map"]["zones"][str(zone)]["id"] == destination["zoneId"]
        ):
            return self.replay_blackflow_floor_arrival(current)

    def replay_blackflow_floor_arrival(self, current):
        player = current["player"]
        cursor = player["cursor"]
        zone = cursor["zone"]
        position = cursor["position"]
        trace = player["trace"]
        if (
            player["state"] != "WAIT_MOVE" or len(player["pending"])
            or position is None or position.copy() != {"x": 0, "y": 0}
            or not len(trace) or trace[-1]["zone"] != zone - 1
        ):
            return

        map_zones = current["map"]["zones"]
        map_zone = map_zones[str(zone)]
        previous = trace[-1]
        previous_zone_id = map_zones[str(previous["zone"])]["id"]
        previous_pos = previous["position"]
        node_id = self.get_node_idx(previous_pos["x"], previous_pos["y"])
        grid = current["module"]["gridZone"]
        grid_zones = grid["zones"]
        cleared_node = grid_zones[previous_zone_id]["nodes"][node_id]

        self.replay_player_pending(player, position.copy())
        delta = self.replay_delta["rlv2"]["current"]
        delta["player"].update(toEnding=player["toEnding"], chgEnding=player["chgEnding"])
        delta["map"] = {"zones": {str(zone): map_zone.copy()}}
        delta["module"] = {"gridZone": {
            "stepRemain": grid["stepRemain"], "needConfirmStepZero": grid["needConfirmStepZero"],
            "zones": {
                map_zone["id"]: grid_zones[map_zone["id"]].copy(),
                previous_zone_id: {"nodes": {node_id: cleared_node.copy()}},
            },
        }}
        return True

    def finish_blackflow_hunt_reward(self, current, state, hunt):
        location = self.blackflow_hunt_location(current)
        plan = blackflow_hunt_after_reward(
            hunt, location=location, next_base_steps=BLACKFLOW_STEPS[hunt["floor"] + 1],
        )
        if plan is None:
            return self.unavailable_theme_action()
        badge = next(
            (item for _, item in current["inventory"]["relic"] if item["id"] == plan["relicId"]), None,
        )
        if badge is None:
            self.add_run_relic(plan["relicId"])
        else:
            badge["count"] += 1
        state["encounter"] = plan["hunt"]
        player = current["player"]
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True)
        current["module"]["gridZone"]["stepRemain"] = plan["stepRemain"]
        record_opening_roguelike_fact(self.player_data, "hunt_escape", **plan["fact"])

    def replay_blackflow_hunt_departure(self, current, hunt):
        player = current["player"]
        cursor = player["cursor"]
        trace = player["trace"]
        position = cursor["position"]
        if (
            cursor["zone"] != hunt["zoneIndex"] + 1 or position is None or position.copy() != {"x": 0, "y": 0}
            or player["state"] != "WAIT_MOVE" or len(player["pending"])
            or not len(trace) or trace[-1]["zone"] != hunt["zoneIndex"]
        ):
            return False
        zone_index = str(cursor["zone"])
        zone = current["map"]["zones"][zone_index].copy()
        zone_id = zone["id"]
        self.replay_blackflow_hunt(current)
        delta = self.replay_delta["rlv2"]["current"]
        delta["map"] = {"zones": {zone_index: zone}}
        delta["module"]["gridZone"]["zones"] = {zone_id: current["module"]["gridZone"]["zones"][zone_id].copy()}
        delta["inventory"] = {"relic": {
            key: item.copy() for key, item in current["inventory"]["relic"]
            if item["id"] == "rogue_6_relic_fight_30"
        }}
        return True

    def rlv2_finishBattleReward(self):
        if not self.has_blackflow_route():
            return super().rlv2_finishBattleReward()
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        state = self.blackflow_hunt_state()
        hunt = state.get("encounter") if state is not None else None
        pending = opening_roguelike_pending(current, "BATTLE_REWARD")
        if hunt and hunt["phase"] == "reward_pending":
            if pending is not None:
                return self.finish_blackflow_hunt_reward(current, state, hunt)
            return
        if BLACKFLOW_ENDINGS not in progress:
            return super().rlv2_finishBattleReward()
        if pending is None:
            if hunt and hunt["phase"] == "escaped" and self.replay_blackflow_hunt_departure(current, hunt):
                return
            return self.replay_blackflow_ending_floor(current, progress)

        player = current["player"]
        floor = player["cursor"]["zone"] - self.get_zone_idx(0) + 1
        marker = select_blackflow_ending_marker(
            floor, self.get_current_node()["stage"],
            (item["id"] for _, item in current["inventory"]["relic"]),
        )
        sun = self.current_blackflow_sun()
        if marker not in BLACKFLOW_ENDING_DESTINATIONS or (
            marker == sun_route.PACT_RELIC and sun is not None and not sun.get("pactClaimed")
        ):
            return super().rlv2_finishBattleReward()

        progress[BLACKFLOW_ENDINGS] = marker
        player["toEnding"] = BLACKFLOW_ENDING_DESTINATIONS[marker]["endingId"]
        player["chgEnding"] = true
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.leave_node(advance_floor=True)

    def leave_node(self, *, advance_floor=False):
        current = self.player_data["rlv2"]["current"]
        cursor = current["player"]["cursor"]
        previous_zone = cursor["zone"]
        super().leave_node(advance_floor=advance_floor)

        if cursor["position"] is None:
            cursor["position"] = {"x": 0, "y": 0}
        if cursor["zone"] != previous_zone:
            floor = cursor["zone"] - self.get_zone_idx(0) + 1
            self.return_blackflow_expedition(current, floor)
        self.queue_blackflow_hunt(current)

    def get_stage_floor(self, stage_id):
        if self.has_blackflow_route():
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            destination = blackflow_ending_destination(progress)
            if destination is not None and stage_id == destination["stageId"]:
                return BLACKFLOW_ENDING_FLOOR
        return super().get_stage_floor(stage_id)

    def get_stage_buff_lst(self, floor_difficulty):
        stage_id = self.request_json["stageId"]

        stage_floor = self.get_stage_floor(stage_id)

        stage_buff_lst = []

        floor_difficulty_rate = 1 + 0.01 * floor_difficulty

        stage_buff_lst += [
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_atk_down"},
                    {"key": "atk", "value": floor_difficulty_rate},
                    {"key": "selector.profession", "valueStr": "none"},
                ],
            },
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_max_hp_down"},
                    {"key": "max_hp", "value": floor_difficulty_rate},
                    {"key": "selector.profession", "valueStr": "none"},
                ],
            },
        ]

        for i in range(stage_floor):
            stage_buff_lst += [
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_atk_down"},
                        {"key": "atk", "value": floor_difficulty_rate},
                        {"key": "selector.profession", "valueStr": "none"},
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": floor_difficulty_rate},
                        {"key": "selector.profession", "valueStr": "none"},
                    ],
                },
            ]
        return stage_buff_lst


def get_rlv2_manager(player_data, request_json, response):
    theme_id = player_data["rlv2"]["current"]["game"]["theme"]
    if theme_id == "rogue_1":
        return Rlv2Theme1BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_2":
        return Rlv2Theme2BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_3":
        return Rlv2Theme3BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_4":
        return Rlv2Theme4BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_5":
        return Rlv2Theme5BasicManager(player_data, theme_id, request_json, response)
    if theme_id == "rogue_6":
        return Rlv2Theme6BasicManager(player_data, theme_id, request_json, response)
    return Rlv2BasicManager(player_data, theme_id, request_json, response)


def missing_opening_roguelike_run(player_data):
    if not player_data.is_opening:
        return False
    rogue = player_data["rlv2"]
    return "current" not in rogue or not rogue["current"]["game"]


@router.post("/rlv2/createGame")
@player_data_decorator
async def rlv2_createGame(player_data, request: Request):
    request_json = await request.json()
    response = {}
    if player_data.is_opening:
        if not opening_roguelike_available(player_data):
            return {"result": 1, "error": "Integrated Strategies is locked"}
        initialize_opening_roguelike(player_data)
        game = player_data["rlv2"]["current"]["game"]
        if game is not None and game["theme"]:
            return {"result": 1, "error": "Settle the active Integrated Strategies run first"}

    mode = request_json["mode"]
    if mode in (MONTH_TEAM, "CHALLENGE") and not player_data.is_opening:
        return Response(status_code=404)

    theme_id = request_json["theme"]
    if player_data.is_opening:
        theme = opening_roguelike_theme(theme_id)
        grade = request_json["modeGrade"]
        predefined_id = request_json.get("predefinedId")
        if predefined_id in (SAMI_MERCHANT, SAMI_TRAVELER) and mode != "CHALLENGE":
            return {"result": 1, "error": "Unknown or unsupported Integrated Strategies investigation"}
        if mode == "CHALLENGE":
            if theme is None or opening_challenge_init(theme, grade, predefined_id) is None:
                return {"result": 1, "error": "Unknown or unsupported Integrated Strategies investigation"}
        else:
            if theme is None:
                return {"result": 1, "error": "Unknown Integrated Strategies theme or difficulty"}
            init = (
                opening_month_team_init(theme, predefined_id, grade)
                if mode == MONTH_TEAM else opening_roguelike_init(theme, mode, grade)
            )
            if init is None:
                return {"result": 1, "error": "Unknown Integrated Strategies theme or difficulty"}
        progress = player_data["rlv2"]["outer"][theme_id]
        if not opening_roguelike_grade_available(progress, mode, grade):
            return {"result": 1, "error": "Integrated Strategies difficulty is locked"}
        if mode == "CHALLENGE" and not opening_challenge_is_unlocked(progress, predefined_id):
            return {"result": 1, "error": "Integrated Strategies investigation prerequisite is locked"}
        if mode == MONTH_TEAM:
            if predefined_id not in progress["monthTeam"]["valid"].copy():
                return {"result": 1, "error": "Integrated Strategies monthly team is not open"}
            if opening_month_team_relic(theme_id, predefined_id) not in theme["relics"]:
                return {"result": 1, "error": "Integrated Strategies monthly team preset is unverified"}
        begin_opening_roguelike_progress(player_data)
    player_data["rlv2"]["current"]["game"] = {"theme": theme_id}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_createGame()
    if player_data.is_opening:
        start_opening_roguelike_month_missions(
            player_data,
            player_data["rlv2"]["current"]["game"],
            player_data.extra_save.save_obj[RUN_PROGRESS],
        )

    return response


@router.post("/rlv2/giveUpGame")
@player_data_decorator
async def rlv2_giveUpGame(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        rogue = player_data["rlv2"]
        if "current" not in rogue or not rogue["current"]["game"] or not rogue["current"]["game"]["theme"]:
            return {"result": "ok"}
    response = {"result": "ok"}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_giveUpGame()

    return response


@router.post("/rlv2/gameSettle")
@player_data_decorator
async def rlv2_gameSettle(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not opening_roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    initialize_opening_roguelike(player_data)
    return settle_opening_roguelike(player_data)


@router.post("/rlv2/battlePass/getReward")
@player_data_decorator
async def rlv2_battlePass_getReward(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not opening_roguelike_available(player_data):
        return {"items": []}
    initialize_opening_roguelike(player_data)
    payload = await request.json()
    return claim_opening_roguelike_rewards(player_data, payload["theme"], payload.get("rewards", ()))


@router.post("/rlv2/battlePass/buyReward")
@player_data_decorator
async def rlv2_battlePass_buyReward(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not opening_roguelike_available(player_data):
        return {"items": []}
    initialize_opening_roguelike(player_data)
    payload = await request.json()
    return claim_opening_roguelike_rewards(
        player_data, payload["theme"], [payload["reward"]], payload["cost"]
    )


@router.post("/rlv2/chooseInitialRelic")
@player_data_decorator
async def rlv2_chooseInitialRelic(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_chooseInitialRelic()

    return response


@router.post("/rlv2/chooseInitialRecruitSet")
@player_data_decorator
async def rlv2_chooseInitialRecruitSet(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_chooseInitialRecruitSet()

    return response


@router.post("/rlv2/finishEvent")
@player_data_decorator
async def rlv2_finishEvent(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_finishEvent()

    return response


@router.post("/rlv2/moveTo")
@player_data_decorator
async def rlv2_moveTo(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_moveTo()

    return rlv2_manager.movement_response()


@router.post("/rlv2/shopAction")
@player_data_decorator
async def rlv2_shopAction(player_data, request: Request):
    request_json = await request.json()
    response = {}
    recycle = request_json.get("recycle")
    if recycle not in (None, []):
        if player_data.is_opening and not missing_opening_roguelike_run(player_data):
            manager = get_rlv2_manager(player_data, request_json, response)
            if isinstance(manager, Rlv2Theme6BasicManager):
                sale = manager.sell_opening_scrap(recycle)
                if sale is not None:
                    return sale
        return {"result": 1, "error": "Unavailable Blackflow scrap sale"}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_shopAction()

    return response


@router.post("/rlv2/scrap/changeVehicle")
@player_data_decorator
async def rlv2_changeScrapVehicle(player_data, request: Request):
    return change_blackflow_vehicle(player_data, await request.json())


@router.post("/rlv2/scrap/loseScrap")
@player_data_decorator
async def rlv2_loseScrap(player_data, request: Request):
    return discard_blackflow_scrap(player_data, await request.json())


@router.post("/rlv2/moveAndBattleStart")
@player_data_decorator
async def rlv2_moveAndBattleStart(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_moveAndBattleStart()

    return rlv2_manager.movement_response()


@router.post("/rlv2/battleFinish")
@player_data_decorator
async def rlv2_battleFinish(player_data, request: Request):
    if missing_opening_roguelike_run(player_data):
        return {}
    request_json = await request.json()
    response = {}

    if "data" in request_json:
        log_battle_log_if_necessary(player_data, request_json["data"])

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_battleFinish()

    return rlv2_manager.movement_response()


@router.post("/rlv2/finishBattleReward")
@player_data_decorator
async def rlv2_finishBattleReward(player_data, request: Request):
    if missing_opening_roguelike_run(player_data):
        return {}
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_finishBattleReward()

    return rlv2_manager.movement_response()


@router.post("/rlv2/chooseBattleReward")
@player_data_decorator
async def rlv2_chooseBattleReward(player_data, request: Request):
    if not player_data.is_opening or not opening_roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    game = player_data["rlv2"]["current"]["game"]
    if game is None or not game["theme"]:
        return {}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_chooseBattleReward()
    return response


@router.post("/rlv2/activeRecruitTicket")
@player_data_decorator
async def rlv2_activeRecruitTicket(player_data, request: Request):
    if not player_data.is_opening or not opening_roguelike_available(player_data):
        return {"result": 1, "error": "Integrated Strategies is locked"}
    game = player_data["rlv2"]["current"]["game"]
    if game is None or not game["theme"]:
        return {}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_activeRecruitTicket()
    return response


@router.post("/rlv2/recruitChar")
@player_data_decorator
async def rlv2_recruitChar(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_recruitChar()

    return response


@router.post("/rlv2/closeRecruitTicket")
@player_data_decorator
async def rlv2_closeRecruitTicket(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_closeRecruitTicket()

    return response


@router.post("/rlv2/selectChoice")
@player_data_decorator
async def rlv2_selectChoice(player_data, request: Request):
    if missing_opening_roguelike_run(player_data):
        return {}
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    choice_response = rlv2_manager.rlv2_selectChoice()

    return response if choice_response is None else choice_response


@router.post("/rlv2/diceChoice")
@player_data_decorator
async def rlv2_diceChoice(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if missing_opening_roguelike_run(player_data):
        return {}
    response = {}
    manager = get_rlv2_manager(player_data, await request.json(), response)
    if manager.theme_id == "rogue_2":
        manager.rlv2_diceChoice()
    return response


@router.post("/rlv2/rerollNode")
@player_data_decorator
async def rlv2_rerollNode(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    manager = get_rlv2_manager(player_data, await request.json(), {})
    if manager.theme_id != "rogue_4":
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    replay = manager.rlv2_rerollNode()
    return replay if replay is not None else manager.movement_response()


@router.post("/rlv2/useTotem")
@player_data_decorator
async def rlv2_useTotem(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_useTotem()
    return response


@router.post("/rlv2/alchemy")
@player_data_decorator
async def rlv2_alchemy(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_alchemy()
    return response


@router.post("/rlv2/alchemyReward")
@player_data_decorator
async def rlv2_alchemyReward(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies theme action"}
    response = {}
    get_rlv2_manager(player_data, await request.json(), response).rlv2_alchemyReward()
    return response


@router.post("/rlv2/expeditionChoice")
@player_data_decorator
async def rlv2_expeditionChoice(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    request_json = await request.json()
    response = {}
    manager = get_rlv2_manager(player_data, request_json, response)
    if not isinstance(manager, (YanOpeningRoute, Rlv2Theme6BasicManager)):
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}
    expedition_response = manager.rlv2_expeditionChoice()
    return response if expedition_response is None else expedition_response


@router.post("/rlv2/game/confirmExpeditonReturn")
@player_data_decorator
async def rlv2_confirmExpeditonReturn(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}
    request_json = await request.json()
    response = {}
    manager = get_rlv2_manager(player_data, request_json, response)
    if not isinstance(manager, (Rlv2Theme5BasicManager, Rlv2Theme6BasicManager)) or request_json != {}:
        return {"result": 1, "error": "Unavailable Integrated Strategies expedition"}
    manager.rlv2_confirmExpeditonReturn()
    return response


@router.post("/rlv2/copper/confirmDraw")
@player_data_decorator
async def rlv2_confirmCopperDraw(player_data, request: Request):
    if not player_data.is_opening or missing_opening_roguelike_run(player_data):
        return {"result": 1, "error": "No Integrated Strategies run"}
    response = {}
    manager = get_rlv2_manager(player_data, {}, response)
    if not isinstance(manager, YanOpeningRoute):
        return {"result": 1, "error": "Unavailable Integrated Strategies copper draw"}
    manager.rlv2_confirmYanSkyDraw()
    return response


@router.post("/rlv2/readEndingChange")
@player_data_decorator
async def rlv2_readEndingChange(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not missing_opening_roguelike_run(player_data):
        player = player_data["rlv2"]["current"]["player"]
        if player["chgEnding"]:
            player["chgEnding"] = false
    return {}


@router.post("/rlv2/setPinned")
@player_data_decorator
async def rlv2_setPinned(player_data, request: Request):
    request_json = await request.json()

    theme_id = request_json["id"]

    player_data["rlv2"]["pinned"] = theme_id

    response = {}
    return response


@router.post("/rlv2/gridZone/moveAndBattleStart")
@player_data_decorator
async def rlv2_gridZone_moveAndBattleStart(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_gridZone_moveAndBattleStart()

    return rlv2_manager.movement_response()


@router.post("/rlv2/gridZone/readStepZero")
@player_data_decorator
async def rlv2_gridZone_readStepZero(player_data, request: Request):
    game = player_data["rlv2"]["current"]["game"]
    if game is not None and game["theme"] == "rogue_6":
        manager = Rlv2Theme6BasicManager(player_data, "rogue_6", {}, {})
        manager.rlv2_gridZone_readStepZero()
        return manager.movement_response()
    return {}


@router.post("/rlv2/gridZone/emptyStep")
@player_data_decorator
async def rlv2_gridZone_emptyStep(player_data, request: Request):
    game = player_data["rlv2"]["current"]["game"]
    if game is not None and game["theme"] == "rogue_6":
        manager = Rlv2Theme6BasicManager(player_data, "rogue_6", {}, {})
        manager.rlv2_gridZone_emptyStep()
        return manager.movement_response()
    return JSONResponse({
        "result": 1, "error": "Unavailable Blackflow pursuit",
        "playerDataDelta": {"modified": {}, "deleted": {}},
    })


@router.post("/rlv2/gridZone/moveTo")
@player_data_decorator
async def rlv2_gridZone_moveTo(player_data, request: Request):
    request_json = await request.json()
    response = {}

    rlv2_manager = get_rlv2_manager(player_data, request_json, response)

    rlv2_manager.rlv2_gridZone_moveTo()

    return rlv2_manager.movement_response()
