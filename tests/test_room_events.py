"""Placed discoveries: generation, detection, movement, saves and rendering."""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from copy import deepcopy
from pathlib import Path
import random
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame
from rogminal.core import room_events, rules
from rogminal.core.engine import Engine
from rogminal.core.save import save_game, load_game
from rogminal.graphics.assets import AssetManager, PROPS
from rogminal.graphics.world import WorldRenderer


def trap(roll=.9):
    return {'kind': 'trap', 'spent': False, 'revealed': False, 'reveal_roll': roll}


class RoomEventTests(unittest.TestCase):
    def setUp(self):
        previous = random.getstate()
        self.addCleanup(random.setstate, previous)
        random.seed(420)

    def test_new_events_are_room_interiors_with_no_other_occupants(self):
        for seed in range(40):
            random.seed(seed)
            floor = rules.Floor(seed % 12, graphical=True)
            kinds = {entry['kind'] for entry in floor.room_events.values()}
            self.assertEqual(kinds, {'purse', 'trap', 'spring', 'mana_spring'})
            for x, y in floor.room_events:
                key_room=any(rx<=x<rx+w and ry<=y<ry+h for rx,ry,w,h in (room['rect'] for room in floor.locked_rooms))
                if key_room:
                    self.assertEqual(floor.room_events[(x,y)]['kind'],'purse')
                else:
                    self.assertTrue(any(rx < x < rx+w-1 and ry < y < ry+h-1 for rx, ry, w, h in floor.room_rects))
                    self.assertTrue(all(floor.grid[y+dy][x+dx] != '#' for dy in (-1,0,1) for dx in (-1,0,1)))
                self.assertNotIn((x, y), floor.corridor_cells)
                self.assertNotIn((x, y), (floor.start, floor.up, floor.down))
                for attr in room_events.OCCUPANTS:
                    self.assertNotIn((x, y), getattr(floor, attr, ()))

    def test_reveal_uses_fixed_roll_twenty_or_sixty_percent_without_rng(self):
        entries = {(i, 1): trap(roll) for i, roll in enumerate((.199, .2, .599, .6, .9))}
        floor = SimpleNamespace(room_events=entries, visible=set(entries))
        player = rules.Player('Test')
        with patch.object(random, 'random', side_effect=AssertionError('Reroll')):
            for _ in range(50):
                room_events.reveal(floor, player)
            self.assertEqual([e['revealed'] for e in entries.values()], [True, False, False, False, False])
            player.active_explore_spells['clairvoyance'] = 1
            floor.visible = {(0, 1), (1, 1)}
            room_events.reveal(floor, player)
            self.assertFalse(entries[(2, 1)]['revealed'])
            floor.visible = set(entries)
            room_events.reveal(floor, player)
            self.assertEqual([e['revealed'] for e in entries.values()], [True, True, True, False, False])
            player.active_explore_spells.clear()
            room_events.reveal(floor, player)
            self.assertTrue(entries[(2, 1)]['revealed'])

    def test_room_resources_and_traps_are_single_use_even_at_full_health(self):
        player = rules.Player('Test')
        floor = SimpleNamespace(depth=3, room_events={
            (1,1): trap(), (2,1): {'kind':'spring', 'spent':False},
            (3,1): {'kind':'purse', 'spent':False, 'gold':8},
            (4,1): {'kind':'spring', 'spent':False}})
        hp, gold = player.hp, player.gold
        self.assertTrue(room_events.step(floor, (1,1), player))
        self.assertEqual(player.hp, hp-5)
        self.assertFalse(room_events.step(floor, (1,1), player))
        self.assertEqual(player.hp, hp-5)
        self.assertTrue(room_events.step(floor, (2,1), player))
        self.assertEqual(player.hp, hp)
        self.assertTrue(room_events.step(floor, (4,1), player))
        player.hp -= 2
        self.assertFalse(room_events.step(floor, (4,1), player))
        self.assertEqual(player.hp, hp-2)
        self.assertTrue(room_events.step(floor, (3,1), player))
        self.assertFalse(room_events.step(floor, (3,1), player))
        self.assertEqual(player.gold, gold+8)
        self.assertFalse(room_events.step(floor, (8,8), player))

    def test_random_events_can_only_start_combat_never_award_room_resources(self):
        player = rules.Player('Test')
        player.hp -= 10
        hp, gold = player.hp, player.gold
        for roll in (0, .09, .1, .2, .29, .3, .49, .5, .9):
            with patch.object(rules.random, 'random', side_effect=(0, roll)):
                event = rules.maybe_trigger_event(player, 0)
                try:
                    if roll < .5:
                        with self.assertRaises(StopIteration) as result:
                            next(event)
                        self.assertIsNone(result.exception.value)
                    else:
                        self.assertEqual(next(event).kind, 'maybe_trigger_event')
                        with self.assertRaises(StopIteration) as result:
                            event.send('')
                        self.assertEqual(result.exception.value, 'fight')
                finally:
                    event.close()
            self.assertEqual((player.hp, player.gold), (hp, gold))

    def test_old_floor_migrates_once_preserving_grid_rng_and_player_cell(self):
        floor = rules.Floor(0)
        grid = deepcopy(floor.grid)
        other = deepcopy(floor)
        before = random.getstate()
        room_events.populate(floor, floor.start)
        room_events.populate(other, other.start)
        self.assertEqual(floor.room_events, other.room_events)
        self.assertEqual(floor.grid, grid)
        self.assertEqual(random.getstate(), before)
        self.assertNotIn(floor.start, floor.room_events)
        pos = next(iter(floor.room_events))
        floor.room_events[pos]['spent'] = True
        saved = deepcopy(floor.room_events)
        room_events.populate(floor)
        self.assertEqual(floor.room_events, saved)
        village = rules.VillageFloor()
        room_events.populate(village)
        self.assertFalse(hasattr(village, 'room_events'))

    def test_walking_triggers_events_and_saved_exhaustion_survives_reentry(self):
        engine = Engine(seed=643)
        engine.start()
        self.addCleanup(lambda: engine._runner.close())
        state = engine.state()
        floor = state['floors'][0]
        x, y = floor.start
        direction = next((dx,dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                         if floor.grid[y+dy][x+dx] != '#')
        destination = (x+direction[0], y+direction[1])
        for attr in room_events.OCCUPANTS:
            getattr(floor, attr, set()).clear()
        for kind in ('purse', 'spring', 'trap'):
            with self.subTest(kind=kind):
                floor.room_events = {destination: trap() if kind == 'trap' else
                                     {'kind':kind, 'spent':False, 'gold':7}}
                state.update(cur=0, pos=floor.start)
                state['player'].hp = state['player'].max_hp-10
                engine.start(state)
                before = (engine.player.hp, engine.player.gold)
                with patch.object(rules.random, 'random', return_value=1):
                    self.assertEqual(engine.advance(('move',(1,direction))).kind, 'explore')
                self.assertTrue(floor.room_events[destination]['spent'])
                self.assertEqual(engine.state()['pos'], destination)
                expected = {'purse':(before[0],before[1]+7), 'spring':(before[0]+5,before[1]),
                            'trap':(before[0]-2,before[1])}[kind]
                self.assertEqual((engine.player.hp,engine.player.gold), expected)
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory)/'save.json'
                    save_game(path, engine.state())
                    restored = load_game(path)
                engine.start(restored)
                restored_floor = engine.state()['floors'][0]
                self.assertTrue(restored_floor.room_events[destination]['spent'])
                self.assertFalse(room_events.step(restored_floor, destination, engine.player))
                self.assertEqual((engine.player.hp,engine.player.gold), expected)

    def test_clairvoyance_cast_reveals_nearby_trap_in_real_engine(self):
        engine = Engine(seed=310)
        engine.start()
        self.addCleanup(lambda: engine._runner.close())
        state = engine.state()
        floor = state['floors'][0]
        pos = floor.start
        floor.room_events = {pos: trap(.4)}
        state.update(cur=0, pos=pos)
        player = state['player']
        player.spellbook_unlocked = True
        player.spell_scrolls = ['clairvoyance']
        engine.start(state)
        self.assertFalse(floor.room_events[pos]['revealed'])
        engine.advance(('quick_spell',1))
        self.assertTrue(floor.room_events[pos]['revealed'])
        self.assertFalse(floor.room_events[pos]['spent'])


class RoomEventGraphicsTests(unittest.TestCase):
    def setUp(self):
        pygame.display.init()
        pygame.display.set_mode((160,160))
        self.addCleanup(pygame.quit)
        self.assets = AssetManager()
        self.renderer = WorldRenderer(self.assets)
        self.surface = pygame.Surface((160,160))
        self.floor = SimpleNamespace(grid=[['·']*10 for _ in range(10)], depth=0,
            visible={(x,y) for y in range(10) for x in range(10)},
            discovered={(x,y) for y in range(10) for x in range(10)},
            room_events={(2,2):trap(), (4,2):{'kind':'spring','spent':False},
                         (6,2):{'kind':'purse','spent':False,'gold':5}})
        self.player = rules.Player('Test')

    def draw(self, dt=1/60):
        self.renderer.draw(self.surface,self.floor,(1,1),self.player,self.surface.get_rect(),dt)

    def test_hidden_trap_has_neither_sprite_nor_tooltip_and_spent_assets_update(self):
        with patch.object(self.assets, 'sprite', wraps=self.assets.sprite) as sprite:
            self.draw()
            self.assertNotIn('trap', [c.args[0] for c in sprite.call_args_list])
        self.assertIsNone(self.renderer.hit((40,40)))
        self.assertEqual(self.renderer.hit((72,40))['event'], 'spring')
        self.assertEqual(self.renderer.hit((104,40))['event'], 'purse')
        room_events.step(self.floor,(2,2),self.player)
        room_events.step(self.floor,(4,2),self.player)
        room_events.step(self.floor,(6,2),self.player)
        with patch.object(self.assets,'sprite',wraps=self.assets.sprite) as sprite:
            self.draw()
        names=[c.args[0] for c in sprite.call_args_list]
        self.assertIn('trap_spent',names)
        self.assertIn('spring_spent',names)
        self.assertNotIn('purse',names)
        self.assertIn('épuisé',self.renderer.label((40,40)))
        self.assertIn('épuisée',self.renderer.label((72,40)))
        self.assertIsNone(self.renderer.hit((104,40)))

    def test_events_respect_fog_and_renderer_never_consumes_gameplay_rng(self):
        self.floor.room_events[(2,2)]['revealed'] = True
        self.floor.discovered = self.floor.visible = {(1,1)}
        before = deepcopy(self.floor.room_events)
        rng = random.getstate()
        for _ in range(20): self.draw()
        self.assertEqual(self.floor.room_events,before)
        self.assertEqual(random.getstate(),rng)
        self.assertTrue(all(self.renderer.hit((x*16+8,40)) is None for x in (2,4,6)))

    def test_native_event_cells_match_the_supplied_reference_and_purse_bounces(self):
        expected={'purse':(15,1),'spring':(21,3),'spring_spent':(21,4),'trap':(7,5),'trap_spent':(6,5)}
        for name,cell in expected.items():
            self.assertEqual(PROPS[name],cell)
            self.assertIs(self.assets.sprite(name,2),self.assets.sprite(name,2))
        self.draw(0)
        first = self.surface.subsurface((96,24,16,24)).copy()
        for _ in range(4): self.draw(.1)
        second = self.surface.subsurface((96,24,16,24))
        self.assertNotEqual(pygame.image.tobytes(first,'RGB'),pygame.image.tobytes(second,'RGB'))
        self.assertFalse(self.assets.missing)

    def test_new_decor_is_cached_deterministic_and_clear_of_events(self):
        previous = random.getstate()
        self.addCleanup(random.setstate, previous)
        random.seed(120)
        floor = rules.Floor(0,graphical=True)
        grid = deepcopy(floor.grid)
        self.renderer._build_terrain(floor)
        first = list(self.renderer.decorations)
        self.assertGreaterEqual(len({kind for kind,x,y in first}),7)
        self.assertTrue({'web','torch','cracked_slabs'} <= {kind for kind,x,y in first})
        self.assertFalse({(x,y) for kind,x,y in first} & floor.room_events.keys())
        cached = self.renderer._terrain
        self.renderer._build_terrain(floor)
        self.assertIs(self.renderer._terrain,cached)
        rng = random.getstate()
        self.renderer.reset()
        self.renderer._build_terrain(floor)
        self.assertEqual(self.renderer.decorations,first)
        self.assertEqual(floor.grid,grid)
        self.assertEqual(random.getstate(),rng)


if __name__ == '__main__':
    unittest.main()
