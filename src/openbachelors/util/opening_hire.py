from math import ceil

from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_base_efficiency import base_multiplier


def sync_opening_hire(player_data, timestamp, slot_ids=None):
    building = player_data["building"]
    rooms = building["rooms"]
    stopped = {}
    if "HIRE" not in rooms:
        return stopped

    slots = building["roomSlots"]
    for slot_id, room in rooms["HIRE"]:
        if slot_id in slots and (slot_ids is None or slot_id in slot_ids):
            stopped_at = update_opening_hire(building, slots[slot_id], room, timestamp, base_multiplier(player_data))
            if stopped_at is not None:
                stopped[slot_id] = stopped_at
    return stopped


def update_opening_hire(building, slot, room, timestamp, multiplier=1):
    data = const_json_loader[BUILDING_DATA]
    hire = data["hireData"]
    phase = hire["phases"][slot["level"] - 1]
    target = data["humanResourceLimit"]
    cap = phase["refreshTimes"]
    staff = slot["charInstIds"].copy() if "charInstIds" in slot else []
    chars = building["chars"]
    workers = [chars[str(char_id)] for char_id in staff if str(char_id) in chars]
    focused = sum(worker["ap"] > data["tiredApThreshold"] for worker in workers)
    speed = phase["resSpeed"] * (1 + hire["basicSpeedBuff"] * focused) * multiplier
    saved = room.copy()
    last_update = saved.get("lastUpdateTime", timestamp)
    timestamp = max(timestamp, last_update)
    count = saved["refreshCount"]
    remaining = saved.get("processPoint", 0) or target
    # The native countdown stores work remaining and divides it by active speed.
    was_running = saved.get("state") == 1 and saved.get("completeWorkTime", -1) >= last_update
    stopped_at = last_update if saved.get("state") == 1 and (not was_running or count >= cap) else None
    if was_running and count < cap:
        needed = (cap - count - 1) * target + remaining
        work = target - remaining + (timestamp - last_update) * saved["speed"]
        gained, remainder = divmod(work, target)
        count = min(cap, count + int(gained))
        remaining = target if count >= cap else target - remainder
        if count >= cap:
            stopped_at = min(timestamp, last_update + ceil(needed / saved["speed"]))

    running = bool(workers) and slot["state"] == 2 and count < cap
    values = {
        "state": int(running),
        "refreshCount": count,
        "processPoint": remaining,
        "speed": speed,
        "lastUpdateTime": timestamp if was_running or running else last_update,
        "completeWorkTime": timestamp + ceil(remaining / speed) if running else -1,
    }
    for key, value in values.items():
        if key not in saved or saved[key] != value:
            room[key] = value
    return stopped_at
