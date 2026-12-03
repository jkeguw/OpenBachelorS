# Local forecast for the three-day RA-EX-1 expedition.
_NEXT_WEATHER = {
    1: "weather_rain",
    2: "weather_normal",
}


def next_expedition_weather(node_id: str, difficulty_id: str, completed_day: int) -> str | None:
    if node_id != "sandbox_2_node_20" or difficulty_id != "difficulty_0":
        return None
    return _NEXT_WEATHER.get(completed_day)
