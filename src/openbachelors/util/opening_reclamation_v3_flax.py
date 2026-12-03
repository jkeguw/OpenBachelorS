def flax_task_credit(node_id, statis, *, can_continue, success, credited) -> int:
    if node_id != "sandbox_2_node_14" or credited or not (can_continue or success):
        return 0
    quest = statis.get("quest") if isinstance(statis, dict) else None
    completed = quest.get("questComplete") if isinstance(quest, dict) else None
    if isinstance(completed, list) and any(
        isinstance(row, dict) and row.get("taskId") == "quest_stage14_1" for row in completed
    ):
        # The fixed task requires two flax seedlings or planting slots.
        return 2
    return 0
