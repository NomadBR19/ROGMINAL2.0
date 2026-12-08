"""Regression coverage for the exploration-magic and magical-art todo items."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import random
import unittest
from unittest.mock import patch

import pygame

from rogminal.core import Engine, rules
from rogminal.core.interactions import ACTOR_COLLECTIONS
from rogminal.core.mage_content import additions
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.world import WorldRenderer


class TodoMagicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        if pygame.display.get_surface() is None:
            pygame.display.set_mode((160, 128))

    def setUp(self):
        self.player = rules.Player('Mage todo', 'Mage')
        self.player.streamlined = True
        self.floor = rules.Floor(0, graphical=True)
        self.pos = self.floor.start
        self.player.spells_cast_this_floor = 0

    def cast(self, sid, pos=None):
        self.player.spell_scrolls = [sid]
        return rules._cast_explore_spell(self.player, sid, self.floor, pos or self.pos)

    def test_starter_offer_is_overwhelmingly_common_and_never_legendary(self):
        counts = {'Commun': 0, 'Rare': 0, 'Épique': 0, 'Légendaire': 0}
        random.seed(6021)
        for _ in range(2000):
            for sid in rules._pick_spell_ids(0, set(), count=3, source='starter'):
                counts[rules._spell_by_id(sid).rarity] += 1
        total = sum(counts.values())
        self.assertGreater(counts['Commun'] / total, .94)
        self.assertLess(counts['Rare'] / total, .05)
        self.assertLess(counts['Épique'] / total, .01)
        self.assertEqual(counts['Légendaire'], 0)

    def test_invocation_of_dead_is_a_legendary_combat_spell(self):
        spell = rules._spell_by_id('call_of_dead')
        self.assertEqual((spell.name, spell.rarity, spell.kind),
                         ('Invocation des morts', 'Légendaire', 'combat'))

    def test_translocation_returns_near_next_stair_and_starts_cooldown(self):
        expected = rules._pick_teleport_destination(self.floor, self.pos)
        destination, casted = self.cast('teleport')
        self.assertTrue(casted)
        self.assertEqual(destination, expected)
        self.assertEqual(self.player.teleport_spell_cd,
                         rules._teleport_cooldown_duration(self.player))
        self.assertEqual(self.player.spells_cast_this_floor, 2)

        unchanged, casted = self.cast('teleport', destination)
        self.assertFalse(casted)
        self.assertEqual(unchanged, destination)
        self.assertEqual(self.player.spells_cast_this_floor, 2)

    def test_recall_marks_then_returns_to_its_own_rune(self):
        marked, casted = self.cast('recall')
        self.assertTrue(casted)
        self.assertEqual(marked, self.pos)
        self.assertEqual(self.floor.recall_rune, self.pos)
        destination = next(cell for cell in self.floor.discovered | {self.floor.down, self.floor.start}
                           if cell != self.pos and self.floor.grid[cell[1]][cell[0]] != rules.WALL)
        recalled, casted = self.cast('recall', destination)
        self.assertTrue(casted)
        self.assertEqual(recalled, self.pos)
        self.assertEqual(self.player.spells_cast_this_floor, 2)

    def test_room_runes_heal_and_grant_power_only_inside_their_room(self):
        base_power = rules._spell_pouv(self.player)
        self.player.hp -= 5
        _, casted = self.cast('rune_vitality')
        self.assertTrue(casted)
        vitality = self.floor.magic_runes['rune_vitality']
        step = next(cell for cell in vitality['cells'] if cell != self.pos)
        before = self.player.hp
        self.assertGreater(rules._step_room_runes(self.player, self.floor, step), 0)
        self.assertGreater(self.player.hp, before)

        # Give this independent spell enough mana, then verify its room scope.
        self.player.spells_cast_this_floor = 0
        _, casted = self.cast('rune_power')
        self.assertTrue(casted)
        self.assertGreater(rules._spell_pouv(self.player), base_power)
        outside = next(cell for cell in self.floor.corridor_cells
                       if cell not in self.floor.magic_runes['rune_power']['cells'])
        rules._sync_room_rune_effects(self.player, self.floor, outside)
        self.assertEqual(rules._spell_pouv(self.player), base_power)
        self.player.reset_floor_magic()
        self.assertEqual(self.player.room_rune_cooldowns['rune_power'], 1)
        self.player.reset_floor_magic()
        self.assertNotIn('rune_power', self.player.room_rune_cooldowns)

    def test_vision_and_darkness_change_floor_rules(self):
        _, casted = self.cast('vision_kings')
        self.assertTrue(casted)
        self.assertTrue(self.floor.reveal_monsters)

        other = rules.Player('Mage sombre', 'Mage')
        other.spells_cast_this_floor = 0
        _, casted = rules._cast_explore_spell(other, 'darkness', self.floor, self.pos)
        self.assertTrue(casted)
        rules.render_map(self.floor, self.pos, other)
        self.assertTrue(self.floor.darkness)
        self.assertTrue(all(abs(x-self.pos[0]) + abs(y-self.pos[1]) <= 5
                            for x, y in self.floor.visible))

        with patch.object(rules.random, 'random', side_effect=[.04, .6]):
            self.assertEqual(next(rules.maybe_trigger_event(other, 0, 1.0)).kind, 'maybe_trigger_event')
        with patch.object(rules.random, 'random', return_value=.04):
            self.assertEqual(list(rules.maybe_trigger_event(other, 0, .35)), [])

    def test_magical_items_keep_native_art_under_blue_alpha_veil(self):
        assets = AssetManager()
        item = additions()[0]
        native = assets.base_item(item, 2)
        veiled = assets.item(item, 2, phase=0)
        self.assertNotEqual(pygame.image.tobytes(native, 'RGBA'), pygame.image.tobytes(veiled, 'RGBA'))
        self.assertEqual(pygame.image.tobytes(native, 'RGBA')[3::4],
                         pygame.image.tobytes(veiled, 'RGBA')[3::4])
        # base_item is now the unmodified atlas crop, not a palette replacement.
        source = assets._atlas('wizard').subsurface((3*16, 6*16, 16, 16))
        self.assertEqual(pygame.image.tobytes(native, 'RGBA'), pygame.image.tobytes(source, 'RGBA'))

    def test_vision_draws_exact_enemy_only_on_discovered_tiles(self):
        floor = rules.Floor(0, graphical=True)
        marker = (2, 2)
        floor.visible = set()
        floor.discovered = {marker}
        floor.monsters = {marker}
        floor.elites = set()
        floor.monster_kinds = {marker: 'skeleton'}
        floor.reveal_monsters = True
        renderer = WorldRenderer(AssetManager(), 16)
        surface = pygame.Surface((640, 360))
        renderer._hit_regions = []
        with patch.object(renderer, '_actor', wraps=renderer._actor) as actor:
            renderer._draw_revealed_monsters(surface, floor, surface.get_rect(), (0, 0))
        self.assertTrue(any(call.args[0] == 'skeleton' for call in actor.call_args_list))
        self.assertEqual(renderer._hit_regions[0][1]['label'], 'Squelette')

        floor.discovered.clear()
        renderer._hit_regions = []
        with patch.object(renderer, '_actor', wraps=renderer._actor) as actor:
            renderer._draw_revealed_monsters(surface, floor, surface.get_rect(), (0, 0))
        actor.assert_not_called()
        self.assertEqual(renderer._hit_regions, [])

    def test_revealed_encounter_tile_forces_the_assigned_monster_fight(self):
        def no_event(player, depth):
            if False:
                yield
            return None

        engine = Engine(734)
        engine.start()
        self.addCleanup(lambda: engine._runner.close())
        state = engine.state()
        floor = state['floors'][0]
        for name in ACTOR_COLLECTIONS:
            setattr(floor, name, {} if name == 'npcs' else set())
        start, marker = (10, 10), (11, 10)
        floor.grid[start[1]][start[0]] = rules.FLOOR
        floor.grid[marker[1]][marker[0]] = rules.FLOOR
        floor.monsters = {marker}
        floor.elites = set()
        floor.monster_kinds = {marker: 'skeleton'}
        floor.reveal_monsters = True
        floor.items = set()
        floor.treasures = set()
        floor.altars = set()
        floor.locked_doors = {}
        state.update(cur=0, pos=start)
        engine.start(state)

        with patch.object(rules, 'maybe_trigger_event', no_event):
            request = engine.advance(('move', (1, (1, 0))))
        self.assertEqual(request.kind, 'fight')
        self.assertEqual(request.context['combat_state']['monster_id'], 'skeleton')
        self.assertEqual(request.context['mdef']['name'], 'Squelette')

    def test_vision_disables_every_unmarked_random_encounter(self):
        engine = Engine(735)
        engine.start()
        self.addCleanup(lambda: engine._runner and engine._runner.close())
        state = engine.state()
        floor = state['floors'][0]
        for name in ACTOR_COLLECTIONS:
            setattr(floor, name, {} if name == 'npcs' else set())
        start = floor.start
        dx, dy = next((dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if floor.grid[start[1] + dy][start[0] + dx] == rules.FLOOR)
        floor.reveal_monsters = True
        floor.room_events = {}
        floor.lava_cells = set()
        state.update(cur=0, pos=start)
        engine.start(state)
        floor.room_events = {}
        with patch.object(rules, 'maybe_trigger_event',
                          side_effect=AssertionError('unmarked encounter under Vision')):
            request = engine.advance(('move', (1, (dx, dy))))
        self.assertEqual(request.kind, 'explore')
        self.assertFalse(engine.presentation.combat)

    def test_hidden_marker_is_shown_before_vision_allows_its_combat(self):
        engine = Engine(736)
        engine.start()
        self.addCleanup(lambda: engine._runner and engine._runner.close())
        state = engine.state()
        floor = state['floors'][0]
        for name in ACTOR_COLLECTIONS:
            setattr(floor, name, {} if name == 'npcs' else set())
        start, marker = (10, 10), (11, 10)
        floor.grid[start[1]][start[0]] = rules.FLOOR
        floor.grid[marker[1]][marker[0]] = rules.FLOOR
        floor.monsters = {marker}
        floor.monster_kinds = {marker: 'skeleton'}
        floor.reveal_monsters = True
        floor.room_events = {}
        floor.lava_cells = set()
        state.update(cur=0, pos=start)
        engine.start(state)
        floor.discovered.discard(marker)
        floor.visible.discard(marker)
        floor.room_events = {}

        request = engine.advance(('move', (1, (1, 0))))
        self.assertEqual(request.kind, 'explore')
        self.assertEqual(engine.state()['pos'], start)
        self.assertIn(marker, floor.discovered)
        self.assertFalse(engine.presentation.combat)

        request = engine.advance(('move', (1, (1, 0))))
        self.assertEqual(request.kind, 'fight')
        self.assertEqual(request.context['combat_state']['monster_id'], 'skeleton')


if __name__ == '__main__':
    unittest.main()
