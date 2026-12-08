"""First-visit mana, casino economy, enchantments and useful wayfinding."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

from collections import deque
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import pygame
from rogminal.core import enchantments, exploration, rules, services
from rogminal.core.engine import Engine
from rogminal.core.save import save_game, load_game
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.signs import for_floor
from rogminal.graphics.world import WorldRenderer
from rogminal.ui.widgets import UI


class CampaignPolishTests(unittest.TestCase):
    def setUp(self):
        rng = random.getstate()
        self.addCleanup(random.setstate, rng)

    def test_one_horizontal_sign_per_floor_follows_an_actual_route(self):
        for seed in range(16):
            random.seed(seed)
            floor = rules.Floor(seed, graphical=True)
            state = random.getstate()
            signs = for_floor(floor)
            self.assertEqual(random.getstate(), state)
            self.assertEqual(len(signs), 1)
            sign = signs[0]
            distances = {floor.down: 0}
            queue = deque([floor.down])
            while queue:
                x, y = queue.popleft()
                for p in ((x-1,y), (x+1,y), (x,y-1), (x,y+1)):
                    if 0<=p[1]<len(floor.grid) and 0<=p[0]<len(floor.grid[0]) and floor.grid[p[1]][p[0]]!='#' and p not in distances:
                        distances[p] = distances[(x,y)]+1
                        queue.append(p)
            x, y = sign['pos']
            dx, dy = sign['direction']
            self.assertEqual(abs(dx)+abs(dy),1)
            self.assertEqual((x+dx,y+dy),floor.down)
            self.assertEqual(distances[(x+dx,y+dy)], distances[(x,y)]-1)
            self.assertNotIn((x,y), floor.room_events)
            renderer = WorldRenderer()
            renderer._build_terrain(floor)
            self.assertFalse({'rubble_small','carved_stone'} & {k for k,_,_ in renderer.decorations})
        village = rules.VillageFloor()
        sign, = for_floor(village)
        self.assertEqual(tuple(a+b for a,b in zip(sign['pos'],sign['direction'])), village.down)

    def test_real_stair_and_village_round_trips_do_not_refill_mana(self):
        engine = Engine(42)
        engine.start()
        self.addCleanup(lambda: engine._runner.close())
        rules.apply_player_class_choice(engine.player, 'mage')

        def travel(stair, choice):
            state = engine.state()
            floor = state['village'] if state['cur'] == -1 else state['floors'][state['cur']]
            state['pos'] = getattr(floor, stair)
            engine.start(state)
            engine.advance(('action','e'))
            self.assertIn(engine.request.kind, ('choose_stair_destination','choose_village_destination'))
            engine.advance(choice)
            self.assertEqual(engine.request.kind, 'explore')

        travel('down', '1')  # Village -> first visit to floor 0.
        p = engine.player
        p.spells_cast_this_floor = 2
        travel('down', '1')  # New floor 1.
        self.assertEqual(p.spells_cast_this_floor, 0)
        p.spells_cast_this_floor = 2
        p.teleport_spell_cd = 3
        travel('up', '1')  # Return to 0.
        self.assertEqual((p.spells_cast_this_floor, p.teleport_spell_cd), (2, 3))
        travel('down', '4')  # Return to village.
        travel('down', '1')  # Re-enter 0.
        travel('down', '1')  # Re-enter 1.
        self.assertEqual((p.spells_cast_this_floor, p.teleport_spell_cd), (2, 3))
        with tempfile.TemporaryDirectory(prefix='rogminal-mana-') as directory:
            path = Path(directory)/'save.json'
            save_game(path, engine.state())
            engine.start(load_game(path))
        p = engine.player
        self.assertEqual(p.spells_cast_this_floor, 2)
        travel('down', '1')  # New floor 2 still refills and ages cooldowns once.
        self.assertEqual((p.spells_cast_this_floor, p.teleport_spell_cd), (0, 2))
        self.assertEqual(p.visited_magic_floors, {-1,0,1,2})

    def test_migration_counts_explored_floors_but_not_unvisited_generated_maps(self):
        p = rules.Player('Mage', 'Mage')
        floors = [rules.Floor(d, graphical=True) for d in range(3)]
        floors[0].discovered = {floors[0].start}
        p.spells_cast_this_floor = 2
        exploration.prepare(p, floors, -1)
        exploration.enter(p, 0)
        self.assertEqual(p.spells_cast_this_floor, 2)
        exploration.enter(p, 2)
        self.assertEqual(p.spells_cast_this_floor, 0)
        self.assertNotIn(1, p.visited_magic_floors)

    def test_casino_price_gold_guard_and_prize_cannot_fund_a_recycling_loop(self):
        p = rules.Player('Test')
        p.streamlined = True
        p.gold = 19
        service = services.loot_casino(p, 30)
        self.addCleanup(service.close)
        self.assertEqual(next(service).context['cost'], 20)
        with patch('rogminal.core.casino.roll', return_value=rules.LEGENDARY_ITEMS[0]) as loot:
            service.send('1')
            loot.assert_not_called()
            self.assertEqual((p.gold, len(p.inventory)), (19,0))
            service.send('')
            p.gold = 20
            service.send('1')
        item = p.inventory[0]
        self.assertEqual(p.gold, 0)
        self.assertEqual(rules._sell_value(item), 10)
        self.assertEqual(rules._sell_value(rules.upgrade_item(item)), 10)
        self.assertFalse(services.recyclable(item))
        self.assertIsNone(rules._parse_recycle_selection('a', p.inventory)[0])
        self.assertIsNone(rules._parse_recycle_selection('1', p.inventory)[0])
        preview = rules._recycle_selection_preview(p, [0])
        self.assertFalse(preview['fragments'])
        self.assertFalse(rules._apply_recycling(p, preview)[0])
        self.assertEqual(p.inventory, [item])
        self.assertNotIn('_casino', rules.effect_str(item.special))
        self.assertNotIn('_casino', rules.LEGENDARY_ITEMS[0].special or {})

    def test_random_enchantments_cover_all_runes_without_mutating_templates(self):
        p = rules.Player('Test')
        p.streamlined = True
        rapier = next(i for i in rules.RARE_ITEMS if i.name == 'Rapière fine')
        before = repr(rapier)
        for name, effects in enchantments.RUNES:
            with patch.object(enchantments.random, 'random', return_value=0), patch.object(enchantments.random, 'choices', return_value=[effects]):
                item = enchantments.roll(rapier, p)
            self.assertEqual(enchantments.bonuses(item), effects)
            self.assertEqual(repr(rapier), before)
            p.inventory = [item, rapier]
            p.enchantments = []
            self.assertTrue(enchantments.extract(p, ('inventory',0))[0])
            self.assertFalse(enchantments.bonuses(p.inventory[0]))
            self.assertTrue(enchantments.apply(p, ('inventory',1),0)[0])
            p.equip(p.inventory[1])
            for key, value in effects.items():
                self.assertEqual(p.all_specials()[key], value)
            self.assertIn(name, [n for n,_ in enchantments.RUNES])

    def test_enchantment_roll_is_opt_in_and_does_not_overwrite_existing_effects(self):
        p = rules.Player('Reference')
        rng = random.getstate()
        self.assertIs(enchantments.roll(rules.RARE_ITEMS[0], p), rules.RARE_ITEMS[0])
        self.assertEqual(random.getstate(), rng)
        p.streamlined = True
        item = rules.RARE_ITEMS[0]._replace(special={'dodge': .04, 'cursed': True})
        self.assertIs(enchantments.roll(item, p), item)
        self.assertEqual(random.getstate(), rng)

    def test_blue_enchantment_border_animates_without_changing_the_item(self):
        ui = UI(AssetManager())
        surface = pygame.Surface((180, 60))
        item = rules.RARE_ITEMS[0]._replace(special={'fov_bonus': 1})
        before = repr(item)
        frames = []
        for elapsed in (0, .4):
            surface.fill((0,0,0)); ui.begin(surface)
            ui.elapsed = elapsed
            ui.enchantment_frame(item, (10,10,150,25))
            frames.append(pygame.image.tobytes(surface, 'RGB'))
        self.assertNotEqual(*frames)
        self.assertEqual(repr(item), before)
        surface.fill((0,0,0))
        ui.enchantment_frame(rules.RARE_ITEMS[0]._replace(special=None), (10,10,150,25))
        self.assertEqual(pygame.image.tobytes(surface, 'RGB'), bytes(180*60*3))


if __name__ == '__main__':
    unittest.main()
