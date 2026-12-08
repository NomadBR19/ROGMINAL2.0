"""Actual HUD/sheet rendering, expiry, source filtering and mouse safety."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
from copy import deepcopy
from pathlib import Path
import random
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import pygame
from rogminal.app import App
from rogminal.core import rules as r
from rogminal.core.save import save_game, load_game
from rogminal.ui.character import permanent_rows, TABS
from rogminal.ui.status_effects import (
    HUD_EDGE_LIGHT, HUD_EDGE_SHADOW, HUD_INNER_EDGE, temporary_effects,
    draw_effect_hud, effect_icon,
)
from rogminal.graphics.item_art import native_item_art


class CharacterHudTests(unittest.TestCase):
    def setUp(self):
        previous=random.getstate(); self.addCleanup(random.setstate,previous)
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.directory=Path(temp.name)
        env=patch.dict(os.environ,{'ROGMINAL_DATA_DIR':temp.name})
        env.start(); self.addCleanup(env.stop)
        self.app=App(seed=112)
        self.app.start(klass='mage',choose_starter=False); self.app.transition=0
        self.p=self.app.engine.player
        self.addCleanup(self.close)

    def close(self):
        self.app.engine._runner.close(); pygame.quit()

    def floor(self):
        return self.app.engine.presentation.world['floor']

    def active(self):
        self.p.temp_buffs={'atk':7,'turns':3}
        self.p.next_combat_buffs={'atk_pct':.12,'def_pct':.15,'spell_pct':.18,'crit_flat':.04,'fights_left':2}
        self.p.active_explore_spells={'clairvoyance':2,'arcane_skin':3,'warding_mist':1,'focus_sigil':4}
        self.p.floor_specials={'fov_bonus':2,'spell_defense':3,'spell_crit':.03,'spell_power':.15}
        floor=self.floor(); floor.reveal_monsters=True; floor.darkness=True
        pos=self.app.engine.presentation.world['player_pos']
        floor.magic_runes={'rune_power':{'cells':{pos},'power':3},'rune_vitality':{'cells':{pos}}}
        self.p.room_rune_power_bonus=3
        return floor,pos

    def click(self,value):
        self.app.draw(0)
        button=next(b for b in self.app.ui.buttons if b.value==value and b.enabled)
        self.click_at(button.rect.center)
        self.app.draw(0)

    def click_at(self,point):
        dest=self.app.destination; scale=dest.width//640
        self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,
                        pos=(dest.x+point[0]*scale,dest.y+point[1]*scale)))

    def test_permanent_equipment_summons_and_cooldowns_never_enter_hud(self):
        self.p.passive_specials={'perm_frag_atk_pct':.2,'perm_frag_def_pct':.1,'regen':4,'fov_bonus':3}
        self.p.equip(r.RARE_ITEMS[0]._replace(special={'pouv':2,'spell_crit':.05}))
        self.p.summon={'name':'Allié','hp':10,'max_hp':10}
        self.p.teleport_spell_cd=2; self.p.summon_spell_cds={'summon_slime':3}
        self.assertEqual(temporary_effects(self.p,self.floor(),(0,0)),[])
        self.app.draw(0)
        self.assertEqual(self.app.ui.hud_regions,[])

    def test_all_native_temporary_sources_have_names_and_correct_duration_units(self):
        floor,pos=self.active()
        self.p.passive_specials['perm_frag_atk_pct']=.3
        effects=temporary_effects(self.p,floor,pos)
        self.assertEqual(len(effects),13)
        by_key={effect.key:effect for effect in effects}
        self.assertEqual(by_key['potion_atk'].duration,'3 tours restants')
        self.assertEqual(by_key['fragment_atk_pct'].detail,'Dégâts physiques +12%.')
        self.assertEqual(by_key['fragment_atk_pct'].duration,'2 combats restants')
        self.assertEqual(by_key['fragment_def_pct'].detail,'Dégâts subis -15%.')
        self.assertEqual(by_key['warding_mist'].duration,'1 étage restant')
        self.assertEqual(by_key['clairvoyance'].name,'Clairvoyance')
        self.assertEqual(by_key['vision_kings'].duration,'Cet étage uniquement')
        self.assertEqual(by_key['rune_power'].duration,'Tant que vous restez dans cette salle')
        self.assertFalse(any('perm_' in effect.key for effect in effects))

    def test_expired_zero_and_unknown_effects_are_filtered(self):
        self.p.temp_buffs={'atk':7,'turns':0}
        self.p.next_combat_buffs={'atk_pct':.2,'fights_left':0}
        self.p.active_explore_spells={'clairvoyance':0,'arcane_skin':-1,'unknown':2}
        self.assertEqual(temporary_effects(self.p),[])
        self.p.temp_buffs={'atk':0,'turns':3}
        self.assertEqual(temporary_effects(self.p),[])

    def test_real_floor_and_fragment_expiry_remove_only_their_effects(self):
        self.p.active_explore_spells={'clairvoyance':1,'arcane_skin':2}
        self.p.next_combat_buffs={'atk_pct':.12,'fights_left':1}
        self.p.passive_specials['perm_frag_atk_pct']=.25
        self.p.reset_floor_magic(); r._consume_next_combat_charge(self.p)
        effects=temporary_effects(self.p)
        self.assertEqual([effect.key for effect in effects],['arcane_skin'])
        self.assertEqual(effects[0].duration,'1 étage restant')
        self.assertEqual(self.p.passive_specials['perm_frag_atk_pct'],.25)

    def test_room_effects_disappear_outside_their_cells_and_floor_effects_do_not_leak(self):
        floor,pos=self.active()
        outside=(-100,-100)
        keys={effect.key for effect in temporary_effects(self.p,floor,outside)}
        self.assertFalse({'rune_power','rune_vitality'} & keys)
        new_floor=SimpleNamespace(reveal_monsters=False,darkness=False,magic_runes={})
        keys={effect.key for effect in temporary_effects(self.p,new_floor,pos)}
        self.assertFalse({'vision_kings','darkness','rune_power','rune_vitality'} & keys)

    def test_rendering_and_all_tabs_do_not_mutate_player_floor_or_rng(self):
        floor,pos=self.active()
        self.p.altar_history=['Bénédiction +2 ATK']*17
        self.app.advance(('action','c'))
        before_player=deepcopy(vars(self.p)); before_floor=deepcopy(vars(floor)); rng=random.getstate()
        for tab in range(len(TABS)):
            self.app.management.handle(('@tab',tab)); self.app.draw(0)
            temporary_effects(self.p,floor,pos)
        self.assertEqual(vars(self.p),before_player)
        self.assertEqual(vars(floor),before_floor)
        self.assertEqual(random.getstate(),rng)

    def test_saved_effects_display_with_same_names_and_durations(self):
        floor,pos=self.active()
        expected=temporary_effects(self.p,floor,pos)
        path=self.directory/'hud.json'; save_game(path,self.app.engine.state())
        state=load_game(path)
        self.app.start(state); self.app.transition=0
        world=self.app.engine.presentation.world
        self.assertEqual(temporary_effects(self.app.engine.player,world['floor'],world['player_pos']),expected)

    def test_map_and_combat_hud_fit_every_effect_without_extra_buttons(self):
        floor,pos=self.active(); ui=self.app.ui
        for compact in (False,True):
            ui.begin(self.app.canvas)
            draw_effect_hud(ui,self.p,floor,pos,compact=compact)
            self.assertEqual(ui.buttons,[])
            self.assertEqual(len(ui.hud_regions),13)
            for rect in ui.hud_regions:
                self.assertTrue(pygame.Rect(0,26,640,310).contains(rect))

    def test_hover_has_name_bonus_and_duration_and_click_does_not_reach_map(self):
        self.active(); self.app.draw(0)
        rect=self.app.ui.hud_regions[0]
        request=self.app.engine.request
        with patch.object(self.app.world,'cell_at') as cell, patch.object(self.app.world,'hit') as hit:
            self.click_at(rect.center); self.click_at(rect.center)
        cell.assert_not_called(); hit.assert_not_called()
        self.assertIs(self.app.engine.request,request)
        self.assertFalse(self.app._walk_route)
        ui=self.app.ui; ui.begin(self.app.canvas,rect.center)
        world=self.app.engine.presentation.world
        draw_effect_hud(ui,self.p,world['floor'],world['player_pos'])
        self.assertIn('Force de potion',ui.hover_tip)
        self.assertIn('Attaque +7',ui.hover_tip)
        self.assertIn('3 tours restants',ui.hover_tip)

    def test_combat_ribbon_updates_after_actual_turn_without_consuming_extra_turn(self):
        self.p.temp_buffs={'atk':5,'turns':3}
        self.p.max_hp=self.p.hp=1000
        engine=self.app.engine
        engine._runner.close(); engine._runner=r.fight(self.p,0,monster_id='slime')
        engine.request=None; engine.done=False; engine.advance()
        monster=engine.request.context['monster']; monster.hp=monster.max_hp=1000
        with patch.object(self.app,'mouse',return_value=(24,56)):
            self.app.draw(0)
        self.assertIn('3 tours restants',self.app.ui.hover_tip)
        turn=engine.request.context['turn_idx']
        with patch.object(r.random,'random',return_value=.9): self.app.advance('1')
        with patch.object(self.app,'mouse',return_value=(24,56)):
            self.app.draw(0)
        self.assertIn('2 tours restants',self.app.ui.hover_tip)
        self.assertEqual(engine.request.context['turn_idx'],turn+1)

    def test_overview_and_temporary_tab_show_readable_labels_and_no_permanents(self):
        self.active(); self.p.passive_specials['perm_frag_atk_pct']=.33
        self.app.advance(('action','c'))
        with patch.object(self.app.ui,'text',wraps=self.app.ui.text) as text:
            self.app.draw(0)
        labels=[str(call.args[0]) for call in text.call_args_list]
        for expected in ('VITALITÉ','MANA','ATTAQUE','DÉFENSE','CRITIQUE','PUISSANCE','ARME','ARMURE','BIJOU'):
            self.assertIn(expected,labels)
        self.click(('@tab',1))
        self.assertEqual(self.app.management.tabs,TABS)
        rows=temporary_effects(self.p,self.floor(),self.app.engine.presentation.world['player_pos'])
        self.assertFalse(any('33%' in effect.detail for effect in rows))
        self.assertTrue(any(row[0]=='Dégâts physiques' and row[1]=='+33.0%' for row in permanent_rows(self.p)))

    def test_sheet_buttons_and_wheel_use_shared_bounded_pagination(self):
        self.active(); self.app.advance(('action','c')); self.click(('@tab',1))
        before=deepcopy(vars(self.p))
        with patch('pygame.time.get_ticks',return_value=10000):
            self.app.event(pygame.event.Event(pygame.MOUSEWHEEL,y=-1,x=0))
        self.app.draw(0)
        self.assertEqual(self.app.management.detail_page,1)
        self.click(('@detail',1))
        self.assertEqual(self.app.management.detail_page,2)
        self.assertFalse(next(b for b in self.app.ui.buttons if b.value==('@detail',1)).enabled)
        self.click(('@detail',-1))
        self.assertEqual(self.app.management.detail_page,1)
        self.assertEqual(vars(self.p),before)
        self.click(('@tab',4)); self.assertEqual(self.app.management.detail_page,0)
        self.click(''); self.assertEqual(self.app.engine.request.kind,'explore')

    def test_loot_notices_do_not_cover_effect_hud(self):
        self.active()
        self.app.loot_notices=[('Nouvel objet', (255,255,255),self.app.elapsed+4)]
        with patch.object(self.app.ui,'translucent_panel',wraps=self.app.ui.translucent_panel) as panel:
            self.app.draw(0)
        loot=pygame.Rect(panel.call_args_list[-1].args[0])
        self.assertFalse(any(loot.colliderect(rect) for rect in self.app.ui.hud_regions))

    def test_effect_art_matches_native_atlas_pixels_without_placeholder_or_recolouring(self):
        floor,pos=self.active(); assets=self.app.assets
        effects=temporary_effects(self.p,floor,pos)
        before={name:pygame.image.tobytes(assets._atlas(name),'RGBA') for name in ('wizard','warrior')}
        for effect in effects:
            kind,reference=effect.icon
            if kind=='scroll':
                self.assertEqual(reference,r._spell_by_id(effect.key).rarity)
                column={'Commun':0,'Rare':1,'Épique':2,'Légendaire':3}[reference]
                atlas,rect='wizard',(column*16,32,16,16)
            else:
                atlas,rect=native_item_art(reference)
                self.assertEqual(atlas,'warrior' if effect.key.startswith('fragment_') else 'wizard')
            with patch.object(assets,'_placeholder',side_effect=AssertionError('Non-native icon')):
                source=effect_icon(assets,effect.icon,3)
            expected=pygame.transform.scale(assets._atlas(atlas).subsurface(rect),(24,24))
            self.assertEqual(pygame.image.tobytes(source,'RGBA'),pygame.image.tobytes(expected,'RGBA'))
        self.assertEqual(before,{name:pygame.image.tobytes(assets._atlas(name),'RGBA') for name in before})

    def test_light_hud_has_only_native_icons_no_text_panels_or_overlapping_hitboxes(self):
        floor,pos=self.active(); ui=self.app.ui
        for compact in (False,True):
            ui.begin(self.app.canvas)
            with patch.object(ui,'text') as text, patch.object(ui,'panel') as panel, patch.object(ui,'translucent_panel') as translucent, patch.object(ui.assets,'sprite',side_effect=AssertionError('Generic icon')):
                draw_effect_hud(ui,self.p,floor,pos,compact=compact)
            text.assert_not_called(); panel.assert_not_called(); translucent.assert_not_called()
            for index,rect in enumerate(ui.hud_regions):
                self.assertFalse(any(rect.colliderect(other) for other in ui.hud_regions[index+1:]))
            self.assertLessEqual(sum(rect.width*rect.height for rect in ui.hud_regions),13*28*28)
            self.assertLessEqual(max(rect.bottom for rect in ui.hud_regions),94)

    def test_exploration_effect_icons_have_subtle_tiles_and_a_stronger_hover_state(self):
        floor,pos=self.active(); ui=self.app.ui
        self.app.canvas.fill((0,0,0)); ui.begin(self.app.canvas)
        draw_effect_hud(ui,self.p,floor,pos)
        rect=ui.hud_regions[0]
        effect_color=temporary_effects(self.p,floor,pos)[0].color
        self.assertEqual(ui.surface.get_at(rect.topleft)[:3],HUD_EDGE_LIGHT)
        self.assertEqual(ui.surface.get_at((rect.x+1,rect.y+1))[:3],HUD_INNER_EDGE)
        self.assertEqual(ui.surface.get_at((rect.right-1,rect.bottom-1))[:3],HUD_EDGE_SHADOW)
        idle_accent=ui.surface.get_at((rect.x+4,rect.bottom-2))[:3]

        ui.surface.fill((0,0,0)); ui.begin(ui.surface,rect.center)
        draw_effect_hud(ui,self.p,floor,pos)
        self.assertNotEqual(ui.surface.get_at(rect.topleft)[:3],HUD_EDGE_LIGHT)
        self.assertEqual(ui.surface.get_at((rect.x+4,rect.bottom-2))[:3],effect_color)
        self.assertNotEqual(idle_accent,effect_color)

    def test_combat_effect_icons_remain_unframed(self):
        floor,pos=self.active(); ui=self.app.ui
        self.app.canvas.fill((0,0,0)); ui.begin(self.app.canvas)
        draw_effect_hud(ui,self.p,floor,pos,compact=True)
        rect=ui.hud_regions[0]
        self.assertEqual(ui.surface.get_at(rect.topleft)[:3],(0,0,0))
        self.assertEqual(ui.surface.get_at((rect.x+1,rect.y+1))[:3],(0,0,0))

    def test_icon_tooltip_is_visible_after_250ms_and_resets_between_effects(self):
        floor,pos=self.active(); ui=self.app.ui
        ui.begin(self.app.canvas); draw_effect_hud(ui,self.p,floor,pos)
        rects=list(ui.hud_regions)
        with patch.object(ui,'panel',wraps=ui.panel) as panel:
            for index,base in ((0,10000),(1,11000)):
                ui.begin(self.app.canvas,rects[index].center)
                draw_effect_hud(ui,self.p,floor,pos)
                panel.reset_mock()
                for ticks in (base,base+249):
                    with patch('pygame.time.get_ticks',return_value=ticks): ui.tooltip()
                panel.assert_not_called()
                with patch('pygame.time.get_ticks',return_value=base+250): ui.tooltip()
                panel.assert_called_once()
                self.assertIn('Durée :',ui.hover_tip)
