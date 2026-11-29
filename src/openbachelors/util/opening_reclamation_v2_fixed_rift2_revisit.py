_REQUIRED_FIXED_RIFTS = frozenset(f"fixed_dungeon_{number}" for number in range(1, 6))


def fixed2_revisit_choice(
    completed_rifts, *, has_reservation, visible_receipt, in_current_visit, menu_open, choice_id,
):
    if not in_current_visit or visible_receipt or not _REQUIRED_FIXED_RIFTS.issubset(completed_rifts or ()):
        return None

    if choice_id == ("2.4" if menu_open else "1.3"):
        return "close"
    if has_reservation:
        return None
    if menu_open and choice_id == "2.1":
        return "prepare"
    if not menu_open and choice_id == "1.1":
        return "show_revisits"
    return None


def fixed2_revisit_award():
    return [], 0
