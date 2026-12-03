"""不期而遇 events whose options are resource trades, plain exits and held-item checks.

Each event lists the options of every scene that has any; a scene without options only offers choice_leave.
Choice numbers, next scenes and the amounts follow the V079 choice table (the amount printed in its description
wins where the PRTS 事件一览 page differs); the floors are the `floor=` values of PRTS 事件一览.
Item entries are (item id, count); a count of "all" heals to full, ("@wish", n) is n random 遗愿 fragments and an id
starting with "pool_" is n items the route's resolve_node_pool draws. An event with "bespoke" set has options that
need route code: its "effects" map a choice to the node_effect the route runs when the choice is taken.
Gates: ("lamp>=", n), ("lamp<", n), ("vision>", n), ("relic", item id), ("char", char id).
"""

WISH_POOL = "@wish"
POOL_PREFIX = "pool_"
ALL = "all"
LAMP = "rogue_2_san"


def option(choice, rewards=(), costs=(), gate=None):
    return (choice, tuple(costs), tuple(rewards), gate)


MIZUKI_EXCHANGE = (
    ((("rogue_2_gold", 10),), (("rogue_2_hpmax", 4),)),
    ((("rogue_2_gold", 10),), (("rogue_2_population", 4),)),
    ((("rogue_2_gold", 10),), (("rogue_2_key", 1),)),
    ((("rogue_2_population", 4),), (("rogue_2_hpmax", 3),)),
    ((("rogue_2_population", 4),), (("rogue_2_dice", 2),)),
    ((("rogue_2_population", 4),), (("rogue_2_shield", 4),)),
    ((("rogue_2_hp", 3),), (("rogue_2_dice", 1),)),
    ((("rogue_2_hp", 3),), (("rogue_2_population", 2),)),
    ((("rogue_2_hp", 3),), (("rogue_2_shield", 3),)),
)
# 梦中之会 shows one trade of each cost group (gold, hope, hp) next to the always present way out.
MIZUKI_EXCHANGE_GROUPS = ((1, 2, 3), (4, 5, 6), (7, 8, 9))
MIZUKI_EXCHANGE_EXIT = "choice_ro2_exchange_10"
MIZUKI_EXCHANGE_LEAVE = "choice_ro2_exchange_20"


def mizuki_exchange_scenes():
    """The scene of each first pick offers the same trade once more or a way out; the first scene is built per node."""
    scenes = {}
    for number, (costs, rewards) in enumerate(MIZUKI_EXCHANGE, 1):
        scenes[f"scene_ro2_exchange_{number}"] = (
            option(f"choice_ro2_exchange_{number + 10}", rewards, costs), option(MIZUKI_EXCHANGE_LEAVE),
        )
    return scenes


EVENTS = {
    # 水月 rogue_2
    "scene_ro2_trade2_enter": {
        "theme": "rogue_2", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro2_trade2_enter": (
            option("choice_ro2_trade2_1", (("rogue_2_population", 3),), (("rogue_2_gold", 5),)),
            option("choice_ro2_trade2_2", (("rogue_2_population", 1),), gate=("lamp>=", 50)),
            option("choice_ro2_trade2_3", gate=("lamp<", 50)),
        )},
    },
    "scene_ro2_blood2_enter": {
        "theme": "rogue_2", "floors": (4, 5),
        "scenes": {"scene_ro2_blood2_enter": (
            option("choice_ro2_blood2_1", ((LAMP, 40),), gate=("relic", "rogue_2_relic_grace_76")),
            option("choice_ro2_blood2_2", ((LAMP, 15),), (("rogue_2_hp", 2),)),
            option("choice_ro2_blood2_3", (("rogue_2_population", 2),)),
        )},
    },
    "scene_ro2_trade1_enter": {
        "theme": "rogue_2", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro2_trade1_enter": (
            option("choice_ro2_trade1_1", (("rogue_2_gold", 8),), (("rogue_2_hp", 3),)),
            option("choice_ro2_trade1_2", (("rogue_2_hpmax", 4),), (("rogue_2_hp", 6),)),
            option("choice_ro2_trade1_3"),
        )},
    },
    "scene_ro2_hp_enter": {
        "theme": "rogue_2", "floors": (2,),
        "scenes": {"scene_ro2_hp_enter": (option("choice_ro2_hp_1", (("rogue_2_hpmax", 2),)),)},
    },
    "scene_ro2_exchange_enter": {
        "theme": "rogue_2", "floors": (4, 5), "subset": True,
        "scenes": mizuki_exchange_scenes(),
    },
    "scene_ro2_hp2_enter": {
        "theme": "rogue_2", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro2_hp2_enter": (option("choice_ro2_hp2_1", (("rogue_2_shield", 3),)),)},
    },
    # 萨米 rogue_3
    "scene_ro3_res1_enter": {
        "theme": "rogue_3", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_res1_enter": (
            option("choice_ro3_res1_1", (("rogue_3_gold", 4),)),
            option("choice_ro3_res1_2", (("rogue_3_population", 2),)),
        )},
    },
    "scene_ro3_res2_enter": {
        "theme": "rogue_3", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_res2_enter": (
            option("choice_ro3_res2_1", (("rogue_3_vision", 1),)),
            option("choice_ro3_res2_2", (("rogue_3_shield", 3),)),
        )},
    },
    "scene_ro3_res3_enter": {
        "theme": "rogue_3", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_res3_enter": (
            option("choice_ro3_res3_1", (("rogue_3_hp", 3),)),
            option("choice_ro3_res3_2", (("rogue_3_hpmax", 3),), gate=("vision>", 3)),
        )},
    },
    "scene_ro3_res4_enter": {
        "theme": "rogue_3", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_res4_enter": (
            option("choice_ro3_res4_1", (("rogue_3_population", 2),)),
            option("choice_ro3_res4_2", (("rogue_3_population", 4),), gate=("vision>", 4)),
            option(
                "choice_ro3_res4_3", (("rogue_3_population", 15),), (("rogue_3_relic_explore_6", 1),),
                gate=("relic", "rogue_3_relic_explore_6"),
            ),
        )},
    },
    "scene_ro3_spring_enter": {
        "theme": "rogue_3", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_spring_enter": (option("choice_ro3_spring_1", (("rogue_3_hp", ALL),)),)},
    },
    "scene_ro3_height_enter": {
        "theme": "rogue_3", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_height_enter": (
            option("choice_ro3_height_1", (("rogue_3_vision", 1),)),
            option("choice_ro3_height_2", (("rogue_3_vision", 2),), (("rogue_3_chaos", 3),)),
        )},
    },
    "scene_ro3_normal2_enter": {
        "theme": "rogue_3", "floors": (1,),
        "scenes": {"scene_ro3_normal2_enter": (
            option("choice_ro3_normal2_1", (("rogue_3_hpmax", 1),)),
            option("choice_ro3_normal2_2", (("rogue_3_gold", 4),), (("rogue_3_hp", 1),)),
            option("choice_ro3_normal2_3"),
        )},
    },
    # 萨卡兹 rogue_4
    "scene_ro4_res1_enter": {
        "theme": "rogue_4", "floors": (2, 3),
        "scenes": {"scene_ro4_res1_enter": (
            option("choice_ro4_res1_1", (("rogue_4_gold", 4),)),
            option("choice_ro4_res1_2", (("rogue_4_population", 2),)),
            option(
                "choice_ro4_res1_3", (("rogue_4_gold", 4), ("rogue_4_population", 2)),
                gate=("relic", "rogue_4_relic_explore_2"),
            ),
        )},
    },
    "scene_ro4_res2_enter": {
        "theme": "rogue_4", "floors": (2, 3),
        "scenes": {"scene_ro4_res2_enter": (
            option("choice_ro4_res2_1", (("rogue_4_population", 2),)),
            option("choice_ro4_res2_2", (("rogue_4_population", 3),), gate=("relic", "rogue_4_relic_explore_2")),
        )},
    },
    "scene_ro4_res3_enter": {
        "theme": "rogue_4", "floors": (3, 4),
        "scenes": {"scene_ro4_res3_enter": (
            option("choice_ro4_res3_1", (("rogue_4_hp", 4),)),
            option("choice_ro4_res3_2", (("rogue_4_hpmax", 4),), gate=("relic", "rogue_4_relic_explore_2")),
            option("choice_ro4_res3_3"),
        )},
    },
    "scene_ro4_res4_enter": {
        "theme": "rogue_4", "floors": (2, 3, 4),
        "scenes": {"scene_ro4_res4_enter": (
            option("choice_ro4_res4_1", ((WISH_POOL, 1),)),
            option("choice_ro4_res4_2", ((WISH_POOL, 2),)),
            option("choice_ro4_res4_3"),
        )},
    },
    "scene_ro4_res5_enter": {
        "theme": "rogue_4", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro4_res5_enter": (
            option("choice_ro4_res5_1", (("rogue_4_fragment_I_1", 3),)),
            option("choice_ro4_res5_2", (("rogue_4_fragment_I_1", 5),), gate=("relic", "rogue_4_relic_explore_2")),
        )},
    },
    "scene_ro4_normal2_enter": {
        "theme": "rogue_4", "floors": (2, 3),
        "scenes": {"scene_ro4_normal2_enter": (
            option("choice_ro4_normal2_1", ((WISH_POOL, 1),)),
            option("choice_ro4_normal2_2"),
        )},
    },
    "scene_ro4_normal3_enter": {
        "theme": "rogue_4", "floors": (3, 4),
        "scenes": {"scene_ro4_normal3_enter": (
            option("choice_ro4_normal3_1", (("rogue_4_squad_capacity", 1),)),
            option("choice_ro4_normal3_2", (("rogue_4_gold", 5),)),
            option("choice_ro4_normal3_3"),
        )},
    },
    "scene_ro4_normal7_enter": {
        "theme": "rogue_4", "floors": (3,),
        "scenes": {"scene_ro4_normal7_enter": (
            option("choice_ro4_normal7_1", (("rogue_4_population", 5),)),
            option("choice_ro4_normal7_2", (("rogue_4_population", 2),)),
        )},
    },
    # 界园 rogue_5
    "scene_ro5_normal1_enter": {
        "theme": "rogue_5", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro5_normal1_enter": (
            option("choice_ro5_normal1_1", (("rogue_5_shield", 2),)),
            option("choice_ro5_normal1_2", (("rogue_5_divinationkit", 2),)),
            option("choice_ro5_normal1_3"),
        )},
    },
    "scene_ro5_res1_enter": {
        "theme": "rogue_5", "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro5_res1_enter": (
            option("choice_ro5_res1_1", (("rogue_5_divinationkit", 2),)),
            option(
                "choice_ro5_res1_2", (("rogue_5_divinationkit", 2), ("rogue_5_hpmax", 2)),
                gate=("char", "char_4195_radian"),
            ),
            option("choice_ro5_res1_3", (("rogue_5_gold", 8),)),
        )},
    },
    # 见钱问柳: the coin throw picks scene_ro5_ticket_2 (花钱), _4 (厉钱) or _6 (衡钱).
    "scene_ro5_ticket_enter": {
        "theme": "rogue_5", "floors": (2, 3, 4, 5), "bespoke": True,
        # Taking the gift shows the scene again with the same choice and no rewards, so the tickets open above a scene.
        "settled": {"scene_ro5_ticket_2": "choice_ro5_ticket_3"},
        "effects": {
            "choice_ro5_ticket_1": "stash_limit_up", "choice_ro5_ticket_2": "throw",
            "choice_ro5_ticket_4": "stash_top_up", "choice_ro5_ticket_6": "stash_reroll",
        },
        "scenes": {
            "scene_ro5_ticket_enter": (
                option("choice_ro5_ticket_1", (("pool_recruit_1", 1),)),
                option("choice_ro5_ticket_2"),
                option("choice_ro5_ticket_3"),
            ),
            "scene_ro5_ticket_1": (option("choice_ro5_ticket_4"),),
            "scene_ro5_ticket_3": (option("choice_ro5_ticket_5"),),
            "scene_ro5_ticket_2": (
                option("choice_ro5_ticket_3", (("rogue_5_divinationkit", 1), ("pool_recruit_1", 2))),
            ),
            "scene_ro5_ticket_4": (option("choice_ro5_ticket_6"),),
            "scene_ro5_ticket_5": (option("choice_ro5_ticket_7"),),
            "scene_ro5_ticket_6": (
                option("choice_ro5_ticket_8", (("pool_recruit_1", 1), ("rogue_5_gold", 4))),
            ),
            "scene_ro5_ticket_7": (option("choice_ro5_ticket_9"),),
        },
    },
}
THEME_EVENTS = {}
for enter_scene_id, definition in EVENTS.items():
    THEME_EVENTS.setdefault(definition["theme"], []).append(enter_scene_id)
