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
    carries one is healed instead of keeping the client out of the game. Only the
    deltas are looked at: the template is ours, so it holds nothing the client
    cannot read.
    """
    legal = voice_langs()
    _repair_delta(player_data.sav_delta_json.modified_dict, legal)
    _repair_delta(player_data.sav_pending_delta_json.modified_dict, legal)


def _repair_delta(node, legal):
    """The voice languages of a delta that the client cannot read, replaced."""
    if not isinstance(node, dict):
        return
    for key, value in node.items():
        if isinstance(value, dict):
            _repair_delta(value, legal)
        elif key in ("voiceLan", "globalVoiceLan") and isinstance(value, str) and value not in legal:
            char_id = node.get("charId")
            node[key] = char_voice_lang(char_id) if char_id else default_voice_lang()
