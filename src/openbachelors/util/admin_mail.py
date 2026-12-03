from itertools import islice
from typing import Literal, get_args

from ..const.filepath import (
    BUILDING_DATA,
    CHARACTER_TABLE,
    MAIL_JSON,
    SKIN_TABLE,
)
from .admin_players import existing_player_path, load_existing_player
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_drops import STATUS_REWARD_FIELDS, grant_battle_item
from .opening_gift_package_tickets import GIFT_PACKAGE_TICKETS
from .opening_item_use import (
    MATERIAL_VOUCHER_CATALOG,
    NEWCOMER_VOUCHER_DATA,
    VOUCHER_CATALOG,
    is_fixed_material_voucher,
)
from .opening_mission import (
    DAY_SECONDS,
    ITEM_TABLE,
    OPENING_RENAME_CARD_IDS,
    grant_mission_consumable,
    grant_mission_reward,
)
from .opening_profile_cosmetics import (
    COSMETIC_TYPES,
    CosmeticGrantResult,
    grant_opening_cosmetic,
    opening_cosmetic_catalog,
)
from .opening_quest import refresh_player_opening_ap
from .opening_save import (
    get_opening_profile_lock,
    write_opening_profile,
)
from .opening_shop_bundles import grant_furniture_reward
from .operator_reward import award_opening_operator
from .skin_reward import grant_opening_skin


ADMIN_MAIL_KEY = "admin_mail"
FIRST_ADMIN_MAIL_ID = 1_000_000
AttachmentKind = Literal["item", "operator", "skin", "avatar", "background", "theme", "namecard"]
CATALOG_KINDS = frozenset(get_args(AttachmentKind))
COSMETIC_CATALOGS = {
    "avatar": ("PLAYER_AVATAR", "avatarItemName"),
    "background": ("HOME_BACKGROUND", "bgName"),
    "theme": ("HOME_THEME", "tmName"),
    "namecard": ("NAME_CARD_SKIN", "name"),
}
ITEM_REWARD_TYPES = STATUS_REWARD_FIELDS.keys() | {
    "AP_GAMEPLAY",
    "AP_SUPPLY",
    "CARD_EXP",
    "DIAMOND",
    "EPGS_COIN",
    "EXTERMINATION_AGENT",
    "MATERIAL",
    "REP_COIN",
    "RETRO_COIN",
    "SOCIAL_PT",
    "TKT_TRY",
    "VOUCHER_ELITE_II_4",
    "VOUCHER_ELITE_II_5",
    "VOUCHER_ELITE_II_6",
    "VOUCHER_LEVELMAX_4",
    "VOUCHER_LEVELMAX_5",
    "VOUCHER_LEVELMAX_6",
    "VOUCHER_SKILL_SPECIALLEVELMAX_4",
    "VOUCHER_SKILL_SPECIALLEVELMAX_5",
    "VOUCHER_SKILL_SPECIALLEVELMAX_6",
}


def is_playable_operator(char_id, character):
    return (
        char_id.startswith("char_")
        and character["profession"] not in ("TOKEN", "TRAP")
        and not character["isNotObtainable"]
    )


def mail_item_ids_by_type(item_table):
    depot_vouchers = const_json_loader[VOUCHER_CATALOG]
    material_choices = {
        item_id for item_id, voucher in depot_vouchers
        if voucher["voucherType"] == "MATERIAL_VOUCHER"
    }
    timestamp = int(faketime())
    return {
        "GIFTPACKAGE_TKT": GIFT_PACKAGE_TICKETS.values(),
        "MATERIAL_ISSUE_VOUCHER": material_choices,
        "OPTIONAL_VOUCHER_PICK": material_choices,
        "RENAMING_CARD": OPENING_RENAME_CARD_IDS,
        "UNI_COLLECTION": item_table["uniCollectionInfo"],
        "VOUCHER_CGACHA": const_json_loader[NEWCOMER_VOUCHER_DATA]["sixStarGroups"],
        "VOUCHER_FULL_POTENTIAL": {
            voucher["itemId"] for _, voucher in item_table["fullPotentialCharacters"]
            if 0 < voucher["ts"] <= timestamp
        },
        "VOUCHER_MGACHA": {
            item_id for item_id, voucher in const_json_loader[MATERIAL_VOUCHER_CATALOG]
            if is_fixed_material_voucher(voucher)
        },
        "VOUCHER_PICK": {
            item_id for item_id, voucher in depot_vouchers
            if voucher["voucherType"] == "CHAR_VOUCHER" and voucher["itemType"] == "CHAR"
        },
    }


def catalog_entries(kind):
    if kind == "item":
        item_table = const_json_loader[ITEM_TABLE]
        item_ids_by_type = mail_item_ids_by_type(item_table)
        for item_id, item in item_table["items"]:
            item_type = item["itemType"]
            if item_type in ITEM_REWARD_TYPES or item_id in item_ids_by_type.get(item_type, ()):
                yield {"id": item_id, "name": item["name"], "type": item_type}
        building = const_json_loader[BUILDING_DATA]
        for item_id, item in building["customData"]["furnitures"]:
            yield {"id": item_id, "name": item["name"], "type": "FURN"}
    elif kind == "operator":
        for char_id, char in const_json_loader[CHARACTER_TABLE]:
            if is_playable_operator(char_id, char):
                yield {
                    "id": char_id,
                    "name": char["name"],
                    "type": "CHAR",
                    "rarity": int(char["rarity"][-1]),
                }
    elif kind == "skin":
        characters = const_json_loader[CHARACTER_TABLE]
        for skin_id, skin in const_json_loader[SKIN_TABLE]["charSkins"]:
            char_id = skin["charId"]
            name = skin["displaySkin"]["skinName"]
            if (
                "@" in skin_id
                and name
                and char_id in characters
                and is_playable_operator(char_id, characters[char_id])
            ):
                yield {"id": skin_id, "name": name, "type": "CHAR_SKIN"}
    elif kind in COSMETIC_CATALOGS:
        item_type, name_field = COSMETIC_CATALOGS[kind]
        for item_id, item in opening_cosmetic_catalog(item_type).items():
            if item_type == "PLAYER_AVATAR" and item["avatarType"] == "ASSISTANT":
                continue
            yield {"id": item_id, "name": item[name_field], "type": item_type}


def search_catalog(kind, query, *, min_rarity=0):
    if not isinstance(kind, str) or kind not in CATALOG_KINDS:
        raise ValueError("无效的附件类别")
    query = query.strip().casefold()
    matches = (
        {key: value for key, value in entry.items() if key != "type"}
        for entry in catalog_entries(kind)
        if (kind != "operator" or entry["rarity"] >= min_rarity)
        and (query in entry["id"].casefold() or query in entry["name"].casefold())
    )
    return list(islice(matches, 30))


def normalize_attachments(attachments):
    if not isinstance(attachments, list) or not attachments:
        raise ValueError("至少选择一项邮件附件")
    catalog = {}
    seen = set()
    result = []
    for attachment in attachments:
        if not isinstance(attachment, dict):
            raise ValueError("无效的邮件附件")
        kind, item_id, count = (
            attachment.get("kind"),
            attachment.get("id"),
            attachment.get("count"),
        )
        if not isinstance(kind, str) or kind not in CATALOG_KINDS:
            raise ValueError("无效的附件类别")
        if not isinstance(item_id, str) or type(count) is not int or count < 1:
            raise ValueError("附件必须包含有效物品及正整数数量")
        if kind == "skin" and count != 1:
            raise ValueError("单项时装附件的数量必须为一")
        if kind in COSMETIC_CATALOGS and count != 1:
            raise ValueError("单项装扮附件的数量必须为一")
        if (kind, item_id) in seen:
            raise ValueError("同一附件不能重复添加")
        if kind not in catalog:
            catalog[kind] = {entry["id"]: entry["type"] for entry in catalog_entries(kind)}
        if item_id not in catalog[kind]:
            raise ValueError(f"不支持发放此附件：{item_id}")
        item_type = catalog[kind][item_id]
        if item_type == "UNI_COLLECTION" and count != 1:
            raise ValueError("单项家具收藏包附件的数量必须为一")
        seen.add((kind, item_id))
        result.append(
            {"kind": kind, "id": item_id, "count": count, "type": item_type}
        )
    return result


def mail_summary(mail):
    return {
        "id": mail["id"],
        "subject": mail["subject"],
        "createdAt": mail["createdAt"],
        "claimed": mail["receiveAt"] >= 0,
        "attachments": [
            {key: item[key] for key in ("kind", "id", "count")}
            for item in mail["attachments"]
        ],
    }


async def list_admin_mail(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        return [
            mail_summary(mail)
            for mail in reversed(profile["extra"].get(ADMIN_MAIL_KEY, []))
        ]


async def send_admin_mail(player_id, subject, content, attachments):
    path = existing_player_path(player_id)
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("邮件主题不能为空")
    if not isinstance(content, str):
        raise ValueError("邮件正文必须是文本")
    attachments = normalize_attachments(attachments)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        mailbox = profile["extra"].setdefault(ADMIN_MAIL_KEY, [])
        legacy_max = max(
            (mail["mailId"] for _, mail in const_json_loader[MAIL_JSON]["mailList"]),
            default=0,
        )
        previous_id = max((mail["id"] for mail in mailbox), default=0)
        mail_id = max(legacy_max + 1, previous_id + 1, FIRST_ADMIN_MAIL_ID)
        mail = {
            "id": mail_id,
            "subject": subject.strip(),
            "content": content,
            "createdAt": int(faketime()),
            "receiveAt": -1,
            "attachments": attachments,
        }
        mailbox.append(mail)
        write_opening_profile(path, profile)
        return mail_summary(mail)


def native_attachment(attachment):
    return {key: attachment[key] for key in ("type", "id", "count")}


def list_player_admin_mail(player_data):
    if not player_data.is_opening:
        return []
    return [
        {
            "mailId": mail["id"],
            "uid": player_data["status"]["uid"],
            "from": "penguin_logistics",
            "subject": mail["subject"],
            "content": mail["content"],
            "items": [native_attachment(item) for item in mail["attachments"]],
            "createAt": mail["createdAt"],
            "expireAt": -1,
            "receiveAt": mail["receiveAt"],
            "state": int(mail["receiveAt"] >= 0),
            "hasItem": int(bool(mail["attachments"])),
            "style": {"route": 0, "banner": ""},
            "platform": -1,
            "collectionId": None,
            "type": 1,
        }
        for mail in player_data.extra_save.save_obj.get(ADMIN_MAIL_KEY, [])
    ]


def claim_player_admin_mail(player_data, mail_id):
    if not player_data.is_opening:
        return None
    for mail in player_data.extra_save.save_obj.get(ADMIN_MAIL_KEY, []):
        if mail["id"] != mail_id or mail["receiveAt"] >= 0:
            continue
        timestamp = int(faketime())
        rewards = []
        for attachment in mail["attachments"]:
            item = native_attachment(attachment)
            item_type, item_id, count = item["type"], item["id"], item["count"]
            if item_type == "CHAR":
                for _ in range(count):
                    award_opening_operator(player_data, item_id, timestamp)
            elif item_type == "CHAR_SKIN":
                if not grant_opening_skin(player_data, item_id, timestamp):
                    continue
            elif item_type in COSMETIC_TYPES:
                if grant_opening_cosmetic(
                    player_data, item_type, item_id, timestamp, source="mail"
                ) is not CosmeticGrantResult.GRANTED:
                    continue
            elif item_type == "AP_GAMEPLAY":
                status = refresh_player_opening_ap(player_data, timestamp)
                status["ap"] += count
            elif item_type == "TKT_TRY":
                player_data["status"]["practiceTicket"] += count
            elif item_type == "RETRO_COIN":
                player_data["retro"]["coin"] += count
            elif item_type == "UNI_COLLECTION":
                grant_furniture_reward(player_data, item, timestamp)
            elif item_type == "VOUCHER_CGACHA":
                # The 30-day validity starts when the recipient claims the voucher.
                grant_mission_consumable(player_data, item_id, count, timestamp + 30 * DAY_SECONDS)
            elif not grant_battle_item(player_data, item):
                grant_mission_reward(player_data, item, rewards)
                continue
            rewards.append(item)
        mail["receiveAt"] = timestamp
        return rewards
    return None
