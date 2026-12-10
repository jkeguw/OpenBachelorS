"""Local single-player room service for the auto-chess client protocol."""

import asyncio
import logging
import secrets
import struct
import time
from dataclasses import dataclass, field


logger = logging.getLogger(__name__)

TEAM_HOST = "127.0.0.1"
TEAM_PORT = 8765

# Values from Torappu.UI.AutoChess.Server.AutoChessTeamState.
TEAM_BUILDING = 1
INFO_SHOW = 5
STRATEGY_CHOOSE = 6
ENTER_BATTLE_COUNT_DOWN = 7

# Values from Torappu.UI.AutoChess.Server.AutoChessPlayerState.
PLAYER_BUILDING_NOT_READY = 0
PLAYER_BUILDING_READY = 1
PLAYER_INFO_NOT_CONFIRM = 5
PLAYER_STRATEGY_NOT_CHOOSE = 7
PLAYER_STRATEGY_CHOSEN = 8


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
    created_at: int = field(default_factory=lambda: int(time.time()))
    clients: set = field(default_factory=set)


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
        uid = str(_field(player_data, "uid", "123456789"))
        identity = {
            "uid": uid,
            "nickName": str(_field(player_data, "nickName", "博士")),
            "nickNumber": str(_field(player_data, "nickNumber", "0000")),
            "level": int(_field(player_data, "level", 1) or 1),
            "avatar": _plain(_field(player_data, "avatar", {})) or {},
            "secretary": str(_field(player_data, "secretary", "")),
            "secretarySkinId": str(_field(player_data, "secretarySkinId", "")),
            "secretarySkinSp": bool(_field(player_data, "secretarySkinSp", False)),
            "nameCardSkinId": _name_card_skin(player_data),
        }
        team = _Team(
            team_id=f"solo-{secrets.token_hex(8)}",
            token=secrets.token_urlsafe(24),
            uid=uid,
            mode_id=str(mode_id or "mode_single_1"),
            identity=identity,
        )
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
                if message_id == 1:
                    await self._write_packet(writer, 2, body)
                elif message_id == 5:
                    uid, offset = self._read_string(body, 0)
                    team_id, offset = self._read_string(body, offset)
                    token, _ = self._read_string(body, offset)
                    team = self._token_to_team.get(token) or self._teams.get(team_id)
                    if team is None or team.uid != uid:
                        await self._write_packet(
                            writer,
                            6,
                            struct.pack(">qi", int(time.time()), 1) + _string(""),
                        )
                        return
                    team.clients.add(writer)
                    await self._write_packet(
                        writer,
                        6,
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
        if message_id == 805:
            ready = bool(body[-1]) if body else False
            team.player_state = (
                PLAYER_BUILDING_READY if ready else PLAYER_BUILDING_NOT_READY
            )
            if ready:
                team.state = INFO_SHOW
                team.player_state = PLAYER_INFO_NOT_CONFIRM
            await self._broadcast_status(team)
        elif message_id == 807:
            ready = bool(body[-1]) if body else False
            if ready:
                team.state = STRATEGY_CHOOSE
                team.player_state = PLAYER_STRATEGY_NOT_CHOOSE
            await self._broadcast_status(team)
        elif message_id == 809:
            skip = bool(body[0]) if body else False
            try:
                team.strategy, _ = self._read_string(body, 1)
            except (IndexError, struct.error, UnicodeDecodeError):
                team.strategy = ""
            team.player_state = PLAYER_STRATEGY_CHOSEN
            team.state = ENTER_BATTLE_COUNT_DOWN
            await self._write_packet(writer, 810, self._strategy_body(team))
            await self._broadcast_status(team)
        elif message_id == 831:
            team.player_state = PLAYER_STRATEGY_CHOSEN
            await self._broadcast_status(team)
        elif message_id in (603, 815):
            self.remove_team(team)

    async def _broadcast_status(self, team):
        for writer in list(team.clients):
            try:
                await self._send_status(writer, team)
            except (ConnectionError, OSError):
                team.clients.discard(writer)

    async def _send_status(self, writer, team):
        await self._write_packet(writer, 802, self._status_body(team))

    @staticmethod
    async def _write_packet(writer, message_id, body):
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
    def _player_body(team):
        identity = team.identity
        avatar = identity.get("avatar") or {}
        body = b"".join(
            _string(identity.get(key))
            for key in ("uid", "nickName", "nickNumber")
        )
        body += _string(avatar.get("type", "ICON"))
        body += _string(avatar.get("id", "avatar_def_10"))
        body += _string(identity.get("secretary"))
        body += _string(identity.get("secretarySkinId"))
        body += struct.pack(">?", identity.get("secretarySkinSp", False))
        body += _string(identity.get("nameCardSkinId"))
        # nameCardSkinTmpl, title list, strategy
        # MsgAutoChessPlayerStatus.Read uses a signed byte for the template.
        body += struct.pack(">bH", 0, 0) + _string("")
        # level, player state, connection state, jointTs, medalCount,
        # gsChannel, currentOptionId, banned options, DIY identifiers
        body += struct.pack(
            ">ibbiiBbHH",
            identity.get("level", 1),
            team.player_state,
            0,
            int(time.time()),
            0,
            0,
            0,
            0,
            0,
        )
        return body

    @classmethod
    def _status_body(cls, team):
        # AutoChessTeamStatus.Read places matchFlag before modeRange.
        body = struct.pack(">qb?b", int(time.time()) + 600, team.state, False, 0)
        body += _string(team.mode_id) + _string(team.uid)
        body += struct.pack(">H", 0) + _string("boss_1")
        body += struct.pack(">H", 1) + cls._player_body(team)
        body += _string("") * 3
        body += struct.pack(">q?", int(time.time()) + 600, True)
        body += _string(team.uid) + struct.pack(">H", 1)
        body += _string(team.uid) + _string(team.strategy) + struct.pack(">i", 0)
        body += _string("act3autochess_m02")
        return body

    @staticmethod
    def _strategy_body(team):
        body = struct.pack(">q?", int(time.time()) + 600, True)
        body += _string(team.uid) + struct.pack(">H", 1)
        body += _string(team.uid) + _string(team.strategy) + struct.pack(">i", 0)
        return body
