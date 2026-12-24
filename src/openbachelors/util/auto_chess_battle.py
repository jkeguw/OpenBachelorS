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
import json
import logging
import struct
import time
from pathlib import Path

from .auto_chess_battle_protocol import (
    GAME_STATE_PREPARE,
    MSG_ALL_STATE_SYNC,
    MSG_CHANGE_STATUS,
    MSG_LOADING_READY,
    MSG_PREPARATION_STATUS,
    PLAYER_STATE_LOADING_NOT_READY,
    all_state_sync,
    char_chess,
    chess_bond_info,
    player_card_info,
    player_runtime_info,
    player_static_info,
    preparation_status,
    scene_status,
    squad_slot,
    store_good,
)
from .auto_chess_team import DEFAULT_STAGE_ID, _string
from .opening_auto_chess import bond_infos, chess_identifier, shop_chess_ids, shop_price


logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

BATTLE_LOG_PATH = Path(__file__).resolve().parents[3] / "tmp" / "auto-chess-battle.log"

# The room of the last run of the auto-chess.  The client opens the socket of
# the scene again when it comes back from a lost connection, but it does not
# join the scene again, so the room is written down here to find the run of
# the client again.
STATE_PATH = Path(__file__).resolve().parents[3] / "tmp" / "auto-chess-battle-state.json"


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
        # The room the player of the scene comes from.  The client does not
        # join the scene again when it comes back from a lost connection, so
        # the room is written down here and the state of the run is sent to
        # the client again when it reconnects.
        self._team_id = self._read_team_id()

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
        joined = False
        state_sent = False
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
                if message_id == MSG_JOIN:
                    joined = True
                    state_sent = True
                elif message_id == MSG_PROBE and not joined and not state_sent:
                    # The client opens the socket of the scene again when it
                    # comes back from a lost connection, but it does not join
                    # the scene again, so the state of the run is sent to it
                    # once more, or the client waits for it forever.  The
                    # state is sent once per connection: sending it again with
                    # every heartbeat would fill the client with the state of
                    # a run it has already read.
                    await self._send_state_again(writer)
                    state_sent = True
        except (ConnectionError, OSError, asyncio.IncompleteReadError) as error:
            logger.debug("Auto-chess battle connection ended: %s", error)
        finally:
            self._writers.discard(writer)
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def _send_state_again(self, writer):
        """Send the state of the run to a client that came back."""
        if not self._team_id:
            return
        logger.info(
            "auto-chess battle: the client came back, the state of the run is sent again"
        )
        await self._send_all_state_sync(writer, self._team_id)

    def _read_team_id(self):
        """The room of the last run the client played."""
        try:
            with open(STATE_PATH, encoding="utf-8") as handle:
                return json.load(handle).get("teamId", "")
        except (OSError, ValueError):
            return ""

    def _write_team_id(self, team_id):
        """Write the room of the last run down, so that it survives a restart."""
        self._team_id = team_id
        try:
            STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(STATE_PATH, "w", encoding="utf-8") as handle:
                json.dump({"teamId": team_id}, handle)
        except OSError:
            logger.debug("auto-chess battle: the room was not written down")

    def set_run(self, team_id):
        """The room the run that is about to begin belongs to.

        The room tells the scene which run it is when the countdown of the
        room is over, so the state of the run is built out of the room the
        player is in and not out of the room of an earlier run.
        """
        if not team_id:
            return
        logger.info("auto-chess battle: the run of the room %s begins", team_id)
        self._write_team_id(team_id)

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
            team_id = self._join_strings(body)[1] if len(self._join_strings(body)) > 1 else ""
            self._write_team_id(team_id)
            await self._send_all_state_sync(writer, team_id)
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

    def _player_of(self, team_id):
        """What the client of the scene plays: the room it comes from."""
        player = {}
        if self.team_service is not None and team_id:
            try:
                player = self.team_service.battle_player(team_id) or {}
            except Exception:  # noqa: BLE001 - the room is optional
                player = {}
        if not player:
            player = {"uid": "", "modeId": "", "strategy": "", "card": {}}
        return player

    async def _send_all_state_sync(self, writer, team_id=""):
        """Send the state of the run to the client.

        The state of the run is the first message of the scene: the client
        fills the scene of the run with it and waits for it before it shows
        the preparation of the run.
        """
        player = self._player_of(team_id)
        card = player.get("card") or {}
        timestamp = int(time.time())
        mode_id = str(player.get("modeId") or "mode_single_20")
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
        # The board of the preparation is built out of the state of the
        # preparation of the player, and the pieces of it are the pieces the
        # player brings into the run.  The number of a piece is the number of
        # it among the pieces of the activity.
        pieces = []
        for index, slot in enumerate(player.get("squad") or []):
            chess_id = str(slot.get("chessId") or "")
            if not chess_id:
                continue
            pieces.append(
                char_chess(
                    inst_id=index + 1,
                    chess_identifier=chess_identifier(chess_id, timestamp),
                )
            )
        goods = [
            store_good(
                chess_identifier=chess_identifier(chess_id, timestamp),
                slot_id=index,
                price=shop_price(timestamp),
            )
            for index, chess_id in enumerate(shop_chess_ids(mode_id, timestamp))
        ]
        # The panel of the strategy of the player is filled with the bonds of
        # the mode, and the client counts the pieces of the player of every
        # one of them.
        lineup = [
            str(slot.get("chessId") or "")
            for slot in (player.get("squad") or [])
            if str(slot.get("chessId") or "")
        ]
        bonds = [
            chess_bond_info(
                bond_identifier=number,
                char_cnt=count,
                is_active=active,
            )
            for number, count, active in bond_infos(mode_id, timestamp, lineup)
        ]
        preparation = preparation_status(
            uid_index=1,
            char_chess=pieces,
            goods=goods,
            bonds=bonds,
        )
        static_players = [
            player_static_info(
                uid=str(player.get("uid") or ""),
                index=1,
                squad=squad,
                band_id=str(player.get("strategy") or ""),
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
                mode_id=mode_id,
                stage_id=str(player.get("stageId") or DEFAULT_STAGE_ID),
                static_players=static_players,
                players=players,
                preparations=[preparation],
            ),
        )
        # The client does not begin the preparation on its own: the state of
        # the scene is what the server changes, and the client waits for the
        # change of it before it shows the preparation.  Without the change the
        # client stays on the bench of the pieces with no round and no clock.
        await self._write_packet(
            writer,
            MSG_CHANGE_STATUS,
            scene_status(
                players,
                ob_uid_index=1,
                preparations=[preparation],
                state=GAME_STATE_PREPARE,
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
