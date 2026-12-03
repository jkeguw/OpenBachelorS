from random import Random

from .opening_roguelike import RUN_PROGRESS, opening_roguelike_theme
from .opening_roguelike_incident_events import (
    ALL,
    EVENTS,
    MIZUKI_EXCHANGE,
    MIZUKI_EXCHANGE_EXIT,
    MIZUKI_EXCHANGE_GROUPS,
    POOL_PREFIX,
    THEME_EVENTS,
    WISH_POOL,
    option,
)
from .opening_roguelike_nodes import (
    NODE_KINDS,
    node_scene,
    normal_run,
    place_node,
    place_variable_cell,
    variable_cell_kind,
)
from .opening_roguelike_route import theme_module


INCIDENT_RECORDS = "incidentNodes"
# Run progress: enter scenes already placed or entered; an event shows at most once per run.
INCIDENT_USED = "incidentUsed"
LEAVE = "choice_leave"
FLOORS = (2, 3, 4, 5)
VARIABLE_FLOORS = (2, 3, 4)
EVENT_PREFIXES = {enter.rpartition("_")[0] + "_": enter for enter in EVENTS}


def event_of(scene_id):
    return EVENT_PREFIXES.get(scene_id.rpartition("_")[0] + "_")


def wish_pool():
    """Plain 遗愿 fragments (the wish type, common rarity) a Sarkaz event may hand out."""
    items = opening_roguelike_theme("rogue_4")["items"]
    data = theme_module("rogue_4", "fragment")["fragmentData"]
    return sorted(key for key, entry in data if entry["type"] == "WISH" and items[key]["rarity"] == "NORMAL")


def place_second_column(zone, node_index, node_type, scene):
    """Add a node in column 2 on its first free row, reached from the first battle lane."""
    nodes = zone["nodes"]
    lanes = [node for node in nodes.values() if node["pos"]["x"] == 1 and "stage" in node]
    siblings = sorted(
        (node for node in nodes.values() if node["pos"]["x"] == 2 and node["next"]), key=lambda node: node["pos"]["y"],
    )
    row = next((y for y in range(1, 4) if node_index(2, y) not in nodes), None)
    first = nodes[node_index(1, 0)] if node_index(1, 0) in nodes else None
    if len(lanes) != 2 or not siblings or row is None or first is None:
        return None
    return place_node(zone, node_index, 2, row, node_type, scene, first, siblings[0])


class IncidentNodes:
    """INCIDENT content: the events of INCIDENT_EVENTS, each at most once per run."""

    kind = "INCIDENT"
    bucket = INCIDENT_RECORDS

    def content(self, route):
        if route.theme_id not in THEME_EVENTS or not normal_run(route):
            return None
        return route.theme_id

    def used(self, route):
        progress = route.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return progress[INCIDENT_USED] if INCIDENT_USED in progress else []

    def mark_used(self, route, enter):
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        used = progress[INCIDENT_USED] if INCIDENT_USED in progress else []
        if enter not in used:
            progress[INCIDENT_USED] = [*used, enter]

    def candidates(self, route, floor):
        theme = self.content(route)
        taken = self.used(route)
        return [
            enter for enter in THEME_EVENTS[theme]
            if enter not in taken and (floor is None or floor in EVENTS[enter]["floors"])
        ]

    def offers(self, route, floor):
        theme = self.content(route)
        return theme is not None and floor in VARIABLE_FLOORS and any(
            floor in EVENTS[enter]["floors"] for enter in THEME_EVENTS[theme]
        )

    def fixed(self, route, floor):
        return False

    def owns(self, route, scene_id):
        enter = event_of(scene_id)
        return enter is not None and self.content(route) == EVENTS[enter]["theme"]

    def enter_scene(self, route, rng):
        if self.content(route) is None:
            return None
        pool = self.candidates(route, None) or THEME_EVENTS[self.content(route)]
        return rng.choice(pool)

    def place(self, route, zone, floor):
        if self.content(route) is None or zone["id"] != f"zone_{floor}":
            return []
        slots = [place_second_column] if floor in FLOORS else []
        if variable_cell_kind(route, floor) == self.kind:
            slots.append(place_variable_cell)
        placed = []
        for number, put in enumerate(slots):
            pool = self.candidates(route, floor)
            if not pool:
                break
            scene = Random(f"{route.procedural_seed()}:incident:{floor}:{number}").choice(pool)
            node = put(zone, route.get_node_idx, NODE_KINDS[self.kind], scene)
            if node is not None:
                self.mark_used(route, scene)
                placed.append(node["index"])
        return placed

    def options(self, route, scene_id, record):
        enter = event_of(scene_id)
        event = EVENTS[enter]
        if scene_id == enter and "subset" in event:
            return self.exchange_offer(route, record)
        if "settled" in record and scene_id in record["settled"]:
            return (option(event["settled"][scene_id]),)
        return event["scenes"][scene_id] if scene_id in event["scenes"] else ()

    def exchange_offer(self, route, record):
        if "offer" not in record:
            floor, node_id = route.node_record_key().split(":")
            rng = Random(f"{route.procedural_seed()}:incident-offer:{floor}:{node_id}")
            offer = sorted(rng.choice(group) for group in MIZUKI_EXCHANGE_GROUPS)
            route.node_record(self, create=True)["offer"] = offer
        return [
            option(f"choice_ro2_exchange_{number}", MIZUKI_EXCHANGE[number - 1][1], MIZUKI_EXCHANGE[number - 1][0])
            for number in route.node_record(self)["offer"]
        ] + [option(MIZUKI_EXCHANGE_EXIT)]

    def gate_open(self, route, gate):
        if gate is None:
            return True
        current = route.player_data["rlv2"]["current"]
        module = current["module"]
        kind, wanted = gate
        if kind in ("lamp>=", "lamp<"):
            lamp = module["san"]["sanity"] if "san" in module else 0
            return lamp >= wanted if kind == "lamp>=" else lamp < wanted
        if kind == "vision>":
            return "vision" in module and module["vision"]["value"] > wanted
        if kind == "relic":
            return any(relic["id"] == wanted for _, relic in current["inventory"]["relic"])
        return any(char["charId"] == wanted for _, char in current["troop"]["chars"])

    def available(self, route, scene_id, record):
        return [entry for entry in self.options(route, scene_id, record) if self.gate_open(route, entry[3])]

    def resolve(self, route, specs, key):
        """(item id, count) pairs of an option; pool and heal-all entries are settled here."""
        current = route.player_data["rlv2"]["current"]
        resolved = []
        for item_id, count in specs:
            if item_id == WISH_POOL:
                picks = Random(key).sample(wish_pool(), count)
                resolved.extend((pick, 1) for pick in picks)
            elif item_id.startswith(POOL_PREFIX):
                resolved.extend((route.resolve_node_pool(item_id, f"{key}:{number}"), 1) for number in range(count))
            elif count == ALL:
                hp = current["player"]["property"]["hp"]
                if hp["max"] > hp["current"]:
                    resolved.append((item_id, hp["max"] - hp["current"]))
            else:
                resolved.append((item_id, count))
        return resolved

    def scene(self, route, scene_id, record):
        enter = event_of(scene_id)
        if scene_id == enter:
            self.mark_used(route, enter)
        entries = self.available(route, scene_id, record)
        choices = [entry[0] for entry in entries] or [LEAVE]
        rewards = {
            entry[0]: [
                (item, count) for item, count in entry[2]
                if item != WISH_POOL and count != ALL and not item.startswith(POOL_PREFIX)
            ]
            for entry in entries
        }
        costs = {entry[0]: list(entry[1]) for entry in entries}
        return node_scene(route.theme_id, scene_id, choices, rewards, costs)

    def entry(self, route, scene_id, choice_id, record):
        return next((entry for entry in self.available(route, scene_id, record) if entry[0] == choice_id), None)

    def rewards(self, route, scene_id, choice_id, record):
        entry = self.entry(route, scene_id, choice_id, record)
        if entry is None:
            return []
        floor, node_id = route.node_record_key().split(":")
        return self.resolve(route, entry[2], f"{route.procedural_seed()}:incident-pool:{floor}:{node_id}:{choice_id}")

    def costs(self, route, scene_id, choice_id, record):
        entry = self.entry(route, scene_id, choice_id, record)
        return [] if entry is None else list(entry[1])

    def chosen(self, route, record, scene_id, choice_id):
        event = EVENTS[event_of(scene_id)]
        if "settled" in event and event["settled"].get(scene_id) == choice_id:
            if "settled" in record and scene_id in record["settled"]:
                return None
            record["settled"] = [*(record["settled"] if "settled" in record else ()), scene_id]
            return self.scene(route, scene_id, record)
        effects = event.get("effects", {})
        if choice_id not in effects or self.entry(route, scene_id, choice_id, record) is None:
            return None
        floor, node_id = route.node_record_key().split(":")
        key = f"{route.procedural_seed()}:incident-effect:{floor}:{node_id}:{choice_id}"
        return route.node_effect(effects[choice_id], key)


INCIDENT_NODES = IncidentNodes()
