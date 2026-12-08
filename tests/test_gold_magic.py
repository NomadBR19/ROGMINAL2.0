"""Gold spells cannot bypass their shared cooldown through UI, mana or saves."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')

from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import pygame
from rogminal.app import App
from rogminal.core import favorites, gold_magic, rules
from rogminal.core.engine import Engine
from rogminal.core.save import save_game, load_game


class GoldMagicTests(unittest.TestCase):
    def setUp(self):
        rng=random.getstate()
        self.addCleanup(random.setstate,rng)
        self.engine=Engine(42)
        self.engine.start()
        self.addCleanup(lambda:self.engine._runner.close())
        self.player=self.engine.player
        rules.apply_player_class_choice(self.player,'mage')
        self.player.level=10
        self.player.spellbook_unlocked=True
        self.player.spell_scrolls=['gild_touch','prospection','mending']

    def travel(self,stair,choice):
        state=self.engine.state()
        floor=state['village'] if state['cur']==-1 else state['floors'][state['cur']]
        state['pos']=getattr(floor,stair)
        self.engine.start(state)
        self.engine.advance(('action','e'))
        self.engine.advance(choice)
        self.assertEqual(self.engine.request.kind,'explore')

    def test_gold_gains_are_halved_and_power_is_capped(self):
        for sid,base in (('gild_touch',9),('prospection',12)):
            spell=rules._spell_by_id(sid)
            for mult,expected in ((1,base),(1.5,int(base*1.5)),(2,base*2),(10000,base*2)):
                with patch.object(rules,'_spell_power_mult',return_value=mult):
                    self.assertEqual(gold_magic.gain(self.player,spell),expected)
                    self.assertIn(f'+{expected} or',rules._spell_effect_details(spell,self.player))
            self.assertEqual(rules._spell_slot_cost(spell),2 if sid=='gild_touch' else 3)
        plain=rules.Player('Reference')
        spell=rules._spell_by_id('gild_touch')
        with patch.object(rules,'_spell_power_mult',return_value=4):
            self.assertEqual(gold_magic.gain(plain,spell),72)

    def test_cast_starts_shared_cooldown_and_failed_recasts_spend_nothing(self):
        p=self.player
        before=p.gold
        expected=gold_magic.gain(p,rules._spell_by_id('gild_touch'))
        self.engine.advance(('quick_spell',1))
        self.assertEqual((p.gold,p.spells_cast_this_floor,p.gold_spell_cd),(before+expected,2,3))
        snapshot=(p.gold,p.spells_cast_this_floor,self.engine._rng_state)
        for index in (1,2,1,2):
            self.engine.advance(('quick_spell',index))
            self.assertEqual((p.gold,p.spells_cast_this_floor,self.engine._rng_state),snapshot)
            self.assertEqual(p.gold_spell_cd,3)
        p.hp=p.max_hp-10
        self.engine.advance(('quick_spell',3))
        self.assertGreater(p.hp,p.max_hp-10)
        self.assertEqual(p.gold_spell_cd,3)

    def test_prospection_also_blocks_toucher_dore(self):
        p=self.player
        self.engine.advance(('quick_spell',2))
        self.assertEqual(p.spells_cast_this_floor,3)
        self.assertEqual(p.gold_spell_cd,3)
        before=(p.gold,p.spells_cast_this_floor)
        self.engine.advance(('quick_spell',1))
        self.assertEqual((p.gold,p.spells_cast_this_floor),before)

    def test_insufficient_mana_does_not_start_cooldown(self):
        p=self.player
        p.spells_cast_this_floor=rules._spell_cast_limit(p)
        before=p.gold
        self.engine.advance(('quick_spell',1))
        self.assertEqual(p.gold,before)
        self.assertEqual(gold_magic.remaining(p),0)

    def test_mana_potion_and_reset_do_not_clear_cooldown(self):
        self.engine.advance(('quick_spell',1))
        p=self.player
        potion=next(it for it in rules.CONSUMABLE_POOL if it.effect=='restore_spell_slots')
        status,_=rules._apply_consumable_effect(p,potion)
        self.assertEqual(status,'used')
        self.assertLess(p.spells_cast_this_floor,2)
        self.assertEqual(p.gold_spell_cd,3)
        p.reset_floor_magic()
        self.assertEqual(p.gold_spell_cd,3)
        before=p.gold
        self.engine.advance(('quick_spell',2))
        self.assertEqual(p.gold,before)

    def test_exactly_three_new_floors_required_even_after_village_and_reload(self):
        self.travel('down','1')
        self.engine.advance(('quick_spell',1))
        self.travel('down','1')
        self.assertEqual(self.engine.player.gold_spell_cd,2)
        self.travel('up','1')
        self.travel('down','4')
        self.travel('down','1')
        self.travel('down','1')
        self.assertEqual(self.engine.player.gold_spell_cd,2)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'save.json'
            save_game(path,self.engine.state())
            self.engine.start(load_game(path))
        self.assertEqual(self.engine.player.gold_spell_cd,2)
        self.travel('down','1')
        self.assertEqual(self.engine.player.gold_spell_cd,1)
        self.travel('down','1')
        self.assertEqual(self.engine.player.gold_spell_cd,0)
        before=self.engine.player.gold
        self.engine.advance(('quick_spell',2))
        self.assertGreater(self.engine.player.gold,before)
        self.assertEqual(self.engine.player.gold_spell_cd,3)

    def test_old_save_without_cooldown_loads_ready(self):
        self.assertFalse(hasattr(self.player,'gold_spell_cd'))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'legacy.json'
            save_game(path,self.engine.state())
            self.engine.start(load_game(path))
        self.assertEqual(gold_magic.remaining(self.engine.player),0)
        self.engine.advance(('quick_spell',1))
        self.assertEqual(self.engine.player.gold_spell_cd,3)

    def test_favorites_and_spellbook_show_and_disable_shared_recharge(self):
        p=self.player
        for sid in gold_magic.SPELL_IDS: favorites.toggle_spell(p,sid)
        self.engine.advance(('quick_spell',1))
        for entry in favorites.entries(p):
            self.assertFalse(entry['usable'])
            self.assertIn('3',entry['reason'])
            self.assertIn('3/3',entry['description'])
            with patch.object(self.engine,'advance') as advance:
                self.assertFalse(favorites.activate(self.engine,entry['token'])[0])
                advance.assert_not_called()
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'ROGMINAL_DATA_DIR':d}):
            app=App(seed=1)
            self.addCleanup(pygame.quit)
            app.start(self.engine.state())
            self.addCleanup(lambda:app.engine._runner.close())
            app.advance(('action','m'))
            for selected in (0,1):
                app.magic.selected=selected
                app.draw(1/60)
                button=next(b for b in app.ui.buttons if b.label=='Lancer')
                self.assertFalse(button.enabled)
                self.assertIn('recharge',button.tip)


if __name__=='__main__': unittest.main()
