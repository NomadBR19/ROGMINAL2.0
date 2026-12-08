"""Persistent, single-use room discoveries. Rendering never rolls their dice."""
import random
import zlib

from .protocol import presentation

TRAP_VISIBILITY = 0.20
CLAIRVOYANCE_VISIBILITY = 0.60
OCCUPANTS = ("shops", "npcs", "sages", "enchanters", "treasures", "altars",
             "casinos", "class_trainers", "tutorials", "icon_guides", "items",
             "locked_doors", "elites", "monsters")


def populate(floor, player_pos=None, rng=None):
    """Seed new floors, or upgrade an old floor once without changing its RNG.

    Room centres and their surrounding walkable ring keep these discoveries
    out of corridors. Existing positions, rolls and spent states are preserved.
    """
    if getattr(floor, "is_village", False):
        return
    existing = hasattr(floor, "room_events")
    if existing and getattr(floor, "mana_springs_seeded", False):
        return
    if existing and any(event['kind'] == 'mana_spring' for event in floor.room_events.values()):
        floor.mana_springs_seeded = True
        return
    grid = floor.grid
    depth = max(0, int(floor.depth))
    if rng is None:
        fingerprint = (str(depth) + ":" + "\n".join("".join(row) for row in grid)).encode("utf-8")
        rng = random.Random(zlib.crc32(fingerprint))
    reserved = {getattr(floor, name, None) for name in ("start", "up", "down", "exit_sign_pos")}
    reserved.add(player_pos)
    for name in OCCUPANTS:
        reserved.update(getattr(floor, name, ()))
    reserved.update(getattr(floor, 'room_events', ()))
    reserved.update(getattr(floor, 'lava_cells', ()))
    rooms = getattr(floor, "room_rects", ())
    candidates = []
    for y in range(1, len(grid) - 1):
        for x in range(1, len(grid[y]) - 1):
            if (x, y) in reserved:
                continue
            if rooms and not any(rx < x < rx + w - 1 and ry < y < ry + h - 1 for rx, ry, w, h in rooms):
                continue
            if all(grid[y + dy][x + dx] != "#" for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                candidates.append((x, y))
    rng.shuffle(candidates)
    if not existing:
        floor.room_events = {}
    floor.mana_springs_seeded = True
    # About one discovery per room, capped so deep floors remain navigable.
    groups = max(2, min(4, len(rooms) // 4)) if rooms else 2
    kinds = (['mana_spring'] if existing else
             ["purse", "trap", "spring"] * groups + ['mana_spring'] + ['trap', 'trap'])
    for kind in kinds:
        if not candidates:
            break
        pos = candidates.pop()
        event = {"kind": kind, "spent": False}
        if kind == "trap":
            event.update(reveal_roll=rng.random(), revealed=False)
        elif kind == "purse":
            from .treasures import gold_event
            event = gold_event(depth,rng)
        floor.room_events[pos] = event
        candidates = [p for p in candidates if abs(p[0] - pos[0]) + abs(p[1] - pos[1]) >= 3]
    # A rare, optional detour: trap-filled interior and an untouched centre chest.
    if not existing and depth >= 2 and rng.random() < .02:
        eligible=[]
        for rect in rooms:
            x,y,w,h=rect
            center=(x+w//2,y+h//2)
            cells={(xx,yy) for yy in range(y+1,y+h-1) for xx in range(x+1,x+w-1)
                   if all(grid[yy+dy][xx+dx]!='#' for dx in (-1,0,1) for dy in (-1,0,1))}
            if w>=7 and h>=7 and center in cells and not cells & reserved:
                eligible.append((rect,center,cells))
        if eligible:
            rect,center,cells=rng.choice(eligible)
            floor.trap_room=rect
            floor.room_events.pop(center,None)
            floor.treasures.add(center)
            floor.treasure_types[center]='normal'
            for p in cells-{center}:
                floor.room_events[p]={'kind':'trap','spent':False,'reveal_roll':rng.random(),
                                      'revealed':False,'damage':2}


def reveal(floor, player):
    """One fixed roll per trap; detection is permanent once within sight."""
    chance = (CLAIRVOYANCE_VISIBILITY if player.active_explore_spells.get("clairvoyance", 0) > 0
              else TRAP_VISIBILITY)
    visible = getattr(floor, "visible", ())
    for pos, event in getattr(floor, "room_events", {}).items():
        if (event["kind"] == "trap" and pos in visible
                and event["reveal_roll"] < chance):
            event["revealed"] = True


def step(floor, pos, player):
    """Resolve a walked-on tile once, without introducing a blocking dialog."""
    event = getattr(floor, "room_events", {}).get(pos)
    if not event or event["spent"]:
        return False
    if event['kind'] == 'mana_spring' and player.spells_cast_this_floor <= 0:
        presentation.log('Votre mana est plein. La source reste disponible.')
        return False
    event["spent"] = True
    depth = max(0, int(floor.depth))
    if event["kind"] == "trap":
        event["revealed"] = True
        previous = player.hp
        player.take_damage(event.get('damage', max(1, 2 + depth)))
        from .hazards import splatter
        splatter(floor,pos)
        presentation.log(f"Un piège ! −{previous - player.hp:g} PV. Le piège est épuisé.")
    elif event["kind"] == "spring":
        previous = player.hp
        player.heal(max(3, 5 + depth))
        presentation.log(f"Source claire : +{player.hp - previous:g} PV. La source est épuisée.")
    elif event["kind"] == "purse":
        gold = event["gold"]
        player.gold += gold
        presentation.log(f"Vous ramassez une pile d’or : +{gold} or.")
    elif event['kind'] == 'mana_spring':
        from .rules import _spell_casts_left
        previous = _spell_casts_left(player)
        player.spells_cast_this_floor = max(0, player.spells_cast_this_floor - 2)
        restored = _spell_casts_left(player) - previous
        presentation.log(f'Source de mana : +{restored} mana. La source est épuisée.')
    return True
