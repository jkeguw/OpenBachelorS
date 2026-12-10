import inspect
from types import SimpleNamespace

import pytest

from openbachelors.bp.bp_autoChess import auto_chess_quit_game
from openbachelors.util import opening_auto_chess as auto_chess


class _Request:
    async def json(self):
        return {"activityId": auto_chess.ACTIVITY_ID, "gameId": "auto_chess_test"}


@pytest.mark.asyncio
async def test_quit_game_returns_no_game_after_clearing_run():
    player_data = SimpleNamespace(extra_save=SimpleNamespace(save_obj={}))
    auto_chess.store_run(
        player_data,
        {
            "gameId": "auto_chess_test",
            "sceneId": "scene_auto_chess_test",
            "modeId": "mode_single_1",
            "status": auto_chess.GAME_IN_GAMING,
            "curRound": 0,
            "startTs": 1,
        },
    )

    handler = inspect.unwrap(auto_chess_quit_game)
    response = await handler(player_data, _Request())

    assert response["result"] == auto_chess.RESULT_OK
    assert response["battleInfo"] == {
        "modeId": "",
        "gameId": "",
        "status": auto_chess.GAME_NO_GAME,
        "curRound": 0,
    }
    assert auto_chess.run_of(player_data) is None