from ..const.filepath import RES_EXCEL_DIRPATH
from .const_json_loader import const_json_loader
from .opening_medals import refresh_opening_medals
from .opening_mission import grant_mission_reward, opening_mission_day
from .opening_profile_cosmetics import CosmeticGrantResult, grant_opening_cosmetic
from .opening_shop import opening_shop_month
from .skin_reward import grant_opening_skin


CHECKIN_TABLE = RES_EXCEL_DIRPATH + "checkin_table.json"
OPEN_SERVER_TABLE = RES_EXCEL_DIRPATH + "open_server_table.json"
DAILY_CHECKIN_DAY = "opening_daily_checkin_day"
DAILY_CHECKIN_MONTH = "opening_daily_checkin_month"


def opening_daily_checkin_group(now):
    groups = [group for _, group in const_json_loader[CHECKIN_TABLE]["groups"]]
    active = next((group for group in groups if group["signStartTime"] <= now <= group["signEndTime"]), None)
    if active is not None:
        return active
    # Reuse the closest monthly schedule outside the pinned catalog's calendar.
    return min(groups, key=lambda group: max(group["signStartTime"] - now, now - group["signEndTime"]))


def refresh_opening_daily_checkin(player_data, now):
    group = opening_daily_checkin_group(now)
    checkin = player_data["checkIn"]
    extra = player_data.extra_save.save_obj
    month = opening_shop_month(now)
    group_id = group["groupId"]
    if (
        "checkInHistory" not in checkin or "checkInRewardIndex" not in checkin
        or "checkInGroupId" not in checkin or checkin["checkInGroupId"] != group_id
        or extra.get(DAILY_CHECKIN_MONTH, month) != month
    ):
        checkin["checkInGroupId"] = group_id
        checkin["checkInRewardIndex"] = 0
        checkin["checkInHistory"] = []
    checkin["canCheckIn"] = int(opening_mission_day(now) > extra.get(DAILY_CHECKIN_DAY, -1))
    extra[DAILY_CHECKIN_MONTH] = month
    return group


def claim_opening_daily_checkin(player_data, now):
    group = refresh_opening_daily_checkin(player_data, now)
    checkin = player_data["checkIn"]
    if not checkin["canCheckIn"]:
        return []
    index = checkin["checkInRewardIndex"]
    daily = group["items"]
    reward = daily[index % len(daily)]
    items = []
    grant_mission_reward(
        player_data, {"id": reward["itemId"], "type": reward["itemType"], "count": reward["count"]}, items,
    )
    player_data.extra_save.save_obj[DAILY_CHECKIN_DAY] = opening_mission_day(now)
    checkin["canCheckIn"] = 0
    checkin["checkInHistory"] = checkin["checkInHistory"].copy() + [0]
    checkin["checkInRewardIndex"] = index + 1
    checkin["showCount"] = (checkin["showCount"] if "showCount" in checkin else 0) + 1
    refresh_opening_medals(player_data, now, templates={"TotalCheckinCount"})
    return items


def claim_opening_long_term_checkin(player_data, group_id, now):
    groups = const_json_loader[OPEN_SERVER_TABLE]["longTermCheckInData"]["groupList"]
    group = next((group for _, group in groups if group["groupId"] == group_id), None)
    checkin = player_data["checkIn"]
    received = checkin["longTermRecvRecord"]
    if (
        group is None or group_id in received or now < group["startTs"]
        or "showCount" not in checkin or checkin["showCount"] < group["days"]
        or player_data["status"]["level"] < group["level"]
    ):
        return []
    items = []
    for _, reward in group["rewardList"]:
        kind, item_id = reward["type"], reward["id"]
        if kind == "CHAR_SKIN":
            if not grant_opening_skin(player_data, item_id, now):
                continue
        elif kind in ("PLAYER_AVATAR", "HOME_BACKGROUND"):
            granted = grant_opening_cosmetic(player_data, kind, item_id, now, source="checkIn")
            if granted is not CosmeticGrantResult.GRANTED:
                continue
        items.append(reward.copy())
    received[group_id] = 1
    return items
