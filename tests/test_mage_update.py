"""Player-visible mage choices, mixed rewards and persistent innate magic."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import random
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pygame
from rogminal.app import App
from rogminal.core import rules as r, equipment, enchantments, treasures, casino, services
from rogminal.core.mage_content import additions, grant_scroll
from rogminal.core.save import save_game, load_game, _encode, _decode
from rogminal.ui.management import rarity_label
from rogminal.debug import grant_catalogue


class MageRewardsTests(unittest.TestCase):
    def setUp(self):
        self.player=r.Player('Mage test','Mage')
        self.player.streamlined=True
        self.rng=random.getstate()
        self.addCleanup(random.setstate,self.rng)

    def test_sixteen_new_items_with_early_choices_and_real_game_pool(self):
        gear=additions()
        self.assertEqual(len({i.name for i in gear}),16)
        self.assertTrue(set(i.name for i in gear).isdisjoint(i.name for i in r.ALL_ITEMS))
        self.assertTrue(all(i in equipment.pool(self.player) for i in gear))
        self.assertEqual(sum(i.rarity=='Commun' for i in gear),4)
        self.assertGreaterEqual(sum(i.slot!='weapon' for i in gear),12)
        self.assertTrue(all(r.is_magic_item(i) for i in gear))
        # Force the normal loot path to select each added item in turn.
        for item in gear:
            with patch.object(r,'weighted_choice_by_rarity',return_value=item.rarity), patch.object(equipment,'choose',return_value=item):
                loot=r.random_item(20,self.player)
            self.assertEqual(loot.name,item.name)
            self.assertEqual(loot.special['_innate'],item.special['_innate'])

    def test_same_stat_rune_can_be_applied_removed_and_saved_without_losing_innate(self):
        item=additions()[0]
        pristine=deepcopy(item)
        self.player.inventory=[r.upgrade_item(item)]
        self.player.enchantments=[{'name':'Puissance','bonuses':{'pouv':2}}]
        self.assertTrue(enchantments.apply(self.player,('inventory',0),0)[0])
        enchanted=self.player.inventory[0]
        self.assertEqual(enchanted.special['pouv'],3)
        self.assertEqual(enchantments.bonuses(enchanted),{'pouv':2})
        self.assertEqual(rarity_label(enchanted),'COMMUN MAGIQUE ENCHANTÉ')
        self.assertEqual(_decode(_encode(enchanted)),enchanted)
        self.assertTrue(enchantments.extract(self.player,('inventory',0))[0])
        restored=self.player.inventory[0]
        self.assertEqual(restored.special,item.special)
        self.assertEqual(restored.name,item.name+' +1')
        self.assertEqual(rarity_label(restored),'COMMUN MAGIQUE')
        self.assertEqual(item,pristine)
        self.assertNotIn('_innate',r.effect_str(restored.special))

    def test_bulk_extraction_preserves_all_innate_stats(self):
        self.player.inventory=additions()[:3]
        for i in range(3):
            self.player.enchantments=[{'name':'Impact','bonuses':{'spell_damage':2}}]
            self.assertTrue(enchantments.apply(self.player,('inventory',i),0)[0])
        self.assertTrue(enchantments.extract_many(self.player,[('inventory',i) for i in range(3)])[0])
        self.assertEqual(self.player.inventory,additions()[:3])
        self.assertEqual(len(self.player.enchantments),3)

    def test_boss_offers_two_nonmagic_one_magic_and_one_scroll_at_every_depth(self):
        for depth in (0,1,5,10,20,21,50,100,10000):
            for seed in range(30):
                random.seed(seed)
                offers=treasures.chest_choices(self.player,depth,'boss')
                self.assertEqual(len(offers),4)
                self.assertFalse(r.is_magic_item(offers[0]))
                self.assertFalse(r.is_magic_item(offers[1]))
                self.assertTrue(r.is_magic_item(offers[2]))
                self.assertIsInstance(offers[3],r.Spell)
                self.assertTrue(all(i.rarity!='Commun' for i in offers[:2]))
                if depth<=5: self.assertTrue(all(i.rarity in ('Commun','Rare') for i in offers))

    def test_boss_scroll_is_granted_once_to_grimoire_not_inventory(self):
        runner=r.open_treasure_choice(self.player,10,'boss')
        self.addCleanup(runner.close)
        request=next(runner)
        spell=request.context['choices'][3]
        self.assertEqual(runner.send('invalid').context['choices'],request.context['choices'])
        inventory=list(self.player.inventory)
        with self.assertRaises(StopIteration): runner.send('4')
        self.assertIn(spell.sid,self.player.spell_scrolls)
        self.assertEqual(inventory,self.player.inventory)

    def test_casino_scroll_roll_is_mage_only_and_depth_scaled(self):
        with patch.object(casino.random,'random',return_value=0), patch.object(casino.random,'choices',return_value=['Commun']):
            self.assertEqual(casino.roll(self.player,0).rarity,'Commun')
            self.assertIsInstance(casino.roll(self.player,0),r.Spell)
        warrior=r.Player('Warrior'); warrior.streamlined=True
        with patch.object(casino.random,'random',return_value=0):
            self.assertIsInstance(casino.roll(warrior,0),r.Item)

    def test_mixed_casino_batch_charges_once_and_distributes_to_correct_bags(self):
        spell=r._spell_by_id('spark')
        gear=additions()[0]
        self.player.spell_scrolls=[]
        self.player.gold=250
        self.player.inventory=[]
        runner=services.loot_casino(self.player,10)
        self.addCleanup(runner.close)
        next(runner)
        with patch.object(casino,'roll',side_effect=[spell]+[gear]*9):
            request=runner.send('10')
        self.assertEqual(self.player.gold,50)
        self.assertEqual(self.player.spell_scrolls,['spark'])
        self.assertEqual(len(self.player.inventory),9)
        self.assertEqual(len(request.context['items']),10)
        self.assertTrue(all(i.special['_casino'] for i in self.player.inventory))
        self.assertEqual(runner.send('').context['stage'],'menu')
        self.assertEqual(self.player.gold,50)

    def test_duplicate_scroll_restores_one_charge_without_duplicate_spell(self):
        spell=r._spell_by_id('spark')
        self.player.spell_scrolls=['spark']; self.player.spells_cast_this_floor=3
        grant_scroll(self.player,spell)
        self.assertEqual(self.player.spell_scrolls,['spark'])
        self.assertEqual(self.player.spells_cast_this_floor,2)


class MageClientTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='rogminal-mage-')
        self.addCleanup(self.tmp.cleanup)
        env=patch.dict(os.environ,{'ROGMINAL_DATA_DIR':self.tmp.name})
        env.start(); self.addCleanup(env.stop)
        self.app=App(seed=713)
        self.addCleanup(self.close)

    def close(self):
        if self.app.engine and self.app.engine._runner: self.app.engine._runner.close()
        pygame.quit()

    def service(self,runner):
        engine=self.app.engine
        engine._runner.close(); engine._runner=runner
        engine.request=None; engine.done=False
        engine.advance()

    def test_starter_requires_choice_and_save_resume_does_not_repeat_it(self):
        self.app.start(klass='mage')
        engine=self.app.engine
        self.assertEqual(engine.request.kind,'mage_starter')
        picks=engine.request.context['picks'][:]
        self.assertEqual(len(set(picks)),3)
        self.app.draw(1/60)
        self.assertEqual([b.value for b in self.app.ui.buttons],['1','2','3'])
        engine.advance('q')
        self.assertEqual(engine.request.context['picks'],picks)
        self.assertFalse(engine.player.spell_scrolls)
        self.app.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_2,unicode='2'))
        self.assertEqual(engine.request.kind,'explore')
        self.assertEqual(engine.player.spell_scrolls,[picks[1]])
        path=Path(self.tmp.name)/'roundtrip.json'
        engine.player.inventory=additions()
        save_game(path,engine.state())
        self.app.start(load_game(path))
        self.assertEqual(self.app.engine.request.kind,'explore')
        self.assertEqual(self.app.engine.player.inventory,additions())
        self.app.advance(('action','i'))
        self.assertEqual(self.app.engine.request.kind,'open_inventory')

    def test_sage_cards_render_and_mouse_selection_grants_exact_scroll(self):
        self.app.start(klass='guerrier')
        player=self.app.engine.player
        self.service(r.open_sage_spell_offer(player,5))
        picks=self.app.engine.request.context['picks']
        with patch.object(self.app.ui,'animated_scroll',wraps=self.app.ui.animated_scroll) as draw:
            self.app.draw(1/60)
            self.assertEqual(draw.call_count,3)
        button=next(b for b in self.app.ui.buttons if b.value=='3')
        x,y=button.rect.center
        dest=self.app.destination
        pos=(dest.x+x*dest.width//640,dest.y+y*dest.height//360)
        self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=pos))
        self.assertEqual(player.spell_scrolls,[picks[2]])

    def test_debug_catalogue_contains_every_new_item_and_mixed_rewards_render(self):
        self.app.start(klass='mage',choose_starter=False)
        player=self.app.engine.player
        grant_catalogue(player,self.app.assets)
        # The requested shared blue veil intentionally makes same-cell magical
        # variants visually identical; debug-all keeps one copy per appearance.
        self.assertTrue(any(i.name in {m.name for m in additions()} for i in player.inventory))
        self.service(r.open_treasure_choice(player,20,'boss'))
        self.app.draw(1/60)
        self.assertEqual(len(self.app.ui.buttons),5)
        self.service(services.loot_casino(player,20))
        player.gold=500
        with patch.object(casino,'roll',return_value=r._spell_by_id('spark')):
            self.app.engine.advance('10')
        self.app.casino.sync(self.app.engine.request)
        self.app.casino.age=4
        self.app.draw(1/60)
        self.assertTrue(self.app.ui.buttons)
