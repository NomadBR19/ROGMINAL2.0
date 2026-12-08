"""Persistent first visits: revisiting floors must never refill mana."""


def prepare(player, floors, current):
    if not hasattr(player, 'visited_magic_floors'):
        # Migrate already explored maps, keeping unvisited pre-generated floors new.
        player.visited_magic_floors = {f.depth for f in floors if getattr(f, 'discovered', ())}
    player.visited_magic_floors.add(-1)
    player.visited_magic_floors.add(current)


def enter(player, depth):
    visited = player.visited_magic_floors
    if depth not in visited:
        visited.add(depth)
        player.reset_floor_magic()
        from .gold_magic import enter_new_floor
        enter_new_floor(player)
