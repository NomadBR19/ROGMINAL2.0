"""Structural guarantees of the new room/corridor campaign generator."""
from collections import deque
from types import SimpleNamespace
import random
import unittest
from rogminal.core import layout


class LayoutTests(unittest.TestCase):
    def test_varied_rooms_are_separated_and_every_corridor_is_reachable(self):
        previous=random.getstate()
        self.addCleanup(random.setstate,previous)
        for seed in range(100):
            random.seed(seed)
            floor=SimpleNamespace(depth=seed%20,grid=[['#']*72 for _ in range(36)])
            layout.carve(floor)
            self.assertIn(len(floor.room_rects),range(10,15))
            opened={(x,y) for y,row in enumerate(floor.grid) for x,value in enumerate(row) if value!='#'}
            visited={floor._first_room_center}
            queue=deque(visited)
            while queue:
                x,y=queue.popleft()
                for dx,dy in ((0,1),(1,0),(-1,0),(0,-1)):
                    neighbor=(x+dx,y+dy)
                    if neighbor in opened and neighbor not in visited:
                        visited.add(neighbor); queue.append(neighbor)
            self.assertEqual(visited,opened,f'Disconnected seed {seed}')
            self.assertIn(0, floor.room_bevels)
            self.assertTrue(any(floor.room_bevels))
            for (x,y,w,h), bevel in zip(floor.room_rects, floor.room_bevels):
                # The four door axes remain passable, even in rounded rooms.
                self.assertTrue(all((xx,y+h//2) in opened for xx in range(x,x+w)))
                self.assertTrue(all((x+w//2,yy) in opened for yy in range(y,y+h)))
                corners=((x,y),(x+w-1,y),(x,y+h-1),(x+w-1,y+h-1))
                self.assertTrue(all(((xx,yy) not in opened) == bool(bevel) for xx,yy in corners))
                if not bevel:
                    self.assertTrue(all((xx,yy) in opened for yy in range(y,y+h) for xx in range(x,x+w)))
                # Four exterior corners must remain walls, independent of seed.
                self.assertTrue(all(floor.grid[yy][xx]=='#' for xx,yy in ((x-1,y-1),(x+w,y-1),(x-1,y+h),(x+w,y+h))))
            self.assertTrue(all(floor.grid[y][x]=='#' for x,y in [(x,0) for x in range(72)]+[(x,35) for x in range(72)]+[(0,y) for y in range(36)]+[(71,y) for y in range(36)]))

    def test_movement_visibility_and_teleport_cover_the_enlarged_floor(self):
        from rogminal.core import rules as r
        from rogminal.core.engine import Engine
        from unittest.mock import patch
        engine=Engine(613); engine.start()
        self.addCleanup(lambda:engine._runner.close())
        floor=r.Floor(0,graphical=True)
        x,y,w,h=next(room for room in floor.room_rects if room[0]+2>48 and room[1]+2>20)
        pos=(x+2,y+2)
        self.assertGreater(pos[0],48)
        self.assertGreater(pos[1],20)
        floor.monsters.clear(); floor.items.clear()
        state=engine.state(); state.update(floors={0:floor},cur=0,pos=pos)
        engine.start(state)
        with patch.object(r.random,'random',return_value=1.0):
            engine.advance(('move',(1,(1,0))))
        self.assertEqual(engine.state()['pos'],(pos[0]+1,pos[1]))
        self.assertIn((pos[0]+1,pos[1]),floor.visible)
        floor.down=(x+2,y+2)
        destination=r._pick_teleport_destination(floor,(x,y))
        self.assertIn(destination,((x+1,y+2),(x+2,y+1)))
        self.assertIsNone(r._pick_teleport_destination(None,pos))

    def test_layout_is_reproducible_with_a_seed(self):
        previous=random.getstate()
        self.addCleanup(random.setstate,previous)
        plans=[]
        for _ in range(2):
            random.seed(710)
            floor=SimpleNamespace(depth=4,grid=[['#']*48 for _ in range(20)])
            layout.carve(floor)
            plans.append((floor.grid,floor.room_rects,floor.room_bevels,floor.corridor_cells))
        self.assertEqual(*plans)

    def test_stairs_are_random_room_interiors_far_from_entry(self):
        previous=random.getstate(); self.addCleanup(random.setstate,previous)
        for seed in range(30):
            random.seed(seed+1800)
            floor=SimpleNamespace(depth=seed,grid=[['#']*72 for _ in range(36)])
            layout.carve(floor)
            entry=floor._first_room_center
            distance={entry:0}; queue=deque([entry])
            while queue:
                x,y=queue.popleft()
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                    p=(x+dx,y+dy)
                    if 0<=p[0]<72 and 0<=p[1]<36 and floor.grid[p[1]][p[0]]!='#' and p not in distance:
                        distance[p]=distance[(x,y)]+1; queue.append(p)
            outcomes={layout.stair_position(floor,entry,{entry}) for _ in range(12)}
            self.assertGreater(len(outcomes),4)
            for p in outcomes:
                self.assertGreaterEqual(distance[p],24)
                self.assertGreaterEqual(abs(p[0]-entry[0])+abs(p[1]-entry[1]),16)
                self.assertTrue(any(x<p[0]<x+w-1 and y<p[1]<y+h-1 for x,y,w,h in floor.room_rects))


if __name__=='__main__': unittest.main()
