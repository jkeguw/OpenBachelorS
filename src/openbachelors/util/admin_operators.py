"""One click maximums for the operators a player already owns.

Every maximum action only touches the operators that are already in the save,
so an account never gains an operator it does not have. The completion action
is the opposite one: it hands out every operator the save misses and raises
the new ones to their maximum. The plan is derived from a plain copy of the
merged data first, so the pending delta only receives the entries that really
change.
"""

import logging
from functools import lru_cache

from ..const.filepath import CHARACTER_TABLE, HANDBOOK_INFO_TABLE, RES_EXCEL_DIRPATH
from .admin_modules import apply_missions, unlock_profile_modules
from .admin_players import existing_player_path, load_existing_player, profile_view
from .const_json_loader import const_json_loader
from .faketime import faketime
from .helper import get_char_num_id
from .opening_activity_medals import refresh_historical_side_story_operator_medal
from .opening_medals import refresh_opening_medals
from .opening_save import backup_opening_profile, get_opening_profile_lock, write_opening_profile
from .opening_template import add_opening_operator

logger = logging.getLogger(__name__)

FAVOR_TABLE = RES_EXCEL_DIRPATH + "favor_table.json"
MAX_SKILL_LEVEL = 7
MAX_SPECIALIZE_LEVEL = 3
OPERATOR_KINDS = ("favor", "potential", "skills", "training")


def _character(char_id):
    table = const_json_loader[CHARACTER_TABLE]
    return table[char_id] if char_id in table else None


def max_favor_point():
    """The favour points of a fully trusted operator."""
    return int(const_json_loader[FAVOR_TABLE]["maxFavor"])


def operator_maximums(char_id):
    """The highest values one operator can reach, or ``None`` when unknown."""
    character = _character(char_id)
    if character is None:
        return None
    phases = character["phases"]
    last_phase = max(index for index, _ in phases)
    maximums = {
        "evolvePhase": last_phase,
        "level": int(phases[last_phase]["maxLevel"]),
        "potentialRank": (
            int(character["maxPotentialLevel"]) if "maxPotentialLevel" in character else 0
        ),
        "favorPoint": max_favor_point(),
        "mainSkillLvl": MAX_SKILL_LEVEL,
    }
    return maximums


def plan_operator(char, kind):
    """The fields one operator needs for the requested action."""
    maximums = operator_maximums(char["charId"])
    if maximums is None:
        return None
    writes = {}
    if kind in ("favor", "training"):
        writes["favorPoint"] = maximums["favorPoint"]
    if kind in ("potential", "training"):
        writes["potentialRank"] = maximums["potentialRank"]
    if kind in ("skills", "training"):
        writes["mainSkillLvl"] = maximums["mainSkillLvl"]
    if kind == "training":
        writes["evolvePhase"] = maximums["evolvePhase"]
        writes["level"] = maximums["level"]
        writes["exp"] = 0
    return writes


def _pairs(node):
    """The ``(key, value)`` pairs of a mapping, whether it is a view or a plain dict."""
    if isinstance(node, dict):
        return list(node.items())
    return [(key, value) for key, value in node]


def _items(node):
    """The ``(index, value)`` pairs of a list, whether it is a view or a plain list."""
    if isinstance(node, list):
        return list(enumerate(node))
    return [(index, value) for index, value in node]


def _plain_skill(skill):
    """One stored skill as plain save data."""
    return {key: value for key, value in _pairs(skill)}


def _form_nodes(char_view, char_plain):
    """The nodes that carry the operator fields, the operator and its forms."""
    nodes = [char_view]
    templates = char_plain.get("tmpl")
    if templates:
        for form, _ in templates.items():
            nodes.append(char_view["tmpl"][form])
    return nodes


def apply_operator(char_view, char_plain, writes, kind, summary, char_group=None):
    """Write the planned maximums into the merged view."""
    changed = False
    for node in _form_nodes(char_view, char_plain):
        for field, value in writes.items():
            current = node[field] if field in node else None
            if current != value:
                node[field] = value
                summary["fields"] += 1
                changed = True
        if kind not in ("skills", "training") or "skills" not in node:
            continue
        # The stored skills are read only views, so the whole list is rebuilt.
        entries = [_plain_skill(skill) for _, skill in _items(node["skills"])]
        touched = False
        for entry in entries:
            unlock = int(entry["unlock"]) if "unlock" in entry else 0
            specialize = int(entry["specializeLevel"]) if "specializeLevel" in entry else 0
            if unlock == 1 and specialize == MAX_SPECIALIZE_LEVEL:
                continue
            entry["unlock"] = 1
            entry["specializeLevel"] = MAX_SPECIALIZE_LEVEL
            summary["skills"] += 1
            touched = True
        if touched:
            node["skills"] = entries
            changed = True
    if char_group is not None and "favorPoint" in writes:
        # The trust of the operator id follows the operator, the archive reads it there.
        char_id = char_plain["charId"]
        points = writes["favorPoint"]
        if char_id not in char_group:
            char_group[char_id] = {"favorPoint": points}
            summary["fields"] += 1
            changed = True
        else:
            group = char_group[char_id]
            if "favorPoint" not in group or group["favorPoint"] != points:
                group["favorPoint"] = points
                summary["fields"] += 1
                changed = True
    return changed


def _char_group_view(view):
    """The trust records of the operator ids, when the save keeps them."""
    troop = view["troop"]
    return troop["charGroup"] if "charGroup" in troop else None


def max_profile_operators(profile, kind):
    """Apply one maximum action to every operator of the save."""
    summary = {"characters": 0, "changedCharacters": 0, "fields": 0, "skills": 0}
    snapshot = profile_view(profile).copy()
    chars = (snapshot.get("troop") or {}).get("chars") or {}
    view = profile_view(profile)
    chars_view = view["troop"]["chars"]
    char_group = _char_group_view(view)
    for inst_id, char in chars.items():
        summary["characters"] += 1
        writes = plan_operator(char, kind)
        if not writes:
            continue
        if apply_operator(chars_view[inst_id], char, writes, kind, summary, char_group):
            summary["changedCharacters"] += 1
    return summary


async def max_player_operators(player_id, kind):
    """Apply one maximum action and store the save."""
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        summary = max_profile_operators(profile, kind)
        if kind == "training":
            # The operator levels are at their maximum now, so every module unlocks.
            modules = unlock_profile_modules(profile)
            apply_missions(profile, modules)
            summary["modules"] = {
                "unlocked": modules["unlocked"],
                "upgraded": modules["upgraded"],
                "written": modules["written"],
                "skipped": modules["skipped"],
            }
            if modules["changedCharacters"]:
                summary["changedCharacters"] = max(
                    summary["changedCharacters"], modules["changedCharacters"]
                )
        summary["kind"] = kind
        summary["id"] = player_id
        if not summary["changedCharacters"] and not summary["skills"]:
            summary["backup"] = None
            return summary
        backup = backup_opening_profile(path, "operators")
        write_opening_profile(path, profile)
    summary["backup"] = backup.as_posix()
    return summary


@lru_cache(maxsize=1)
def obtainable_operator_ids():
    """Every operator the game knows, taken from the operator handbook.

    The handbook holds the operators and the story characters, so the entries
    without a character table row are dropped.  The placeholders of the recruit
    pool are not part of the handbook either.
    """
    handbook = const_json_loader[HANDBOOK_INFO_TABLE]["handbookDict"]
    characters = const_json_loader[CHARACTER_TABLE]
    char_ids = []
    for char_id, _ in handbook:
        if char_id not in characters:
            continue
        if not characters[char_id]["phases"]:
            continue
        char_ids.append(char_id)
    return tuple(sorted(char_ids))


def owned_operator_ids(profile):
    """The operators the save already has."""
    snapshot = profile_view(profile).copy()
    chars = (snapshot.get("troop") or {}).get("chars") or {}
    return {char["charId"] for char in chars.values()}


def missing_operator_ids(profile):
    """The operators the player does not own yet."""
    owned = owned_operator_ids(profile)
    return [char_id for char_id in obtainable_operator_ids() if char_id not in owned]


def grant_missing_operators(profile, kind="training"):
    """Hand out every operator the save misses and raise the new ones.

    The new operators are written through the merged view, so they land in the
    pending delta the way the client stores them.  The maximum only applies to
    the operators this action granted, the ones the player already owns stay as
    they are.
    """
    summary = {
        "missing": 0,
        "granted": 0,
        "grantedIds": [],
        "characters": 0,
        "changedCharacters": 0,
        "fields": 0,
        "skills": 0,
    }
    missing = missing_operator_ids(profile)
    summary["missing"] = len(missing)
    if not missing:
        return summary

    view = profile_view(profile)
    chars_view = view["troop"]["chars"]
    timestamp = int(faketime())
    granted = []
    for char_id in missing:
        inst_id = str(get_char_num_id(char_id))
        if inst_id in chars_view:
            continue
        add_opening_operator(view, char_id, timestamp)
        granted.append(char_id)
    summary["granted"] = len(granted)
    summary["grantedIds"] = granted
    if not granted:
        return summary

    # The medals follow the roster, so they are refreshed once the operators are there.
    for char_id in granted:
        refresh_opening_medals(
            view, timestamp, templates={"CharNum", "GotChars"}, changed_char_id=char_id,
        )
    refresh_historical_side_story_operator_medal(view, timestamp)

    if kind:
        snapshot = profile_view(profile).copy()
        chars = (snapshot.get("troop") or {}).get("chars") or {}
        chars_view = view["troop"]["chars"]
        char_group = _char_group_view(view)
        for char_id in granted:
            inst_id = str(get_char_num_id(char_id))
            char = chars.get(inst_id)
            if char is None:
                continue
            writes = plan_operator(char, kind)
            if not writes:
                continue
            summary["characters"] += 1
            if apply_operator(chars_view[inst_id], char, writes, kind, summary, char_group):
                summary["changedCharacters"] += 1
        # The new operators are at their maximum now, so their modules unlock.
        modules = unlock_profile_modules(
            profile, inst_ids={str(get_char_num_id(char_id)) for char_id in granted},
        )
        apply_missions(profile, modules)
        summary["modules"] = {
            "unlocked": modules["unlocked"],
            "upgraded": modules["upgraded"],
            "written": modules["written"],
            "skipped": modules["skipped"],
        }
    return summary


async def list_missing_player_operators(player_id):
    """The operators the player does not own yet."""
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        characters = const_json_loader[CHARACTER_TABLE]
        rows = []
        for char_id in missing_operator_ids(profile):
            definition = characters[char_id]
            rows.append({
                "id": char_id,
                "name": definition["name"],
                "rarity": int(definition["rarity"].rpartition("_")[2]),
            })
        return rows


async def grant_missing_player_operators(player_id, kind="training"):
    """Complete the roster and store the save."""
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        summary = grant_missing_operators(profile, kind)
        summary["kind"] = kind
        summary["id"] = player_id
        if not summary["granted"]:
            summary["backup"] = None
            return summary
        backup = backup_opening_profile(path, "grant-operators")
        write_opening_profile(path, profile)
    summary["backup"] = backup.as_posix()
    return summary
