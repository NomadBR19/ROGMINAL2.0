"""Campaign progression, catalogue starter and nonblocking confirmations."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import pygame

from rogminal.app import App
from rogminal.core import magic, rules
from rogminal.core.protocol import Request
from rogminal.core.save import load_game
from rogminal.debug import appearance, catalogue, grant_catalogue
from rogminal.ui.notifications import is_notification


class CatalogueProgressionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='rogminal-catalogue-')
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        environment = patch.dict(os.environ, {'ROGMINAL_DATA_DIR': temporary.name})
        environment.start()
        self.addCleanup(environment.stop)
        self.app = App(seed=42, debug_all=True)
        self.app.start(klass='mage',choose_starter=False)
        self.addCleanup(self.close)

    def close(self):
        self.app.engine._runner.close()
        pygame.quit()

    def service(self, generator):
        engine = self.app.engine
        engine._runner.close()
        engine._runner = generator
        engine.request = None
        engine.presentation.clear()
        engine.advance()

    def test_xp_boundaries_and_chained_levels_use_increasing_costs(self):
        player = self.app.engine.player
        self.assertEqual(rules.level_xp_threshold(player), 60)
        self.assertEqual(player.gain_xp(59), 0)
        self.assertEqual(player.gain_xp(1), 1)
        self.assertEqual((player.level, player.xp), (2, 0))
        self.assertEqual(rules.level_xp_threshold(player), 76)
        self.assertEqual(player.gain_xp(76 + 94 + 5), 2)
        self.assertEqual((player.level, player.xp), (4, 5))
        self.assertIn('5/114', player.stats_summary())
        # Splitting the same reward must not change progression or stats.
        other = rules.Player('Test', 'Mage')
        other.streamlined = True
        other.gain_xp(60 + 76 + 94 + 5)
        for key in ('level', 'xp', 'max_hp', 'atk', 'defense'):
            self.assertEqual(getattr(other, key), getattr(player, key))

    def test_late_rewards_no_longer_give_a_level_per_fight(self):
        player = self.app.engine.player
        player.level = 20
        self.assertEqual(rules.level_xp_threshold(player), 706)
        self.assertEqual(player.gain_xp(109), 0)
        reference = rules.Player('Reference')
        self.assertEqual(reference.gain_xp(40), 1)

    def test_every_catalogue_appearance_once_and_all_spells_known(self):
        player, assets = self.app.engine.player, self.app.assets
        before = [repr(item) for item in catalogue()]
        rng = random.getstate()
        count = grant_catalogue(player, assets)
        bag = [*player.inventory, *(s['item'] for s in player.consumables)]
        expected = {appearance(item, assets) for item in catalogue()}
        self.assertEqual({appearance(item, assets) for item in bag}, expected)
        self.assertEqual(len(bag), len(expected))
        self.assertEqual(count, len(expected))
        self.assertTrue(all(s['qty'] == 1 for s in player.consumables))
        spells = {s.sid for s in rules.available_spells()} | {r['sid'] for r in magic.recipes()}
        self.assertEqual(set(player.spell_scrolls), spells)
        self.assertEqual(len(player.spell_scrolls), 41)
        self.assertTrue(all(rules._spell_by_id(sid) for sid in spells))
        self.assertEqual(random.getstate(), rng)
        enchanted = next(item for item in player.inventory if item.special)
        enchanted.special['test_only'] = 12
        self.assertEqual([repr(item) for item in catalogue()], before)

    def test_debug_save_is_isolated_and_catalogue_survives_loading(self):
        normal = self.directory / 'save.json'
        normal.write_text('existing campaign', encoding='utf-8')
        grant_catalogue(self.app.engine.player, self.app.assets)
        player = self.app.engine.player
        player.gain_xp(65)
        self.assertTrue(self.app.save())
        self.assertEqual(self.app.save_path, self.directory / 'debug-all' / 'save.json')
        self.assertEqual(normal.read_text(encoding='utf-8'), 'existing campaign')
        state = load_game(self.app.save_path)
        self.assertEqual(state['player'].spell_scrolls, player.spell_scrolls)
        self.assertEqual(state['player'].custom_spells, player.custom_spells)
        self.assertEqual(len(state['player'].inventory), len(player.inventory))
        self.assertEqual((state['player'].level, state['player'].xp), (2, 5))
        self.assertEqual(rules.level_xp_threshold(state['player']), 76)
        self.app.start(state)
        self.app.draw(1 / 60)

    def test_healing_returns_to_exploration_and_charges_once(self):
        app = self.app
        player = app.engine.player
        state = app.engine.state()
        player.hp = 1
        gold = player.gold
        def visit():
            yield from rules.open_village_healer(player, 'Soigneuse')
            yield Request('explore', state, mode='explore')
        self.service(visit())
        app.advance('1')
        self.assertEqual(app.engine.request.kind, 'explore')
        self.assertEqual(player.hp, player.max_hp)
        self.assertEqual(player.gold, gold - 10)
        self.assertIn('soigné', app.notice)
        self.assertEqual(len([line for line in app.engine.presentation.logs if 'soigné' in line]), 1)

    def test_insufficient_gold_still_shows_error(self):
        player = self.app.engine.player
        player.gold = 0
        player.hp = 1
        self.service(rules.open_village_healer(player, 'Soigneuse'))
        self.app.advance('1')
        self.assertEqual(self.app.engine.request.site, 5843)
        self.assertEqual(player.hp, 1)

    def test_notification_chain_stops_at_first_real_choice(self):
        player = self.app.engine.player
        def event():
            yield Request('explore', {'player': player}, mode='explore')
            rules.draw_box('Trouvaille', ['Un objet ramassé.'])
            yield Request('game_loop', {'player': player}, mode='ack', site=6380)
            rules.draw_box('Événement', ['Un combat approche.'])
            yield Request('maybe_trigger_event', {'player': player}, mode='ack', site=3)
            yield Request('fight', {'player': player}, mode='choice')
            self.fail('A combat action was submitted automatically')
        self.service(event())
        self.app.advance(('move', (1, 0)))
        self.assertEqual(self.app.engine.request.kind, 'fight')
        self.assertEqual(self.app.engine.request.mode, 'choice')
        self.assertIn('Un objet ramassé.', self.app.engine.presentation.logs)
        self.assertEqual(self.app.notice, 'Un combat approche.')
        for kind, site in [('fight', 4640), ('journal', 4746), ('open_lore_mentor', 5887),
                           ('open_village_tutorial', 5799)]:
            self.assertFalse(is_notification(Request(kind, mode='ack', site=site)))

    def test_chest_animation_changes_pixels_without_changing_choices(self):
        app = self.app
        self.service(rules.open_treasure_choice(app.engine.player, 5, chest_type='boss'))
        request = app.engine.request
        original = repr(request.context['choices'])
        frames = []
        buttons = []
        for elapsed in (0, .3):
            app.canvas.fill((0, 0, 0))
            app.ui.begin(app.canvas, (-1, -1))
            app.ui.elapsed = elapsed
            app.battle.treasure(app.ui, request)
            frames.append(pygame.image.tobytes(app.canvas.subsurface((27, 108, 33, 38)), 'RGB'))
            buttons.append([b.value for b in app.ui.buttons])
        self.assertNotEqual(*frames)
        self.assertEqual(*buttons)
        self.assertEqual(repr(request.context['choices']), original)

    def test_altar_uses_designated_tile_and_differs_from_purse(self):
        assets = self.app.assets
        altar = pygame.image.tobytes(assets.sprite('altar'), 'RGBA')
        target = pygame.image.tobytes(assets._crop('tiles', (48, 64, 8, 8)), 'RGBA')
        self.assertEqual(altar, target)
        self.assertNotEqual(altar, pygame.image.tobytes(assets.sprite('purse'), 'RGBA'))


if __name__ == '__main__':
    unittest.main()
