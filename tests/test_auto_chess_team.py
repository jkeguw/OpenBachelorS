import asyncio
import inspect
import struct
from types import SimpleNamespace

from openbachelors.bp.bp_autoChess import auto_chess_create_team
from openbachelors.util.auto_chess_team import (
    ENTER_BATTLE_COUNT_DOWN,
    INFO_SHOW,
    STRATEGY_CHOOSE,
    AutoChessTeamServer,
)


def _wire_string(value):
    encoded = value.encode("utf-8")
    return struct.pack(">H", len(encoded)) + encoded


async def _read_packet(reader):
    length, message_id = struct.unpack(">II", await reader.readexactly(8))
    return message_id, await reader.readexactly(length)


async def _send_packet(writer, message_id, body=b""):
    writer.write(struct.pack(">II", len(body), message_id) + body)
    await writer.drain()


def _team_state(body):
    return struct.unpack_from(">qb?b", body)[1]


def test_single_player_room_handshake_and_strategy_flow():
    async def run():
        service = AutoChessTeamServer(port=0)
        await service.start()
        try:
            player = {
                "uid": "player-1",
                "nickName": "Doctor",
                "nickNumber": "0001",
                "level": 120,
                "avatar": {"type": "ICON", "id": "avatar_def_10"},
            }
            team = service.create_team(player, "mode_single_20")
            reader, writer = await asyncio.open_connection(service.host, service.port)
            await _send_packet(
                writer,
                5,
                _wire_string(team.uid)
                + _wire_string(team.team_id)
                + _wire_string(team.token),
            )

            message_id, joined = await _read_packet(reader)
            assert message_id == 6
            assert struct.unpack(">qiH", joined)[1:] == (0, 0)
            message_id, status = await _read_packet(reader)
            assert message_id == 802
            # A solo run goes straight to the screen of the banned bonds.
            assert _team_state(status) == INFO_SHOW

            await _send_packet(writer, 807, b"\x01")
            message_id, status = await _read_packet(reader)
            assert message_id == 802
            assert _team_state(status) == STRATEGY_CHOOSE

            await _send_packet(writer, 809, b"\x00" + _wire_string("bond_amiya"))
            message_id, strategy = await _read_packet(reader)
            assert message_id == 810
            assert strategy.endswith(_wire_string("bond_amiya") + struct.pack(">i", 0))
            message_id, status = await _read_packet(reader)
            assert message_id == 802
            assert _team_state(status) == ENTER_BATTLE_COUNT_DOWN
            writer.close()
            await writer.wait_closed()
        finally:
            await service.close()

    asyncio.run(run())


def test_the_player_picks_a_group_of_the_banned_bonds():
    async def run():
        service = AutoChessTeamServer(port=0)
        await service.start()
        try:
            team = service.create_team({"uid": "player-1"}, "mode_single_20")
            reader, writer = await asyncio.open_connection(service.host, service.port)
            await _send_packet(
                writer,
                5,
                _wire_string(team.uid)
                + _wire_string(team.team_id)
                + _wire_string(team.token),
            )
            await _read_packet(reader)
            await _read_packet(reader)

            await _send_packet(writer, 829, struct.pack(">i", 7))
            message_id, answer = await _read_packet(reader)
            assert message_id == 830
            assert answer == struct.pack(">i", 7)
            message_id, status = await _read_packet(reader)
            assert message_id == 802
            assert _team_state(status) == STRATEGY_CHOOSE
            writer.close()
            await writer.wait_closed()
        finally:
            await service.close()

    asyncio.run(run())


def test_the_client_can_leave_the_room():
    async def run():
        service = AutoChessTeamServer(port=0)
        await service.start()
        try:
            team = service.create_team({"uid": "player-1"}, "mode_single_20")
            reader, writer = await asyncio.open_connection(service.host, service.port)
            await _send_packet(
                writer,
                5,
                _wire_string(team.uid)
                + _wire_string(team.team_id)
                + _wire_string(team.token),
            )
            await _read_packet(reader)
            await _read_packet(reader)

            # The client waits for the answer of the server, without it the
            # screen of the room stays open.
            await _send_packet(writer, 603)
            message_id, answer = await _read_packet(reader)
            assert message_id == 604
            assert answer == b""
            assert service.find_team(team.team_id) is None
            writer.close()
            await writer.wait_closed()
        finally:
            await service.close()

    asyncio.run(run())


def test_room_tokens_and_player_sessions_are_isolated():
    service = AutoChessTeamServer(port=0)
    player = {"uid": "player-1"}

    first = service.create_team(player, "mode_single_20")
    second = service.create_team(player, "mode_single_20")

    assert first.team_id != second.team_id
    assert first.token != second.token
    assert service.find_team(first.team_id) is first
    assert service.team_info(first)["serverAddress"] == service.address


def test_create_team_route_returns_a_live_local_room_endpoint():
    async def run():
        service = AutoChessTeamServer(port=0)
        await service.start()
        app = SimpleNamespace(state=SimpleNamespace(auto_chess_team_service=service))
        class Payload:
            def __init__(self):
                self.app = app

            async def json(self):
                return {
                    "activityId": "act3autochess",
                    "modeId": "mode_single_20",
                    "matchOpt": 0,
                    "matchFlag": 1,
                }

        try:
            handler = inspect.unwrap(auto_chess_create_team)
            response = await handler({"uid": "player-1"}, Payload())
            team = response["team"]
            assert response["result"] == 0
            assert team["serverAddress"] == service.address
            assert service.find_team(team["teamId"]).token == team["serverToken"]
        finally:
            await service.close()

    asyncio.run(run())
