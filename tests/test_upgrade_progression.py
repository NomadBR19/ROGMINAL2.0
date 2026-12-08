"""Uniform escalating reinforcement risk, legendary caps and save compatibility."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from rogminal.core import rules as r, services


class UpgradeProgressionTests(unittest.TestCase):
    def gear(self,level=0,rarity='Légendaire',cursed=False):
        return r.Item('Lame'+(f' +{level}' if level else ''),'weapon',2,5,1,.02,
                      rarity,'Test.',{'cursed':True} if cursed else None)

    def test_risk_doubles_by_level_for_every_rarity_and_curse(self):
        self.assertEqual(r.BALANCE['casino_upgrade_break_chance'],.02)
        for rarity in ('Commun','Rare','Épique','Légendaire','Étrange'):
            for cursed in (False,True):
                for level,risk in enumerate((.02,.04,.08,.16)):
                    with self.subTest(rarity=rarity,cursed=cursed,level=level):
                        self.assertEqual(r._upgrade_break_chance_for_item(self.gear(level,rarity,cursed),.02),risk)

    def test_legendary_is_capped_even_when_cursed_or_saved_above_cap(self):
        for cursed in (False,True):
            for level in (0,1,2,3,4,8):
                item=self.gear(level,cursed=cursed)
                self.assertEqual(r._item_upgrade_limit(item),4)
                self.assertEqual(r._can_upgrade_item(item),level<4)
                if level>=4:
                    player=r.Player('Test'); player.equip(item); player.gold=1000
                    before=deepcopy(vars(player))
                    with patch.object(r.random,'random') as roll:
                        result=r._casino_upgrade_equipped_item(player,'weapon',35,.02)
                    self.assertEqual(result['status'],'blocked_cap')
                    roll.assert_not_called()
                    self.assertEqual(vars(player),before)

    def test_existing_nonlegendary_caps_and_cursed_odditity_are_preserved(self):
        for rarity,cap in (('Commun',0),('Rare',1),('Épique',2),('Étrange',0)):
            self.assertEqual(r._item_upgrade_limit(self.gear(rarity=rarity)),cap)
        self.assertIsNone(r._item_upgrade_limit(self.gear(7,'Étrange',True)))
        self.assertEqual(r._upgrade_break_chance_for_item(self.gear(9999,'Étrange',True),.02),.9)

    def test_real_roll_uses_each_level_risk_and_charges_once(self):
        for level,risk in enumerate((.02,.04,.08,.16)):
            for value,status in ((risk-.00001,'broke'),(risk,'upgraded')):
                with self.subTest(level=level,value=value):
                    item=self.gear(level)
                    player=r.Player('Test'); player.equip(item); player.gold=1000
                    with patch.object(r.random,'random',return_value=value) as roll:
                        result=r._casino_upgrade_equipped_item(player,'weapon',35,.02)
                    roll.assert_called_once_with()
                    self.assertEqual(result['status'],status)
                    self.assertEqual(player.gold,965)
                    self.assertEqual(player.equipment['weapon'],r.upgrade_item(item) if status=='upgraded' else None)

    def test_service_displays_same_risk_as_roll_at_each_step(self):
        player=r.Player('Test'); player.equip(self.gear()); player.gold=1000
        service=services.enchant_equipment(player)
        self.addCleanup(service.close)
        next(service)
        for level,risk in enumerate((.02,.04,.08,.16)):
            confirm=service.send('1')
            self.assertEqual(confirm.context['break_chance'],risk)
            with patch.object(r.random,'random',return_value=1):
                result=service.send('o')
            self.assertEqual(r._item_upgrade_level(result.context['result']['new']),level+1)
            next_request=service.send('')
            self.assertEqual(next_request.context['stage'],'item')
        before=deepcopy(vars(player))
        self.assertEqual(service.send('1').context['stage'],'result')
        self.assertEqual(vars(player),before)
