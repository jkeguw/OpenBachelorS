"""act3autochess 卫戍协议:规程: read a running game for the admin page and edit it.

A game connection reads the profile for every message, so an edit written to the save is
taken up by the next action of the client (a drag, a refresh, or the next round). The
numbers stay within what `wire` encodes: coin is a u8, hp an i16, and the layers of a
bond run from 0 to `board.MAX_LAYERS`.
"""

from ...const.filepath import CHARACTER_TABLE
from ...util.const_json_loader import const_json_loader
from . import board, pieces, state, shop
from .wire import GameState


STATE_NAMES = {
    GameState.LOADING: "载入中", GameState.SP_PREPARE: "休整", GameState.PREPARE: "准备",
    GameState.BATTLE: "战斗", GameState.BOSS_BATTLE: "首领战", GameState.SETTLE: "结算",
    GameState.END: "结束",
}
MAX_HP = 32767  # wire: hp is an i16


def bond_table():
    return state.season_table()["bondInfoDict"].copy()


def operator_names():
    """{identifier: name} of every operator of the catalog, the shop's row naming it."""
    season = state.season_table()
    chars = const_json_loader[CHARACTER_TABLE].copy()
    rows = season["charShopChessDatas"].copy()
    table = pieces.catalog()
    names = {}
    for identifier, piece in table.items():
        if piece.is_item:
            continue
        base = table.get(piece.base, piece)
        row = rows.get(piece.chess_id) or rows.get(base.chess_id)
        char_id = row["charId"] if row is not None and "charId" in row else ""
        definition = chars[char_id] if char_id in chars else None
        names[identifier] = (
            definition["name"] if definition is not None and "name" in definition else base.chess_id
        )
    return names


def catalog():
    """The operators the shop may sell: {identifier, chessId, name, tier, bonds}."""
    if not state.served():
        return []
    names = operator_names()
    rows, seen = [], set()
    for identifier, piece in pieces.shop_pieces():
        if piece.is_item or identifier in seen:
            continue
        seen.add(identifier)
        rows.append({
            "identifier": identifier, "chessId": piece.chess_id, "name": names.get(identifier, piece.chess_id),
            "tier": piece.tier, "bonds": list(piece.bonds),
        })
    return sorted(rows, key=lambda row: (row["tier"], row["name"], row["identifier"]))


def bonds(run):
    """The bonds of the mode with their count, layers and whether they are disabled this game."""
    info, counts, game = bond_table(), board.bond_counts(run), run["game"]
    layers, temporary = game["layers"], game["tempLayers"]
    rows = []
    for bond in board.mode_bonds(run):
        row = info[bond]
        count, active = counts.get(bond, (0, False))
        rows.append({
            "id": bond, "name": row["name"], "identifier": row["identifier"],
            "count": count, "activeCount": row["activeCount"], "active": active,
            "layers": layers.get(bond, 0), "tmpLayers": temporary.get(bond, 0),
            "noStack": bool(row["noStack"]), "banned": bond in run.get("bannedBonds", []),
        })
    return rows


def summary(run):
    """What the admin page shows of a running game, None before the client has loaded it."""
    if run is None or not run.get("game") or not state.served():
        return None
    game = run["game"]
    mode = state.season_table()["modeDataDict"][run["modeId"]]
    return {
        "gameId": run["gameId"], "modeId": run["modeId"], "modeName": mode["name"],
        "round": game["round"], "state": game["state"],
        "stateName": STATE_NAMES.get(game["state"], str(game["state"])),
        "coin": game["coin"], "hp": game["hp"], "shopLevel": game["shopLevel"],
        "maxDeployment": game["maxDeployment"], "fielded": len(board.fielded(run)),
        "hand": len(board.in_hand(run)), "bonds": bonds(run), "levels": _levels(run),
    }


def _number(label, current, mode, value, low, high):
    wanted = current + value if mode == "add" else value
    result = max(low, min(wanted, high))
    notice = f"{label} {current} → {result}"
    if wanted != result:
        notice += f"（已截到 {low}–{high}）"
    return result, notice


def _levels(run):
    return sorted(int(level) for level in state.season_table()["shopLevelDataDict"][run["modeId"]].copy())


def _piece(chess):
    text = str(chess).strip()
    if not text.isdigit() or int(text) not in pieces.catalog():
        raise ValueError("没有这个干员。")
    piece = pieces.catalog()[int(text)]
    if piece.is_item:
        raise ValueError("这不是干员。")
    return int(text), piece


def _mode_bond(run, bond):
    table = bond_table()
    if bond not in table:
        raise ValueError("没有这个盟约。")
    if bond not in board.mode_bonds(run):
        raise ValueError("这个盟约不在当前模式里。")
    return table[bond]["name"]


def _add(run, identifier, count):
    added = 0
    for _ in range(count):
        places = board.free_places(run)
        if not places:
            break
        board.add(run, identifier, position=places[0])
        added += 1
    return added


def edit(run, action, *, mode="add", value=0, bond="", chess="", count=1):
    """Make one edit to a running game; returns the notice of what changed."""
    game = run["game"]
    if action == "coin":
        game["coin"], notice = _number("金币", game["coin"], mode, value, 0, shop.MAX_COIN)
        return notice
    if action == "hp":
        game["hp"], notice = _number("生命", game["hp"], mode, value, 1, MAX_HP)
        return notice
    if action == "level":
        levels = _levels(run)
        game["shopLevel"], notice = _number("商店等级", game["shopLevel"], mode, value, levels[0], levels[-1])
        game["upgradePrice"] = shop.level_row(run)["initialUpgradePrice"]
        return notice
    if action == "layers":
        name = _mode_bond(run, bond)
        current = game["layers"].get(bond, 0)
        layers, notice = _number(f"{name} 层数", current, mode, value, 0, board.MAX_LAYERS)
        game["layers"][bond] = layers
        best = game["stats"].setdefault("maxLayers", {})
        best[bond] = max(layers, best.get(bond, 0))
        return notice
    if action == "give":
        identifier, piece = _piece(chess)
        added = _add(run, identifier, count)
        notice = f"加入 {added} 个 {operator_names().get(identifier, piece.chess_id)} 到备战区"
        if added < count:
            notice += "（备战区已满）"
        return notice
    if action == "spawn":
        name = _mode_bond(run, bond)
        wanted = [row for row in catalog() if bond in row["bonds"]][:count]
        added = [row["name"] for row in wanted if _add(run, row["identifier"], 1)]
        if not added:
            return f"{name} 没有可加入的干员，或备战区已满。"
        notice = f"加入 {'、'.join(added)} 到备战区（{name}）"
        if len(added) < len(wanted):
            notice += "（备战区已满）"
        return notice
    if action == "unbann":
        table = bond_table()
        if bond not in table:
            raise ValueError("没有这个盟约。")
        name = table[bond]["name"]
        banned = run.get("bannedBonds", [])
        if bond not in banned:
            return f"{name} 没有被禁用。"
        banned.remove(bond)
        return f"已解除 {name} 的禁用"
    raise ValueError("不认识的操作。")
