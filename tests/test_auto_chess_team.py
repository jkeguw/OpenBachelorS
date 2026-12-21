import asyncio
import inspect
import struct
from types import SimpleNamespace

from openbachelors.bp.bp_autoChess import auto_chess_create_team
from openbachelors.util.auto_chess_team import (
    DIY_CHOOSE,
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


class _Reader:
    """The reader of the client of the room protocol."""

    def __init__(self, body):
        self.body = body
        self.offset = 0

    def string(self):
        length = struct.unpack_from(">H", self.body, self.offset)[0]
        self.offset += 2
        value = self.body[self.offset:self.offset + length].decode("utf-8")
        self.offset += length
        return value

    def byte(self):
        value = struct.unpack_from(">b", self.body, self.offset)[0]
        self.offset += 1
        return value

    def ubyte(self):
        value = self.body[self.offset]
        self.offset += 1
        return value

    def int32(self):
        value = struct.unpack_from(">i", self.body, self.offset)[0]
        self.offset += 4
        return value

    def int64(self):
        value = struct.unpack_from(">q", self.body, self.offset)[0]
        self.offset += 8
        return value

    def boolean(self):
        value = self.body[self.offset]
        self.offset += 1
        return bool(value)

    def list(self, read):
        size = struct.unpack_from(">H", self.body, self.offset)[0]
        self.offset += 2
        return [read(self) for _ in range(size)]


def _read_banned_unit(reader):
    """A bond of a group of the banned bonds."""
    bond_id = reader.string()
    reader.list(lambda r: r.int32())
    return bond_id


def _read_banned_option(reader):
    """A group of the banned bonds."""
    option_id = reader.byte()
    return option_id, reader.list(_read_banned_unit)


def _read_player(reader):
    """The state of a player of the room."""
    uid = reader.string()
    nick_name = reader.string()
    reader.string()
    avatar_type = reader.string()
    avatar_id = reader.string()
    reader.string()
    reader.string()
    reader.boolean()
    reader.string()
    reader.byte()
    reader.list(lambda r: r.string())
    strategy = reader.string()
    level = reader.int32()
    state = reader.byte()
    reader.byte()
    reader.int32()
    reader.int32()
    reader.ubyte()
    option_id = reader.byte()
    banned = reader.list(_read_banned_option)
    diy = reader.list(lambda r: r.int32())
    return {
        "uid": uid,
        "nickName": nick_name,
        "avatarType": avatar_type,
        "avatarId": avatar_id,
        "strategy": strategy,
        "level": level,
        "state": state,
        "optionId": option_id,
        "bannedOptions": banned,
        "diyIdentifiers": diy,
    }


def _read_choice(reader):
    """The strategy a player took."""
    reader.string()
    reader.string()
    reader.int32()


def test_the_body_of_the_room_lines_up_with_the_reader_of_the_client():
    service = AutoChessTeamServer(port=0)
    team = service.create_team(
        {
            "status": {
                "uid": "player-1",
                "nickName": "Doctor",
                "nickNumber": "0001",
                "level": 120,
                "avatar": {"type": "ICON", "id": "avatar_def_10"},
            }
        },
        "mode_single_20",
    )
    team.room_uid = "1"

    reader = _Reader(AutoChessTeamServer._status_body(team))
    assert reader.int64() > 0
    assert reader.byte() == INFO_SHOW
    reader.boolean()
    reader.byte()
    assert reader.string() == "mode_single_20"
    reader.string()
    reader.list(lambda r: r.string())
    reader.string()
    players = reader.list(_read_player)
    assert len(players) == 1
    player = players[0]
    # The avatar of a player is the name of the type of it, and the client
    # turns the name into the enum of its own.
    assert player["avatarType"] == "ICON"
    assert player["avatarId"] == "avatar_def_10"
    assert player["nickName"] == "Doctor"
    assert player["level"] == 120
    # The two groups of the banned bonds.
    assert [option for option, _bonds in player["bannedOptions"]] == [0, 1]
    assert all(bonds for _option, bonds in player["bannedOptions"])
    reader.string()
    reader.string()
    reader.string()
    reader.int64()
    reader.boolean()
    reader.string()
    reader.list(_read_choice)
    reader.string()
    # The body holds nothing but the fields the client reads.
    assert reader.offset == len(reader.body)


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
            # The lineup of the player comes after the strategy.
            assert _team_state(status) == DIY_CHOOSE

            # The player tells the room which of the operators of his own
            # lineup he brings into the run.
            await _send_packet(writer, 831, struct.pack(">H", 2) + struct.pack(">ii", 7, 9))
            message_id, answer = await _read_packet(reader)
            assert message_id == 832
            assert answer == struct.pack(">H", 2) + struct.pack(">ii", 7, 9)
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
