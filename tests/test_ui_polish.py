"""Mouse/keyboard polish exercised through the real client event loop."""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pygame

from rogminal.app import App
from rogminal.core import favorites, rules as r
from rogminal.core.protocol import Request


class PolishFlowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="rogminal-polish-")
        self.addCleanup(self.temporary.cleanup)
        env = patch.dict(os.environ, {"ROGMINAL_DATA_DIR": self.temporary.name,
                                     "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"})
        env.start()
        self.addCleanup(env.stop)
        self.app = App(seed=713)
        self.addCleanup(self.close)
        self.render()

    def close(self):
        if self.app.engine and self.app.engine._runner:
            self.app.engine._runner.close()
        pygame.quit()

    def render(self):
        self.app.draw(1 / 60)

    def key(self, key):
        self.app.event(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=""))
        self.app.event(pygame.event.Event(pygame.KEYUP, key=key))
        self.render()

    def click(self, value, ticks=None):
        self.render()
        button = next((button for button in self.app.ui.buttons if button.value == value and button.enabled), None)
        self.assertIsNotNone(button, f"Missing mouse target {value!r}")
        self.click_point(button.rect.center, ticks)

    def click_point(self, point, ticks=None):
        destination = self.app.destination
        factor = destination.width // 640
        point = (destination.x + point[0] * factor, destination.y + point[1] * factor)
        event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point)
        if ticks is None:
            self.app.event(event)
        else:
            with patch("pygame.time.get_ticks", return_value=ticks):
                self.app.event(event)
        self.render()

    def start(self, klass="guerrier"):
        self.click("@new")
        self.assertEqual(self.app.scene, "class_select")
        self.click(("@class", klass))
        self.assertEqual(self.app.scene, "game")
        if klass=='mage':
            self.assertEqual(self.app.engine.request.kind,'mage_starter')
            self.click('1')
        return self.app.engine.player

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

    def test_class_choice_precedes_village_and_is_applied(self):
        self.click("@new")
        self.assertEqual(self.app.scene, "class_select")
        self.assertIsNone(self.app.engine)
        self.assertEqual([button.value for button in self.app.ui.buttons],
                         [("@class", "guerrier"), ("@class", "mage"), "@title"])
        self.key(pygame.K_ESCAPE)
        self.assertEqual(self.app.scene, "title")
        player = self.start("mage")
        self.assertTrue(player.class_chosen)
        self.assertEqual(player.klass, "Mage")
        self.assertTrue(player.spellbook_unlocked)
        self.assertTrue(player.spell_scrolls)
        self.assertEqual(self.app.engine.state()["cur"], -1)

    def test_opening_hotkeys_also_close_the_same_window(self):
        player = self.start()
        player.spellbook_unlocked = True
        player.spell_scrolls = ["pulse"]
        for key, kind in ((pygame.K_i, "open_inventory"), (pygame.K_TAB, "open_inventory"),
                          (pygame.K_j, "journal"), (pygame.K_c, "open_stats_interface"),
                          (pygame.K_g, "open_spellbook"), (pygame.K_m, "open_spellbook")):
            with self.subTest(key=key):
                self.key(key)
                self.assertEqual(self.app.engine.request.kind, kind)
                self.key(key)
                self.assertEqual(self.app.engine.request.kind, "explore")
        self.key(pygame.K_f)
        self.assertTrue(self.app.favorites.visible)
        self.key(pygame.K_f)
        self.assertFalse(self.app.favorites.visible)

    def test_double_click_equips_unequips_and_uses_exactly_one_potion(self):
        player = self.start()
        item = r.Item("Lame double clic", "weapon", 0, 4, 0, 0.02, "Rare", "Une lame.", None)
        potion = r.Consumable("Potion double clic", "heal", 5, "Commun", "Restaure 5 PV.")
        player.inventory = [item]
        player.consumables = []
        r._add_consumable(player, potion, 2)
        self.key(pygame.K_i)
        self.click(("@select", 0), ticks=1000)
        self.assertIsNone(player.equipment["weapon"])
        self.click(("@select", 0), ticks=1150)
        self.assertEqual(player.equipment["weapon"], item)
        self.assertNotIn(item, player.inventory)
        self.click(("@tab", 2), ticks=1600)
        self.click(("@select", 0), ticks=2000)
        self.click(("@select", 0), ticks=2120)
        self.assertIsNone(player.equipment["weapon"])
        self.assertIn(item, player.inventory)
        self.click(("@tab", 1), ticks=2500)
        player.hp = player.max_hp - 10
        before = player.hp
        self.click(("@select", 0), ticks=3000)
        self.click(("@select", 0), ticks=3120)
        self.assertEqual(player.hp, before + 5)
        self.assertEqual(r._consumable_total_count(player), 1)

    def test_favorite_consumable_mouse_binding_capture_and_hotkey(self):
        player = self.start()
        potion = r.Consumable("Potion du raccourci", "heal", 5, "Commun", "Restaure 5 PV.")
        player.consumables = []
        r._add_consumable(player, potion, 2)
        player.hp = player.max_hp - 15
        self.key(pygame.K_TAB)
        self.click(("@tab", 1))
        self.click(("@favorite_consumable", potion))
        self.key(pygame.K_TAB)
        self.key(pygame.K_f)
        token = favorites.consumable_token(potion)
        self.click(("@favorite_bind", token))
        self.key(pygame.K_F5)
        self.assertEqual(self.app.favorites.binding_token, token)
        self.assertFalse(self.app.save_path.exists(), "Key capture leaked F5 to global save")
        self.key(pygame.K_7)
        self.assertIsNone(self.app.favorites.binding_token)
        self.assertEqual(favorites.token_for_key(player, "7"), token)
        self.key(pygame.K_f)
        before = player.hp
        self.key(pygame.K_7)
        self.assertEqual(player.hp, before + 5)
        self.assertEqual(r._consumable_total_count(player), 1)
        self.assertEqual(self.app.engine.request.kind, "explore")

    def test_shop_double_click_buys_once_and_respects_insufficient_gold(self):
        player=self.start()
        player.gold=10000
        player.inventory=[]
        self.service(r.open_shop(player,0))
        stock=self.app.engine.request.context['stock']
        first=r.Item('Achat double clic','weapon',0,3,0,0,'Rare','Test',None)
        second=first._replace(name='Article suivant')
        stock[:]=[first,second]
        price=round(r.price_of(first)*self.app.engine.request.context['price_mult'])
        before=player.gold
        self.click(('@select',0),ticks=1000)
        self.assertEqual(player.gold,before)
        self.click(('@select',0),ticks=1100)
        self.assertEqual(player.inventory,[first])
        self.assertEqual(stock,[second])
        self.assertEqual(player.gold,before-price)
        self.click(('@select',0),ticks=1200)
        self.assertEqual(stock,[second], 'A third click must not buy the next row')
        player.gold=0
        self.click(('@select',0),ticks=1300)
        self.assertEqual(player.inventory,[first])
        self.assertEqual(stock,[second])
        self.assertEqual(player.gold,0)

    def test_combat_toolbar_is_centred_and_neutral_above_the_logs(self):
        self.start()
        self.service(r.fight(self.app.engine.player, 0, monster_id='goblin'))
        self.app.engine.presentation.log('Journal test A\nJournal test B')
        self.app.ui.focus = -1
        with patch.object(self.app.ui, 'text', wraps=self.app.ui.text) as text:
            self.render()
        buttons = self.app.ui.buttons
        self.assertEqual([button.value for button in buttons], ['1', '2', '3', '4', 'f', 'q'])
        self.assertEqual(len({button.rect.y for button in buttons}), 1)
        self.assertLessEqual(abs((buttons[0].rect.left+buttons[-1].rect.right)/2-320), 1)
        self.assertGreater(buttons[0].rect.left, 40)
        backgrounds = {tuple(self.app.canvas.get_at((b.rect.x+23, b.rect.centery))) for b in buttons}
        self.assertEqual(len(backgrounds), 1, 'Actions must share the same neutral palette')
        screen = pygame.Rect(0, 0, 640, 360)
        for i, button in enumerate(buttons):
            self.assertTrue(screen.contains(button.rect))
            self.assertLessEqual(button.rect.height, 28)
            self.assertLessEqual(button.rect.width, 100)
            if i:
                self.assertLess(buttons[i-1].rect.right, button.rect.left)
        labels = [call.args[0] for call in text.call_args_list]
        for shortcut in ('1', '2', '3', '4', 'F', 'Q'):
            self.assertIn(shortcut, labels)
        self.assertIn('Journal test A', labels)
        self.assertIn('Journal test B', labels)
        for call in text.call_args_list:
            if call.args[0] in ('Journal test A', 'Journal test B'):
                line, x, y, _, size, _ = call.args
                self.assertGreater(y, buttons[0].rect.bottom)
                self.assertLess(y+size, 346)
                width = self.app.ui.assets.font(size).size(line)[0]
                self.assertLessEqual(abs(x+width/2-320), 1)

    def test_new_fight_does_not_display_previous_damage_or_rewards(self):
        player = self.start()
        player.hp = player.max_hp = 500

        def encounters():
            yield from r.fight(player, 0, monster_id='goblin')
            yield from r.fight(player, 0, monster_id='goblin')

        self.service(encounters())
        presentation = self.app.engine.presentation
        previous_monster = presentation.combat['monster']
        previous_monster.hp = 1
        self.click('1')
        self.assertEqual(self.app.engine.request.mode, 'ack')
        old_messages = presentation.combat_logs[:]
        self.assertTrue(old_messages)
        self.click('')
        self.assertEqual(self.app.engine.request.kind, 'fight')
        self.assertEqual(self.app.engine.request.mode, 'choice')
        self.assertIsNot(presentation.combat['monster'], previous_monster)
        self.assertEqual(presentation.combat_logs, [])
        self.assertTrue(all(line in presentation.logs for line in old_messages))
        with patch.object(self.app.ui, 'text', wraps=self.app.ui.text) as text:
            self.render()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn('Choisissez une action.', labels)
        for line in old_messages:
            self.assertNotIn(line, labels)
        presentation.combat['monster'].hp = 500
        self.click('1')
        self.assertTrue(presentation.combat_logs, 'New combat feedback must still appear')

    def test_combat_menus_and_unified_favorites_work_with_mouse(self):
        player = self.start()
        player.max_hp = 500
        player.hp = 450
        player.spellbook_unlocked = True
        player.spell_scrolls = ["pulse", "spark"]
        potion = r.Consumable("Potion de combat", "heal", 5, "Commun", "Restaure 5 PV.")
        r._add_consumable(player, potion, 2)
        favorites.toggle_spell(player, "pulse")
        favorites.toggle_consumable(player, potion)
        self.service(r.fight(player, 0))
        monster = self.app.engine.presentation.combat["monster"]
        monster.hp = monster.max_hp = 500
        turn = self.app.engine.request.context["turn_idx"]
        self.click("3")
        self.assertEqual(self.app.engine.request.kind, "_cast_combat_spell")
        self.click("q")
        self.assertEqual(self.app.engine.request.kind, "fight")
        self.click("4")
        self.assertEqual(self.app.engine.request.kind, "_use_combat_consumable")
        self.click("q")
        self.assertEqual(r._consumable_total_count(player), 2)
        self.click("f")
        self.assertTrue(self.app.favorites.visible)
        before = monster.hp
        token = favorites.spell_token("pulse")
        self.click(("@favorite_select", token))
        self.click(("@favorite_use", token))
        self.assertFalse(self.app.favorites.visible)
        self.assertEqual(self.app.engine.request.kind, "fight")
        self.assertLess(monster.hp, before)
        self.assertTrue(self.app.effects.particles, "Favorite bypassed the client action effects")

    def test_boss_portrait_survives_submenus_and_resets_for_normal_fight(self):
        player = self.start()
        player.spellbook_unlocked = True
        player.spell_scrolls = ['spark']
        self.service(r.fight(player, 5, boss=True))
        boss_id='guardian_combat'
        self.assertTrue(self.app.engine.request.context['guardian'])
        with patch.object(self.app.assets, 'sprite', wraps=self.app.assets.sprite) as sprite:
            self.render()
            self.assertIn((boss_id, 12), [call.args for call in sprite.call_args_list])
            self.click('3')
            self.assertEqual(self.app.engine.request.kind, '_cast_combat_spell')
            sprite.reset_mock()
            self.render()
            self.assertIn((boss_id, 12), [call.args for call in sprite.call_args_list])
            self.click('q')
            self.service(r.fight(player, 0))
            expected = self.app.engine.request.context['mdef']['id']
            sprite.reset_mock()
            self.render()
            self.assertIn((expected, 12), [call.args for call in sprite.call_args_list])
            self.assertNotIn((boss_id, 12), [call.args for call in sprite.call_args_list])

    def test_sorcerer_dialogue_uses_spell_giver_portrait(self):
        player = self.start('mage')
        self.service(r.open_sage_spell_offer(player, 1))
        with patch.object(self.app.ui, 'actor', wraps=self.app.ui.actor) as actor:
            self.render()
            self.assertIn('sage', [call.args[0] for call in actor.call_args_list])
            self.assertNotIn('enchanter', [call.args[0] for call in actor.call_args_list])

    def test_zqsd_do_not_navigate_menus(self):
        self.start()
        self.key(pygame.K_i)
        original=self.app.ui.focus
        for key in (pygame.K_z,pygame.K_q,pygame.K_s,pygame.K_d,pygame.K_w,pygame.K_a,
                    pygame.K_UP,pygame.K_DOWN,pygame.K_LEFT,pygame.K_RIGHT):
            self.key(key)
            self.assertEqual(self.app.ui.focus,original)
            self.assertEqual(self.app.engine.request.kind,'open_inventory')

    def test_combat_numbers_override_favorites_and_accept_keypad_and_azerty(self):
        player=self.start('mage')
        player.max_hp=player.hp=500
        player.spell_scrolls=['pulse']
        favorites.toggle_spell(player,'pulse')
        favorites.bind(player,favorites.spell_token('pulse'),'1')
        self.service(r.fight(player,0))
        monster=self.app.engine.presentation.combat['monster']
        monster.hp=monster.max_hp=1000
        casts=player.spells_cast_this_floor
        self.key(pygame.K_1)
        self.assertEqual(player.spells_cast_this_floor,casts)
        self.assertLess(monster.hp,1000)
        self.key(pygame.K_KP3)
        self.assertEqual(self.app.engine.request.kind,'_cast_combat_spell')
        self.key(pygame.K_ESCAPE)
        self.app.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_QUOTEDBL,unicode='"',scancode=32))
        self.render()
        self.assertEqual(self.app.engine.request.kind,'_cast_combat_spell')

    def test_healing_and_summon_casts_have_effects_and_readable_names(self):
        player=self.start('mage')
        player.spell_scrolls=['mending','summon_slime']
        player.hp=5
        self.app.effects.clear()
        self.app.advance(('quick_spell',1))
        self.assertTrue(self.app.effects.casts)
        self.assertEqual(tuple(self.app.effects.casts[-1].target),(0,0))
        self.assertEqual(self.app.effects.casts[-1].anchor,'player')
        self.assertIn(r._spell_by_id('mending').name,[label.text for label in self.app.effects.floats])
        self.app.effects.clear()
        player.spells_cast_this_floor=0
        self.app.advance(('quick_spell',2))
        self.assertTrue(player.summon)
        self.assertTrue(self.app.effects.casts)
        self.app.effects.clear()
        self.app.advance(('quick_spell',2))
        self.assertFalse(self.app.effects.casts,'Failed cast animated as successful')

    def test_enchantment_workshop_extracts_and_transfers_with_mouse(self):
        player=self.start()
        player.inventory=[r.Item('Baton','weapon',0,2,0,0,'Rare','',{'pouv':3}),
                          r.Item('Armure','armor',5,0,2,0,'Commun','',None)]
        player.equipment={slot:None for slot in player.equipment}
        self.app.dispatch('@workshop'); self.render()
        self.click('@enchantments')
        self.click(('@rune_item',0))
        self.click(('@rune_extract',))
        self.assertEqual(len(player.enchantments),1)
        self.click(('@rune_mode',1))
        self.click(('@rune_item',1))
        self.click(('@rune_apply',))
        self.assertEqual(player.enchantments,[])
        self.assertEqual(player.inventory[1].special,{'pouv':3})
        self.key(pygame.K_ESCAPE)
        self.assertEqual(self.app.scene,'workshop')

    def test_npc_click_and_bump_only_target_e_opens_dialogue(self):
        self.start()
        state = self.app.engine.state()
        village = state["village"]
        npc = next(pos for pos, value in village.npcs.items() if value.get("role") == "healer")
        candidates = [(npc[0], npc[1] + 1, pygame.K_UP), (npc[0], npc[1] - 1, pygame.K_DOWN),
                      (npc[0] - 1, npc[1], pygame.K_RIGHT), (npc[0] + 1, npc[1], pygame.K_LEFT)]
        x, y, bump_key = next(candidate for candidate in candidates if village.grid[candidate[1]][candidate[0]] == r.FLOOR)
        state["pos"] = (x, y)
        self.app.start(state)
        self.app.transition = 0
        for _ in range(8):
            self.render()
        position = self.app.engine.state()["pos"]
        region = next(rect for rect, details in self.app.world._hit_regions if details["pos"] == npc)
        self.click_point(region.center)
        self.assertEqual(self.app.engine.request.kind, "explore")
        self.assertEqual(self.app.engine.state()["pos"], position)
        self.assertEqual(self.app.engine.player.interaction_target, npc)
        self.key(bump_key)
        self.assertEqual(self.app.engine.request.kind, "explore")
        self.assertEqual(self.app.engine.state()["pos"], position)
        self.key(pygame.K_e)
        self.assertEqual(self.app.engine.request.kind, "open_village_healer")

    def test_event_card_is_below_the_map_and_has_no_npc_actor(self):
        player = self.start()
        def event():
            r.draw_box("Trouvaille", ["Un trésor discret apparaît.", "+14 OR"])
            yield Request("game_loop", {"player": player}, mode="ack", site=6380)
        self.service(event())
        with patch.object(self.app.ui, "actor", wraps=self.app.ui.actor) as actor:
            self.render()
        actor.assert_not_called()
        self.assertEqual([button.value for button in self.app.ui.buttons], [""])
        self.assertTrue(all(button.rect.top > 230 for button in self.app.ui.buttons))

    def test_boss_treasure_shows_colored_comparisons_without_hover(self):
        player = self.start()
        weapon = r.Item('Lame équipée', 'weapon', 0, 5, 0, 0, 'Commun', '', None)
        player.equipment['weapon'] = weapon
        choices = [weapon._replace(name=f'Lame {i}', atk_bonus=attack)
                   for i, attack in enumerate((7, 3, 5, 5))]
        # Test comparisons independently of the chest's random rarity/stats.
        with patch('rogminal.core.treasures.chest_choices', return_value=choices):
            self.service(r.open_treasure_choice(player, 5, chest_type="boss"))
        seen = []
        original = self.app.ui.text
        def text(value, x, y, color=None, *args, **kwargs):
            seen.append((str(value), x, y, color))
            return original(value, x, y, color, *args, **kwargs)
        with patch.object(self.app.ui, "text", side_effect=text):
            self.render()
        from rogminal.ui.widgets import GREEN, RED
        comparisons = {(value, color) for value, x, y, color in seen
                       if color in (GREEN, RED) and 167 <= y <= 219}
        self.assertIn(('+2', GREEN), comparisons)
        self.assertIn(('-2', RED), comparisons)
        self.assertEqual(len([button for button in self.app.ui.buttons if str(button.value).isdigit()]), 4)

    def test_hover_waits_one_second_and_sizes_to_text(self):
        ui=self.app.ui
        ui.begin(self.app.canvas,(620,340))
        ui.hover_tip='Une clé.'
        ui.hover_owner=('key',(1,2))
        with patch.object(ui,'panel',wraps=ui.panel) as panel:
            for ticks in (5000,5500,5999):
                with patch('pygame.time.get_ticks',return_value=ticks): ui.tooltip()
                panel.assert_not_called()
            with patch('pygame.time.get_ticks',return_value=6000): ui.tooltip()
            rect=pygame.Rect(panel.call_args.args[0])
            self.assertLess(rect.width,150)
            self.assertLess(rect.height,50)
            self.assertTrue(self.app.canvas.get_rect().contains(rect))
            panel.reset_mock()
            ui.hover_owner=('key',(3,2))
            with patch('pygame.time.get_ticks',return_value=6010): ui.tooltip()
            panel.assert_not_called()

    def test_feedback_survives_a_full_two_hundred_line_history(self):
        self.start()
        presentation=self.app.engine.presentation
        for i in range(230): presentation.log(f'Ancien message {i}')
        player=self.app.engine.player
        def event():
            yield Request('game_loop',{'player':player},mode='ack')
            r.presentation.log('Nouveau message visible')
            yield Request('game_loop',{'player':player},mode='ack')
        self.service(event())
        self.app.advance('')
        self.assertEqual(len(presentation.logs),200)
        self.assertEqual(self.app.notice,'Nouveau message visible')


if __name__ == "__main__":
    unittest.main()
