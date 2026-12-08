"""Reviewed silhouettes and compatibility with equipment from the first pack."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import unittest
from copy import deepcopy

import pygame
from rogminal.core import rules, equipment, weapon_pack
from rogminal.core.engine import Engine
from rogminal.core.save import _encode, _decode
from rogminal.graphics.assets import AssetManager


class WeaponCorrectionTests(unittest.TestCase):
    def test_restored_items_use_previous_native_cells(self):
        assets=AssetManager()
        pool={i.name:i for i in equipment.graphical_pool()}
        for name,col,row in (('Hache de bûcheron',8,0),('Hache de garde',9,0),
                             ('Hache du volcan',10,0),('Hache du conquérant',0,1),
                             ('Bâton de noisetier',2,3),('Bâton de pèlerin',3,3),('Faux des ombres',7,2)):
            actual=assets.base_item(pool[name],2)
            source=assets._atlas('items').subsurface((col*16,row*16,16,16))
            self.assertEqual(pygame.image.tobytes(actual,'RGBA'),pygame.image.tobytes(source,'RGBA'),name)

    def test_corrected_catalogue_contains_no_retired_names(self):
        names={item.name for item in equipment.graphical_pool()}
        self.assertFalse(names & (weapon_pack.RENAMED.keys()|weapon_pack.RETIRED.keys()))
        self.assertTrue(set(weapon_pack.RENAMED.values())<=names)
        self.assertTrue(set(weapon_pack.RETIRED.values())<=names)
        self.assertFalse(any(name.startswith(('Carquois','Arbalète','Pioche','Boomerang')) for name in names))

    def test_saved_names_migrate_once_without_losing_stats_upgrades_or_runes(self):
        pool={item.name:item for item in equipment.graphical_pool()}
        for old,new in {**weapon_pack.RENAMED,**weapon_pack.RETIRED}.items():
            with self.subTest(old=old):
                original=pool[new]._replace(name=old.replace('’',"'")+' +2',atk_bonus=17,
                    special={'regen':3,'_casino':True},description='Ancienne description')
                player=rules.Player('Test')
                player.inventory=[original]
                player.equipment[original.slot]=original
                player.shop_stocks={'village':{'stock':[original],'depth':8}}
                original_stats=(player.hp,player.atk,player.defense,player.crit)
                equipment.migrate(player)
                item=player.inventory[0]
                self.assertEqual(item.name,new+' +2')
                self.assertEqual(item[1:7],original[1:7])
                self.assertEqual(item.special,original.special)
                self.assertEqual(player.equipment[original.slot],item)
                self.assertEqual(player.shop_stocks['village']['stock'],[item])
                self.assertEqual((player.hp,player.atk,player.defense,player.crit),original_stats)
                self.assertLessEqual(rules._sell_value(item),10)
                state=deepcopy(vars(player))
                equipment.migrate(player)
                self.assertEqual(vars(player),state)

    def test_engine_resume_migrates_saved_inventory_and_shop_stock(self):
        engine=Engine(42); engine.start()
        self.addCleanup(lambda: engine._runner.close())
        original=next(i for i in equipment.graphical_pool() if i.name=='Tonfa de fer')
        original=original._replace(name='Boomerang de fer +1')
        state=engine.state()
        state['player'].inventory=[original]
        state['player'].shop_stocks={'test':{'stock':[original]}}
        restored=_decode(_encode(state))
        engine.start(restored)
        self.assertEqual(engine.player.inventory[0].name,'Tonfa de fer +1')
        self.assertEqual(engine.player.shop_stocks['test']['stock'][0].name,'Tonfa de fer +1')
