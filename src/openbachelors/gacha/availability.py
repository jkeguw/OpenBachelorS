"""Whether the draw screen may offer a pool right now."""
from .pools import get_opening_pool
from .schedule import pool_is_live


# The newbee pool is a one-off offer, never a banner in the draw screen.
NEWBEE_POOL_ID = "BOOT_0_1_3"


def pool_is_available(pool_id):
    """Whether the draw screen may offer this pool right now.

    The banner window decides, not the pity counter: the counter latched after
    the first five star pull and locked every pool of the player for good.
    """
    if pool_id == NEWBEE_POOL_ID:
        return False
    pool = get_opening_pool(pool_id)
    if pool is None:
        return False
    return pool_is_live(pool)


def sync_opening_pool_availability(player_data):
    """Refresh the availability of the pools of the player; syncData calls this."""
    pools = player_data["gacha"]["normal"]
    for pool_id, _row in pools:
        pools[pool_id]["avail"] = pool_is_available(pool_id)
