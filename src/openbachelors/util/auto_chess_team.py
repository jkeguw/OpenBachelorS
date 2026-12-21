"""Local single-player room service for the auto-chess client protocol."""

import asyncio
import logging
import secrets
import struct
import time
from dataclasses import dataclass, field

from .opening_auto_chess import banned_bond_groups


logger = logging.getLogger(__name__)
# The room protocol is spoken by the client only, so the trace of it is worth
# keeping even when the server itself runs quietly.
logger.setLevel(logging.DEBUG)

TEAM_HOST = "127.0.0.1"
TEAM_PORT = 8765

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
    diy_identifiers: list = field(default_factory=list)
    created_at: int = field(default_factory=lambda: int(time.time()))
    clients: set = field(default_factory=set)
    room_uid: str = ""


class AutoChessTeamServer:
    """Serve the room handshake required before a solo match starts."""

    def __init__(self, host=TEAM_HOST, port=TEAM_PORT):
        self.host = host
        self.requested_port = int(port)
        self.port = int(port)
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
        logger.info("Auto-chess team service listening on %s", self.address)

    async def close(self):
        server, self._server = self._server, None
        if server is None:
            return
        server.close()
        await server.wait_closed()
        for team in self._teams.values():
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
        )
        if _is_solo(team.mode_id):
            # A solo run never waits for a second player: the client goes
            # straight to the screen of the banned bonds.
            team.state = INFO_SHOW
            team.player_state = PLAYER_INFO_NOT_CONFIRM
        self._teams[team.team_id] = team
        self._token_to_team[team.token] = team
        self._team_id_by_player[team.uid] = team.team_id
        return team

    def find_team(self, team_id):
        return self._teams.get(str(team_id))

    def find_player_team(self, uid):
        return self.find_team(self._team_id_by_player.get(str(uid), ""))

    def remove_team(self, team):
        self._teams.pop(team.team_id, None)
        self._token_to_team.pop(team.token, None)
        if self._team_id_by_player.get(team.uid) == team.team_id:
            self._team_id_by_player.pop(team.uid, None)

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
                logger.info("auto-chess room <- %d (%d bytes)", message_id, len(body))
                logger.debug("auto-chess room <- %d %s", message_id, body[:96].hex())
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
                team.state = INFO_SHOW
                team.player_state = PLAYER_INFO_NOT_CONFIRM
            else:
                team.state = TEAM_BUILDING
                team.player_state = PLAYER_BUILDING_NOT_READY
            await self._broadcast_status(team)
        elif message_id == MSG_ENEMY_ASSIGN_READY:
            ready = bool(body[-1]) if body else False
            if ready:
                team.state = STRATEGY_CHOOSE
                team.player_state = PLAYER_STRATEGY_NOT_CHOOSE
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
            team.player_state = PLAYER_DIY_NOT_CHOOSE
            team.state = DIY_CHOOSE
            await self._write_packet(writer, MSG_CHOOSE_STRATEGY_RET, self._strategy_body(team))
            await self._broadcast_status(team)
        elif message_id == MSG_CHANGE_BOND_GROUP:
            # The player takes one of the two groups of the banned bonds, the
            # other group stays banned.
            option = struct.unpack_from(">i", body, 0)[0] if len(body) >= 4 else 0
            team.option_id = option
            team.state = STRATEGY_CHOOSE
            team.player_state = PLAYER_STRATEGY_NOT_CHOOSE
            await self._write_packet(
                writer, MSG_CHANGE_BOND_GROUP_RET, struct.pack(">i", option)
            )
            await self._broadcast_status(team)
        elif message_id == MSG_DIY_CHOOSE_READY:
            # The player tells the room which of the operators of his own
            # lineup he brings into the run, and the room tells the pick of
            # every player to the client.
            team.diy_identifiers = self._read_int_list(body)
            team.player_state = PLAYER_DIY_CHOSEN
            team.state = ENTER_BATTLE_COUNT_DOWN
            await self._write_packet(
                writer, MSG_DIY_CHOOSE_READY_RET, self._int_list_body(team.diy_identifiers)
            )
            await self._broadcast_status(team)
        elif message_id == MSG_START_MATCH:
            if team.state == ENTER_BATTLE_COUNT_DOWN:
                # The run begins once the countdown is over.
                team.state = IN_BATTLE
                team.player_state = PLAYER_IN_BATTLE
            else:
                team.state = ENTER_BATTLE_COUNT_DOWN
                team.player_state = PLAYER_STRATEGY_CHOSEN
            await self._broadcast_status(team)
        elif message_id == MSG_TEAM_LEAVE:
            # The client waits for the answer of the server to leave the room,
            # without it the screen of the room stays open.
            await self._write_packet(writer, MSG_TEAM_LEAVE_RET, b"")
            self.remove_team(team)
        elif message_id == MSG_BACK_TEAM:
            await self._write_packet(writer, MSG_BACK_TEAM, b"")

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
        logger.info("auto-chess room -> %d (%d bytes)", message_id, len(body))
        logger.debug("auto-chess room -> %d %s", message_id, body[:96].hex())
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
        """The numbers of a message, in the shape the client writes them."""
        if len(body) < 2:
            return []
        count = struct.unpack_from(">H", body, 0)[0]
        values = []
        for index in range(count):
            offset = 2 + index * 4
            if offset + 4 > len(body):
                break
            values.append(struct.unpack_from(">i", body, offset)[0])
        return values

    @staticmethod
    def _int_list_body(values):
        """The numbers of a message, in the shape the client reads them."""
        body = struct.pack(">H", len(values))
        for value in values:
            body += struct.pack(">i", value)
        return body

    @staticmethod
    def _uid_of(team):
        """The uid the client uses in the room."""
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
        body += AutoChessTeamServer._int_list_body(team.diy_identifiers)
        return body

    @staticmethod
    def _banned_options_body(team):
        """The groups of the banned bonds, in the shape the client reads.

        The client reads the groups of the banned bonds into a list of the
        options, and every option holds the id of it and the bonds of it.
        """
        groups = banned_bond_groups(
            team.mode_id, f"{team.team_id}:{team.mode_id}", int(time.time())
        )
        body = struct.pack(">H", len(groups))
        for option_id, bonds in enumerate(groups):
            body += struct.pack(">b", option_id)
            body += struct.pack(">H", len(bonds))
            for bond_id in bonds:
                body += _string(bond_id)
                # The pieces of the chess that the bond touches.
                body += struct.pack(">H", 0)
        return body

    @classmethod
    def _status_body(cls, team):
        # AutoChessTeamStatus.Read places matchFlag before modeRange.
        uid = cls._uid_of(team)
        body = struct.pack(">qb?b", int(time.time()) + 600, team.state, False, 0)
        body += _string(team.mode_id) + _string(uid)
        body += struct.pack(">H", 0) + _string("boss_1")
        body += struct.pack(">H", 1) + cls._player_body(team)
        body += _string("") * 3
        body += struct.pack(">q?", int(time.time()) + 600, True)
        body += _string(uid) + struct.pack(">H", 1)
        body += _string(uid) + _string(team.strategy) + struct.pack(">i", 0)
        body += _string("act3autochess_m02")
        return body

    @classmethod
    def _strategy_body(cls, team):
        uid = cls._uid_of(team)
        body = struct.pack(">q?", int(time.time()) + 600, True)
        body += _string(uid) + struct.pack(">H", 1)
        body += _string(uid) + _string(team.strategy) + struct.pack(">i", 0)
        return body
