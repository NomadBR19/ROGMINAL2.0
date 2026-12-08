"""Updated workshop, loot presentation and service transactions."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')

import tempfile
import unittest
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch
import pygame
from rogminal.app import App
from rogminal.core import rules as r, services, magic, favorites, save
from rogminal.core.protocol import Request
from rogminal.ui.widgets import RARITY


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env=patch.dict(os.environ,{'ROGMINAL_DATA_DIR':self.temp.name})
        env.start(); self.addCleanup(env.stop)
        self.app=App(seed=23)
        self.app.start(klass='mage')
        self.app.advance('1')
        self.app.transition=0
        self.p=self.app.engine.player
        self.p.consumables=[]
        self.addCleanup(self.close)

    def close(self):
        self.app.engine._runner.close()
        pygame.quit()

    def service(self, runner):
        engine=self.app.engine
        engine._runner.close()
        engine._runner=runner
        engine.request=None
        engine.advance()

    def test_old_fragments_merge_and_favorites_survive_save(self):
        item=r.GEM_FRAGMENT_POOL[0]
        old=item._replace(name='Éclat de grenat')
        favorites.toggle_consumable(self.p,old)
        self.p.consumables=[{'item':old,'qty':4},{'item':item,'qty':3}]
        path=Path(self.temp.name)/'legacy.json'
        save.save_game(path,self.app.engine.state())
        restored=save.load_game(path)['player']
        stacks=r._consumable_stacks(restored)
        self.assertEqual(stacks,[{'item':item,'qty':7}])
        entry=next(e for e in favorites.entries(restored) if e['kind']=='consumable')
        self.assertEqual((entry['name'],entry['quantity']),(item.name,7))

    def test_conversion_spends_only_selected_lots_and_keeps_native_bonus(self):
        first,second=r.GEM_FRAGMENT_POOL[:2]
        r._add_consumable(self.p,first,12)
        r._add_consumable(self.p,second,7)
        self.assertTrue(services.convert_fragments(self.p,first)[0])
        self.assertEqual(self.p.consumables[0]['qty'],7)
        self.assertAlmostEqual(self.p.passive_specials['perm_frag_atk_pct'],.06)
        self.assertTrue(services.convert_fragments(self.p,first,True)[0])
        self.assertEqual([s['qty'] for s in self.p.consumables],[1,7])
        self.assertAlmostEqual(self.p.passive_specials['perm_frag_atk_pct'],.12)
        before=deepcopy((self.p.consumables,self.p.passive_specials))
        self.assertFalse(services.convert_fragments(self.p,first)[0])
        self.assertEqual(before,(self.p.consumables,self.p.passive_specials))

    def test_spell_and_permanent_bonus_share_fragment_stock(self):
        r._add_consumable(self.p,r.GEM_FRAGMENT_POOL[0],12)
        self.assertTrue(magic.craft(self.p,'nova','braise')[0])
        self.assertEqual(r._consumable_total_count(self.p),9)
        self.assertTrue(services.convert_fragments(self.p,r.GEM_FRAGMENT_POOL[0])[0])
        self.assertEqual(r._consumable_total_count(self.p),4)
        self.app.scene='fragments'
        self.app.draw(1/60)
        self.assertFalse(any(b.enabled for b in self.app.ui.buttons if isinstance(b.value,tuple) and b.value[0]=='@fragment_convert'))

    def test_recycle_all_pages_requires_confirmation_and_preserves_equipment(self):
        self.p.inventory=list(r.COMMON_ITEMS[:8])+list(r.RARE_ITEMS[:2])
        equipped=deepcopy(self.p.equipment)
        self.service(r.open_recycling_workshop(self.p))
        self.app.draw(1/60)
        self.app.dispatch(('@recycle_all',))
        self.app.draw(1/60)
        self.assertEqual(len(self.app.management.recycle),10)
        selection=','.join(str(i) for i in sorted(self.app.management.recycle))
        self.assertTrue(any(b.value==selection and b.enabled for b in self.app.ui.buttons))
        self.app.advance(selection)
        self.assertEqual(self.app.engine.request.site,1703)
        self.assertEqual(len(self.p.inventory),10)
        self.app.advance('n')
        self.assertEqual(len(self.p.inventory),10)
        self.app.advance('a'); self.app.advance('o')
        self.assertFalse(self.p.inventory)
        self.assertEqual(self.p.equipment,equipped)
        self.assertGreater(r._consumable_total_count(self.p),0)

    def test_casino_requires_gold_but_has_no_inventory_capacity_limit(self):
        self.p.gold=0
        self.service(r.open_casino(self.p,0))
        before=list(self.p.inventory)
        self.app.advance('1')
        self.assertEqual((self.p.gold,self.p.inventory),(0,before))
        self.app.advance('')
        self.p.gold=100
        self.p.inventory=[r.COMMON_ITEMS[0]]*self.p.inventory_limit
        self.app.advance('1')
        self.assertEqual(self.p.gold,80)
        self.assertEqual(len(self.p.inventory),self.p.inventory_limit+1)

    def test_pickup_rarity_and_gold_effect_follow_player(self):
        item=r.RARE_ITEMS[0]
        def reward():
            yield Request('test',{'player':self.p},mode='ack')
            self.p.inventory.append(item)
            self.p.gold+=7
            yield Request('test',{'player':self.p},mode='ack')
        self.service(reward())
        with patch.object(self.app.effects,'emit') as emit:
            self.app.advance('')
            emit.assert_any_call('treasure',(0,0),text='+7 OR',anchor='player')
        self.assertEqual(self.app.notice_color,RARITY[item.rarity])
        self.assertIn(item.name,self.app.notice)
        self.assertEqual(self.app.loot_notices[-1][1],RARITY[item.rarity])

    def test_afterimage_tint_alpha_and_source_immutability(self):
        for hero in ('mage','knight'):
            original=self.app.assets.sprite(hero)
            before=pygame.image.tobytes(original,'RGBA')
            ghost=self.app.assets.sprite('afterimage_'+hero)
            pixels=[ghost.get_at((x,y)) for y in range(8) for x in range(8)]
            opaque=[p for p in pixels if p.a]
            self.assertTrue(opaque)
            self.assertTrue(all(p.b>p.r and p.a==140 for p in opaque))
            self.assertTrue(any(p.a==0 for p in pixels))
            self.assertEqual(before,pygame.image.tobytes(original,'RGBA'))

    def test_hud_has_no_health_or_spells_in_top_bar(self):
        self.app.ui.begin(self.app.canvas,(0,0))
        floor=self.app.engine.presentation.world['floor']
        with patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.draw_hud(self.p,floor)
        top=[str(c.args[0]) for c in text.call_args_list if c.args[2]<26]
        self.assertFalse(any('Sorts' in line or line==f'{self.p.hp}/{self.p.max_hp}' for line in top))

    def test_enter_and_space_do_not_activate_exploration_hud(self):
        self.app.draw(1/60)
        for focus in range(len(self.app.ui.buttons)):
            self.app.ui.focus=focus
            for key in (pygame.K_RETURN,pygame.K_SPACE,pygame.K_KP_ENTER):
                self.app.event(pygame.event.Event(pygame.KEYDOWN,key=key,unicode=''))
                self.assertEqual(self.app.engine.request.kind,'explore')
                self.assertEqual(self.app.scene,'game')
        self.app.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_TAB,unicode=''))
        self.assertEqual(self.app.engine.request.kind,'open_inventory')
        self.app.draw(1/60)
        self.app.ui.focus=next(i for i,b in enumerate(self.app.ui.buttons) if b.value=='q')
        self.app.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN,unicode=''))
        self.assertEqual(self.app.engine.request.kind,'explore')

    def test_grimoire_lists_actual_fragments_and_quantities(self):
        first,second=r.GEM_FRAGMENT_POOL[0],r.GEM_FRAGMENT_POOL[4]
        self.p.consumables=[{'item':first._replace(name='Éclat de grenat'),'qty':4},
                            {'item':first,'qty':3},{'item':second,'qty':2}]
        self.app.ui.begin(self.app.canvas,(0,0))
        with patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.magic.fragments(self.app.ui,self.p)
        labels=[str(c.args[0]) for c in text.call_args_list]
        self.assertIn(first.name,labels)
        self.assertIn(second.name,labels)
        self.assertIn('Commun · Quantité : 7',labels)
        self.assertIn('Rare · Quantité : 2',labels)
        self.assertFalse(any('Éclat' in s or s in ('BRAISE','GIVRE','VIDE','STELLAIRE') for s in labels))
        rare=next(c for c in text.call_args_list if c.args[0]==second.name)
        self.assertEqual(rare.args[3],RARITY[second.rarity])

    def test_close_inventory_ack_in_one_press_and_ignore_held_escape(self):
        self.p.inventory=[r.COMMON_ITEMS[0]]
        self.app.advance(('action','i'))
        self.app.advance('s1')
        self.assertEqual(self.app.engine.request.mode,'ack')
        self.app.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_i,unicode='i'))
        self.assertEqual(self.app.engine.request.kind,'explore')
        self.app.event(pygame.event.Event(pygame.KEYUP,key=pygame.K_i))
        self.app.advance(('action','i'))
        self.app.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE,unicode=''))
        self.assertEqual(self.app.engine.request.kind,'explore')
        for _ in range(3):
            self.app.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE,unicode=''))
            self.assertEqual(self.app.scene,'game')
        self.app.event(pygame.event.Event(pygame.KEYUP,key=pygame.K_ESCAPE))
        self.app.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE,unicode=''))
        self.assertEqual(self.app.scene,'pause')

    def test_treasure_and_unequip_ignore_old_capacity(self):
        self.p.inventory_limit=0
        item=r.COMMON_ITEMS[0]
        self.p.equip(item)
        self.assertTrue(services.unequip(self.p,item.slot)[0])
        self.assertIn(item,self.p.inventory)
        self.service(r.open_treasure_choice(self.p,1))
        reward=self.app.engine.request.context['choices'][0]
        before=len(self.p.inventory)
        self.app.advance('1')
        if isinstance(reward,r.Item): self.assertEqual(len(self.p.inventory),before+1)
        else: self.assertTrue(any(s['item']==reward for s in self.p.consumables))

    def test_unlimited_consumable_slots_persist(self):
        self.p.consumables_limit=0
        for i in range(30):
            self.assertEqual(r._add_consumable(self.p,r.CONSUMABLE_POOL[0]._replace(name=f'Potion {i}'),100),100)
        self.assertEqual(r._consumable_slots_used(self.p),60)
        path=Path(self.temp.name)/'large-bag.json'
        save.save_game(path,self.app.engine.state())
        restored=save.load_game(path)['player']
        self.assertEqual(r._consumable_total_count(restored),3000)
        self.assertTrue(restored.streamlined)

    def test_chest_shows_enchantments_and_magic_rarity(self):
        item=r.Item('Lame runique','weapon',0,5,0,0,'Rare','Test',{'spell_power':.12,'regen':2})
        request=Request('open_treasure_choice',{'player':self.p,'choices':[item,r.COMMON_ITEMS[0],r.RARE_ITEMS[0]]})
        self.app.ui.begin(self.app.canvas,(0,0))
        with patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text, patch.object(self.app.ui,'wrap',wraps=self.app.ui.wrap) as wrap:
            self.app.battle.treasure(self.app.ui,request)
            self.assertIn('RARE MAGIQUE ENCHANTÉ',[c.args[0] for c in text.call_args_list])
        effects=' '.join(str(c.args[0]) for c in wrap.call_args_list)
        self.assertIn('Puissance des sorts +12%',effects)
        self.assertIn('Régénération +2',effects)
        self.app.ui.begin(self.app.canvas,(0,0))
        with patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.management.item_detail(self.app.ui,item,self.p,'Dans votre sac')
        self.assertIn('RARE MAGIQUE ENCHANTÉ',[c.args[0] for c in text.call_args_list])

    def test_horde_draws_single_file_without_count(self):
        self.p.summon=r._create_horde(self.p,count=5)
        with patch.object(self.app.world,'_actor',wraps=self.app.world._actor) as actor:
            self.app.draw(1/60)
        self.assertEqual(sum(c.args[0]=='horde' for c in actor.call_args_list),5)
        self.service(r.fight(self.p,1))
        with patch.object(self.app.ui,'actor',wraps=self.app.ui.actor) as actor, patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.draw(1/60)
        self.assertEqual(sum(c.args[0]=='horde' for c in actor.call_args_list),5)
        self.assertFalse(any('squelettes' in str(c.args[0]) for c in text.call_args_list))
        positions=[c.args[1] for c in actor.call_args_list if c.args[0]=='horde']
        self.assertEqual(len({p[1] for p in positions}),1)
        self.assertEqual(len({p[0] for p in positions}),5)

    def test_horde_follows_each_previous_step_around_corners(self):
        from types import SimpleNamespace
        floor=SimpleNamespace(grid=[list('########'),*[list('#......#') for _ in range(5)],list('########')])
        world=self.app.world
        for pos in ((3,2),(4,2),(4,3),(4,4)):
            positions=world._horde_positions(floor,pos,3,1)
        self.assertEqual([tuple(p) for p in positions],[(4,3),(4,2),(3,2)])
        halfway=world._horde_positions(floor,(4,4),3,.5)
        self.assertEqual([tuple(p) for p in halfway],[(4,2.5),(3.5,2),(2.5,2)])
        self.assertEqual(len(world._horde_positions(floor,(4,4),15,1)),15)
        for point in world._horde_positions(floor,(1,5),3,1):
            self.assertNotEqual(floor.grid[int(point.y)][int(point.x)],'#')


if __name__=='__main__': unittest.main()
