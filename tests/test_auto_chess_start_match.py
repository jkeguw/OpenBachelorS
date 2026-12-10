import inspect
from types import SimpleNamespace

import pytest

from openbachelors.bp.bp_autoChess import auto_chess_start_match
from openbachelors.util import opening_auto_chess as auto_chess


class _Request:
    def __init__(self, mode):
        self.mode = mode

    async def json(self):
        return {"option": {"mode": self.mode, "matchType": 0}}


@pytest.mark.asyncio
async def test_unsupported_multi_mode_does_not_leave_a_running_game():
    player_data = SimpleNamespace(extra_save=SimpleNamespace(save_obj={}))
    handler = inspect.unwrap(auto_chess_start_match)

    response = await handler(player_data, _Request("mode_multi_normal"))

    assert response == {"result": auto_chess.RESULT_NO_SCENE_INFO}
    assert auto_chess.run_of(player_data) is None


@pytest.mark.asyncio
async def test_single_mode_still_starts_a_game():
    player_data = SimpleNamespace(extra_save=SimpleNamespace(save_obj={}))
    handler = inspect.unwrap(auto_chess_start_match)

    response = await handler(player_data, _Request("mode_single_1"))

    assert response == {"result": auto_chess.RESULT_OK}
    assert auto_chess.run_of(player_data)["status"] == auto_chess.GAME_IN_GAMING