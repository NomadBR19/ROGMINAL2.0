"""Progressive chest rewards and persistent gold in rooms behind keys."""
import random
import zlib


# Base percentages per offered item (common, rare, epic, legendary).
# Depth 0 is the first dungeon map; it shares the conservative floor-1 rates.
# Interpolate between milestones, then cap the infinite dungeon at the last row.
CHEST_RARITIES = ('Commun', 'Rare', 'Épique', 'Légendaire')
CHEST_PROGRESSION = (
    (1, (99, 1, 0, 0)),
    (5, (97, 3, 0, 0)),
    (6, (95, 4.8, .2, 0)),
    (10, (70, 29, 1, 0)),
    (11, (40, 57, 2.95, .05)),
    (20, (15, 75, 9.8, .2)),
    (30, (5, 64, 30, 1)),
    (50, (0, 40, 55, 5)),
    (100, (0, 15, 65, 20)),
)


def chest_rarity_weights(depth, kind):
    """Base rarity rolls before the boss chest's minimum reward guarantee."""
    d = max(1, depth)
    weights = CHEST_PROGRESSION[-1][1]
    for (start, low), (end, high) in zip(CHEST_PROGRESSION, CHEST_PROGRESSION[1:]):
        if d <= end:
            progress = (d-start)/(end-start)
            weights = tuple(a+(b-a)*progress for a, b in zip(low, high))
            break
    bonus = {'locked': 1.25, 'boss': 1.5}.get(kind, 1)
    return (weights[0], *(weight*bonus for weight in weights[1:]))


def boss_rarities(depth):
    """Keep every natural upgrade, promoting commons until two offers are rare+."""
    weights = chest_rarity_weights(depth, 'boss')
    rarities = [random.choices(CHEST_RARITIES, weights=weights, k=1)[0] for _ in range(4)]
    common = [i for i, rarity in enumerate(rarities) if rarity == 'Commun']
    missing = max(0, len(common)-2)
    for index in random.sample(common, missing):
        rarities[index] = 'Rare'
    return rarities


def altar_options(player, depth, roll):
    if not getattr(player,'streamlined',False):
        return [roll(),roll()]
    if not hasattr(player,'altar_offers'):
        player.altar_offers={}
    if depth not in player.altar_offers:
        player.altar_offers[depth]=[roll(),roll()]
    return player.altar_offers[depth]


def chest_choices(player, depth, kind):
    from . import rules, equipment, enchantments
    d=max(0,depth)
    weights=chest_rarity_weights(d,kind)
    count=4 if kind=='boss' else 3
    rarities = boss_rarities(d) if kind=='boss' else None
    choices=[]
    mage = kind == 'boss' and player.klass == 'Mage'
    if mage:
        # Keep the two rare+ guarantees on equipment, not on the extra scroll.
        rarities = [max(rarities[:2], key=CHEST_RARITIES.index),
                    max(rarities[2:], key=CHEST_RARITIES.index), rarities[2]]
        for i in (0, 1):
            if rarities[i] == 'Commun': rarities[i] = 'Rare'
        count = 3
    for index in range(count):
        rarity=rarities[index] if rarities is not None else random.choices(CHEST_RARITIES,weights=weights,k=1)[0]
        pool=[it for it in equipment.pool(player) if it.rarity==rarity]
        if mage:
            pool=[it for it in pool if rules.is_magic_item(it) == (index == 2)]
        fresh=[it for it in pool if it.name not in {x.name for x in choices}]
        item=equipment.choose(fresh or pool,player)
        # Ready-made reinforcement belongs to the later dungeon only.
        if kind=='boss' and d>=21 and rules._can_upgrade_item(item):
            item=rules.upgrade_item(item)
        item = enchantments.roll(item,player)
        if mage and index < 2 and rules.is_magic_item(item):
            # An arcane rune would turn this guaranteed non-magical offer magical.
            item = item._replace(special=enchantments.without_bonuses(item) or None)
        choices.append(item)
    if mage:
        from .mage_content import scroll
        choices.append(scroll(player, d, random.choices(CHEST_RARITIES, weights=weights, k=1)[0]))
    return choices


def reserve_exit(floor, occupied):
    if not getattr(floor,'graphical',False):
        return
    x,y=floor.down
    candidates=[(x-1,y),(x+1,y),(x,y-1),(x,y+1)]
    cell=next((p for p in candidates if floor.grid[p[1]][p[0]]!='#' and p not in occupied),None)
    if cell:
        floor.exit_sign_pos=cell
        occupied.add(cell)


def door_position_available(floor, pos):
    from .interactions import interaction_points, separated
    return separated(pos, interaction_points(floor))


def register_room(floor, rect, door, prize, kind):
    if not getattr(floor,'graphical',False):
        return
    if not hasattr(floor,'locked_rooms'):
        floor.locked_rooms=[]
    floor.locked_rooms.append({'rect':rect,'door':door,'chest':prize,'kind':kind})
    if kind=='normal':
        floor.treasure_types[prize]='locked'


def gold_event(depth, rng, room=None):
    sizes=('small','medium','large')
    weights=(60,30,10) if room is None else (15,55,30) if room=='normal' else (0,25,75)
    size=rng.choices(sizes,weights=weights,k=1)[0]
    i=sizes.index(size)
    base=(4,9,18)[i]+max(0,depth)*(1,2,3)[i]
    multiplier=1 if room is None else 1.5 if room=='normal' else 2.5
    amount=max(1,round(base*multiplier*rng.uniform(.85,1.15)))
    return {'kind':'purse','spent':False,'pile':size,'gold':amount}


def prepare_floor(floor):
    if getattr(floor,'is_village',False) or getattr(floor,'key_gold_prepared',False):
        return
    from .room_events import OCCUPANTS
    rng=random.Random(zlib.crc32((str(floor.depth)+str(floor.grid)).encode()))
    rooms=getattr(floor,'locked_rooms',[])
    # Old, still-locked rooms can be recovered from their isolated interior.
    if not hasattr(floor,'locked_rooms'):
        for door,kind in getattr(floor,'locked_doors',{}).items():
            for chest in getattr(floor,'treasures',()):
                x,y=chest
                cells={(x+dx,y+dy) for dx in (-1,0,1) for dy in (-1,0,1)}
                rim={(xx,yy) for yy in range(y-2,y+3) for xx in range(x-2,x+3)
                     if abs(xx-x)==2 or abs(yy-y)==2}
                if (door in rim and all(0<=yy<len(floor.grid) and 0<=xx<len(floor.grid[yy]) and floor.grid[yy][xx]!='#' for xx,yy in cells)
                        and all(0<=yy<len(floor.grid) and 0<=xx<len(floor.grid[yy]) and floor.grid[yy][xx]=='#' for xx,yy in rim)):
                    rooms.append({'rect':(x-1,y-1,3,3),'door':door,'chest':chest,'kind':kind})
                    if kind=='normal': floor.treasure_types[chest]='locked'
        floor.locked_rooms=rooms
    blocked={getattr(floor,k,None) for k in ('start','up','down','exit_sign_pos')}
    for key in OCCUPANTS:
        blocked.update(getattr(floor,key,()))
    for room in rooms:
        x,y,w,h=room['rect']
        cells=[(xx,yy) for yy in range(y,y+h) for xx in range(x,x+w)
               if floor.grid[yy][xx]!='#' and (xx,yy) not in blocked
               and (xx,yy) not in floor.room_events]
        rng.shuffle(cells)
        for cell in cells[:rng.randint(1,3)]:
            floor.room_events[cell]=gold_event(floor.depth,rng,room['kind'])
    # Existing purses retain their exact saved value and spent state.
    for event in floor.room_events.values():
        if event['kind']=='purse' and 'pile' not in event:
            base=max(1,4+max(0,floor.depth))
            event['pile']='small' if event['gold']<base*2 else 'medium' if event['gold']<base*4 else 'large'
    floor.key_gold_prepared=True
