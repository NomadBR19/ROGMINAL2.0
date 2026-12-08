"""Deterministic lava geometry and persistent blood decals; no frame-based damage."""
from .biomes import profile
from .protocol import presentation
from .room_events import OCCUPANTS


def lava_layout(floor):
    if hasattr(floor, 'lava_patches'):
        return floor.lava_patches
    if getattr(floor, 'is_village', False) or profile(floor)['patch'] != 'lava':
        return []
    grid = floor.grid
    reserved = {getattr(floor, key, None) for key in ('start', 'up', 'down', 'exit_sign_pos')}
    for key in (*OCCUPANTS, 'room_events'):
        reserved.update(getattr(floor, key, ()))
    candidates = []
    for y in range(2, len(grid)-3):
        for x in range(2, len(grid[y])-3):
            cells = {(xx, yy) for yy in range(y,y+3) for xx in range(x,x+3)}
            if not cells & reserved and all(grid[yy][xx]!='#' for xx,yy in cells):
                rank=((x*73856093)^(y*19349663)^((floor.depth+4)*83492791))&0xffffffff
                candidates.append((rank,x,y,cells))
    used=set(); patches=[]
    for _,x,y,cells in sorted(candidates):
        if not cells & used:
            patches.append((x,y)); used.update(cells)
            if len(patches)==3:
                break
    return patches


def prepare(floor):
    if not hasattr(floor, 'lava_patches'):
        floor.lava_patches=lava_layout(floor)
    if not hasattr(floor, 'lava_cells'):
        floor.lava_cells={(x+dx,y+dy) for x,y in floor.lava_patches for dx in range(3) for dy in range(3)}


def splatter(floor, pos):
    if not hasattr(floor, 'grid'):
        return
    prepare(floor)
    blood=getattr(floor,'blood',{})
    protected=set(floor.lava_cells)
    for key in (*OCCUPANTS, 'room_events'):
        protected.update(getattr(floor,key,()))
    protected.update(getattr(floor,key,None) for key in ('start','up','down'))
    x,y=pos
    for p in ((x-1,y),(x,y+1),(x+1,y),(x,y-1)):
        xx,yy=p
        if (0<=yy<len(floor.grid) and 0<=xx<len(floor.grid[yy]) and floor.grid[yy][xx]!='#'
                and p not in protected and p not in blood):
            # Remember the impact cell so the renderer can avoid visual-only
            # decorations while keeping every mark adjacent to this impact.
            blood[p]=tuple(pos)
            break
    while len(blood)>64:
        del blood[next(iter(blood))]
    floor.blood=blood


def step(floor, pos, player):
    prepare(floor)
    if pos in floor.lava_cells and player.is_alive():
        player.take_damage(1)
        presentation.log('Lave : −1 PV.')
        splatter(floor,pos)
    if 0<player.hp<=player.max_hp/4:
        player.bleeding_steps=getattr(player,'bleeding_steps',0)+1
        if player.bleeding_steps%3==0:
            splatter(floor,pos)
    else:
        player.bleeding_steps=0
