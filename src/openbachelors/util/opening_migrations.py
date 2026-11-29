import logging

from .opening_cosmetic_progress import (
    grant_default_opening_cosmetics,
    refresh_opening_cosmetic_progress,
)
from .opening_profile_cosmetics import (
    COSMETIC_TYPES,
    _detached_cosmetic_view,
    opening_cosmetic_catalog,
    player_owns_opening_cosmetic,
)


OPENING_MIGRATION_VERSION_KEY = "opening_migration_version"
PAID_RENAME_CARD_GOOD_ID = "GP_Once_522"
logger = logging.getLogger(__name__)


def _backfill_opening_cosmetics(player_data, timestamp):
    grant_default_opening_cosmetics(player_data, timestamp)
    refresh_opening_cosmetic_progress(player_data, timestamp)


def _repair_opening_cosmetic_records(player_data, timestamp):
    # Version 1 could leave placeholder avatars and an unlocked card without progress.
    _backfill_opening_cosmetics(player_data, timestamp)
    if "inventory" in player_data:
        inventory = player_data["inventory"]
        candidates = {
            item_id
            for item_type in COSMETIC_TYPES
            for item_id in opening_cosmetic_catalog(item_type)
            if item_id in inventory
        }
        if candidates:
            logger.warning(
                "Retained opening inventory entries with unverified cosmetic provenance: %s",
                ", ".join(sorted(candidates)),
            )


def _repair_opening_name_card_template(player_data, _timestamp):
    from .player_data import OverlayJson

    card_id = "nc_p3r_1"
    if not player_owns_opening_cosmetic(player_data, "NAME_CARD_SKIN", card_id):
        return
    view = _detached_cosmetic_view(player_data, "nameCardStyle")
    skin = view["nameCardStyle"]["skin"]
    if "tmpl" not in skin:
        return
    templates = skin["tmpl"]
    if not isinstance(templates, (dict, OverlayJson)) or card_id not in templates:
        return

    # V079 has four styles for this card. The client defaults to style 0.
    ordinal = templates[card_id]
    if type(ordinal) is not int or not 0 <= ordinal < 4:
        player_data["nameCardStyle"]["skin"]["tmpl"][card_id] = 0


def recover_paid_opening_rename_card(player_data):
    from .opening_mission import grant_mission_consumable, opening_rename_card_expiration
    from .opening_recharge import opening_cash_orders
    from .player_data import recursive_collapse_deleted_dict

    item_id = "renamingCard_30_079"
    cash_orders = opening_cash_orders(player_data)
    if not isinstance(cash_orders, dict):
        return
    orders = [
        order for order in cash_orders.values()
        if isinstance(order, dict) and order.get("goodId") == PAID_RENAME_CARD_GOOD_ID
    ]
    if len(orders) != 1:
        return
    order = orders[0]
    issued_at = order.get("createTime")
    items = order.get("items")
    if (
        order.get("confirmed") is not True or order.get("bundleGroup") != "oneTime"
        or order.get("amount") != 3000
        or type(issued_at) is not int or issued_at <= 0
        or items != [{"type": "RENAMING_CARD", "id": item_id, "count": 1}]
        or type(items[0]["count"]) is not int
    ):
        return

    if "inventory" not in player_data or "consumable" not in player_data:
        return
    inventory = _detached_cosmetic_view(player_data, "inventory")["inventory"]
    consumable = _detached_cosmetic_view(player_data, "consumable")["consumable"]
    if item_id not in inventory or type(inventory[item_id]) is not int or inventory[item_id] != 1:
        return
    if item_id in consumable:
        return

    # The confirmed receipt supplies the original grant time, including expired cards.
    expires_at = opening_rename_card_expiration(item_id, issued_at)
    grant_mission_consumable(player_data, item_id, 1, expires_at)
    # Receipt confirmation copies this new bucket before the response delta is built.
    pending_deletions = player_data.sav_pending_delta_json.deleted_dict
    recursive_collapse_deleted_dict(pending_deletions["consumable"][item_id])
    del player_data["inventory"][item_id]


def _recover_paid_opening_rename_card(player_data, _timestamp):
    recover_paid_opening_rename_card(player_data)


# The profile marker is the number of migrations applied. Append new entries.
OPENING_PROFILE_MIGRATIONS = (
    _backfill_opening_cosmetics,
    _repair_opening_cosmetic_records,
    _repair_opening_name_card_template,
    _recover_paid_opening_rename_card,
)


def apply_opening_migrations(player_data, timestamp):
    extra = player_data.extra_save.save_obj
    if not isinstance(extra, dict):
        raise ValueError("Invalid opening profile metadata")
    version = extra.get(OPENING_MIGRATION_VERSION_KEY, 0)
    if type(version) is not int or version < 0:
        raise ValueError(f"Invalid opening migration version: {version!r}")
    if version >= len(OPENING_PROFILE_MIGRATIONS):
        return False

    for migration in OPENING_PROFILE_MIGRATIONS[version:]:
        migration(player_data, timestamp)
    extra[OPENING_MIGRATION_VERSION_KEY] = len(OPENING_PROFILE_MIGRATIONS)
    return True
