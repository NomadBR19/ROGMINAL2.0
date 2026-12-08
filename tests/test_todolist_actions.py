"""Mana springs and actual mouse flows for the October todolist."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

from copy import deepcopy
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import pygame
from rogminal.app import App
from rogminal.core import favorites, room_events, rules, Request
from rogminal.core.save import load_game, save_game
from rogminal.graphics.assets import PROPS


class TodolistActionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        environment = patch.dict(os.environ, {'ROGMINAL_DATA_DIR': temporary.name})
        environment.start()
        self.addCleanup(environment.stop)
        self.app = App(seed=112)
        self.app.start(klass='mage', choose_starter=False)
        self.app.transition = 0
        self.player = self.app.engine.player
        self.input_ticks = 10000
        self.addCleanup(self.close)

    def close(self):
        if self.app.engine._runner:
            self.app.engine._runner.close()
        pygame.quit()

    def service(self, runner):
        engine = self.app.engine
        engine._runner.close()
        engine._runner = runner
        engine.request = None
        engine.done = False
        engine.presentation.combat = None
        engine.advance()
        self.app.draw(0)

    def click(self, value, ticks=1000):
        self.app.draw(0)
        button = next(button for button in self.app.ui.buttons
                      if button.value == value and button.enabled)
        scale = self.app.destination.width // 640
        x, y = button.rect.center
        with patch('pygame.time.get_ticks', return_value=ticks):
            self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                pos=(self.app.destination.x+x*scale, self.app.destination.y+y*scale)))
        self.app.draw(0)

    def wheel(self, amount, pos=None):
        if pos:
            self.app.ui.mouse = pos
        self.input_ticks += 150
        with patch('pygame.time.get_ticks',return_value=self.input_ticks):
            self.app.event(pygame.event.Event(pygame.MOUSEWHEEL, y=amount, x=0))
            self.app.draw(0)

    def test_mana_spring_refills_once_and_persists_its_empty_state(self):
        state = self.app.engine.state()
        floor = state['floors'][0]
        marker = next(pos for pos, event in floor.room_events.items()
                      if event['kind'] == 'mana_spring')
        self.player.spells_cast_this_floor = 3
        cooldown = self.player.teleport_spell_cd = 2
        self.assertTrue(room_events.step(floor, marker, self.player))
        self.assertEqual(self.player.spells_cast_this_floor, 1)
        self.assertEqual(self.player.teleport_spell_cd, cooldown)
        self.assertFalse(room_events.step(floor, marker, self.player))
        save_game(self.app.save_path, state)
        restored = load_game(self.app.save_path)
        self.assertTrue(restored['floors'][0].room_events[marker]['spent'])
        self.assertEqual(restored['player'].spells_cast_this_floor, 1)
        self.assertFalse(room_events.step(restored['floors'][0], marker, restored['player']))

    def test_full_mana_preserves_spring_and_last_charge_never_overflows(self):
        floor = self.app.engine.state()['floors'][0]
        marker = next(pos for pos, event in floor.room_events.items()
                      if event['kind'] == 'mana_spring')
        self.assertFalse(room_events.step(floor, marker, self.player))
        self.assertFalse(floor.room_events[marker]['spent'])
        self.player.spells_cast_this_floor = 1
        room_events.step(floor, marker, self.player)
        self.assertEqual(self.player.spells_cast_this_floor, 0)

    def test_old_floor_receives_mana_without_rerolling_existing_events(self):
        floor = self.app.engine.state()['floors'][0]
        floor.room_events = {pos: event for pos, event in floor.room_events.items()
                             if event['kind'] != 'mana_spring'}
        del floor.mana_springs_seeded
        previous = deepcopy(floor.room_events)
        grid = deepcopy(floor.grid)
        rng = random.getstate()
        room_events.populate(floor)
        self.assertEqual(random.getstate(), rng)
        self.assertEqual(floor.grid, grid)
        self.assertTrue(all(floor.room_events[pos] == event for pos, event in previous.items()))
        self.assertEqual(sum(event['kind'] == 'mana_spring' for event in floor.room_events.values()), 1)
        upgraded = deepcopy(floor.room_events)
        room_events.populate(floor)
        self.assertEqual(floor.room_events, upgraded)

    def test_mana_assets_and_renderer_use_the_active_and_empty_native_cells(self):
        self.assertEqual(PROPS['mana_spring'], (22, 3))
        self.assertEqual(PROPS['mana_spring_spent'], (22, 4))
        state = self.app.engine.state()
        floor = state['floors'][0]
        marker = next(pos for pos, event in floor.room_events.items()
                      if event['kind'] == 'mana_spring')
        state.update(cur=0, pos=marker)
        self.app.start(state)
        for spent, name in ((False, 'mana_spring'), (True, 'mana_spring_spent')):
            floor.room_events[marker]['spent'] = spent
            with patch.object(self.app.assets, 'sprite', wraps=self.app.assets.sprite) as sprite:
                self.app.draw(0)
            self.assertIn(name, [call.args[0] for call in sprite.call_args_list])

    def test_favorites_wheel_changes_pages_without_zoom_or_usage(self):
        self.player.spell_scrolls = ['pulse','spark','mending','frostbind','rift','siphon']
        for sid in self.player.spell_scrolls:
            favorites.toggle_spell(self.player, sid)
        self.app.favorites.toggle()
        self.app.draw(0)
        before = self.player.spells_cast_this_floor
        zoom = self.app.world.zoom_target
        self.wheel(-1)
        self.assertEqual(self.app.favorites.page, 1)
        self.assertIn(('@favorite_select', favorites.spell_token('siphon')),
                      [button.value for button in self.app.ui.buttons])
        self.wheel(-100)
        self.assertEqual(self.app.favorites.page, 1)
        self.wheel(100)
        self.assertEqual(self.app.favorites.page, 0)
        self.assertEqual(self.player.spells_cast_this_floor, before)
        self.assertEqual(self.app.world.zoom_target, zoom)

    def test_recycler_wheel_preserves_checked_items_across_pages(self):
        self.player.inventory = [rules.COMMON_ITEMS[0]._replace(name=f'Objet {i}') for i in range(15)]
        self.service(rules.open_recycling_workshop(self.player))
        first = next(button.value for button in self.app.ui.buttons
                     if isinstance(button.value, tuple) and button.value[0] == '@recycle_pick')
        self.click(first)
        selected = self.app.management.recycle.copy()
        self.wheel(-1)
        self.assertEqual(self.app.management.page, 1)
        self.assertEqual(self.app.management.recycle, selected)
        self.wheel(-100)
        self.assertEqual(self.app.management.page, 2)
        self.assertLess(self.app.management.selected, len(self.app.management.entries))

    def test_enchanter_wheel_routes_equipment_and_runes_independently(self):
        self.player.inventory = [rules.RARE_ITEMS[0]]*14
        self.player.enchantments = [{'name': f'Rune {i}', 'bonuses': {'pouv': 1}} for i in range(7)]
        self.app.dispatch('@enchantments')
        self.app.draw(0)
        self.wheel(-1, (100,160))
        self.assertEqual(self.app.enchantments.page, 1)
        self.click(('@rune_mode',1))
        self.wheel(-1, (400,160))
        self.assertEqual(self.app.enchantments.rune_page, 1)
        self.assertEqual(self.app.enchantments.page, 0)
        self.wheel(-1, (100,160))
        self.assertEqual(self.app.enchantments.page, 1)
        self.assertEqual(self.app.enchantments.rune_page, 1)

    def test_large_wheel_deltas_advance_only_one_page_in_each_menu(self):
        def check(owner, attribute='page', pos=None):
            setattr(owner, attribute, 0)
            self.wheel(-4, pos)
            self.assertEqual(getattr(owner, attribute), 1)
            self.wheel(-8, pos)
            self.assertEqual(getattr(owner, attribute), 2)
            self.wheel(7, pos)
            self.assertEqual(getattr(owner, attribute), 1)
            self.wheel(0, pos)
            self.assertEqual(getattr(owner, attribute), 1)

        spells = [spell.sid for spell in rules.SPELLS if spell.kind == 'combat']
        self.player.spell_scrolls = spells
        for sid in spells:
            favorites.toggle_spell(self.player, sid)
        self.app.favorites.toggle()
        self.app.draw(0)
        check(self.app.favorites)
        self.app.favorites.close()

        self.player.inventory = [rules.COMMON_ITEMS[0]] * 24
        self.service(rules.open_recycling_workshop(self.player))
        check(self.app.management)

        self.app.dispatch('@enchantments')
        self.app.draw(0)
        check(self.app.enchantments, pos=(100,160))
        self.player.enchantments = [{'name': f'Rune {i}', 'bonuses': {'pouv': 1}} for i in range(8)]
        self.click(('@rune_mode',1))
        check(self.app.enchantments, 'rune_page', (400,160))

        self.app.scene = 'game'
        self.combat(spells)
        check(self.app.battle)

    def mouse_tick(self, direction, legacy_first=False):
        """pygame 2 sends both compatibility button events and MOUSEWHEEL."""
        button = 4 if direction > 0 else 5
        pos = (self.app.destination.x+100, self.app.destination.y+150)
        legacy = [pygame.event.Event(kind, button=button, pos=pos)
                  for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)]
        modern = pygame.event.Event(pygame.MOUSEWHEEL, y=direction, x=0)
        events = legacy+[modern] if legacy_first else [modern]+legacy
        pygame.event.clear()
        for event in events:
            pygame.event.post(event)
        self.input_ticks += 150
        with patch('pygame.time.get_ticks',return_value=self.input_ticks):
            for event in pygame.event.get():
                self.app.event(event)
                # Compatibility events can also arrive after the next frame.
                self.app.draw(0)

    def test_duplicate_native_wheel_events_across_frames_do_not_skip_pages(self):
        self.player.inventory = [rules.COMMON_ITEMS[0]]*40
        self.player.spell_scrolls = [spell.sid for spell in rules.SPELLS]
        for action,owner in (('i',self.app.management),('m',self.app.magic)):
            self.app.advance(('action',action))
            self.app.draw(0)
            with self.subTest(menu=action):
                base = self.input_ticks + 1000
                for offset in (0,1,16,40,89):
                    with patch('pygame.time.get_ticks',return_value=base+offset):
                        self.app.event(pygame.event.Event(pygame.MOUSEWHEEL,y=-1,x=0))
                        self.app.draw(0)
                    self.assertEqual(owner.page,1)
                # A continuing scroll progresses; echoes do not push the deadline.
                with patch('pygame.time.get_ticks',return_value=base+100):
                    self.app.event(pygame.event.Event(pygame.MOUSEWHEEL,y=-1,x=0))
                    self.app.draw(0)
                self.assertEqual(owner.page,2)
                # Reversing direction is immediately responsive.
                with patch('pygame.time.get_ticks',return_value=base+101):
                    self.app.event(pygame.event.Event(pygame.MOUSEWHEEL,y=1,x=0))
                    self.app.draw(0)
                self.assertEqual(owner.page,1)
            self.app.advance('q')

    def test_page_buttons_are_immediate_during_the_wheel_repeat_filter(self):
        self.player.inventory = [rules.COMMON_ITEMS[0]]*40
        self.app.advance(('action','i'))
        self.app.draw(0)
        self.wheel(-1)
        self.click(('@page',1),ticks=self.input_ticks+1)
        self.click(('@page',1),ticks=self.input_ticks+2)
        self.assertEqual(self.app.management.page,3)
        with patch('pygame.time.get_ticks',return_value=self.input_ticks+3):
            self.app.event(pygame.event.Event(pygame.MOUSEWHEEL,y=-1,x=0))
            self.app.draw(0)
        self.assertEqual(self.app.management.page,4)

    def test_one_physical_mouse_tick_changes_one_inventory_or_spellbook_page(self):
        self.player.inventory = [rules.COMMON_ITEMS[0]]*40
        self.player.spell_scrolls = [spell.sid for spell in rules.SPELLS]
        for action,owner in (('i',self.app.management),('m',self.app.magic)):
            self.app.advance(('action',action))
            self.app.draw(0)
            with self.subTest(menu=action):
                self.mouse_tick(-1)
                self.assertEqual(owner.page,1)
                self.mouse_tick(-1,legacy_first=True)
                self.assertEqual(owner.page,2)
                self.mouse_tick(1)
                self.assertEqual(owner.page,1)
                self.mouse_tick(1,legacy_first=True)
                self.assertEqual(owner.page,0)
            self.app.advance('q')

    def test_shared_buttons_and_wheel_agree_in_all_paginated_lists(self):
        self.player.inventory = [rules.COMMON_ITEMS[0]]*40
        self.player.spell_scrolls = [spell.sid for spell in rules.SPELLS]
        self.player.consumables = [
            {'item':rules.Consumable(f'Potion {i}','heal',5,'Commun','Soin.'),'qty':2}
            for i in range(18)]

        def check(command, pos=None):
            owner,attr,last,_,_ = self.app.ui._pagination[command]
            self.assertGreaterEqual(last,2)
            self.assertEqual(getattr(owner,attr),0)
            buttons = {button.value:button for button in self.app.ui.buttons
                       if isinstance(button.value,tuple) and button.value[0]==command}
            self.assertEqual(buttons[(command,-1)].label,'Page précédente')
            self.assertEqual(buttons[(command,1)].label,'Page suivante')
            self.assertFalse(buttons[(command,-1)].enabled)
            self.wheel(-1,pos)
            self.assertEqual(getattr(owner,attr),1)
            self.click((command,-1))
            self.assertEqual(getattr(owner,attr),0)
            self.click((command,1))
            self.assertEqual(getattr(owner,attr),1)
            self.wheel(-1,pos)
            self.assertEqual(getattr(owner,attr),2)
            for _ in range(last+2): self.wheel(-1,pos)
            self.assertEqual(getattr(owner,attr),last)
            self.assertFalse(next(button.enabled for button in self.app.ui.buttons
                                  if button.value==(command,1)))

        self.app.advance(('action','i'))
        self.app.draw(0)
        check('@page')
        self.click(('@tab',1))
        check('@page')
        self.app.advance('q')
        self.app.advance(('action','m'))
        self.app.draw(0)
        check('@magic_page')
        self.app.advance('q')
        for sid in self.player.spell_scrolls: favorites.toggle_spell(self.player,sid)
        self.app.favorites.toggle()
        self.app.draw(0)
        check('@favorite_page')
        self.app.favorites.close()
        self.service(rules.open_recycling_workshop(self.player))
        check('@page')
        self.service(rules.open_shop(self.player,0))
        self.click(('@tab',1))
        check('@page')
        self.click(('@tab',2))
        check('@page')
        self.app.dispatch('@enchantments')
        self.app.draw(0)
        check('@rune_page',(100,160))
        self.player.enchantments = [{'name':f'Rune {i}','bonuses':{'pouv':1}} for i in range(8)]
        self.click(('@rune_mode',1))
        check('@rune_list_page',(400,160))
        self.app.scene = 'game'
        self.combat([spell.sid for spell in rules.SPELLS if spell.kind=='combat'])
        check('@combat_page')
        self.click('q')
        self.click('4')
        check('@combat_page')

    def test_zero_and_boundary_wheel_events_preserve_selection(self):
        self.player.inventory = [rules.COMMON_ITEMS[0]]*8
        self.app.advance(('action','i'))
        self.app.draw(0)
        self.click(('@select',3))
        self.wheel(0)
        self.wheel(1)
        self.assertEqual(self.app.management.page,0)
        self.assertEqual(self.app.management.selected,3)
        self.wheel(-1)
        self.assertEqual(self.app.management.page,1)
        self.assertEqual(self.app.management.selected,7)
        self.wheel(-1)
        self.assertEqual(self.app.management.selected,7)

    def test_confirmation_overlay_owns_wheel_and_blocks_background_pagination(self):
        self.player.spell_scrolls = [spell.sid for spell in rules.SPELLS]
        self.app.advance(('action','m'))
        self.app.draw(0)
        self.click(('@spell_delete',rules.SPELLS[0].name,'d1'))
        self.assertFalse(self.app.ui._pagination)
        self.mouse_tick(-1)
        self.assertEqual(self.app.magic.page,0)
        self.assertTrue(self.app.magic.pending)

    def test_fragment_lists_use_their_own_page_sizes_and_shared_buttons(self):
        self.player.consumables = [
            {'item':rules.Consumable(f'Fragment {i}','frag_atk_pct',(.06,1),'Commun','Bonus.'),'qty':1}
            for i in range(19)]
        self.app.advance(('action','m'))
        self.app.draw(0)
        self.click(('@magic_tab',2))
        self.mouse_tick(-1)
        self.assertEqual(self.app.magic.page,1)
        self.mouse_tick(-1)
        self.assertEqual(self.app.magic.page,2)
        self.assertFalse(next(button.enabled for button in self.app.ui.buttons
                              if button.value==('@magic_page',1)))
        self.app.advance('q')
        self.app.dispatch('@fragments')
        self.app.draw(0)
        self.mouse_tick(-1)
        self.assertEqual(self.app.magic.page,1)
        self.click(('@magic_page',1))
        self.assertEqual(self.app.magic.page,2)
        self.click(('@magic_page',-1))
        self.assertEqual(self.app.magic.page,1)

    def test_journal_and_character_text_are_paginated_by_the_same_controls(self):
        self.player.quests_active = [rules.Quest(i,'slay','goblin',3,0,0,(1,1),'Test',5,5,'Active')
                                     for i in range(20)]
        self.app.advance(('action','j'))
        self.app.draw(0)
        self.mouse_tick(-1)
        self.assertEqual(self.app.management.page,1)
        self.click(('@page',1))
        self.assertEqual(self.app.management.page,2)
        self.app.advance('')
        self.player.altar_history = [f'Offrande {i}' for i in range(31)]
        self.app.advance(('action','c'))
        self.app.draw(0)
        self.click(('@tab',2))
        self.mouse_tick(-1)
        self.assertEqual(self.app.management.detail_page,1)
        self.click(('@detail',1))
        self.assertEqual(self.app.management.detail_page,2)

    def test_long_dialog_choices_and_narration_scroll_independently(self):
        engine = self.app.engine
        engine.request = Request('choose_floor_destination',{'player':self.player},site=42)
        engine.presentation.clear()
        engine.presentation.panel('Destinations',
            [f'Ligne de récit {i}' for i in range(18)] + [f'{i+1}) Étage {i}' for i in range(12)])
        self.app.draw(0)
        self.wheel(-1,(400,260))
        self.assertEqual(self.app.dialogs.page,1)
        self.assertEqual(self.app.dialogs.scroll,0)
        self.wheel(-1,(400,150))
        self.assertEqual(self.app.dialogs.page,1)
        self.assertEqual(self.app.dialogs.scroll,1)
        self.click(('@dialog_scroll',-1))
        self.assertEqual(self.app.dialogs.scroll,0)
        self.click(('@dialog_page',1))
        self.assertEqual(self.app.dialogs.page,2)

    def test_map_zoom_ignores_duplicate_compatibility_wheel_buttons(self):
        before = self.app.world.zoom_target
        self.app.draw(0)
        self.mouse_tick(-1)
        self.assertAlmostEqual(self.app.world.zoom_target,before/1.12)

    def combat(self, spells):
        self.player.spell_scrolls = spells
        self.player.max_hp = self.player.hp = 1000
        self.service(rules.fight(self.player,0,monster_id='slime'))
        monster = self.app.engine.presentation.combat['monster']
        monster.hp = monster.max_hp = 1000
        self.click('3')
        return monster

    def test_spell_inspection_and_cancel_spend_neither_mana_nor_turn(self):
        monster = self.combat(['pulse','spark','mending','summon_slime','call_of_dead','rift'])
        request = self.app.engine.request
        hp, casts = monster.hp, self.player.spells_cast_this_floor
        self.click(('@combat_spell', 1))
        self.assertIs(self.app.engine.request, request)
        self.wheel(-1)
        self.assertEqual(self.app.battle.page, 1)
        self.assertIn(('@combat_spell',5), [button.value for button in self.app.ui.buttons])
        self.click('q')
        self.assertEqual(self.app.engine.request.kind, 'fight')
        self.assertEqual((monster.hp,self.player.spells_cast_this_floor), (hp,casts))

    def test_unavailable_spells_stay_visible_with_reasons_and_cannot_cast(self):
        monster = self.combat(['pulse','spark','call_of_dead'])
        self.player.spells_cast_this_floor = rules._spell_cast_limit(self.player)
        request = self.app.engine.request
        self.click(('@combat_spell',1))
        with patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.draw(0)
        self.assertTrue(any('Mana insuffisant' in str(call.args[0]) for call in text.call_args_list))
        launch = next(button for button in self.app.ui.buttons if button.label == 'Lancer le sort')
        self.assertFalse(launch.enabled)
        self.assertIsNone(self.app.battle.spell_command(request,1))
        self.player.spells_cast_this_floor = 0
        self.click(('@combat_spell',2))
        self.assertIn('squelette',rules._combat_spell_block_reason(self.player,'call_of_dead',
                                                               request.context['combat_state']))
        self.assertIsNone(self.app.battle.spell_command(request,2))
        before = (monster.hp, self.player.spells_cast_this_floor)
        self.app.advance('3')
        self.assertEqual(self.app.engine.request.kind,'fight')
        self.assertEqual((monster.hp,self.player.spells_cast_this_floor), before)

    def test_selected_spell_launch_and_double_click_resolve_one_turn(self):
        monster = self.combat(['pulse','spark'])
        self.click(('@combat_spell',1))
        before = monster.hp
        with patch.object(rules,'compute_damage',return_value=(1,False)):
            self.click('2')
        self.assertLess(monster.hp,before)
        self.assertEqual(self.player.spells_cast_this_floor,1)
        self.click('3')
        before = monster.hp
        with patch.object(rules,'compute_damage',return_value=(1,False)):
            self.click(('@combat_spell',0),2000)
            self.click(('@combat_spell',0),2100)
        self.assertEqual(self.app.engine.request.kind,'fight')
        self.assertLess(monster.hp,before)
        self.assertEqual(self.player.spells_cast_this_floor,1)


if __name__ == '__main__':
    unittest.main()
