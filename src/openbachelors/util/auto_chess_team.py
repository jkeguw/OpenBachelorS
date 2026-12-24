"""Local single-player room service for the auto-chess client protocol."""

import asyncio
import json
import logging
import secrets
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path

from .opening_auto_chess import _items, _read, banned_bond_units, squad_of


logger = logging.getLogger(__name__)
# The room protocol is spoken by the client only, so the trace of it is worth
# keeping even when the server itself runs quietly.
logger.setLevel(logging.DEBUG)

# The server runs quietly, so the trace of the room goes into a file of its
# own: the room is the only place where the shape of the messages of the
# client can be read.
ROOM_LOG_PATH = Path(__file__).resolve().parents[3] / "tmp" / "auto-chess-room.log"

# The rooms of the auto-chess live in the memory of the server, but the client
# holds on to the room it joined and joins it again after the server comes
# back.  The rooms are written down here, so the client finds its room again
# after a restart of the server instead of being told that the room is gone.
ROOM_STATE_PATH = Path(__file__).resolve().parents[3] / "tmp" / "auto-chess-teams.json"

# The stage a run of the third season of the auto-chess is played on.  The
# stages of the season are the ones of the table of the activity, and the
# client reads the stage out of the state of the room.
DEFAULT_STAGE_ID = "act3autochess_m02"


def _squad_of(player_data):
    """The pieces the player brings into the run.

    The pieces of the player are in the save of the player, and the battle
    service puts them into the state of the run.  The save holds nodes and
    not plain dictionaries, so they are read the way the save is read.
    """
    try:
        squad = squad_of(player_data)
    except (AttributeError, KeyError, TypeError):
        return []
    slots = []
    for slot_id, slot in _items(squad):
        slots.append(
            {
                "chessId": str(_read(slot, "chessId", slot_id) or slot_id),
                "charId": str(_read(slot, "charId", "") or ""),
                "tmplId": str(_read(slot, "tmplId", "") or ""),
                "cultivateEffect": str(_read(slot, "cultivateEffect", "") or ""),
                "currentEquip": str(_read(slot, "currentEquip", "") or ""),
                "skin": str(_read(slot, "skin", "") or ""),
                "type": _number(_read(slot, "type", 0)),
                "potentialRank": _number(_read(slot, "potentialRank", 0)),
                "skillIndex": _number(_read(slot, "skillIndex", 0)),
            }
        )
    return slots


def _number(value):
    """A number of the save, or zero when it is not a number."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _attach_room_log():
    if logger.handlers:
        return
    try:
        ROOM_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(ROOM_LOG_PATH, encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger.addHandler(handler)


_attach_room_log()

TEAM_HOST = "127.0.0.1"
TEAM_PORT = 8765

# The length of the countdown the room waits before it starts the battle.
# The client counts the seconds down on its own, and the room ends the
# countdown by moving the state of the room to the battle.
COUNTDOWN_SECONDS = 15

# The time the room gives the player to decide, on the steps that are not
# the countdown.
DECIDE_SECONDS = 600

# Values from Torappu.UI.AutoChess.Server.AutoChessTeamState.
TEAM_BUILDING = 1
INFO_SHOW = 5
STRATEGY_CHOOSE = 6
ENTER_BATTLE_COUNT_DOWN = 7
IN_BATTLE = 8
DIY_CHOOSE = 10

# Values from Torappu.UI.AutoChess.Server.AutoChessPlayerState.
PLAYER_BUILDING_NOT_READY = 0
PLAYER_BUILDING_READY = 1
PLAYER_INFO_NOT_CONFIRM = 5
PLAYER_STRATEGY_NOT_CHOOSE = 7
PLAYER_STRATEGY_CHOSEN = 8
PLAYER_IN_BATTLE = 9
PLAYER_DIY_NOT_CHOOSE = 11
PLAYER_DIY_CHOSEN = 12

# The ids of the messages of the room protocol.  Every message class of the
# client writes its own id into the base class, so the ids are read out of the
# constructors of the classes of the client.
MSG_PROBE = 1
MSG_PROBE_RET = 2
MSG_JOIN = 5
MSG_JOIN_RET = 6
MSG_TEAM_LEAVE = 603  # TeamLeave
MSG_TEAM_LEAVE_RET = 604  # TeamLeaveRet
MSG_STATUS = 802  # MsgAutoChessTeamStatusDn
MSG_PLAYER_STATE = 804  # AutoChessTeamPlayerStateDn
MSG_READY = 805  # AutoChessTeamReadyInRoomUp
MSG_ENEMY_ASSIGN_READY = 807  # AutoChessTeamEnemyAssignReadyUp
MSG_CHOOSE_STRATEGY = 809  # AutoChessTeamChooseStrategyUp
MSG_CHOOSE_STRATEGY_RET = 810  # AutoChessTeamChooseStrategyDn
MSG_START_MATCH = 813  # AutoChessTeamStartMatchUp
MSG_BACK_TEAM = 815  # BackTeamUp
MSG_CHANGE_BOND_GROUP = 829  # MsgAutoChessTeamChangeBondGroupUp
MSG_CHANGE_BOND_GROUP_RET = 830  # MsgAutoChessTeamChangeBondGroupDn
MSG_DIY_CHOOSE_READY = 831  # AutoChessTeamDiyChooseReadyUp
MSG_DIY_CHOOSE_READY_RET = 832  # AutoChessTeamDiyChooseReadyDn

# Torappu.PlayerAvatarType: NONE, ASSISTANT, ICON, DEFAULT.  The client
# reads the avatar of a player as a name and turns the name into the enum
# of its own, so the name of the player data is sent as it is.  A name the
# enum does not know makes the client fail to read the whole state of the
# room, so an unknown name becomes the name of the default avatar.
AVATAR_TYPES = ("NONE", "ASSISTANT", "ICON", "DEFAULT")
DEFAULT_AVATAR_TYPE = "DEFAULT"


def _string(value):
    encoded = str(value or "").encode("utf-8")
    if len(encoded) > 0xFFFF:
        raise ValueError("auto-chess protocol string is too long")
    return struct.pack(">H", len(encoded)) + encoded


def _plain(value):
    if hasattr(value, "copy"):
        try:
            return value.copy()
        except (AttributeError, TypeError):
            pass
    return value


def _field(player_data, key, default=None):
    try:
        return _plain(player_data[key])
    except (KeyError, TypeError):
        return default


def _name_card_skin(player_data):
    try:
        style = _plain(player_data["nameCardStyle"])
        skin = _plain(style["skin"])
        return str(_plain(skin["selected"]) or "")
    except (KeyError, TypeError):
        return ""


def _is_solo(mode_id):
    """The solo modes are played alone, so they never wait for a teammate."""
    return str(mode_id or "").startswith("mode_single")


@dataclass
class _Team:
    team_id: str
    token: str
    uid: str
    mode_id: str
    identity: dict
    state: int = TEAM_BUILDING
    player_state: int = PLAYER_BUILDING_NOT_READY
    strategy: str = ""
    option_id: int = 0
    # The stage the run is played on.  The client reads it out of the state
    # of the room, so the battle service has to use the same one.
    stage_id: str = DEFAULT_STAGE_ID
    # The pieces the player brings into the run.
    squad: list = field(default_factory=list)
    diy_identifiers: list = field(default_factory=list)
    created_at: int = field(default_factory=lambda: int(time.time()))
    clients: set = field(default_factory=set)
    room_uid: str = ""
    # The moment the state of the room ends.  The client shows the seconds
    # that are left of it and waits for them before it goes on.
    state_end_ts: int = 0
    # The task that moves the room from the countdown into the battle.
    battle_task: object = None


class AutoChessTeamServer:
    """Serve the room handshake required before a solo match starts."""

    def __init__(self, host=TEAM_HOST, port=TEAM_PORT, battle_address=""):
        self.host = host
        self.requested_port = int(port)
        self.port = int(port)
        # The address of the scene the client enters when the run begins.
        # The client reads it out of the state of the room and opens a socket
        # to it, so it is written as "host:port".
        self.battle_address = str(battle_address or "")
        # The service of the scene: the room tells it which run begins when
        # the countdown of the room is over, so the state of the run is built
        # out of the room the player is in.
        self.battle_service = None
        self._server = None
        self._teams = {}
        self._token_to_team = {}
        self._team_id_by_player = {}

    @property
    def address(self):
        return f"{self.host}:{self.port}"

    async def start(self):
        if self._server is not None:
            return
        try:
            self._server = await asyncio.start_server(
                self._handle_client, self.host, self.requested_port
            )
        except OSError:
            if not self.requested_port:
                raise
            logger.warning(
                "Auto-chess team port %d is busy; using an ephemeral local port",
                self.requested_port,
            )
            self._server = await asyncio.start_server(self._handle_client, self.host, 0)
        self.port = self._server.sockets[0].getsockname()[1]
        self._restore_rooms()
        logger.info("Auto-chess team service listening on %s", self.address)

    async def close(self):
        server, self._server = self._server, None
        if server is None:
            return
        server.close()
        await server.wait_closed()
        for team in self._teams.values():
            self._cancel_battle_start(team)
            for writer in list(team.clients):
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass
        self._teams.clear()
        self._token_to_team.clear()
        self._team_id_by_player.clear()

    def create_team(self, player_data, mode_id):
        status = _field(player_data, "status", {})
        if not isinstance(status, dict):
            status = {}
        uid = str(status.get("uid") or "123456789")
        identity = {
            "uid": uid,
            "nickName": str(status.get("nickName") or "博士"),
            "nickNumber": str(status.get("nickNumber") or "0000"),
            "level": int(status.get("level") or 1),
            "avatar": _plain(status.get("avatar")) or {},
            "secretary": str(status.get("secretary") or ""),
            "secretarySkinId": str(status.get("secretarySkinId") or ""),
            "secretarySkinSp": bool(status.get("secretarySkinSp", False)),
            "nameCardSkinId": _name_card_skin(player_data),
        }
        team = _Team(
            team_id=f"solo-{secrets.token_hex(8)}",
            token=secrets.token_urlsafe(24),
            uid=uid,
            mode_id=str(mode_id or "mode_single_1"),
            identity=identity,
            stage_id=DEFAULT_STAGE_ID,
            squad=_squad_of(player_data),
        )
        if _is_solo(team.mode_id):
            # A solo run never waits for a second player: the client goes
            # straight to the screen of the banned bonds.
            team.state = INFO_SHOW
            team.player_state = PLAYER_INFO_NOT_CONFIRM
        team.state_end_ts = int(time.time()) + DECIDE_SECONDS
        self._teams[team.team_id] = team
        self._token_to_team[team.token] = team
        self._team_id_by_player[team.uid] = team.team_id
        self._save_rooms()
        return team

    def _restore_rooms(self):
        """Bring the rooms of the last run of the server back.

        The client joins the room it is in again after the server comes back,
        so a room that is not written down would be lost to the client.
        """
        try:
            records = json.loads(ROOM_STATE_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(records, list):
            return
        for record in records:
            if not isinstance(record, dict):
                continue
            try:
                team = _Team(
                    team_id=str(record["team_id"]),
                    token=str(record["token"]),
                    uid=str(record["uid"]),
                    mode_id=str(record["mode_id"]),
                    identity=dict(record.get("identity") or {}),
                    state=int(record.get("state", INFO_SHOW)),
                    player_state=int(record.get("player_state", PLAYER_INFO_NOT_CONFIRM)),
                    strategy=str(record.get("strategy") or ""),
                    option_id=int(record.get("option_id", 0)),
                    diy_identifiers=list(record.get("diy_identifiers") or []),
                    stage_id=str(record.get("stage_id") or DEFAULT_STAGE_ID),
                    squad=list(record.get("squad") or []),
                    created_at=int(record.get("created_at", 0)) or int(time.time()),
                )
            except (KeyError, TypeError, ValueError):
                continue
            if team.state == ENTER_BATTLE_COUNT_DOWN:
                # The countdown of the room starts again with the client that
                # joins it, so the run begins either way.
                team.state_end_ts = int(time.time()) + COUNTDOWN_SECONDS
            else:
                team.state_end_ts = int(time.time()) + DECIDE_SECONDS
            self._teams[team.team_id] = team
            self._token_to_team[team.token] = team
            self._team_id_by_player[team.uid] = team.team_id
        if self._teams:
            logger.info("Auto-chess: %d rooms came back", len(self._teams))

    def _save_rooms(self):
        """Write the rooms of the auto-chess down, so they outlive the server."""
        records = []
        for team in self._teams.values():
            records.append(
                {
                    "team_id": team.team_id,
                    "token": team.token,
                    "uid": team.uid,
                    "mode_id": team.mode_id,
                    "identity": team.identity,
                    "state": team.state,
                    "player_state": team.player_state,
                    "strategy": team.strategy,
                    "option_id": team.option_id,
                    "diy_identifiers": list(team.diy_identifiers),
                    "stage_id": team.stage_id,
                    "squad": list(team.squad),
                    "created_at": team.created_at,
                }
            )
        try:
            ROOM_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            ROOM_STATE_PATH.write_text(
                json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8"
            )
        except OSError:
            logger.warning("The rooms of the auto-chess could not be written down")

    def find_team(self, team_id):
        return self._teams.get(str(team_id))

    def find_player_team(self, uid):
        return self.find_team(self._team_id_by_player.get(str(uid), ""))

    def remove_team(self, team):
        self._teams.pop(team.team_id, None)
        self._token_to_team.pop(team.token, None)
        if self._team_id_by_player.get(team.uid) == team.team_id:
            self._team_id_by_player.pop(team.uid, None)
        self._save_rooms()

    def team_info(self, team):
        return {
            "teamId": team.team_id,
            "serverAddress": self.address,
            "serverToken": team.token,
        }

    async def _handle_client(self, reader, writer):
        team = None
        try:
            while True:
                packet = await self._read_packet(reader)
                if packet is None:
                    return
                message_id, body = packet
                logger.info(
                    "auto-chess room <- %d (%d bytes) %s", message_id, len(body), body.hex()
                )
                if message_id == MSG_PROBE:
                    await self._write_packet(writer, MSG_PROBE_RET, body)
                elif message_id == MSG_JOIN:
                    uid, offset = self._read_string(body, 0)
                    team_id, offset = self._read_string(body, offset)
                    token, _ = self._read_string(body, offset)
                    team = self._token_to_team.get(token) or self._teams.get(team_id)
                    if team is None:
                        await self._write_packet(
                            writer,
                            MSG_JOIN_RET,
                            struct.pack(">qi", int(time.time()), 1) + _string(""),
                        )
                        return
                    # The client joins the room with the uid it uses in the
                    # room, which is not the uid of the account, so the token
                    # of the room is the proof of the join.  The uid of the
                    # client is the one the room answers with.
                    team.room_uid = uid
                    team.clients.add(writer)
                    await self._write_packet(
                        writer,
                        MSG_JOIN_RET,
                        # CommonJoinDn.OnRead reads time before code and reason.
                        struct.pack(">qi", int(time.time()), 0) + _string(""),
                    )
                    await self._send_status(writer, team)
                    if team.state == ENTER_BATTLE_COUNT_DOWN:
                        # The room was in the countdown when the server was
                        # restarted, so the run begins with the client that
                        # joins it now.
                        self._schedule_battle_start(team)
                elif team is not None:
                    await self._handle_team_message(team, writer, message_id, body)
        except (ConnectionError, OSError, asyncio.IncompleteReadError) as error:
            logger.debug("Auto-chess room connection ended: %s", error)
        finally:
            if team is not None:
                team.clients.discard(writer)
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def _handle_team_message(self, team, writer, message_id, body):
        if message_id == MSG_READY:
            ready = bool(body[-1]) if body else False
            if ready:
                self._enter_state(team, INFO_SHOW, PLAYER_INFO_NOT_CONFIRM)
            else:
                self._enter_state(team, TEAM_BUILDING, PLAYER_BUILDING_NOT_READY)
            await self._broadcast_status(team)
        elif message_id == MSG_ENEMY_ASSIGN_READY:
            ready = bool(body[-1]) if body else False
            if ready:
                self._enter_state(team, STRATEGY_CHOOSE, PLAYER_STRATEGY_NOT_CHOOSE)
            await self._broadcast_status(team)
        elif message_id == MSG_CHOOSE_STRATEGY:
            skip = bool(body[0]) if body else False
            try:
                team.strategy, _ = self._read_string(body, 1)
            except (IndexError, struct.error, UnicodeDecodeError):
                team.strategy = ""
            # The lineup of the player comes after the strategy: the client
            # goes from the step of the strategy to the step of the own
            # lineup of the player.
            self._enter_state(team, DIY_CHOOSE, PLAYER_DIY_NOT_CHOOSE)
            await self._write_packet(writer, MSG_CHOOSE_STRATEGY_RET, self._strategy_body(team))
            await self._broadcast_status(team)
        elif message_id == MSG_CHANGE_BOND_GROUP:
            # The player takes one of the two groups of the banned bonds, the
            # other group stays banned.  A group the room does not have is
            # ignored: the client looks for the group of the option it holds
            # by its id, and a group that is not there leaves the client
            # without any bond at all.
            option = struct.unpack_from(">i", body, 0)[0] if len(body) >= 4 else 0
            if option in self._option_ids(team):
                team.option_id = option
            else:
                logger.info(
                    "auto-chess room: the group %d is not known, the group %d stays",
                    option,
                    team.option_id,
                )
            self._enter_state(team, STRATEGY_CHOOSE, PLAYER_STRATEGY_NOT_CHOOSE)
            await self._write_packet(
                writer, MSG_CHANGE_BOND_GROUP_RET, struct.pack(">i", team.option_id)
            )
            await self._broadcast_status(team)
        elif message_id == MSG_DIY_CHOOSE_READY:
            # The player tells the room which of the operators of his own
            # lineup he brings into the run, and the room tells the pick of
            # every player to the client.  The pick is sent back the way it
            # came in, because the client reads it with a reader of its own.
            team.diy_identifiers = self._read_int_list(body)
            self._enter_state(
                team, ENTER_BATTLE_COUNT_DOWN, PLAYER_DIY_CHOSEN, COUNTDOWN_SECONDS
            )
            await self._write_packet(writer, MSG_DIY_CHOOSE_READY_RET, body)
            await self._broadcast_status(team)
            # The client goes into the battle when the state of the room says
            # that the battle is on, so the room moves itself into it when the
            # countdown is over.
            self._schedule_battle_start(team)
        elif message_id == MSG_START_MATCH:
            if team.state == ENTER_BATTLE_COUNT_DOWN:
                # The run begins once the countdown is over.
                self._enter_state(team, IN_BATTLE, PLAYER_IN_BATTLE)
            else:
                self._enter_state(team, ENTER_BATTLE_COUNT_DOWN, PLAYER_STRATEGY_CHOSEN)
            await self._broadcast_status(team)
        elif message_id == MSG_TEAM_LEAVE:
            # The client waits for the answer of the server to leave the room,
            # without it the screen of the room stays open.
            await self._write_packet(writer, MSG_TEAM_LEAVE_RET, b"")
            self.remove_team(team)
        elif message_id == MSG_BACK_TEAM:
            await self._write_packet(writer, MSG_BACK_TEAM, b"")

    def _enter_state(self, team, state, player_state, seconds=DECIDE_SECONDS):
        """Move the room into a state and give it the time of it."""
        self._cancel_battle_start(team)
        team.state = state
        team.player_state = player_state
        team.state_end_ts = int(time.time()) + seconds
        self._save_rooms()

    def _schedule_battle_start(self, team):
        self._cancel_battle_start(team)
        team.battle_task = asyncio.ensure_future(self._battle_start(team))

    def _cancel_battle_start(self, team):
        task = team.battle_task
        team.battle_task = None
        if task is not None and not task.done():
            task.cancel()

    async def _battle_start(self, team):
        # The countdown of the room ends at the moment it was given, so the
        # wait is the time that is left of it and not a fixed one.
        wait = team.state_end_ts - int(time.time())
        if wait > 0:
            await asyncio.sleep(wait)
        if team.state != ENTER_BATTLE_COUNT_DOWN:
            return
        self._enter_state(team, IN_BATTLE, PLAYER_IN_BATTLE)
        # The scene builds the state of the run out of the room, so it has to
        # know which room the run belongs to before the client enters it.
        if self.battle_service is not None:
            try:
                self.battle_service.set_run(team.team_id)
            except Exception:  # noqa: BLE001 - the scene is optional
                logger.debug("auto-chess room: the scene was not told of the run")
        await self._broadcast_status(team)

    async def _broadcast_status(self, team):
        for writer in list(team.clients):
            try:
                await self._send_status(writer, team)
            except (ConnectionError, OSError):
                team.clients.discard(writer)

    async def _send_status(self, writer, team):
        await self._write_packet(writer, MSG_STATUS, self._status_body(team))

    @staticmethod
    async def _write_packet(writer, message_id, body):
        logger.info(
            "auto-chess room -> %d (%d bytes) %s", message_id, len(body), body.hex()
        )
        writer.write(struct.pack(">II", len(body), message_id) + body)
        await writer.drain()

    @staticmethod
    async def _read_packet(reader):
        try:
            header = await reader.readexactly(8)
        except asyncio.IncompleteReadError as error:
            if not error.partial:
                return None
            raise
        length, message_id = struct.unpack(">II", header)
        if length > 1_048_576:
            raise ValueError("auto-chess packet exceeds 1 MiB")
        return message_id, await reader.readexactly(length)

    @staticmethod
    def _read_string(body, offset):
        length = struct.unpack_from(">H", body, offset)[0]
        start = offset + 2
        end = start + length
        return body[start:end].decode("utf-8"), end

    @staticmethod
    def _read_int_list(body):
        """The numbers of a message, in the shape the client writes them.

        The client writes the numbers of the pick of the player either as
        short or as int, and the length of the message tells which one it
        is: the numbers take two bytes each or four bytes each.
        """
        if len(body) < 2:
            return []
        count = struct.unpack_from(">H", body, 0)[0]
        for width in (2, 4):
            if len(body) != 2 + count * width:
                continue
            if width == 2:
                return [
                    struct.unpack_from(">h", body, 2 + index * 2)[0]
                    for index in range(count)
                ]
            return [
                struct.unpack_from(">i", body, 2 + index * 4)[0]
                for index in range(count)
            ]
        return []

    @staticmethod
    def _short_list_body(values):
        """The numbers of the state of the room, in the shape the client reads them.

        The client reads the lists of the numbers of the state of the room
        as short: every number of them takes two bytes, not four.  A number
        that is written in four bytes shifts everything that follows it, and
        the client then reads the rest of the state of the room as garbage.
        """
        body = struct.pack(">H", len(values))
        for value in values:
            body += struct.pack(">h", max(-32768, min(32767, int(value))))
        return body

    @staticmethod
    def _uid_of(team):
        """The uid of the player in the room.

        The client looks for its own player status among the players of the
        room by the uid it uses in the room, and that uid is the one it
        sends when it joins the room.
        """
        return team.room_uid or team.uid

    @staticmethod
    def _player_body(team):
        identity = team.identity
        avatar = identity.get("avatar") or {}
        body = b"".join(
            _string(value)
            for value in (AutoChessTeamServer._uid_of(team), identity.get("nickName"), identity.get("nickNumber"))
        )
        # The avatar of a player is the name of the type of it and not a
        # number: the client turns the name into the enum of the types of
        # the avatars.
        avatar_type = str(avatar.get("type", "ICON")).upper()
        if avatar_type not in AVATAR_TYPES:
            avatar_type = DEFAULT_AVATAR_TYPE
        body += _string(avatar_type)
        body += _string(avatar.get("id", "avatar_def_10"))
        body += _string(identity.get("secretary"))
        body += _string(identity.get("secretarySkinId"))
        body += struct.pack(">?", identity.get("secretarySkinSp", False))
        body += _string(identity.get("nameCardSkinId"))
        # nameCardSkinTmpl, title list, strategy
        # MsgAutoChessPlayerStatus.Read uses a signed byte for the template.
        body += struct.pack(">bH", 0, 0) + _string("")
        # level, player state, connection state, jointTs, medalCount,
        # gsChannel, currentOptionId
        body += struct.pack(
            ">ibbiiBb",
            identity.get("level", 1),
            team.player_state,
            0,
            int(time.time()),
            0,
            0,
            team.option_id,
        )
        # The groups of the banned bonds and the DIY identifiers.
        body += AutoChessTeamServer._banned_options_body(team)
        body += AutoChessTeamServer._short_list_body(team.diy_identifiers)
        return body

    @staticmethod
    def _option_ids(team):
        """The ids of the groups of the banned bonds the room offers."""
        return range(len(AutoChessTeamServer._banned_units(team)))

    @staticmethod
    def _banned_units(team):
        """The groups of the banned bonds, with the pieces of every bond."""
        return banned_bond_units(
            team.mode_id, f"{team.team_id}:{team.mode_id}", int(time.time())
        )

    @staticmethod
    def _banned_options_body(team):
        """The groups of the banned bonds, in the shape the client reads.

        The client reads the groups of the banned bonds into a list of the
        options, and every option holds the id of it and the bonds of it.
        Every bond holds the pieces of it, and the client drops a bond
        without any piece out of the group, so the pieces are named.
        """
        groups = AutoChessTeamServer._banned_units(team)
        body = struct.pack(">H", len(groups))
        for option_id, bonds in enumerate(groups):
            body += struct.pack(">b", option_id)
            body += struct.pack(">H", len(bonds))
            for bond_id, chess_ids in bonds:
                body += _string(bond_id)
                # The pieces of the chess that the bond touches.  The client
                # reads the numbers of the pieces as short.
                body += struct.pack(">H", len(chess_ids))
                for chess_id in chess_ids:
                    body += struct.pack(">h", chess_id)
        return body

    def _scene_body(self, team):
        """The scene the client enters when the run begins.

        The scene is read as three strings: the id of the scene, the address
        of the server of it and the token of the player on it.  The client
        splits the address on a colon and takes the host out of the first
        part and the port out of the second one, so the address is written
        as "host:port".
        """
        return (
            _string(team.team_id)
            + _string(self.battle_address)
            + _string(team.token)
        )

    def _status_body(self, team):
        # AutoChessTeamStatus.Read places matchFlag before modeRange.
        uid = self._uid_of(team)
        body = struct.pack(">qb?b", team.state_end_ts, team.state, False, 0)
        body += _string(team.mode_id) + _string(uid)
        body += struct.pack(">H", 0) + _string("boss_1")
        body += struct.pack(">H", 1) + self._player_body(team)
        body += self._scene_body(team)
        body += struct.pack(">q?", team.state_end_ts, True)
        body += _string(uid) + struct.pack(">H", 1)
        body += _string(uid) + _string(team.strategy) + struct.pack(">i", 0)
        body += _string(team.stage_id)
        return body

    def battle_player(self, team_id):
        """What the battle service needs to know about the player of a room.

        The battle service builds the state of the run out of it, so the room
        gives the name of the player, the mode of the run and the card of the
        player.
        """
        team = self._teams.get(str(team_id or ""))
        if team is None:
            return {}
        identity = team.identity or {}
        avatar = identity.get("avatar") or {}
        return {
            "uid": self._uid_of(team),
            "modeId": team.mode_id,
            "stageId": team.stage_id,
            "strategy": team.strategy,
            "squad": list(team.squad),
            "card": {
                "nickName": str(identity.get("nickName") or "博士"),
                "nickNumber": str(identity.get("nickNumber") or "0000"),
                "avatarType": str(avatar.get("type") or "ICON").upper(),
                "avatarId": str(avatar.get("id") or "avatar_def_10"),
                "secretary": str(identity.get("secretary") or ""),
                "secretarySkinId": str(identity.get("secretarySkinId") or ""),
                "secretarySkinSp": bool(identity.get("secretarySkinSp", False)),
                "level": int(identity.get("level", 1) or 1),
                "nameCardSkin": str(identity.get("nameCardSkinId") or ""),
                "nameCardSkinTmpl": 0,
            },
        }

    @classmethod
    def _strategy_body(cls, team):
        uid = cls._uid_of(team)
        body = struct.pack(">q?", int(time.time()) + 600, True)
        body += _string(uid) + struct.pack(">H", 1)
        body += _string(uid) + _string(team.strategy) + struct.pack(">i", 0)
        return body
