"""Real client flows for sales, batch workshops and reinforcement cards."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')

from copy import deepcopy
import random
import tempfile
import unittest
from unittest.mock import patch
import pygame
from rogminal.app import App
from rogminal.core import rules as r, enchantments, services
from rogminal.ui.upgrade import UpgradeUI


class WorkshopUpdateTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env=patch.dict(os.environ,{'ROGMINAL_DATA_DIR':temp.name})
        env.start(); self.addCleanup(env.stop)
        self.app=App(seed=112)
        self.app.start(klass='mage')
        self.app.advance('1')
        self.app.transition=0
        self.p=self.app.engine.player
        self.addCleanup(self.close)

    def close(self):
        self.app.engine._runner.close()
        pygame.quit()

    def service(self,runner):
        e=self.app.engine
        e._runner.close(); e._runner=runner
        e.request=None; e.done=False
        e.presentation.combat=None; e.presentation.clear()
        e.advance(); self.app.draw(1/60)

    def click(self,value,ticks=1000):
        self.app.draw(1/60)
        button=next(b for b in self.app.ui.buttons if b.value==value and b.enabled)
        dest=self.app.destination; scale=dest.width//640
        x,y=button.rect.center
        with patch('pygame.time.get_ticks',return_value=ticks):
            self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=(dest.x+x*scale,dest.y+y*scale)))
        self.app.draw(1/60)

    def gear(self):
        return r.Item('Lame de test','weapon',2,5,1,.02,'Rare','Une lame.',{'pouv':2})

    def test_equipped_details_show_bonus_without_removal_comparison(self):
        item=self.gear(); self.p.equip(item)
        self.app.advance(('action','i')); self.app.draw(1/60)
        self.click(('@tab',2))
        with patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.draw(1/60)
        labels=[str(c.args[0]) for c in text.call_args_list]
        self.assertIn('BONUS APPORTÉS',labels)
        self.assertIn('+5',labels)
        self.assertNotIn('SI RETIRÉ',labels)
        self.assertNotIn('-5',labels)
        with patch.object(r,'preview_delta',side_effect=AssertionError('Removal comparison')):
            self.click(('@item_details',))

    def test_checked_gear_sale_and_consumable_double_click_sell_only_selected(self):
        first=self.gear(); second=first._replace(name='Autre lame')
        self.p.inventory=[first,second]
        potion=r.Consumable('Potion de test','heal',8,'Commun','Soin.')
        self.p.consumables=[{'item':potion,'qty':3}]
        self.service(r.open_shop(self.p,2))
        self.click(('@tab',1),500)
        gold=self.p.gold
        self.click(('@sell_pick',0,1),1000)
        self.assertEqual(self.p.gold,gold)
        confirm=next(button.value for button in self.app.ui.buttons
                     if isinstance(button.value,tuple) and button.value[0]=='@confirm_action')
        self.click(confirm,1150)
        self.click(('@execute_confirm','vs:1'),1200)
        self.assertEqual(self.p.inventory,[second])
        self.assertEqual(self.p.gold,gold+r._sell_value(first))
        self.click(('@tab',2),1500)
        gold=self.p.gold
        self.click(('@select',0),2000); self.click(('@select',0),2100)
        self.assertEqual(r._consumable_total_count(self.p),2)
        self.assertGreater(self.p.gold,gold)
        self.click(('@select',0),2190)
        self.assertEqual(r._consumable_total_count(self.p),2)

    def test_recycle_selection_across_pages_only_removes_chosen_items(self):
        items=[self.gear()._replace(name=f'Objet {i}') for i in range(9)]
        casino=items[0]._replace(name='Casino',special={'_casino':True})
        self.p.inventory=[casino]+items
        self.service(r.open_recycling_workshop(self.p))
        self.click(('@recycle_pick',0,2))
        self.click(('@page',1))
        self.click(('@recycle_pick',8,10))
        self.assertEqual(self.app.management.recycle,{2,10})
        self.click('2,10')
        self.assertEqual(self.app.engine.request.site,1703)
        self.app.advance('o')
        self.assertEqual(self.p.inventory,[casino]+items[1:8])
        self.assertEqual(r._consumable_total_count(self.p),2)

    def test_batch_extract_keeps_base_stats_curses_reinforcement_and_other_items(self):
        item=self.gear()._replace(name='Lame +1',special={'pouv':2,'cursed':True,'_casino':True,'dodge':-.1})
        self.p.equip(item)
        self.p.inventory=[self.gear(),self.gear()._replace(special=None)]
        self.p.enchantments=[]
        stats=(self.p.hp,self.p.max_hp,self.p.atk,self.p.defense,self.p.crit)
        result=enchantments.extract_many(self.p,[('equipment','weapon'),('inventory',0),('equipment','weapon')])
        self.assertTrue(result[0])
        self.assertEqual(len(self.p.enchantments),2)
        self.assertEqual(self.p.equipment['weapon'].special,{'cursed':True,'_casino':True,'dodge':-.1})
        self.assertEqual(self.p.equipment['weapon'].name,'Lame +1')
        self.assertIsNone(self.p.inventory[0].special)
        self.assertEqual((self.p.hp,self.p.max_hp,self.p.atk,self.p.defense,self.p.crit),stats)
        before=deepcopy((self.p.inventory,self.p.equipment,self.p.enchantments))
        self.assertFalse(enchantments.extract_many(self.p,[('inventory',1),('inventory',99)])[0])
        self.assertEqual((self.p.inventory,self.p.equipment,self.p.enchantments),before)

    def test_batch_extract_rejects_stale_selection_atomically(self):
        self.p.inventory=[self.gear(),self.gear()._replace(special=None)]
        self.p.enchantments=[]
        before=deepcopy(self.p.inventory)
        self.assertFalse(enchantments.extract_many(self.p,[('inventory',0),('inventory',1)])[0])
        self.assertEqual(self.p.inventory,before)
        self.assertEqual(self.p.enchantments,[])

    def test_enchantment_check_all_includes_other_pages_and_excludes_plain_items(self):
        self.p.equipment={slot:None for slot in self.p.equipment}
        self.p.inventory=[self.gear()._replace(name=f'Objet {i}') for i in range(10)]+[self.gear()._replace(special=None)]
        self.p.enchantments=[]
        self.app.dispatch('@enchantments')
        self.click(('@rune_item',0)); self.click(('@rune_page',1))
        self.click(('@rune_item',7))
        self.assertEqual(self.app.enchantments.selection,{('inventory',0),('inventory',7)})
        self.click(('@rune_all',))
        self.assertEqual(len(self.app.enchantments.selection),10)
        self.click(('@rune_extract',))
        self.assertEqual(len(self.p.enchantments),10)
        self.assertEqual(len(self.p.inventory),11)
        self.assertFalse(self.app.enchantments.selection)

    def test_consumable_picker_icons_effects_and_second_page_action(self):
        self.p.max_hp=500; self.p.hp=300
        self.p.consumables=[{'item':r.Consumable(f'Soin {i}','heal',10+i,'Commun','Soin.'),'qty':2} for i in range(7)]
        self.service(r.fight(self.p,1))
        self.app.engine.presentation.combat['monster'].hp=999
        self.click('4')
        with patch.object(self.app.ui.assets,'item',wraps=self.app.ui.assets.item) as icon, patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.draw(1/60)
        self.assertTrue(any(c.args[0]==self.p.consumables[0]['item'] and c.args[1]==3 for c in icon.call_args_list))
        self.assertIn('Restaure 10 PV.',[c.args[0] for c in text.call_args_list])
        self.click(('@combat_page',1))
        self.click(('@combat_consumable',5))
        self.assertEqual([s['qty'] for s in self.p.consumables],[2]*7)
        self.click('6')
        self.assertEqual([s['qty'] for s in self.p.consumables],[2,2,2,2,2,1,2])
        self.assertEqual(self.app.engine.request.kind,'fight')

    def test_summon_cannot_be_dismissed_by_combat_button_or_command(self):
        self.p.summon=r._create_horde(self.p,count=3)
        self.service(r.fight(self.p,1))
        self.assertFalse(any(b.value=='r' for b in self.app.ui.buttons))
        before=deepcopy(self.p.summon); hp=self.p.hp
        self.app.advance('r')
        self.assertEqual(self.p.summon,before)
        self.assertEqual(self.p.hp,hp)
        self.assertEqual(self.app.engine.request.kind,'fight')

    def consumable_fight(self,qty=2):
        self.p.max_hp=500; self.p.hp=300
        self.p.consumables=[{'item':r.Consumable(f'Soin {i}','heal',10+i,'Commun','Soin.'),'qty':qty} for i in range(2)]
        self.service(r.fight(self.p,1))
        self.app.engine.presentation.combat['monster'].hp=999
        turn=self.app.engine.request.context['turn_idx']
        self.click('4')
        return turn

    def test_consumable_single_click_only_selects_and_cancel_resets_selection(self):
        self.consumable_fight()
        request=self.app.engine.request
        hp=self.p.hp
        self.assertFalse(next(b for b in self.app.ui.buttons if b.label=='Utiliser').enabled)
        self.click(('@combat_consumable',0),1000)
        self.assertIs(self.app.engine.request,request)
        self.assertEqual(self.p.hp,hp)
        self.assertEqual(r._consumable_total_count(self.p),4)
        self.assertTrue(next(b for b in self.app.ui.buttons if b.label=='Utiliser').enabled)
        self.click('q',1100)
        self.click('4',1150)
        self.assertFalse(next(b for b in self.app.ui.buttons if b.label=='Utiliser').enabled)
        self.click(('@combat_consumable',0),1200)
        self.assertEqual(r._consumable_total_count(self.p),4)

    def test_consumable_use_button_consumes_exactly_one_turn_and_unit(self):
        turn=self.consumable_fight()
        self.click(('@combat_consumable',1),1000)
        self.click('2',1200)
        self.assertEqual([s['qty'] for s in self.p.consumables],[2,1])
        self.assertEqual(self.app.engine.request.kind,'fight')
        self.assertEqual(self.app.engine.request.context['turn_idx'],turn+1)

    def test_consumable_double_click_requires_same_item_and_ignores_third_click(self):
        turn=self.consumable_fight(qty=1)
        self.click(('@combat_consumable',0),1000)
        self.click(('@combat_consumable',1),1100)
        self.assertEqual(r._consumable_total_count(self.p),2)
        button=next(b for b in self.app.ui.buttons if b.value==('@combat_consumable',1))
        point=button.rect.center
        self.click(('@combat_consumable',1),1200)
        self.assertEqual(len(self.p.consumables),1)
        self.assertEqual(self.p.consumables[0]['item'].name,'Soin 0')
        self.assertEqual(self.app.engine.request.kind,'fight')
        self.assertEqual(self.app.engine.request.context['turn_idx'],turn+1)
        hp=self.p.hp
        dest=self.app.destination; scale=dest.width//640
        with patch('pygame.time.get_ticks',return_value=1280):
            self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,
                           pos=(dest.x+point[0]*scale,dest.y+point[1]*scale)))
        self.assertEqual(r._consumable_total_count(self.p),1)
        self.assertEqual(self.app.engine.request.context['turn_idx'],turn+1)
        self.assertEqual(self.p.hp,hp)

    def test_merchant_services_show_native_scroll_key_and_spell_effect(self):
        self.p.gold=1000
        self.service(r.open_shop(self.p,12))
        self.app.engine.request.context['shop_spell_sid']='spark'
        self.click(('@tab',3))
        with patch.object(self.app.ui.assets,'sprite',wraps=self.app.ui.assets.sprite) as sprite, patch.object(self.app.ui,'wrap',wraps=self.app.ui.wrap) as wrap, patch.object(self.app.ui,'animated_scroll',wraps=self.app.ui.animated_scroll) as scroll:
            self.app.draw(1/60)
        self.assertIn(('key',5),[c.args for c in sprite.call_args_list])
        scroll.assert_called_once_with(r._spell_by_id('spark').rarity,(337,145),4)
        self.assertTrue(any('Combat' in str(c.args[0]) and 'dégâts' in str(c.args[0]) for c in wrap.call_args_list))
        assets=self.app.ui.assets
        self.assertEqual(pygame.image.tobytes(assets.sprite('scroll',2),'RGBA'),
                         pygame.image.tobytes(assets._atlas('wizard').subsurface((16,32,16,16)),'RGBA'))

    def test_guarded_upgrade_preserves_item_and_consumes_one_fragment(self):
        item=self.gear()._replace(special={'cursed':True,'pouv':2})
        self.p.equip(item); self.p.gold=500
        self.p.consumables=[{'item':r.GEM_FRAGMENT_POOL[0],'qty':2}]
        self.service(services.enchant_equipment(self.p))
        self.click('1'); self.click('o')
        self.assertEqual(self.app.engine.request.context['stage'],'guard')
        with patch.object(r.random,'random',return_value=0): self.click('o')
        self.assertEqual(self.app.engine.request.context['result']['status'],'guarded')
        self.assertEqual(self.p.equipment['weapon'],item)
        self.assertEqual(r._consumable_total_count(self.p),1)

    def test_upgrade_preview_matches_actual_and_cap_is_disabled(self):
        item=self.gear()
        self.p.equip(item); self.p.gold=500
        self.service(services.enchant_equipment(self.p))
        with patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.draw(1/60)
        self.assertIn('+5 → +6',[c.args[0] for c in text.call_args_list])
        self.click('1')
        before=self.p.gold
        with patch.object(r.random,'random',return_value=1): self.click('o')
        self.assertEqual(self.p.equipment['weapon'],r.upgrade_item(item))
        self.assertEqual(self.p.gold,before-35)
        self.assertEqual(self.app.engine.request.context['result']['status'],'upgraded')
        self.app.elapsed+=UpgradeUI.DURATION/self.app.settings['animation_speed']+.01
        self.click('')
        self.assertFalse(next(b for b in self.app.ui.buttons if b.value=='1').enabled)

    def test_broken_upgrade_animates_without_mutating_items_or_random_state(self):
        item=self.gear(); self.p.equip(item); self.p.gold=500
        self.service(services.enchant_equipment(self.p))
        self.click('1')
        with patch.object(r.random,'random',return_value=0): self.click('o')
        self.assertEqual(self.app.engine.request.context['result']['status'],'broke')
        self.assertIsNone(self.p.equipment['weapon'])
        ui=self.app.ui
        state=random.getstate(); source=pygame.image.tobytes(ui.assets.item(item,8),'RGBA')
        frames=[]
        for age in (0,.5,1):
            ui.surface.fill((0,0,0))
            UpgradeUI.shatter(ui,item,age)
            frames.append(pygame.image.tobytes(ui.surface,'RGB'))
        self.assertEqual(len(set(frames)),3)
        self.assertEqual(source,pygame.image.tobytes(ui.assets.item(item,8),'RGBA'))
        self.assertEqual(random.getstate(),state)

    def test_success_animation_changes_frames_without_mutating_assets_or_rng(self):
        self.app.draw(0)
        old=self.gear(); new=r.upgrade_item(old); ui=self.app.ui
        state=random.getstate()
        sources=[pygame.image.tobytes(ui.assets.item(item,8),'RGBA') for item in (old,new)]
        for guarded in (False,True):
            frames=[]
            for age in (0,.4,.75,1.25):
                ui.surface.fill((0,0,0))
                UpgradeUI.evolve(ui,old,new,age,guarded=guarded)
                frames.append(pygame.image.tobytes(ui.surface,'RGB'))
            self.assertEqual(len(set(frames)),4)
        self.assertEqual(sources,[pygame.image.tobytes(ui.assets.item(item,8),'RGBA') for item in (old,new)])
        self.assertEqual(random.getstate(),state)

    def test_result_cannot_be_dismissed_by_mouse_keyboard_or_escape_mid_animation(self):
        for roll,status in ((1,'upgraded'),(0,'broke')):
            with self.subTest(status=status):
                self.p.equip(self.gear()); self.p.gold=500
                self.service(services.enchant_equipment(self.p))
                self.click('1')
                with patch.object(r.random,'random',return_value=roll): self.click('o')
                request=self.app.engine.request
                self.assertEqual(request.context['result']['status'],status)
                self.assertFalse(next(b for b in self.app.ui.buttons if b.value=='').enabled)
                gold=self.p.gold
                button=next(b for b in self.app.ui.buttons if b.value=='')
                dest=self.app.destination; scale=dest.width//640
                x,y=button.rect.center
                self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=(dest.x+x*scale,dest.y+y*scale)))
                for key in (pygame.K_RETURN,pygame.K_SPACE,pygame.K_ESCAPE):
                    self.app.event(pygame.event.Event(pygame.KEYDOWN,key=key,unicode=''))
                    self.app.event(pygame.event.Event(pygame.KEYUP,key=key))
                self.app.advance('')
                self.assertIs(self.app.engine.request,request)
                self.assertEqual(self.p.gold,gold)
                self.app.elapsed+=UpgradeUI.DURATION/self.app.settings['animation_speed']+.01
                self.app.draw(0)
                self.click('')
                self.assertEqual(self.app.engine.request.context['stage'],'item')

    def test_success_reveals_new_stats_after_animation_without_map_effect_overlay(self):
        item=self.gear(); self.p.equip(item); self.p.gold=500
        self.service(services.enchant_equipment(self.p))
        self.click('1')
        with patch.object(r.random,'random',return_value=1): self.click('o')
        for age,expected in ((0,item),(UpgradeUI.DURATION+.01,r.upgrade_item(item))):
            self.app.elapsed=self.app.upgrade.started/self.app.settings['animation_speed']+age/self.app.settings['animation_speed']
            with patch.object(self.app.upgrade,'card',wraps=self.app.upgrade.card) as card, patch.object(self.app.effects,'draw') as effects:
                self.app.draw(0)
            self.assertEqual(card.call_args.args[1],expected)
            effects.assert_not_called()


if __name__=='__main__': unittest.main()
