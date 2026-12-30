"""The voice language of the account and of its operators.

The client reads both as ``Torappu.VoiceLangType``, an enum whose members the
word table spells out. A value the enum does not know makes the client refuse
the whole player data, which the login screen reports as
"同步身份信息失败 错误号30000", so such a value must never reach a save.
"""

from ..const.filepath import CHARWORD_TABLE
from ..util.const_json_loader import const_json_loader


# The client keeps a member for "no voice at all"; the word table does not list it.
NO_VOICE = "NONE"


def _word_table():
    return const_json_loader[CHARWORD_TABLE]


def _keys(table):
    """The keys of a table the loader hands out."""
    return [key for key, _ in table]


def voice_langs():
    """Every voice language the client can read."""
    return frozenset(_keys(_word_table()["voiceLangTypeDict"])) | {NO_VOICE}


def is_voice_lang(value):
    """Whether the client can read this value as a voice language."""
    return isinstance(value, str) and value in voice_langs()


def default_voice_lang():
    """The voice language a value the client cannot read falls back to."""
    return _word_table()["defaultLangType"]


def char_voice_lang(char_id):
    """The voice language one operator uses by default."""
    defaults = _word_table()["charDefaultTypeDict"]
    value = defaults[char_id] if char_id in defaults else None
    return value if is_voice_lang(value) else default_voice_lang()


def repair_voice_langs(player_data):
    """Replace the voice language values the client cannot read.

    The values are repaired every time a save is loaded, so a save that already
    carries one is healed instead of keeping the client out of the game.
    """
    legal = voice_langs()

    if "status" in player_data:
        status = player_data["status"]
        if "globalVoiceLan" in status and status["globalVoiceLan"] not in legal:
            status["globalVoiceLan"] = default_voice_lang()

    if "troop" not in player_data:
        return
    troop = player_data["troop"]
    if "chars" not in troop:
        return

    chars = troop["chars"]
    entries = list(chars.items()) if isinstance(chars, dict) else list(chars)
    for _, char in entries:
        if "voiceLan" not in char:
            continue
        if char["voiceLan"] in legal:
            continue
        char_id = char["charId"] if "charId" in char else None
        char["voiceLan"] = char_voice_lang(char_id)
