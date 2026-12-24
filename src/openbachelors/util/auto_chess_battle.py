"""The battle service of the auto-chess: the scene the player enters to play.

The client reads the address of the scene out of the state of the room and
opens a socket to it, so the scene needs a server of its own.  The client
splits the address on a colon and takes the host out of the first part and
the port out of the second one, so the address of the scene is written as
``host:port``.

The protocol of the scene is spoken by the client only, so the trace of it
goes into a file of its own: the trace is the only place where the shape of
the messages of the scene can be read.
"""

import asyncio
import logging
import struct
import time
from pathlib import Path

from .auto_chess_battle_protocol import (
    MSG_ALL_STATE_SYNC,
    MSG_LOADING_READY,
    MSG_PREPARATION_STATUS,
    PLAYER_STATE_LOADING_NOT_READY,
    all_state_sync,
    player_card_info,
    player_runtime_info,
    player_static_info,
    preparation_status,
    squad_slot,
)
from .auto_chess_team import DEFAULT_STAGE_ID, _string


logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

BATTLE_LOG_PATH = Path(__file__).resolve().parents[3] / "tmp" / "auto-chess-battle.log"


def _attach_battle_log():
    if logger.handlers:
        return
    try:
        BATTLE_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(BATTLE_LOG_PATH, encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger.addHandler(handler)


_attach_battle_log()

BATTLE_HOST = "127.0.0.1"
BATTLE_PORT = 8766

# The heartbeat of the socket layer of the client: it asks and the server
# answers with the same body.
MSG_PROBE = 1
MSG_PROBE_RET = 2

# The join of the client and the answer of the server.  The ids belong to the
# socket layer of the client, every service of the client joins with them.
MSG_JOIN = 5
MSG_JOIN_RET = 6


class AutoChessBattleServer:
    """Serve the scene of the auto-chess: the run itself is played there."""

    def __init__(self, host=BATTLE_HOST, port=BATTLE_PORT):
        self.host = host
        self.requested_port = int(port)
        self.port = int(port)
        self._server = None
        self._writers = set()
        # The service of the rooms: the state of the run is built out of the
        # room the player comes from.
        self.team_service = None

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
                "Auto-chess battle port %d is busy; using an ephemeral local port",
                self.requested_port,
            )
            self._server = await asyncio.start_server(self._handle_client, self.host, 0)
        self.port = self._server.sockets[0].getsockname()[1]
        logger.info("Auto-chess battle service listening on %s", self.address)

    async def close(self):
        server, self._server = self._server, None
        if server is None:
            return
        server.close()
        await server.wait_closed()
        for writer in list(self._writers):
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
        self._writers.clear()

    async def _handle_client(self, reader, writer):
        self._writers.add(writer)
        peer = writer.get_extra_info("peername")
        logger.info("auto-chess battle: the client connected from %s", peer)
        try:
            while True:
                packet = await self._read_packet(reader)
                if packet is None:
                    return
                message_id, body = packet
                logger.info(
                    "auto-chess battle <- %d (%d bytes) %s",
                    message_id,
                    len(body),
                    body.hex(),
                )
                await self._answer(writer, message_id, body)
        except (ConnectionError, OSError, asyncio.IncompleteReadError) as error:
            logger.debug("Auto-chess battle connection ended: %s", error)
        finally:
            self._writers.discard(writer)
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def _answer(self, writer, message_id, body):
        """Answer the messages the client sends on the socket of the scene."""
        if message_id == MSG_PROBE:
            await self._write_packet(writer, MSG_PROBE_RET, body)
        elif message_id == MSG_JOIN:
            # The answer of the join is the same in every service of the
            # client: the time, the code of the answer and the reason.
            await self._write_packet(
                writer,
                MSG_JOIN_RET,
                struct.pack(">qi", int(time.time()), 0) + _string(""),
            )
            # The client waits for the state of the run once it is in the
            # scene, so the state of the run follows the answer of the join.
            await self._send_all_state_sync(writer, body)
        elif message_id == MSG_LOADING_READY:
            # The client tells the scene that it has loaded, and the scene
            # answers with the state of the preparation of the player.
            await self._write_packet(
                writer, MSG_PREPARATION_STATUS, preparation_status()
            )
            logger.info(
                "auto-chess battle: the client has loaded, the preparation is sent"
            )
        else:
            # Every other message of the scene is answered once the shape of
            # it is known; until then it is only written down.
            logger.info("auto-chess battle: the message %d is not answered yet", message_id)

    @staticmethod
    def _join_strings(body):
        """The strings the join of the client carries.

        The join of the scene is the join of the room: the uid the player uses
        in the room, the id of the room and the token of it.
        """
        values = []
        offset = 0
        while offset + 2 <= len(body):
            length = struct.unpack_from(">H", body, offset)[0]
            offset += 2
            if offset + length > len(body):
                break
            values.append(body[offset:offset + length].decode("utf-8", "replace"))
            offset += length
            if len(values) >= 3:
                break
        return values

    def _player_of(self, body):
        """What the client of the scene plays: the room it comes from."""
        strings = self._join_strings(body)
        uid = strings[0] if strings else ""
        team_id = strings[1] if len(strings) > 1 else ""
        player = {}
        if self.team_service is not None and team_id:
            try:
                player = self.team_service.battle_player(team_id) or {}
            except Exception:  # noqa: BLE001 - the room is optional
                player = {}
        if not player:
            player = {"uid": uid, "modeId": "", "strategy": "", "card": {}}
        return player

    async def _send_all_state_sync(self, writer, body=b""):
        """Send the state of the run to the client.

        The state of the run is the first message of the scene: the client
        fills the scene of the run with it and waits for it before it shows
        the preparation of the run.
        """
        player = self._player_of(body)
        card = player.get("card") or {}
        squad = [
            squad_slot(
                chess_id=slot.get("chessId", ""),
                char_id=slot.get("charId", ""),
                tmpl_id=slot.get("tmplId", ""),
                cultivate_effect_id=slot.get("cultivateEffect", ""),
                current_equip=slot.get("currentEquip", ""),
                skin_id=slot.get("skin", ""),
                slot_type=slot.get("type", 0),
                potential_rank=slot.get("potentialRank", 0),
                skill_index=slot.get("skillIndex", 0),
            )
            for slot in (player.get("squad") or [])
        ]
        static_players = [
            player_static_info(
                uid=str(player.get("uid") or ""),
                index=0,
                squad=squad,
                band_id="",
                card_info=player_card_info(
                    nick_name=card.get("nickName", ""),
                    nick_number=card.get("nickNumber", ""),
                    avatar_type=card.get("avatarType", ""),
                    avatar_id=card.get("avatarId", ""),
                    secretary=card.get("secretary", ""),
                    secretary_skin_id=card.get("secretarySkinId", ""),
                    secretary_skin_sp=card.get("secretarySkinSp", False),
                    level=card.get("level", 1),
                    name_card_skin=card.get("nameCardSkin", ""),
                    name_card_skin_tmpl=card.get("nameCardSkinTmpl", 0),
                ),
                auto_chess_skin="",
                banned_units=[],
            )
        ]
        players = [player_runtime_info(state=PLAYER_STATE_LOADING_NOT_READY)]
        await self._write_packet(
            writer,
            MSG_ALL_STATE_SYNC,
            all_state_sync(
                mode_id=str(player.get("modeId") or "mode_single_20"),
                stage_id=str(player.get("stageId") or DEFAULT_STAGE_ID),
                static_players=static_players,
                players=players,
            ),
        )

    @staticmethod
    async def _write_packet(writer, message_id, body):
        logger.info(
            "auto-chess battle -> %d (%d bytes) %s", message_id, len(body), body.hex()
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
            raise ValueError("auto-chess battle packet exceeds 1 MiB")
        return message_id, await reader.readexactly(length)
