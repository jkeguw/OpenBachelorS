"""The messages of the battle service of the auto-chess.

The client reads every message of the scene with a reader of its own, and the
shape of the readers is the shape of the messages.  The layout of the
messages below is taken from the Read methods of the client:

* every number is read big endian;
* a string takes two bytes of length and the bytes of it;
* a list takes two bytes of count and the elements of it;
* every number of a message takes the width of the field of it: a byte for
  the small numbers, two bytes for the middling ones and four bytes for the
  large ones.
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
GAME_STATE_NONE = 0
GAME_STATE_LOADING = 1
GAME_STATE_SP_PREPARE = 2
GAME_STATE_PREPARE = 3
GAME_STATE_BATTLE = 4

# The states of a player of the game: Torappu.AutoChessPlayerGameStateType.
PLAYER_STATE_LOADING_NOT_READY = 0
PLAYER_STATE_LOADING_READY = 1
PLAYER_STATE_PREPARATION_NOT_READY = 2
PLAYER_STATE_PREPARATION_READY = 3

# The states of the connection of a player: Torappu.AutoChessPlayerConnectStateType.
PLAYER_CONNECT_ONLINE = 0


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


def player_runtime_info(uid_index=0, hp=100, shop_level=1, state=PLAYER_STATE_PREPARATION_NOT_READY):
    """The state of a player in the run.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattlePlayerRuntimeInfo.
    """
    return (
        u8(uid_index)
        + u8(0)  # gameFinish
        + u8(PLAYER_CONNECT_ONLINE)  # connectState
        + u8(shop_level)
        + i16(hp)
        + u8(state)
        + u8(0)  # streak
        + u8(0)  # hpNotChangedStreak
        + u8(0)  # hpChangedStreak
        + i32(0)  # bossDamage
    )


def sp_preparation_info():
    """The special preparation of the scene."""
    return (
        items([])  # options
        + items([])  # playersQueue
        + text("")  # spId
        + i64(0)  # finTs
        + s8(0)  # currQueueIndex
        + u8(0)  # isCoopSelection
    )


def boss_round_info():
    """The boss of the round of the scene."""
    return (
        u8(0)  # isHiddenBoss
        + text("")  # bossId
        + i16(0)  # hp
        + items([])  # groupInfos
    )


def help_battle_info():
    """The help battle of the scene."""
    return items([]) + items([])  # escapedEnemies, players


def boss_battle_info():
    """The boss battle of the scene."""
    return (
        u8(0)  # group
        + i32(0)  # bossHp
        + i16(0)  # enemyCount
        + items([])  # enemyGroup
        + items([])  # players
    )


def settle_info():
    """The result of the run of the scene."""
    return u8(0) + items([])  # settleState, bossRecords


def scene_status(players=(), round_number=1, state=GAME_STATE_PREPARE):
    """The state of the scene of the run.

    The layout is the one of Torappu.UI.AutoChess.Server.AutoChessBattleSceneStatus.
    """
    return (
        s8(0)  # obUidIndex
        + u8(state)
        + u8(round_number)
        + i64(0)  # forceEndTs
        + items(list(players))  # runtimePlayers
        + items([])  # roundEnemies
        + sp_preparation_info()
        + items([])  # preparationStatus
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
    uid_index=0,
    banned_bonds=(),
    players=(),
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
        + items(list(players))
        + scene_status(players)
        + items([text(enemy) for enemy in enemy_types])
    )
