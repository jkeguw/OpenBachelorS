from collections import Counter

from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE
from .admin_players import existing_player_path, load_existing_player
from .const_json_loader import const_json_loader
from .faketime import faketime
from .gacha_professions import POOLS as PROFESSION_POOLS
from .opening_save import get_opening_profile_lock


DRAW_HISTORY_KEY = "headhunting_history"
DRAW_HISTORY_LIMIT = 100
STANDARD_RULES = {"NORMAL", "SINGLE", "DOUBLE"}


def record_draw(player_data, pool_id, rewards):
    history = player_data.extra_save.save_obj.setdefault(DRAW_HISTORY_KEY, [])
    history.append({
        "createdAt": int(faketime()),
        "poolId": pool_id,
        "charIds": [reward["charId"] for reward in rewards],
    })
    del history[:-DRAW_HISTORY_LIMIT]


async def list_draw_history(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
    history = profile["extra"].get(DRAW_HISTORY_KEY, [])
    if not history:
        return []

    gacha_table = const_json_loader[GACHA_TABLE]
    pool_names = {
        pool["gachaPoolId"]: pool["gachaPoolName"]
        for _, pool in gacha_table["gachaPoolClient"]
    }
    pool_names.update((pool.id, pool.title) for pool in PROFESSION_POOLS.values())
    for _, pool in gacha_table["newbeeGachaPoolClient"]:
        pool_names[pool["gachaPoolId"]] = "新人特惠寻访"
    characters = const_json_loader[CHARACTER_TABLE]
    rows = []
    for record in reversed(history[-DRAW_HISTORY_LIMIT:]):
        pool_id = record["poolId"]
        operators = []
        for char_id in record["charIds"]:
            if char_id in characters:
                char = characters[char_id]
                operators.append({
                    "id": char_id, "name": char["name"], "rarity": int(char["rarity"][-1]),
                })
            else:
                operators.append({"id": char_id, "name": char_id, "rarity": None})
        rows.append({
            "createdAt": record["createdAt"],
            "poolId": pool_id,
            "poolName": pool_names.get(pool_id, pool_id),
            "operators": operators,
        })
    return rows


def draw_totals(rarities):
    count = sum(rarities.values())
    return {
        "pullCount": count,
        "rarities": {str(stars or "unknown"): total for stars, total in rarities.items()},
        "sixStarRate": rarities[6] / count if count else None,
    }


def group_draw_history(history):
    at_limit = len(history) >= DRAW_HISTORY_LIMIT
    pool_rules = {
        pool["gachaPoolId"]: pool["gachaRuleType"]
        for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]
    }
    batches_by_pool = {}
    for batch in history:
        batches_by_pool.setdefault(batch["poolId"], []).append(batch)

    pools = []
    all_rarities = Counter()
    standard_rarities = Counter()
    for pool_id, batches in batches_by_pool.items():
        pool_rarities = Counter()
        segments = []
        pending = []
        for batch in reversed(batches):
            for operator in batch["operators"]:
                pull = {**operator, "createdAt": batch["createdAt"]}
                rarity = pull["rarity"]
                pool_rarities[rarity] += 1
                if rarity == 6:
                    segments.append({"sixStar": pull, "otherPulls": pending})
                    pending = []
                else:
                    pending.append(pull)
        if pending:
            segments.append({"sixStar": None, "otherPulls": pending})
        for index, segment in enumerate(segments):
            six_star = segment["sixStar"]
            other_pulls = segment["otherPulls"]
            segment["createdAt"] = (six_star or other_pulls[-1])["createdAt"]
            segment["pullCount"] = len(other_pulls) + (six_star is not None)
            segment["partial"] = at_limit and index == 0
        pools.append({
            "poolId": pool_id,
            "poolName": batches[0]["poolName"],
            "pullCount": sum(pool_rarities.values()),
            "sixStarCount": pool_rarities[6],
            "segments": list(reversed(segments)),
        })
        all_rarities.update(pool_rarities)
        if pool_rules.get(pool_id) in STANDARD_RULES:
            standard_rarities.update(pool_rarities)
    return {
        "pools": pools,
        "totals": {"all": draw_totals(all_rarities), "standard": draw_totals(standard_rarities)},
        "limit": DRAW_HISTORY_LIMIT,
        "atLimit": at_limit,
    }
