from .opening_profile_cosmetics import grant_opening_cosmetic, opening_cosmetic_catalog
from .opening_quest import COMPLETE, has_cleared_opening_stage


# The client displays 9-19 for main_09-17 in the normal environment.
NIGHT_CLOUD_STAGE_ID = "main_09-17"


def grant_default_opening_cosmetics(player_data, timestamp):
    for avatar_id, avatar in opening_cosmetic_catalog("PLAYER_AVATAR").items():
        if avatar["avatarType"] == "DEFAULT":
            grant_opening_cosmetic(
                player_data, "PLAYER_AVATAR", avatar_id, timestamp, source="initial"
            )
    grant_opening_cosmetic(player_data, "HOME_BACKGROUND", "bg_rhodes_night", timestamp)


def opening_cosmetic_progress_changed(modified):
    stages = modified.get("dungeon", {}).get("stages", {})
    return (
        "level" in modified.get("status", {})
        or "state" in stages.get(NIGHT_CLOUD_STAGE_ID, {})
    )


def refresh_opening_cosmetic_progress(player_data, timestamp):
    level = player_data["status"]["level"]
    if level >= 50:
        grant_opening_cosmetic(player_data, "HOME_THEME", "tm_rhodes_night", timestamp)
    if level >= 80:
        grant_opening_cosmetic(player_data, "NAME_CARD_SKIN", "nc_rhodes_light", timestamp)
    if has_cleared_opening_stage(player_data, NIGHT_CLOUD_STAGE_ID, COMPLETE):
        grant_opening_cosmetic(player_data, "HOME_BACKGROUND", "bg_main_victoria_1", timestamp)
