"""Drive the real SDL UI and rule generators with keyboard/mouse decisions."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

import unittest
import pygame

from rogminal.app import App
from rogminal.core import rules as r
from rogminal.core.protocol import Presentation, Request
from rogminal.ui.dialogs import dialog_content


class UIFlowTests(unittest.TestCase):
    def setUp(self):
        self.app = App(seed=71)
        self.app.start()
        self.render()

    def tearDown(self):
        if self.app.engine and self.app.engine._runner:
            self.app.engine._runner.close()
        pygame.quit()

    def render(self):
        self.app.draw(1 / 60)

    def key(self, key, redraw=True):
        self.app.event(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=''))
        self.app.event(pygame.event.Event(pygame.KEYUP, key=key))
        if redraw:
            self.render()

    def choose(self, value, mouse=True):
        self.render()
        button = next(b for b in self.app.ui.buttons if b.value == value and b.enabled)
        if mouse:
            x, y = button.rect.center
            self.app.ui.mouse = (x, y)
            destination = self.app.destination
            scale = destination.width // 640
            self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                             pos=(destination.x + x * scale, destination.y + y * scale)))
        else:
            # Navigate through the actual widget focus loop; no direct dispatch.
            target = self.app.ui.buttons.index(button)
            for _ in range(len(self.app.ui.buttons)):
                if self.app.ui.focus % len(self.app.ui.buttons) == target:
                    break
                self.key(pygame.K_TAB, redraw=False)
            self.key(pygame.K_RETURN, redraw=False)
        self.render()

    def service(self, generator):
        engine = self.app.engine
        engine._runner.close()
        engine._runner = generator
        engine.request = None
        engine.done = False
        engine.presentation.combat = None
        engine.presentation.clear()
        engine.advance()
        self.render()

    def assert_modal(self):
        self.assertTrue(self.app.ui.buttons)
        self.assertFalse(any(isinstance(b.value, tuple) and b.value[0] == '@action'
                             for b in self.app.ui.buttons), 'Hidden HUD commands survived a modal')

    def test_keyboard_inventory_equipment_and_exit(self):
        player = self.app.engine.player
        item = r.Item('Épée de vérification', 'weapon', 0, 9, 0, 0.02, 'Rare', 'Une lame.', None)
        player.inventory = [item]
        self.key(pygame.K_i)
        self.assertEqual(self.app.engine.request.kind, 'open_inventory')
        self.assert_modal()
        self.choose('e1')
        self.assertEqual(player.equipment['weapon'], item)
        self.choose('q')
        self.assertEqual(self.app.engine.request.kind, 'explore')

    def test_mouse_consumable_stack_and_discard_confirmation(self):
        player = self.app.engine.player
        potion = r.Consumable('Potion test', 'heal', 5, 'Commun', 'Restaure 5 PV.')
        player.consumables = []
        r._add_consumable(player, potion, qty=2)
        player.hp = max(1, player.max_hp - 15)
        item = r.Item('À jeter', 'weapon', 0, 1, 0, 0, 'Commun', '', None)
        player.inventory = [item]
        self.key(pygame.K_i)
        self.choose(('@tab', 1), mouse=True)
        before = player.hp
        self.choose('uc1', mouse=True)
        self.assertGreater(player.hp, before)
        self.assertEqual(r._consumable_total_count(player), 1)
        self.choose(('@tab', 0), mouse=True)
        self.choose(('@confirm_action', 'Jeter À jeter ?', 'd1'), mouse=True)
        self.assertEqual(len(self.app.ui.buttons), 2)
        self.assert_modal()
        self.key(pygame.K_ESCAPE)
        self.assertIn(item, player.inventory)
        self.choose(('@confirm_action', 'Jeter À jeter ?', 'd1'), mouse=True)
        self.choose(('@execute_confirm', 'd1'), mouse=True)
        self.assertNotIn(item, player.inventory)

    def test_real_shop_buy_and_sell_preserves_original_indices(self):
        player = self.app.engine.player
        player.gold = 10000
        player.inventory = []
        self.service(r.open_shop(player, 0))
        self.assert_modal()
        stock = self.app.engine.request.context['stock']
        index = next(i for i, item in enumerate(stock) if isinstance(item, r.Item))
        item = stock[index]
        while self.app.management.page < index // 7:
            self.choose(('@page', 1))
        self.choose(('@select', index), mouse=True)
        before = player.gold
        self.choose(str(index + 1), mouse=True)
        self.assertIn(item, player.inventory)
        self.assertEqual(player.gold, before - r.price_of(item))
        self.choose(('@tab', 1))
        before = player.gold
        self.choose('v1')
        self.assertNotIn(item, player.inventory)
        self.assertEqual(player.gold, before + r._sell_value(item))

    def test_treasure_keyboard_fourth_boss_card_awards_exact_item(self):
        player = self.app.engine.player
        player.inventory = []
        self.service(r.open_treasure_choice(player, 5, chest_type='boss'))
        choices = self.app.engine.request.context['choices']
        self.assertEqual(len(choices), 4)
        self.assert_modal()
        expected = choices[3]
        self.key(pygame.K_4)
        self.assertEqual(player.inventory, [expected])

    def test_combat_action_and_spell_picker_are_real_turns(self):
        player = self.app.engine.player
        player.hp = player.max_hp = 500
        player.spellbook_unlocked = True
        player.spell_scrolls = ['pulse', 'spark', 'mending', 'frostbind', 'arcbolt', 'sunder_ward']
        self.service(r.fight(player, 0))
        self.assert_modal()
        monster = self.app.engine.presentation.combat['monster']
        monster.hp = monster.max_hp = 500
        before = monster.hp
        self.choose('1')
        self.assertLess(monster.hp, before)
        self.choose('3', mouse=True)
        self.assertEqual(self.app.engine.request.kind, '_cast_combat_spell')
        self.assert_modal()
        choices = self.app.engine.request.context['choices']
        self.assertEqual(len(choices), 6)
        self.choose(('@combat_page', 1), mouse=True)
        self.assertTrue(any(b.value == '6' for b in self.app.ui.buttons))
        before = player.spells_cast_this_floor
        self.choose('6', mouse=True)
        self.assertEqual(self.app.engine.request.kind, 'fight')
        self.assertEqual(player.spells_cast_this_floor, before + r._spell_slot_cost(choices[5]))

    def test_dialogs_discard_underlying_hud_buttons(self):
        ui = self.app.ui
        self.assertTrue(any(isinstance(b.value, tuple) and b.value[0] == '@action' for b in ui.buttons))
        presentation = Presentation()
        presentation.panel('Rencontre', ['1) Parler', 'q) Partir'])
        request = Request('npc', mode='choice')
        self.app.dialogs.draw(ui, request, presentation)
        self.assertEqual([b.value for b in ui.buttons], ['1', 'q'])

    def test_grouped_events_cannot_activate_stale_hud_after_opening_modal(self):
        self.key(pygame.K_i, redraw=False)
        self.assertEqual(self.app.engine.request.kind, 'open_inventory')
        # A second queued event arrives before the renderer builds modal controls.
        self.key(pygame.K_RETURN, redraw=False)
        self.assertEqual(self.app.engine.request.kind, 'open_inventory')
        self.render()
        self.assert_modal()

    def test_mouse_click_uses_event_position_even_without_prior_hover_frame(self):
        button = next(b for b in self.app.ui.buttons if b.value == ('@action', 'i'))
        x, y = button.rect.center
        destination = self.app.destination
        scale = destination.width // 640
        self.app.ui.mouse = (-1, -1)
        self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                         pos=(destination.x + x * scale, destination.y + y * scale)))
        self.assertEqual(self.app.engine.request.kind, 'open_inventory')

    def test_casino_sells_equipment_for_twenty_gold(self):
        player = self.app.engine.player
        player.gold = 10000
        player.equipment['weapon'] = next(item for item in r.RARE_ITEMS if item.slot == 'weapon')
        self.service(r.open_casino(player, 3))
        request = self.app.engine.request
        _, _, options = dialog_content(request, self.app.engine.presentation)
        self.assertEqual([value for _, value in options], ['1', '10', 'q'])
        count=len(player.inventory)
        self.choose('1')
        self.assertEqual(len(player.inventory),count+1)
        self.assertEqual(player.gold,9980)
        self.assertEqual(self.app.engine.request.mode,'ack')


if __name__ == '__main__':
    unittest.main()
