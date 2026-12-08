"""Transfer conserves base stats, curses, rune quantities and saved data."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from rogminal.core import rules as r, enchantments as e, save
from rogminal.core.engine import Engine


class EnchantmentTests(unittest.TestCase):
    def setUp(self):
        self.player=r.Player('Test')
        self.original=r.Item('Lame +1','weapon',5,9,2,.04,'Rare','',
                             {'pouv':3,'lifesteal':.10,'cursed':True,'unlucky':1})
        self.player.equip(self.original)
        self.target=r.Item('Plastron','armor',7,0,4,0,'Commun','',None)
        self.player.inventory=[self.target]

    def test_transfer_is_single_use_and_preserves_base_stats_and_curses(self):
        p=self.player
        base=(p.hp,p.max_hp,p.atk,p.defense,p.crit,p.gold)
        self.assertTrue(e.extract(p,('equipment','weapon'))[0])
        stripped=p.equipment['weapon']
        self.assertEqual(stripped,self.original._replace(special={'cursed':True,'unlucky':1}))
        self.assertEqual((p.hp,p.max_hp,p.atk,p.defense,p.crit,p.gold),base)
        self.assertNotIn('pouv',p.all_specials())
        self.assertFalse(e.extract(p,('equipment','weapon'))[0])
        self.assertEqual(len(p.enchantments),1)
        self.assertTrue(e.apply(p,('inventory',0),0)[0])
        self.assertFalse(e.apply(p,('inventory',0),0)[0])
        self.assertEqual(p.enchantments,[])
        self.assertEqual(p.inventory[0],self.target._replace(special=e.bonuses(self.original)))
        self.assertEqual(self.original.special['pouv'],3)
        self.assertIsNone(self.target.special)
        p.equip(p.inventory.pop(0))
        self.assertEqual(p.all_specials()['pouv'],3)
        self.assertTrue(e.extract(p,('equipment','armor'))[0])
        self.assertNotIn('pouv',p.all_specials())

    def test_existing_enchantment_and_negative_trait_cannot_be_overwritten(self):
        p=self.player
        p.enchantments=[{'name':'Test','bonuses':{'pouv':2}}]
        before=deepcopy(vars(p))
        self.assertFalse(e.apply(p,('equipment','weapon'),0)[0])
        self.assertEqual(vars(p),before)
        p.inventory[0]=self.target._replace(special={'pouv':-1})
        before=deepcopy(vars(p))
        self.assertFalse(e.apply(p,('inventory',0),0)[0])
        self.assertEqual(vars(p),before)

    def test_upgrade_does_not_amplify_transferable_bonus(self):
        upgraded=r.upgrade_item(self.original)
        self.assertEqual(upgraded.name,'Lame +2')
        self.assertGreater(upgraded.atk_bonus,self.original.atk_bonus)
        self.assertEqual(upgraded.special,self.original.special)
        self.assertIsNot(upgraded.special,self.original.special)

    def test_runes_and_large_floor_survive_save_and_reload(self):
        engine=Engine(412); engine.start()
        self.addCleanup(lambda:engine._runner.close())
        state=engine.state(); state['player']=self.player
        floor=r.Floor(0,graphical=True)
        state.update(floors={0:floor},cur=0,pos=floor.start)
        e.extract(self.player,('equipment','weapon'))
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json'
            save.save_game(path,state)
            loaded=save.load_game(path)
        self.assertEqual(loaded['player'].enchantments,self.player.enchantments)
        self.assertEqual(loaded['floors'][0].grid,floor.grid)
        self.assertTrue(e.apply(loaded['player'],('inventory',0),0)[0])
        self.assertEqual(loaded['player'].inventory[0].special,e.bonuses(self.original))
