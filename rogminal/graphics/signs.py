"""One upright sign directly beside every descending stair."""


def for_floor(floor):
    target = getattr(floor, 'down', None)
    if target is None:
        return []
    grid = floor.grid
    reserved = {getattr(floor, key, None) for key in ('start', 'up', 'down')}
    for key in ('shops', 'npcs', 'sages', 'enchanters', 'treasures', 'altars', 'casinos',
                'class_trainers', 'tutorials', 'items', 'locked_doors', 'elites', 'room_events'):
        reserved.update(getattr(floor, key, ()))
    x,y=target
    candidates=[p for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1))
                if 0<=p[1]<len(grid) and 0<=p[0]<len(grid[p[1]]) and p not in reserved]
    if not candidates:
        return []
    stored=getattr(floor,'exit_sign_pos',None)
    p=stored if stored in candidates else min(candidates,key=lambda q:grid[q[1]][q[0]]=='#')
    dx,dy=x-p[0],y-p[1]
    sprite='sign_right' if dx>0 else 'sign_left' if dx<0 else 'sign_down' if dy>0 else 'sign_up'
    return [{'pos':p,'sprite':sprite,'direction':(dx,dy),
             'distance':1,'kind':'signs',
             'label':'Donjon : commencez ici' if getattr(floor,'is_village',False) else 'Sortie : escalier suivant'}]
