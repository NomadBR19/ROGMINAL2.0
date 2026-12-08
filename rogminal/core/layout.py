"""Irregular partitioned rooms, corridors outside their walls, and distant stairs."""
from collections import deque
import random
from .biomes import profile


def _partitions(width,height,count):
    leaves=[(0,0,width,height)]
    while len(leaves)<count:
        eligible=[r for r in leaves if r[2]>=24 or r[3]>=18]
        if not eligible: break
        room=max(eligible,key=lambda r:r[2]*r[3]*random.uniform(.7,1.3))
        x,y,w,h=room
        vertical=w>=24 and (h<18 or random.random()<w/(w+h))
        if vertical:
            cut=random.randint(12,w-12)
            children=[(x,y,cut,h),(x+cut,y,w-cut,h)]
        else:
            cut=random.randint(9,h-9)
            children=[(x,y,w,cut),(x,y+cut,w,h-cut)]
        leaves.remove(room); leaves.extend(children)
    return leaves


def _doors(room,width,height):
    x,y,w,h=room
    candidates=[(x-1,y+h//2),(x+w,y+h//2),(x+w//2,y-1),(x+w//2,y+h)]
    return [p for p in candidates if 1<p[0]<width-2 and 1<p[1]<height-2]


def _route(a,b,rooms,blocked,width,height):
    starts=_doors(rooms[a],width,height)
    targets=set(_doors(rooms[b],width,height))
    forbidden=blocked-set(starts)-targets
    random.shuffle(starts)
    queue=deque(starts); parents={p:None for p in starts}
    directions=[(1,0),(-1,0),(0,1),(0,-1)]; random.shuffle(directions)
    while queue:
        p=queue.popleft()
        if p in targets:
            route=[]
            while p is not None:
                route.append(p); p=parents[p]
            return route
        for dx,dy in directions:
            q=(p[0]+dx,p[1]+dy)
            if 0<q[0]<width-1 and 0<q[1]<height-1 and q not in forbidden and q not in parents:
                parents[q]=p; queue.append(q)
    raise RuntimeError('Room corridor could not be connected')


def room_cells(room, bevel=0):
    """Pixel-rounded corners leave the four central door axes unobstructed."""
    x, y, w, h = room
    for row in range(h):
        inset = max(0, bevel - min(row, h - 1 - row))
        for col in range(inset, w - inset):
            yield x + col, y + row


def carve(floor):
    height,width=len(floor.grid),len(floor.grid[0])
    target=random.randint(10,14) if width>=64 else 6
    rooms=[]
    bevels=[]
    for left,top,pw,ph in _partitions(width,height,target):
        w=random.randint(6,min(15,pw-4)); h=random.randint(4,min(10,ph-4))
        x=random.randint(left+2,left+pw-w-2); y=random.randint(top+2,top+ph-h-2)
        rooms.append((x,y,w,h))
        bevel = 0 if len(rooms) % 3 == 1 else min(1 + len(rooms) % 2, (w - 2) // 2, (h - 2) // 2)
        bevels.append(bevel)
        for xx, yy in room_cells(rooms[-1], bevel):
            floor.grid[yy][xx]='·'
    centers=[(x+w//2,y+h//2) for x,y,w,h in rooms]
    blocked={(xx,yy) for x,y,w,h in rooms for yy in range(y-1,y+h+1) for xx in range(x-1,x+w+1)}
    distances={(a,b):abs(centers[a][0]-centers[b][0])+abs(centers[a][1]-centers[b][1])+random.uniform(0,12)
               for a in range(len(rooms)) for b in range(a+1,len(rooms))}
    connected={random.randrange(len(rooms))}; edges=[]
    while len(connected)<len(rooms):
        edge=min((e for e in distances if (e[0] in connected)!=(e[1] in connected)),key=distances.get)
        edges.append(edge); connected.update(edge)
    extras=sorted((e for e in distances if e not in edges),key=distances.get)[:6]
    edges.extend(random.sample(extras,min(len(extras),random.randint(1,3))))
    corridors=set(); portals=[]
    for a,b in edges:
        route=_route(a,b,rooms,blocked,width,height)
        portals.extend((route[0],route[-1]))
        for x,y in route: floor.grid[y][x]='·'; corridors.add((x,y))
    floor.room_rects=rooms
    floor.room_bevels=bevels
    floor.biome=profile(floor)['id']
    floor.room_themes={index:profile(floor)['tiles'] for index in range(len(rooms))}
    floor.corridor_cells=corridors
    floor.room_portals=portals
    floor._first_room_center=random.choice(centers)


def stair_position(floor,entry,occupied):
    """Choose a random interior at least 24 steps and 16 cells from entry."""
    queue=deque([entry]); distance={entry:0}
    while queue:
        x,y=queue.popleft()
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            p=(x+dx,y+dy)
            if 0<=p[1]<len(floor.grid) and 0<=p[0]<len(floor.grid[0]) and floor.grid[p[1]][p[0]]!='#' and p not in distance:
                distance[p]=distance[(x,y)]+1; queue.append(p)
    interiors={(xx,yy) for x,y,w,h in floor.room_rects for yy in range(y+1,y+h-1) for xx in range(x+1,x+w-1)}
    candidates=sorted(p for p in interiors if p not in occupied and distance.get(p,0)>=24
                      and abs(p[0]-entry[0])+abs(p[1]-entry[1])>=16)
    if not candidates:
        candidates=[max((p for p in distance if p not in occupied),key=distance.get)]
    return random.choice(candidates)
