"""Casino probabilities, committed purchases, wheel timing and readable cards."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
from collections import Counter
from copy import deepcopy
import math
import random
import tempfile
import unittest
from unittest.mock import patch

import pygame
from rogminal.app import App
from rogminal.core import casino, rules, services
from rogminal.ui.casino import CasinoUI


class CasinoUpdateTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env=patch.dict(os.environ,{'ROGMINAL_DATA_DIR':temp.name})
        env.start(); self.addCleanup(env.stop)
        self.app=App(seed=17)
        self.app.start(klass='guerrier')
        self.app.transition=0
        self.player=self.app.engine.player
        self.addCleanup(self.close)

    def close(self):
        self.app.engine._runner.close()
        pygame.quit()

    def enter(self,depth=0):
        engine=self.app.engine
        engine._runner.close()
        engine._runner=services.loot_casino(self.player,depth)
        engine.request=None; engine.done=False
        engine.advance()
        self.app.draw(1/60)

    def test_casino_progression_is_bounded_and_early_epic_is_possible_but_exceptional(self):
        previous=(0,0,0)
        for depth in range(151):
            weights=casino.weights(depth)
            self.assertAlmostEqual(sum(weights),100)
            self.assertTrue(all(w>=0 for w in weights))
            chances=tuple(sum(weights[i:]) for i in (1,2,3))
            self.assertTrue(all(a<=b+1e-10 for a,b in zip(previous,chances)))
            previous=chances
        self.assertEqual(casino.weights(0),(93.8,6,.2,0))
        self.assertEqual(casino.weights(10000),casino.weights(100))
        state=random.getstate(); self.addCleanup(random.setstate,state)
        random.seed(714)
        counts=Counter(casino.roll(self.player,0).rarity for _ in range(20000))
        self.assertGreater(counts['Commun']/20000,.925)
        self.assertAlmostEqual(counts['Rare']/20000,.06,delta=.008)
        self.assertIn(counts['Épique'],range(15,70))
        self.assertEqual(counts['Légendaire'],0)

    def test_village_uses_deepest_floor_and_insufficient_gold_does_not_roll(self):
        self.player.max_depth_reached=20
        self.player.gold=19
        self.enter(-1)
        self.assertEqual(self.app.engine.request.context['odds'],casino.weights(20))
        state=self.app.engine._rng_state
        with patch.object(casino,'roll',side_effect=AssertionError('Unpaid roll')):
            self.app.advance('1')
        self.assertEqual(self.player.gold,19)
        self.assertEqual(self.app.engine._rng_state,state)
        self.assertFalse(self.app.casino.accepts(self.app.engine.request))

    def test_wheel_cannot_double_charge_skip_or_reroll_and_reveals_exact_prize(self):
        self.player.gold=100
        self.enter(5)
        before=len(self.player.inventory)
        self.app.advance('1')
        request=self.app.engine.request
        item=request.context['item']
        rng=self.app.engine._rng_state
        self.assertEqual((self.player.gold,len(self.player.inventory)),(80,before+1))
        self.assertFalse(any(item.name in entry[0] for entry in self.app.loot_notices))
        for value in ('1','','q'):
            self.app.advance(value)
            self.assertIs(self.app.engine.request,request)
        for key in (pygame.K_RETURN,pygame.K_ESCAPE):
            self.app.event(pygame.event.Event(pygame.KEYDOWN,key=key,unicode=''))
            self.app.event(pygame.event.Event(pygame.KEYUP,key=key))
        self.assertIs(self.app.engine.request,request)
        with patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.draw(.05)
        self.assertNotIn(item.name,[str(call.args[0]) for call in text.call_args_list])
        self.assertFalse(self.app.ui.buttons)
        for _ in range(60): self.app.draw(.05)
        self.assertFalse(self.app.casino.blocking(request))
        self.assertEqual(self.app.engine._rng_state,rng)
        self.assertEqual((self.player.gold,len(self.player.inventory)),(80,before+1))
        self.assertTrue(any(b.label=='Continuer' for b in self.app.ui.buttons))
        self.app.advance('')
        self.assertEqual(self.app.engine.request.context['stage'],'menu')
        self.app.advance('1')
        self.assertEqual(self.player.gold,60)
        self.assertTrue(self.app.casino.blocking(self.app.engine.request))

    def test_pointer_lands_inside_actual_prize_sector_for_every_rarity(self):
        self.enter(30)
        for rarity in casino.RARITIES:
            prize=next(i for i in rules.ALL_ITEMS if i.rarity==rarity)
            with patch.object(casino,'roll',return_value=prize):
                self.player.gold=20
                self.app.advance('1')
            request=self.app.engine.request
            self.app.casino.sync(request)
            self.app.casino.age=CasinoUI.DURATION
            pointer=(-math.pi/2-self.app.casino.rotation(request))%math.tau
            actual=next(name for name,start,end in self.app.casino.sectors(request.context['odds']) if start<=pointer<end)
            self.assertEqual(actual,rarity)
            self.app.advance('')

    def test_spin_starts_at_displayed_angle_and_moves_forward_to_a_stable_stop(self):
        self.player.gold=100
        self.enter(10)
        for _ in range(12): self.app.draw(.1)
        wheel=self.app.casino
        start=wheel.rotation(self.app.engine.request)%math.tau
        self.app.advance('1')
        request=self.app.engine.request
        wheel.sync(request)
        self.assertAlmostEqual(wheel.rotation(request),start)
        angles=[]
        for frame in range(101):
            wheel.age=wheel.DURATION*frame/100
            angles.append(wheel.rotation(request))
        self.assertTrue(all(a<b for a,b in zip(angles,angles[1:])))
        self.assertGreaterEqual(angles[-1]-angles[0],4*math.tau)
        wheel.age=wheel.DURATION+1
        self.assertEqual(wheel.rotation(request),angles[-1])
        self.app.draw(0)
        end=wheel.rotation(request)%math.tau
        self.app.advance('')
        wheel.sync(self.app.engine.request)
        self.assertAlmostEqual(wheel.rotation(self.app.engine.request),end)

    def test_casino_rolls_do_not_mutate_catalogue_or_grant_reinforcement(self):
        original=deepcopy(rules.ALL_ITEMS)
        for depth in (0,5,20,100):
            item=casino.roll(self.player,depth)
            self.assertEqual(rules._item_upgrade_level(item),0)
        self.assertEqual(rules.ALL_ITEMS,original)

    def test_ten_purchases_commit_once_and_reveal_all_items(self):
        self.player.gold=240
        self.enter(20)
        before=len(self.player.inventory)
        prizes=[rules.COMMON_ITEMS[0]]*7+[rules.RARE_ITEMS[0]]*2+[rules.EPIC_ITEMS[0]]
        with patch.object(casino,'roll',side_effect=prizes) as roll:
            self.app.advance('10')
            request=self.app.engine.request
            self.assertEqual(roll.call_count,10)
            self.assertEqual(self.player.gold,40)
            self.assertEqual(len(self.player.inventory),before+10)
            self.assertEqual(request.context['item'].rarity,'Épique')
            self.assertEqual([i.name for i in request.context['items']],[i.name for i in prizes])
            for item in request.context['items']:
                self.assertTrue(item.special['_casino'])
                self.assertLessEqual(rules._sell_value(item),10)
                self.assertFalse(services.recyclable(item))
            rng=self.app.engine._rng_state
            for value in ('10','1','','q'): self.app.advance(value)
            self.assertIs(self.app.engine.request,request)
            for _ in range(60): self.app.draw(.05)
            self.assertEqual(self.app.engine._rng_state,rng)
            self.assertEqual(roll.call_count,10)
            self.assertEqual(len(self.app.ui.buttons),1)
            self.app.advance('')
            self.assertEqual(self.app.engine.request.context['stage'],'menu')
            self.assertEqual(len(self.player.inventory),before+10)

    def test_ten_purchases_do_not_partially_charge_or_roll_when_unaffordable(self):
        self.player.gold=199
        self.enter(5)
        before=list(self.player.inventory)
        rng=self.app.engine._rng_state
        with patch.object(casino,'roll',side_effect=AssertionError('Unpaid roll')):
            self.app.advance('10')
        self.assertEqual(self.player.gold,199)
        self.assertEqual(self.player.inventory,before)
        self.assertEqual(self.app.engine._rng_state,rng)
        self.assertFalse(self.app.casino.accepts(self.app.engine.request))

    def test_batch_uses_same_ten_independent_rolls_as_single_purchases(self):
        self.player.gold=200
        self.enter(20)
        state=self.app.engine._rng_state
        outside=random.getstate()
        try:
            random.setstate(state)
            expected=[casino.roll(self.player,20) for _ in range(10)]
            expected_state=random.getstate()
        finally:
            random.setstate(outside)
        self.app.advance('10')
        actual=self.app.engine.request.context['items']
        self.assertEqual([(i.name,i.rarity) for i in actual],[(i.name,i.rarity) for i in expected])
        self.assertEqual(self.app.engine._rng_state,expected_state)

    def test_event_cards_are_dark_while_vitals_keep_their_transparency(self):
        surface=pygame.Surface((200,100))
        surface.fill((255,255,255))
        self.app.ui.begin(surface)
        self.app.ui.translucent_panel((0,0,80,80))
        self.app.ui.translucent_panel((100,0,80,80),opacity=65)
        self.assertLess(max(surface.get_at((40,40))[:3]),65)
        self.assertGreater(min(surface.get_at((140,40))[:3]),170)


if __name__=='__main__': unittest.main()
