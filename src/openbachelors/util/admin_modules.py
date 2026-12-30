"""One click unlock of the operator modules (模组) in an opening save.

Every operator form owns an ``equip`` map with one slot per module and every
slot carries ``hide``, ``locked`` and ``level``.  Unlocking a module therefore
means writing those fields and keeping ``currentEquip`` on a usable module.

The roster lives in the save as a template plus a delta, so the change goes
through the merged view, which writes the result into the pending delta -
exactly the way the client stores it.  The plan is derived from a plain copy of
the merged data first, so the pending delta only receives the entries that
really change.
"""

import logging

from ..admin.players import existing_player_path, load_existing_player, profile_view
from ..char_build.equipment import module_mission_target
from ..const.filepath import UNIEQUIP_TABLE
from .const_json_loader import const_json_loader
from .profile_store import backup_opening_profile, get_opening_profile_lock, write_opening_profile

logger = logging.getLogger(__name__)

MODULE_PROGRESS = "opening_module_missions"
MIN_EVOLVE_PHASE = 2


def _table():
    return const_json_loader[UNIEQUIP_TABLE]


def equip_ids_of(form):
    """The module ids that belong to a character form."""
    table = _table()
    if form not in table["charEquip"]:
        return []
    return [equip_id for _, equip_id in table["charEquip"][form]]


def max_level_of(definition):
    """The highest level a module can reach."""
    costs = definition["itemCost"] if "itemCost" in definition else None
    if not costs:
        return 1
    levels = [int(key) for key, _ in costs if str(key).isdigit()]
    return max(levels) if levels else 1


def missions_of(definition):
    """The objective ids that belong to one module."""
    missions = definition["missionList"] if "missionList" in definition else None
    if not missions:
        return []
    return [mission_id for _, mission_id in missions]


def module_requirement(definition):
    """The evolve phase and the level an operator needs before a module unlocks."""
    phase = definition["unlockEvolvePhase"] if "unlockEvolvePhase" in definition else None
    level = definition["unlockLevel"] if "unlockLevel" in definition else None
    try:
        return int(str(phase)[-1]), int(level)
    except (TypeError, ValueError, IndexError):
        return None


def module_unlockable(char, definition):
    """Whether the operator reached the phase and the level the module asks for.

    The client only applies the module and its trait once the operator is that
    far, so unlocking a module below the requirement leaves it without effect.
    """
    requirement = module_requirement(definition)
    if requirement is None:
        return True
    have = (int(char.get("evolvePhase", 0) or 0), int(char.get("level", 0) or 0))
    return have >= requirement


def slot_state(slots, equip_id):
    """The stored ``locked``/``level`` of one module slot."""
    if equip_id not in slots:
        return 1, 0
    slot = slots[equip_id]
    if isinstance(slot, dict):
        return int(slot.get("locked", 1)), int(slot.get("level", 0))
    locked = slot["locked"] if "locked" in slot else 1
    level = slot["level"] if "level" in slot else 0
    return int(locked), int(level)


def plain_forms(char):
    """The module bearing forms of one operator, as plain save data."""
    templates = char.get("tmpl")
    if templates:
        return list(templates.items())
    char_id = char.get("charId")
    return [(char_id, char)] if char_id else []


def plan_character(char, level=None, skipped=None):
    """The module writes one operator needs.

    The plan is derived from plain save data, so the merged view only receives
    the entries that really change. The ids of the modules the operator is not
    allowed to unlock yet are appended to ``skipped``.
    """
    definitions = _table()["equipDict"]
    plans = []
    for form, node in plain_forms(char):
        equip_ids = equip_ids_of(form)
        if not equip_ids:
            continue
        slots = node.get("equip") or {}
        entries = []
        for equip_id in equip_ids:
            if equip_id not in definitions:
                continue
            definition = definitions[equip_id]
            if not module_unlockable(char, definition):
                if skipped is not None:
                    skipped.append(equip_id)
                continue
            top = max_level_of(definition)
            locked, previous = slot_state(slots, equip_id)
            if level is None:
                target = top
            else:
                requested = max(1, min(int(level), top))
                # A requested level never lowers an unlocked module.
                target = requested if locked != 0 else max(requested, previous)
            entries.append({
                "equipId": equip_id,
                "level": target,
                "locked": locked,
                "previousLevel": previous,
            })
        if not entries:
            continue
        best_level = max(entry["level"] for entry in entries)
        strongest = [entry["equipId"] for entry in entries if entry["level"] == best_level]
        current = node.get("currentEquip")
        plans.append({
            "form": form,
            "entries": entries,
            "writes": [
                entry for entry in entries
                if entry["locked"] != 0 or entry["previousLevel"] != entry["level"]
            ],
            # Keep the chosen module when it ends up as strong as the others.
            "keep": current in strongest,
            "best": strongest[0],
        })
    return plans


def apply_character(char_view, char_plain, plans, summary):
    """Write the planned module changes into the merged view."""
    changed = False
    templates = char_plain.get("tmpl")
    for plan in plans:
        writes = plan["writes"]
        if not writes:
            # The form is already complete, so it must not appear in the delta.
            continue
        node = char_view["tmpl"][plan["form"]] if templates else char_view
        if "equip" not in node or node["equip"] is None:
            node["equip"] = {}
        slots = node["equip"]
        for entry in writes:
            equip_id = entry["equipId"]
            if entry["locked"] != 0:
                summary["unlocked"] += 1
            elif entry["previousLevel"] != entry["level"]:
                summary["upgraded"] += 1
            slots[equip_id] = {"hide": 0, "locked": 0, "level": entry["level"]}
            summary["written"] += 1
        if not plan["keep"]:
            current = node["currentEquip"] if "currentEquip" in node else None
            if current != plan["best"]:
                # Unlocking a module equips it, the way the game does.
                node["currentEquip"] = plan["best"]
        changed = True
    return changed


def unlock_profile_modules(profile, level=None, inst_ids=None):
    """Unlock every module of every operator the player owns.

    ``inst_ids`` limits the action to the given operators, so a grant that
    only concerns the new operators leaves the rest of the roster alone.
    """
    summary = {
        "characters": 0,
        "changedCharacters": 0,
        "forms": 0,
        "modules": 0,
        "unlocked": 0,
        "upgraded": 0,
        "written": 0,
        "skipped": 0,
        "missions": {},
    }
    snapshot = profile_view(profile).copy()
    chars = (snapshot.get("troop") or {}).get("chars") or {}
    view = profile_view(profile)
    chars_view = view["troop"]["chars"]
    definitions = _table()["equipDict"]
    rules = _table()["missionList"]
    skipped = []
    for inst_id, char in chars.items():
        if inst_ids is not None and inst_id not in inst_ids:
            continue
        phase = char.get("evolvePhase", 0)
        if int(phase) < MIN_EVOLVE_PHASE:
            continue
        plans = plan_character(char, level, skipped)
        if not plans:
            continue
        summary["characters"] += 1
        summary["forms"] += len(plans)
        for plan in plans:
            for entry in plan["entries"]:
                summary["modules"] += 1
                definition = definitions[entry["equipId"]]
                for mission_id in missions_of(definition):
                    if mission_id in rules:
                        summary["missions"][mission_id] = module_mission_target(rules[mission_id])
        if not any(plan["writes"] for plan in plans):
            continue
        if apply_character(chars_view[inst_id], char, plans, summary):
            summary["changedCharacters"] += 1
    summary["skipped"] = len(set(skipped))
    return summary


def apply_missions(profile, summary):
    """Mark the module objectives as done so the client stops showing them."""
    missions = summary.get("missions") or {}
    if not missions:
        return 0
    written = 0
    snapshot = profile_view(profile).copy()
    stored_plain = ((snapshot.get("equipment") or {}).get("missions") or {})
    view = profile_view(profile)
    stored = view["equipment"]["missions"]
    for mission_id, target in missions.items():
        current = stored_plain.get(mission_id)
        value = current.get("value") if isinstance(current, dict) else None
        if value == target:
            # Reading the slot through the merged view would leave an empty
            # entry behind, so the plain copy decides whether a write is due.
            continue
        stored[mission_id] = {"value": target, "target": target}
        written += 1
    extra = profile.get("extra")
    if isinstance(extra, dict):
        progress = extra.setdefault(MODULE_PROGRESS, {})
        for mission_id, target in missions.items():
            if progress.get(mission_id) != target:
                progress[mission_id] = target
    return written


def module_status(profile):
    """How many modules of the roster exist and how many are already unlocked."""
    status = {
        "characters": 0,
        "forms": 0,
        "modules": 0,
        "unlocked": 0,
        "maxed": 0,
        "locked": 0,
        "blocked": 0,
    }
    snapshot = profile_view(profile).copy()
    chars = (snapshot.get("troop") or {}).get("chars") or {}
    definitions = _table()["equipDict"]
    for _, char in chars.items():
        phase = char.get("evolvePhase", 0)
        if int(phase) < MIN_EVOLVE_PHASE:
            continue
        status["characters"] += 1
        for form, node in plain_forms(char):
            equip_ids = equip_ids_of(form)
            if not equip_ids:
                continue
            status["forms"] += 1
            slots = node.get("equip") or {}
            for equip_id in equip_ids:
                if equip_id not in definitions:
                    continue
                status["modules"] += 1
                if not module_unlockable(char, definitions[equip_id]):
                    status["blocked"] += 1
                locked, level = slot_state(slots, equip_id)
                if locked == 0:
                    status["unlocked"] += 1
                    if level >= max_level_of(definitions[equip_id]):
                        status["maxed"] += 1
                else:
                    status["locked"] += 1
    return status


async def get_player_module_status(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        return module_status(profile)


async def unlock_player_modules(player_id, level=None):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        summary = unlock_profile_modules(profile, level)
        missions = apply_missions(profile, summary)
        if not summary["changedCharacters"] and not missions:
            summary["id"] = player_id
            summary["backup"] = None
            summary["missionCount"] = 0
            summary.pop("missions", None)
            return summary
        backup = backup_opening_profile(path, "modules")
        write_opening_profile(path, profile)
    summary["id"] = player_id
    summary["backup"] = backup.as_posix()
    summary["missionCount"] = len(summary["missions"])
    summary.pop("missions", None)
    return summary
