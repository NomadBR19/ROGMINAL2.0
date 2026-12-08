"""Grid interaction reach and actor occupancy, independent of the renderer.

Services can be addressed on the current tile or one cardinal neighbor. Stairs
still require standing on their tile; locked doors and treasure keep the native
movement/key and pickup rules. Explicit mouse targets never extend reach.
"""
import zlib

ACTOR_COLLECTIONS = (
    "npcs", "class_trainers", "enchanters", "sages", "shops", "tutorials", "icon_guides", "casinos",
)
SERVICE_COLLECTIONS = ACTOR_COLLECTIONS + ("altars",)
CARDINALS = ((0, -1), (1, 0), (0, 1), (-1, 0))
POINT_COLLECTIONS = ('treasures', 'items', 'altars', 'elites', 'locked_doors') + ACTOR_COLLECTIONS


def interaction_points(floor):
    return {p for field in POINT_COLLECTIONS for p in getattr(floor, field, ())} | {
        p for p in (getattr(floor,'up',None),getattr(floor,'down',None)) if p is not None}


def separated(pos, others):
    """Keep an empty tile between targets, including diagonals."""
    return all(max(abs(pos[0]-p[0]),abs(pos[1]-p[1]))>1 for p in others)


def _move_point(floor, field, old, new, player=None):
    collection = getattr(floor, field)
    if isinstance(collection, dict):
        value = collection.pop(old)
        if field == 'npcs' and value.get('quest') is not None:
            quest = value['quest']
            value['quest'] = quest._replace(giver_pos=new)
            if player is not None:
                for name in ('quests_active','quests_done'):
                    quests = getattr(player,name,[])
                    quests[:] = [q._replace(giver_pos=new) if q.qid==quest.qid else q for q in quests]
        collection[new] = value
    else:
        collection.discard(old)
        collection.add(new)
    if field == 'npcs' and hasattr(floor,'npc_home'):
        floor.npc_home.pop(old,None)
        floor.npc_home[new] = new
    seen = getattr(floor,'seen_'+field,None)
    if isinstance(seen,set) and old in seen:
        seen.discard(old); seen.add(new)
    if field == 'treasures':
        if old in getattr(floor,'treasure_types',{}):
            floor.treasure_types[new] = floor.treasure_types.pop(old)
        if old in getattr(floor,'boss_treasures',set()):
            floor.boss_treasures.discard(old); floor.boss_treasures.add(new)
    if player is not None and getattr(player,'interaction_target',None)==old:
        player.interaction_target = new
    getattr(floor,'nonblocking_actors',set()).discard(old)


def space_points(floor, player_pos=None, player=None):
    """Deterministic repair preserving the grid, key-room prizes and stairs."""
    # Old saves can have two doors touching at a corner. Shift a door along
    # its room's existing wall; the grid and the key guarding the prize stay intact.
    for room in getattr(floor,'locked_rooms',()):
        old=room['door']
        if old not in getattr(floor,'locked_doors',{}):
            continue
        others=interaction_points(floor)-{old}
        if separated(old,others):
            continue
        x,y,w,h=room['rect']
        rim=([(xx,y-1) for xx in range(x,x+w)]+[(xx,y+h) for xx in range(x,x+w)]
             +[(x-1,yy) for yy in range(y,y+h)]+[(x+w,yy) for yy in range(y,y+h)])
        inside={(xx,yy) for xx in range(x,x+w) for yy in range(y,y+h)}
        def opening(p):
            xx,yy=p
            return (1<=yy<len(floor.grid)-1 and 1<=xx<len(floor.grid[yy])-1
                    and floor.grid[yy][xx]=='#' and separated(p,others)
                    and any((xx+dx,yy+dy) not in inside and floor.grid[yy+dy][xx+dx]!='#'
                            for dx,dy in CARDINALS))
        new=next((p for p in sorted(rim,key=lambda p:(abs(p[0]-old[0])+abs(p[1]-old[1]),p)) if opening(p)),None)
        if new is not None:
            _move_point(floor,'locked_doors',old,new,player)
            room['door']=new
    fixed = set(getattr(floor,'locked_doors',()))
    fixed.update(p for p in (getattr(floor,'up',None),getattr(floor,'down',None)) if p is not None)
    fixed.update(room['chest'] for room in getattr(floor,'locked_rooms',())
                 if room['chest'] in getattr(floor,'treasures',()))
    # Closed legacy key rooms are isolated from the main reachable component.
    start = getattr(floor,'start',player_pos)
    reachable = {start}
    pending = [start]
    while pending:
        x,y = pending.pop()
        for dx,dy in CARDINALS:
            cell=(x+dx,y+dy); cx,cy=cell
            if (0<=cy<len(floor.grid) and 0<=cx<len(floor.grid[cy])
                    and floor.grid[cy][cx]!='#' and cell not in reachable and cell not in fixed):
                reachable.add(cell); pending.append(cell)
    fixed.update(p for p in getattr(floor,'treasures',()) if p not in reachable)
    fields = ('casinos','shops','sages','enchanters','class_trainers','tutorials','icon_guides',
              'treasures','altars','items','elites','npcs')
    entries=[(field,p) for field in fields for p in sorted(getattr(floor,field,())) if p not in fixed]
    occupied=interaction_points(floor)
    placed=set(fixed)
    reserved={player_pos,getattr(floor,'start',None),getattr(floor,'exit_sign_pos',None)}
    for field in ('room_events','monsters','lava_cells'):
        reserved.update(getattr(floor,field,()))
    for field,old in entries:
        if separated(old,placed):
            placed.add(old)
            continue
        candidates=sorted(reachable-reserved-occupied,key=lambda p:(abs(p[0]-old[0])+abs(p[1]-old[1]),p[1],p[0]))
        others=(occupied-{old}) | placed
        new=next((p for p in candidates if separated(p,others)
                  and (field not in ACTOR_COLLECTIONS or safe_actor_cell(floor,p,others))),None)
        if new is None:
            # Preserve services on hand-authored maps too small to satisfy spacing.
            # Production room layouts have ample candidates; never delete rewards.
            placed.add(old)
            continue
        _move_point(floor,field,old,new,player)
        occupied=interaction_points(floor)
        placed.add(new)


def layout_signature(floor):
    return (tuple((field,tuple(sorted(getattr(floor,field,())))) for field in POINT_COLLECTIONS),
            getattr(floor,'up',None),getattr(floor,'down',None),
            zlib.crc32(''.join(''.join(row) for row in floor.grid).encode()))


def _coordinate(value):
    if (not isinstance(value, (tuple, list)) or len(value) != 2
            or any(type(part) is not int for part in value)):
        return None
    return tuple(value)


def actor_at(floor, pos):
    """Whether an NPC/service actor occupies this grid cell."""
    pos = _coordinate(pos)
    return (pos is not None and pos not in getattr(floor, "nonblocking_actors", ())
            and any(pos in getattr(floor, field, ()) for field in ACTOR_COLLECTIONS))


def _available(floor, pos, origin):
    if abs(pos[0] - origin[0]) + abs(pos[1] - origin[1]) > 1:
        return False
    if any(pos in getattr(floor, field, ()) for field in SERVICE_COLLECTIONS):
        return True
    return pos == origin and pos in (getattr(floor, "up", None), getattr(floor, "down", None))


def nearest_interaction(floor, pos, player, target=None):
    """Return a valid nearby target, prioritizing explicit target and facing.

    This query is read-only so the UI may use it for hit testing and hints.
    The game loop consumes ``player.interaction_target`` once on an E action.
    """
    origin = _coordinate(pos)
    if origin is None:
        return None
    target = _coordinate(target if target is not None else getattr(player, "interaction_target", None))
    if target is not None and _available(floor, target, origin):
        return target
    facing = _coordinate(getattr(player, "last_move", (0, 0)))
    if facing in CARDINALS:
        ahead = (origin[0] + facing[0], origin[1] + facing[1])
        if _available(floor, ahead, origin):
            return ahead
    if _available(floor, origin, origin):
        return origin
    for dx, dy in CARDINALS:
        candidate = (origin[0] + dx, origin[1] + dy)
        if _available(floor, candidate, origin):
            return candidate
    return None


def safe_actor_cell(floor, pos, occupied=()):
    """A room interior whose surrounding ring still provides a bypass route."""
    x, y = pos
    grid = floor.grid
    if not (1 <= y < len(grid) - 1 and 1 <= x < len(grid[y]) - 1):
        return False
    room = {(x + dx, y + dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1)}
    if any(grid[cy][cx] == "#" for cx, cy in room):
        return False
    blocked = set(occupied) | {pos}
    neighbors = {(x + dx, y + dy) for dx, dy in CARDINALS} - blocked
    if len(neighbors) < 2:
        return False
    available = room - blocked
    reached = {next(iter(neighbors))}
    pending = list(reached)
    while pending:
        cx, cy = pending.pop()
        for dx, dy in CARDINALS:
            nxt = (cx + dx, cy + dy)
            if nxt in available and nxt not in reached:
                reached.add(nxt)
                pending.append(nxt)
    return neighbors <= reached


def retire_asset_guide(floor):
    """Remove the obsolete icon guide, including a wandering saved Tessa."""
    if not getattr(floor,'is_village',False): return
    for pos,npc in list(floor.npcs.items()):
        if npc.get('role')=='icons' or npc.get('name')=='Tessa':
            del floor.npcs[pos]
            getattr(floor,'npc_home',{}).pop(pos,None)
            getattr(floor,'seen_npcs',set()).discard(pos)
            getattr(floor,'nonblocking_actors',set()).discard(pos)
    getattr(floor,'icon_guides',set()).clear()


def prepare_floor_actors(floor, player_pos=None, player=None):
    """Move service actors out of corridors without changing terrain or RNG."""
    retire_asset_guide(floor)
    signature = layout_signature(floor)
    if getattr(floor, "actor_layout_signature", None) == signature:
        return
    space_points(floor,player_pos,player)
    entries = [(field, pos) for field in ACTOR_COLLECTIONS for pos in sorted(getattr(floor, field, ()))]
    occupied = {pos for _, pos in entries}
    reserved = {getattr(floor, "start", None), getattr(floor, "up", None), getattr(floor, "down", None), player_pos}
    for field in ("treasures", "items", "altars", "locked_doors", "elites", "monsters", "room_events"):
        reserved.update(getattr(floor, field, ()))
    start = getattr(floor, "start", player_pos)
    reachable = {start}
    pending = [start]
    while pending:
        x, y = pending.pop()
        for dx, dy in CARDINALS:
            candidate = (x + dx, y + dy)
            cx, cy = candidate
            if (0 <= cy < len(floor.grid) and 0 <= cx < len(floor.grid[cy])
                    and floor.grid[cy][cx] != "#" and candidate not in reachable):
                reachable.add(candidate)
                pending.append(candidate)
    interiors = [(x, y) for y in range(1, len(floor.grid) - 1)
                 for x in range(1, len(floor.grid[y]) - 1)
                 if (x, y) in reachable and safe_actor_cell(floor, (x, y))]
    for field, old in entries:
        others = occupied - {old}
        points=interaction_points(floor)-{old}
        if old in reachable and safe_actor_cell(floor, old, others) and old not in reserved and separated(old,points):
            continue
        candidates = sorted(interiors, key=lambda pos: (abs(pos[0] - old[0]) + abs(pos[1] - old[1]), pos[1], pos[0]))
        new = next((pos for pos in candidates if pos not in occupied | reserved
                    and separated(pos,points)
                    and safe_actor_cell(floor, pos, others)
                    and all(safe_actor_cell(floor, other, (others | {pos}) - {other})
                            for other in others if max(abs(other[0] - pos[0]), abs(other[1] - pos[1])) <= 1)), None)
        if new is None:
            # Degenerate authored maps may have no room at all. Keep the service
            # available but make it passable rather than trapping the player.
            floor.nonblocking_actors = set(getattr(floor, "nonblocking_actors", ())) | {old}
            continue
        _move_point(floor,field,old,new,player)
        occupied.discard(old)
        occupied.add(new)
        getattr(floor, "nonblocking_actors", set()).discard(old)
    floor.actor_layout_signature = layout_signature(floor)


def tick_safe_npcs(floor, player_pos):
    """Retain native wandering probabilities, constrained to room interiors."""
    import random

    if random.random() > 0.45:
        return
    occupied = {pos for field in ACTOR_COLLECTIONS for pos in getattr(floor, field, ())}
    reserved = {player_pos, floor.down, floor.start}
    for pos, npc in list(floor.npcs.items()):
        if npc.get("role") == "lore" or random.random() > 0.35:
            continue
        home = floor.npc_home.get(pos, pos)
        others = occupied - {pos}
        choices = [(pos[0] + dx, pos[1] + dy) for dx, dy in CARDINALS]
        choices = [candidate for candidate in choices if candidate not in others | reserved
                   and separated(candidate,interaction_points(floor)-{pos})
                   and abs(candidate[0] - home[0]) + abs(candidate[1] - home[1]) <= 3
                   and safe_actor_cell(floor, candidate, others)
                   and all(safe_actor_cell(floor, other, (others | {candidate}) - {other})
                           for other in others if max(abs(other[0] - candidate[0]), abs(other[1] - candidate[1])) <= 1)]
        if choices:
            new = random.choice(choices)
            floor.npcs[new] = floor.npcs.pop(pos)
            floor.npc_home.pop(pos, None)
            floor.npc_home[new] = home
            occupied.discard(pos)
            occupied.add(new)
