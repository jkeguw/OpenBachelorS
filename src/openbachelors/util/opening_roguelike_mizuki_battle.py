import json
from base64 import b64decode
from io import BytesIO
from random import choice, random
from zipfile import BadZipFile, ZipFile

from .opening_roguelike_items import available_run_relics
from .opening_roguelike_phantom_mizuki_squads import squad_buff_fields


BATTLE_DICE_TOKENS = frozenset({"trap_067_dice", "trap_088_dice2", "trap_089_dice3"})
DICE_ITEM = "rogue_2_dice"
LAYER_BATTLES = "layerBattles"
# V079 has no contents or odds for these pools; the chances only follow "has" and "higher" in the squad text.
EXTRA_DROP_CHANCE = {"deepsea_1": 0.3, "deepsea_2": 0.45}


def issued_battle_dice(battle):
    for _, buff in battle["unKeepBuff"]:
        if buff["key"] != "misc_insert_token_card":
            continue
        fields = {field["key"]: field for _, field in buff["blackboard"]}
        if fields["token_key"]["valueStr"] in BATTLE_DICE_TOKENS:
            return fields["token_key"]["valueStr"], int(fields["cnt"]["value"])
    return None


def spent_battle_dice(payload, token_key):
    """Count dice deployments in the battle log; a missing or malformed log counts as none."""
    if "battleLog" not in payload:
        return 0
    try:
        with ZipFile(BytesIO(b64decode(payload["battleLog"]))) as archive:
            logs = json.loads(archive.read(archive.infolist()[0]))["journal"]["logs"]
        return sum(
            1 for entry in logs
            if entry["op"] in (0, "SPAWN") and entry["signiture"]["charId"] == token_key
        )
    except (BadZipFile, IndexError, KeyError, TypeError, ValueError):
        return 0


def battle_journal(payload):
    """Journal of the submitted battle report, or None when it is missing or malformed."""
    if "battleLog" not in payload:
        return None
    try:
        with ZipFile(BytesIO(b64decode(payload["battleLog"]))) as archive:
            return json.loads(archive.read(archive.infolist()[0]))["journal"]
    except (BadZipFile, IndexError, KeyError, TypeError, ValueError):
        return None


def extra_battle_relic(theme, current, groups):
    pool_id = next((fields["id"]["valueStr"] for fields in squad_buff_fields(theme, current, "drop_extra_pool")), None)
    if pool_id not in EXTRA_DROP_CHANCE or random() >= EXTRA_DROP_CHANCE[pool_id]:
        return None
    shown = {item["id"] for group in groups for item in group["items"]}
    pool = [item_id for item_id, _ in available_run_relics(theme, current["inventory"]) if item_id not in shown]
    return choice(pool) if pool else None


def layer_sources(theme, current):
    """Yield the owned relics whose layer counts battles; kill counters have no `init`."""
    relics = theme["relics"]
    for _, owned in current["inventory"]["relic"]:
        if owned["id"] in relics and any(
            buff["key"] == "layer_after_battle_data" and any(field["key"] == "init" for _, field in buff["blackboard"])
            for _, buff in relics[owned["id"]]["buffs"]
        ):
            yield owned["id"]


def battle_layer_buffs(theme, current, counters):
    buffs = []
    for relic_id in layer_sources(theme, current):
        for _, definition in theme["relics"][relic_id]["buffs"]:
            if not definition["key"].startswith("layer_"):
                continue
            buff = definition.copy()
            if buff["key"] == "layer_after_battle_data":
                fields = {field["key"]: field for field in buff["blackboard"]}
                done = counters[fields["src"]["valueStr"]] if fields["src"]["valueStr"] in counters else 0
                fields["init"]["value"] = min(fields["max"]["value"], fields["init"]["value"] + done)
            buffs.append(buff)
    return buffs


def count_layer_battle(theme, current, progress):
    for relic_id in layer_sources(theme, current):
        for _, buff in theme["relics"][relic_id]["buffs"]:
            if buff["key"] == "layer_after_battle_data":
                fields = {field["key"]: field for _, field in buff["blackboard"]}
                counters = progress.setdefault(LAYER_BATTLES, {})
                src = fields["src"]["valueStr"]
                counters[src] = min(int(fields["max"]["value"]), (counters[src] if src in counters else 0) + 1)
