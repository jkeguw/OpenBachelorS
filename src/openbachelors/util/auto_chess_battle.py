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
    all_state_sync,
    player_runtime_info,
)
from .auto_chess_team import _string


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
            await self._send_all_state_sync(writer)
        elif message_id == MSG_LOADING_READY:
            # The client tells the scene that it has loaded.  The scene
            # answers with the state of the preparation of the player, and
            # that answer is written down until its shape is known.
            logger.info(
                "auto-chess battle: the client has loaded, the preparation is not answered yet"
            )
        else:
            # Every other message of the scene is answered once the shape of
            # it is known; until then it is only written down.
            logger.info("auto-chess battle: the message %d is not answered yet", message_id)

    async def _send_all_state_sync(self, writer):
        """Send the state of the run to the client.

        The state of the run is the first message of the scene: the client
        fills the scene of the run with it and waits for it before it shows
        the preparation of the run.
        """
        players = [player_runtime_info()]
        await self._write_packet(
            writer,
            MSG_ALL_STATE_SYNC,
            all_state_sync(players=players),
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
