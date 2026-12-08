"""Progressive permanent costs, reduced resale and weighted life-steal loot."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import random
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from rogminal.core import rules as r, services as s, enchantments as e, equipment, save
from rogminal.core.engine import Engine


class ProgressiveFragmentTests(unittest.TestCase):
    def setUp(self):
        self.p=r.Player('Test'); self.p.streamlined=True
        self.p.consumables=[]
        self.fragment=r.GEM_FRAGMENT_POOL[0]
        state=random.getstate(); self.addCleanup(random.setstate,state)

    def test_cost_increases_globally_across_fragment_types_and_rarities(self):
        for index,fragment in enumerate(r.GEM_FRAGMENT_POOL):
            r._add_consumable(self.p,fragment,5+index)
            self.assertEqual(s.fragment_cost(self.p),5+index)
            self.assertTrue(s.convert_fragments(self.p,fragment)[0])
            self.assertEqual(r._consumable_total_count(self.p),0)
        self.assertEqual(s.fragment_cost(self.p),13)
        self.assertAlmostEqual(self.p.passive_specials['perm_frag_atk_pct'],.18)

    def test_bulk_conversion_equals_repeated_single_conversions_and_leaves_remainder(self):
        r._add_consumable(self.p,self.fragment,99)
        single=deepcopy(self.p)
        self.assertEqual(s.fragment_quote(self.p,99,True),(10,95))
        self.assertTrue(s.convert_fragments(self.p,self.fragment,True)[0])
        for _ in range(10): self.assertTrue(s.convert_fragments(single,self.fragment)[0])
        self.assertEqual(vars(self.p),vars(single))
        self.assertEqual(r._consumable_total_count(self.p),4)
        self.assertEqual(s.fragment_cost(self.p),15)
        before=deepcopy(vars(self.p))
        self.assertFalse(s.convert_fragments(self.p,self.fragment,True)[0])
        self.assertEqual(vars(self.p),before)

    def test_quote_covers_cost_boundaries_and_large_saved_stacks(self):
        for count in (0,1,25,150):
            self.p.fragment_permanents_bought=count
            cost=5+count
            for available in (0,cost-1,cost,cost*2,99,10000):
                n,spent=s.fragment_quote(self.p,available,True)
                self.assertLessEqual(spent,available)
                self.assertGreater(spent+cost+n,available)
                self.assertEqual(spent,n*(2*cost+n-1)//2)

    def test_cost_survives_save_and_old_saves_start_at_five(self):
        engine=Engine(13); engine.start()
        self.addCleanup(lambda: engine._runner.close())
        player=engine.player
        self.assertEqual(s.fragment_cost(player),5)
        player.passive_specials['perm_frag_def_pct']=.30
        r._add_consumable(player,self.fragment,11)
        self.assertTrue(s.convert_fragments(player,self.fragment,True)[0])
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'save.json'
            save.save_game(path,engine.state())
            restored=save.load_game(path)
        engine.start(restored)
        self.assertEqual(s.fragment_cost(engine.player),7)
        self.assertEqual(engine.player.passive_specials['perm_frag_def_pct'],.30)

    def test_fragment_resale_is_low_and_bulk_sale_pays_exact_quantity(self):
        values={'Commun':3,'Rare':6,'Épique':10}
        for fragment in r.GEM_FRAGMENT_POOL:
            self.assertEqual(r._sell_value(fragment),values[fragment.rarity])
            self.assertLess(r._sell_value(fragment),r.price_of(fragment)//2)
        r._add_consumable(self.p,self.fragment,9)
        gold=self.p.gold
        _,qty,gain=r._sell_consumable_at(self.p,0,qty=4)
        self.assertEqual((qty,gain,self.p.gold),(4,12,gold+12))
        self.assertEqual(r._consumable_total_count(self.p),5)
        potion=r.CONSUMABLE_POOL[0]
        self.assertEqual(r._sell_value(potion),max(5,r.price_of(potion)//2))

    def test_enchantment_chance_is_exactly_one_percentage_point_lower(self):
        for rarity,old in {'Commun':.15,'Rare':.45,'Épique':.70,'Légendaire':1}.items():
            item=r.COMMON_ITEMS[0]._replace(rarity=rarity,special=None)
            self.assertAlmostEqual(e.CHANCES[rarity],old-.01)
            with patch.object(e.random,'random',return_value=e.CHANCES[rarity]-.0001):
                self.assertTrue(e.bonuses(e.roll(item,self.p)))
            with patch.object(e.random,'random',return_value=e.CHANCES[rarity]):
                self.assertIs(e.roll(item,self.p),item)

    def test_vampire_rune_has_about_one_quarter_the_other_runes_weight(self):
        item=r.COMMON_ITEMS[0]._replace(special=None)
        random.seed(309)
        with patch.object(e.random,'random',return_value=0):
            count=sum(bool((e.roll(item,self.p).special or {}).get('lifesteal')) for _ in range(20000))
        self.assertAlmostEqual(count/20000,.25/14.25,delta=.004)

    def test_innate_lifesteal_has_reduced_weight_without_modifying_the_item(self):
        vampire=next(i for i in r.EPIC_ITEMS if (i.special or {}).get('lifesteal'))
        ordinary=vampire._replace(name='Sans vol de vie',special=None)
        before=deepcopy(vampire)
        random.seed(13)
        count=sum(equipment.choose([vampire,ordinary],self.p)==vampire for _ in range(10000))
        self.assertAlmostEqual(count/10000,.2,delta=.015)
        self.assertEqual(vampire,before)
        self.assertIs(e.roll(vampire,self.p),vampire)
