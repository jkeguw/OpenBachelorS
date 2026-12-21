import pytest

from openbachelors.util import opening_auto_chess as auto_chess


TIMESTAMP = 1797838000


class _Store:
    """The extra store of a save."""

    def __init__(self):
        self.save_obj = {}


class _PlayerData:
    """The player data of a player that never played."""

    def __init__(self):
        self.data = {"activity": {}}
        self.extra_save = _Store()

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def __contains__(self, key):
        return key in self.data


def _player_data():
    return _PlayerData()


def test_the_squad_holds_every_piece_of_the_table():
    rows = auto_chess.chess_squad_rows(TIMESTAMP)
    chess = auto_chess._read(
        auto_chess._version_block(auto_chess.latest_version(TIMESTAMP)),
        "charShopChessDatas",
        {},
    )
    expected = {
        chess_id
        for chess_id, row in auto_chess._items(chess)
        if not auto_chess._read(row, "isHidden", False)
        and auto_chess._read(row, "chessType", "") != "DIY"
    }

    assert expected
    assert set(rows) == expected


def test_a_piece_of_the_squad_has_the_shape_the_client_reads():
    rows = auto_chess.chess_squad_rows(TIMESTAMP)

    slot = rows["chess_char_6_20_a"]
    assert set(slot) == {
        "chessId",
        "charId",
        "tmplId",
        "diyBackupChessId",
        "cultivateEffect",
        "currentEquip",
        "skin",
        "type",
        "potentialRank",
        "skillIndex",
        "assistInfo",
    }
    assert slot["chessId"] == "chess_char_6_20_a"
    assert slot["charId"] == "char_485_pallas"
    assert slot["currentEquip"] == "uniequip_002_pallas"
    assert slot["skillIndex"] == 2
    assert set(slot["assistInfo"]) == {"uid", "nickName", "nickNumber", "alias"}


def test_the_sync_writes_the_pieces_into_the_save_of_the_player():
    player_data = _player_data()

    auto_chess.sync_section(player_data, TIMESTAMP)

    squad = player_data[auto_chess.SECTION]["seasons"][auto_chess.ACTIVITY_ID]["chessSquad"]
    assert len(squad) == len(auto_chess.chess_squad_rows(TIMESTAMP))
    assert "chess_char_6_20_a" in squad


def test_the_sync_keeps_what_the_player_did_with_a_piece():
    player_data = _player_data()
    auto_chess.sync_section(player_data, TIMESTAMP)
    squad = player_data[auto_chess.SECTION]["seasons"][auto_chess.ACTIVITY_ID]["chessSquad"]
    squad["chess_char_6_20_a"]["skin"] = "skin_of_the_player"

    auto_chess.sync_section(player_data, TIMESTAMP)

    squad = player_data[auto_chess.SECTION]["seasons"][auto_chess.ACTIVITY_ID]["chessSquad"]
    assert squad["chess_char_6_20_a"]["skin"] == "skin_of_the_player"


def test_the_player_hears_about_the_pieces_only_once():
    player_data = _player_data()

    first = auto_chess.pool_changes(player_data, TIMESTAMP)
    second = auto_chess.pool_changes(player_data, TIMESTAMP)

    assert first == auto_chess.card_pool_ids(TIMESTAMP)
    assert second == []


@pytest.mark.parametrize("version", ["V3_1", "V3_1_1"])
def test_every_version_of_the_activity_has_pieces(version):
    block = auto_chess._version_block(version)

    assert "charShopChessDatas" in block
