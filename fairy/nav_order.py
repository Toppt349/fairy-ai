"""The order of the sidebar's entries: a default by importance, which the user can change within each group.

Only the order is stored (a comma separated list of routes). An entry cannot leave its group, and an entry the
saved list does not know yet (a new feature) stays after the known ones in its default place.
"""

# Talking first, then work, then camera, sound and games; the system pages last. Each entry is (route, icon).
GROUPS = (
    ("nav_main", ("home", "chat", "memory", "teach")),
    ("nav_work", ("code", "desktop", "web")),
    ("nav_media", ("vision", "voice", "minecraft")),
    ("nav_system", ("models", "bench", "usage", "hardware", "toolcheck", "activity")),
)
ICONS = {
    "home": "home",
    "chat": "chat",
    "code": "edit",
    "memory": "memory",
    "teach": "activity",
    "desktop": "desktop",
    "web": "web",
    "voice": "voice",
    "minecraft": "activity",
    "vision": "camera",
    "models": "models",
    "bench": "check",
    "usage": "usage",
    "hardware": "hardware",
    "activity": "activity",
    "toolcheck": "check",
}


def parse(text: str) -> list[str]:
    seen: list[str] = []
    for route in (text or "").split(","):
        route = route.strip()
        if route and route not in seen:
            seen.append(route)
    return seen


def arrange(groups=GROUPS, saved=()) -> list[tuple[str, list[str]]]:
    """The groups with their entries in the saved order (default order for what the list does not mention)."""
    saved = list(saved)
    result = []
    for key, routes in groups:
        default = {route: index for index, route in enumerate(routes)}
        known = len(saved)
        ordered = sorted(
            routes,
            key=lambda r: (saved.index(r) if r in saved else known, default[r]),
        )
        result.append((key, ordered))
    return result


def flat(groups) -> list[str]:
    return [route for _, routes in groups for route in routes]


def can_move(groups, route: str, delta: int) -> bool:
    for _, routes in groups:
        if route in routes:
            return 0 <= routes.index(route) + delta < len(routes)
    return False


def move(groups, route: str, delta: int) -> list[str]:
    """The whole order after moving one entry up (-1) or down (+1) inside its group."""
    moved = []
    for key, routes in groups:
        routes = list(routes)
        if route in routes and can_move(groups, route, delta):
            index = routes.index(route)
            routes[index], routes[index + delta] = routes[index + delta], routes[index]
        moved.append((key, routes))
    return flat(moved)
