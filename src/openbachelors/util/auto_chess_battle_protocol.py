"""The messages of the battle service of the auto-chess.

The client reads every message of the scene with a reader of its own, and the
shape of the readers is the shape of the messages.  The layout of the
messages below is taken from the Read methods of the client:

* every number is read big endian;
* a string takes two bytes of length and the bytes of it;
* a list takes two bytes of count and the elements of it;
* every number of a message takes the width of the field of it: a byte for
  the small numbers, two bytes for the middling ones and four bytes for the
  large ones;
* an object that may be there takes two bytes of head, and the object itself
  follows only when the head is not zero.  The special preparation of the
  scene, the boss of the round, the help battle, the boss battle, the result
  of the run and the pick of the player are objects of that kind.

The element of a list is the class the client reads the element with, and the
class of the element is the one the field of the message holds, not the one
the name of the field suggests.
"""

import struct


# The ids of the messages of the scene.  The ids of the messages the client
# sends are the odd ones and the ids of the messages the server sends are the
# even ones.
MSG_ALL_STATE_SYNC = 300
MSG_CHANGE_STATUS = 302
MSG_LOADING_READY = 303
MSG_PREPARATION_STATUS = 306
MSG_PREPARATION_READY = 307
MSG_PLAYER_STATUS = 310
MSG_SHOP_FROZE = 320
MSG_CHANGE_POSITION = 328
MSG_SP_PREPARATION_PICK = 332
MSG_HISTORY = 344
MSG_STEP = 348
MSG_DEAD_AUTO_OB = 360
MSG_SETTLE_LIKE = 362
MSG_QUICK_VIEW = 379
MSG_PLAYER_KICK = 110

# The states of the game of the auto-chess: Torappu.AutoChessGameStateType.
GAME_STATE_NONE = 1
GAME_STATE_LOADING = 2
GAME_STATE_SP_PREPARE = 3
GAME_STATE_PREPARE = 4
GAME_STATE_BATTLE = 5
GAME_STATE_HELP_BATTLE = 6
GAME_STATE_BOSS_BATTLE = 7
GAME_STATE_SETTLE = 8
GAME_STATE_END = 9

# The states of a player of the game: Torappu.AutoChessPlayerGameStateType.
PLAYER_STATE_LOADING_NOT_READY = 1
PLAYER_STATE_LOADING_READY = 2
PLAYER_STATE_PREPARATION_NOT_READY = 3
PLAYER_STATE_PREPARATION_READY = 4
PLAYER_STATE_BATTLE_NOT_COMPLETE = 5
PLAYER_STATE_BATTLE_COMPLETE = 6

# The states of the connection of a player: Torappu.AutoChessPlayerConnectStateType.
PLAYER_CONNECT_ONLINE = 1
PLAYER_CONNECT_MISS_CONN = 2
PLAYER_CONNECT_QUIT = 3

# The states of the end of a run: Torappu.AutoChessSettleStateType.
SETTLE_STATE_FAILED = 1
SETTLE_STATE_SUCCESS = 2


def u8(value):
    return struct.pack(">B", int(value) & 0xFF)


def s8(value):
    return struct.pack(">b", max(-128, min(127, int(value))))


def u16(value):
    return struct.pack(">H", int(value) & 0xFFFF)


def i16(value):
    return struct.pack(">h", max(-32768, min(32767, int(value))))


def i32(value):
    return struct.pack(">i", int(value))


def i64(value):
    return struct.pack(">q", int(value))


def text(value):
    encoded = str(value or "").encode("utf-8")
    return u16(len(encoded)) + encoded


def items(values):
    """A list of the client: two bytes of count and the elements of it."""
    body = u16(len(values))
    for value in values:
        body += value
    return body


def player_runtime_info(
    uid_index=1,
    game_finish=False,
    connect_state=PLAYER_CONNECT_ONLINE,
    shop_level=1,
    hp=100,
    state=PLAYER_STATE_LOADING_NOT_READY,
    streak=0,
    hp_not_changed_streak=0,
    hp_changed_streak=0,
    boss_damage=0,
):
    """The state of a player in the run.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattlePlayerRuntimeInfo.
    """
    return (
        u8(uid_index)
        + u8(1 if game_finish else 0)
        + u8(connect_state)
        + u8(shop_level)
        + i16(hp)
        + u8(state)
        + u8(streak)
        + u8(hp_not_changed_streak)
        + u8(hp_changed_streak)
        + i32(boss_damage)
    )


def squad_slot(
    chess_id="",
    char_id="",
    tmpl_id="",
    cultivate_effect_id="",
    current_equip="",
    skin_id="",
    slot_type=0,
    potential_rank=0,
    skill_index=0,
    bond_list=(),
    is_banned=False,
):
    """A piece of the board of a player.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattleSquadSlot.
    """
    return (
        text(chess_id)
        + text(char_id)
        + text(tmpl_id)
        + text(cultivate_effect_id)
        + text(current_equip)
        + text(skin_id)
        + u8(slot_type)
        + s8(potential_rank)
        + s8(skill_index)
        + items([text(bond) for bond in bond_list])
        + u8(1 if is_banned else 0)
    )


def banned_unit(bond_id="", chess_identifier=()):
    """A bond the player may not take.

    The layout is the one of Torappu.UI.AutoChess.Server.BannedUnit.
    """
    return text(bond_id) + items([i32(value) for value in chess_identifier])


def char_chess(
    inst_id=0,
    chess_identifier=0,
    equip_inst_ids=(),
    bond_max_add=0,
    sold_price=0,
):
    """A piece of the board of a player in the preparation.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattleCharChess.
    """
    return (
        i32(inst_id)
        + items([i32(value) for value in equip_inst_ids])
        + i16(chess_identifier)
        + i16(bond_max_add)
        + u8(sold_price)
    )


def chess_pos_unit(inst_id=0, position=0, chess_type=0, direction=0):
    """A piece of a player on the board of the preparation.

    The layout is the one of
    Torappu.UI.AutoChess.Server.AutoChessBattleChessPosUnitInfo.
    """
    return i32(inst_id) + i32(position) + u8(chess_type) + u8(direction)


def store_good(chess_identifier=0, slot_id=0, price=0, is_frozen=False):
    """A piece in the shop of the preparation of a player.

    The layout is the one of
    Torappu.UI.AutoChess.Server.AutoChessBattleStoreGoodInfo.
    The client reads the place of the piece and its price before the number of
    the piece, so the order of the fields is the order of the reading.
    """
    return (
        u8(slot_id)
        + u8(price)
        + i16(chess_identifier)
        + u8(1 if is_frozen else 0)
    )


def player_card_info(
    nick_name="",
    nick_number="",
    avatar_type="",
    avatar_id="",
    secretary="",
    secretary_skin_id="",
    secretary_skin_sp=False,
    level=1,
    name_card_skin="",
    name_card_skin_tmpl=0,
):
    """The card of a player: the name and the picture of it.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattlePlayerCardInfo.
    """
    return (
        text(nick_name)
        + text(nick_number)
        + text(avatar_type)
        + text(avatar_id)
        + text(secretary)
        + text(secretary_skin_id)
        + u8(1 if secretary_skin_sp else 0)
        + i32(level)
        + text(name_card_skin)
        + u8(name_card_skin_tmpl)
    )


def player_static_info(
    uid="",
    index=1,
    squad=(),
    band_id="",
    card_info=None,
    auto_chess_skin="",
    banned_units=(),
):
    """The state of a player that does not change during the run.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattlePlayerStaticInfo.
    """
    return (
        text(uid)
        + s8(index)
        + items(list(squad))
        + text(band_id)
        + (card_info if card_info is not None else player_card_info())
        + text(auto_chess_skin)
        + items(list(banned_units))
    )


def sp_preparation_info():
    """The special preparation of the scene.

    The client reads the preparation as an object that may be there: the two
    bytes of the head tell it if the object follows.  The object itself has a
    list of the options, a list of the players in the queue, the id of the
    preparation, the time it ends, the place of the player in the queue and
    the sign of a choice of more than one player.

    The head is what the preparation of the players follows, so the state of
    the preparation of the players is read at the right place.
    """
    return (
        u16(1)  # the object is there
        + items([])  # options
        + items([])  # playersQueue
        + text("")  # spId
        + i64(0)  # finTs
        + s8(0)  # currQueueIndex
        + u8(0)  # isCoopSelection
    )


def boss_round_info(present=False):
    """The boss of the round of the scene.

    The client reads it as an object that may be there: the two bytes of the
    head tell it if the object follows, so the object is only sent when the
    round has a boss.
    """
    if not present:
        return u16(0)
    return (
        u16(1)
        + u8(0)  # isHiddenBoss
        + text("")  # bossId
        + i16(0)  # hp
        + items([])  # groupInfos
    )


def help_battle_info(present=False):
    """The help battle of the scene.

    The client reads it as an object that may be there: the two bytes of the
    head tell it if the object follows.
    """
    if not present:
        return u16(0)
    return u16(1) + items([]) + items([])  # escapedEnemies, players


def boss_battle_info(present=False):
    """The boss battle of the scene.

    The client reads it as an object that may be there: the two bytes of the
    head tell it if the object follows.
    """
    if not present:
        return u16(0)
    return (
        u16(1)
        + u8(0)  # group
        + i32(0)  # bossHp
        + i16(0)  # enemyCount
        + items([])  # enemyGroup
        + items([])  # players
    )


def settle_info(present=False):
    """The result of the run of the scene.

    The client reads it as an object that may be there: the two bytes of the
    head tell it if the object follows, so the object is only sent when the
    run is over.
    """
    if not present:
        return u16(0)
    return u16(1) + u8(SETTLE_STATE_FAILED) + items([])  # settleState, bossRecords


def store_info(level=1, coin=10, upgrade_price=3, refresh_price=2, goods=()):
    """The shop of the preparation of a player.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattleStoreInfo.
    """
    return (
        u8(level)
        + u8(coin)
        + u8(upgrade_price)
        + u8(refresh_price)
        + u8(0)  # isSpecialGoods
        + s8(1)  # freeRefreshCnt
        + u8(0)  # specialRefresh
        + items(list(goods))  # goods
        + u8(0)  # refreshSeq
    )


def self_choice_info(present=False):
    """The pick of the player of the preparation.

    The layout is the one of
    Torappu.UI.AutoChess.Server.AutoChessBattleSelfChoiceInfo.

    The client reads it as an object that may be there: the two bytes of the
    head tell it if the object follows, so the object is only sent when the
    player has a pick to make.
    """
    if not present:
        return u16(0)
    return u16(1) + items([]) + text("")  # options, id


def round_analytics():
    """What the player gained in the round of the preparation.

    The layout is the one of
    Torappu.UI.AutoChess.Server.AutoChessBattlePreparationRoundAnalytics.
    """
    return items([]) + u8(0)  # chessGained, coinCost


def effect_status():
    """The state of the effects of the run.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessEffectStatus.
    """
    return items([])  # progressStatuses


def player_skill_status(
    skill_id="",
    is_active=False,
    cost=0,
    used_count=0,
    limited_count=0,
    available_round=0,
    unlock_cur_value=0,
    unlock_tar_value=0,
):
    """The skill of a player in the run.

    The layout is the one of
    Torappu.UI.AutoChess.Server.AutoChessPlayerSkillStatus.
    """
    return (
        text(skill_id)
        + u8(1 if is_active else 0)
        + u8(cost)
        + u8(used_count)
        + u8(limited_count)
        + u8(available_round)
        + i32(unlock_cur_value)
        + i32(unlock_tar_value)
    )


def chess_bond_info(
    bond_identifier=0,
    stack_persist_cnt=0,
    stack_tmp_cnt=0,
    char_cnt=0,
    is_active=False,
):
    """A bond of the preparation of a player.

    The layout is the one of
    Torappu.UI.AutoChess.Server.AutoChessBattleChessBondInfo.

    The client writes the object in the order of the members of the class and
    not in the order of the declaration of them: the state of the bond comes
    first, then the two counters of the stacks, then the number of the bond
    and the number of the pieces of the player of that bond.  Every one of
    them is a byte or a short, so a bond is seven bytes long.

    The number of a bond is the ``identifier`` of it in the table of the
    activity, not its name: the names of the table are strings, and the
    client reads the number of the bond as a single byte.
    """
    return (
        u8(1 if is_active else 0)
        + i16(stack_persist_cnt)
        + i16(stack_tmp_cnt)
        + u8(bond_identifier)
        + u8(char_cnt)
    )


def preparation_status(
    uid_index=1,
    hp=100,
    round_number=1,
    max_deployment_cnt=8,
    char_chess=(),
    positions=(),
    goods=(),
    bonds=(),
    store_level=1,
    store_coin=10,
):
    """The state of the preparation of a player.

    The layout is the one of
    Torappu.UI.AutoChess.Server.AutoChessBattlePreparationStatus.
    """
    return (
        u8(uid_index)
        + i16(hp)
        + u8(round_number)
        + store_info(level=store_level, coin=store_coin, goods=goods)
        + items(list(char_chess))
        + items([])  # equipChess
        + items([])  # trapChess
        + items(list(positions))
        + items(list(bonds))
        + self_choice_info()
        + u8(max_deployment_cnt)
        + items([])  # effectEnemies
        + round_analytics()
        + effect_status()
        + items([])  # battleSpecialEffects
        + player_skill_status()
    )


def scene_status(
    players=(),
    round_number=1,
    state=GAME_STATE_LOADING,
    ob_uid_index=1,
    preparations=(),
):
    """The state of the scene of the run.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattleSceneStatus.

    The index of the observer names a player of the run: the client builds a
    player of its own for that index, and it refuses an index below 1, so the
    index of the player of the run itself is sent.

    The state of the preparation of the players is part of the state of the
    scene: the client builds the board of the preparation out of it, so the
    pieces of the player are sent with the state of the run.
    """
    return (
        s8(ob_uid_index)  # obUidIndex
        + u8(state)
        + u8(round_number)
        + i64(0)  # forceEndTs
        + items(list(players))  # runtimePlayers
        + items([])  # roundEnemies
        + sp_preparation_info()
        + items(list(preparations))  # preparationStatus
        + boss_round_info()
        + items([])  # selfBattleInfos
        + help_battle_info()
        + boss_battle_info()
        + items([])  # lastBattleResult
        + settle_info()
        + items([])  # globalBattleEffects
    )


def all_state_sync(
    mode_id="mode_single_20",
    stage_id="act3autochess_m02",
    boss_id="",
    hidden_boss_id="",
    stage_seed=0,
    uid_index=1,
    banned_bonds=(),
    static_players=(),
    players=(),
    preparations=(),
    enemy_types=(),
):
    """The whole state of the run, the first message of the scene.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattleAllStateSyncData.
    """
    return (
        text(mode_id)
        + text(stage_id)
        + text(boss_id)
        + text(hidden_boss_id)
        + i32(stage_seed)
        + u8(uid_index)
        + items([text(bond) for bond in banned_bonds])
        + items(list(static_players))
        + scene_status(
            players,
            ob_uid_index=uid_index,
            preparations=preparations,
        )
        + items([text(enemy) for enemy in enemy_types])
    )
