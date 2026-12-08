"""Semantic hero-sheet art uses native cached crops, never placeholder drawings."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
from copy import deepcopy
import random
import unittest
from unittest.mock import patch
import pygame
from rogminal.core import rules as r
from rogminal.graphics.assets import AssetManager, PROPS
from rogminal.graphics.item_art import native_item_art
from rogminal.ui.character import EFFECT_ART, PERMANENT_LABELS, DEFAULT_EFFECT_ART, stat_effect_icon, permanent_rows, magic_rows, altar_rows, summon_icon
from rogminal.ui.status_effects import effect_icon


class CharacterIconTests(unittest.TestCase):
    def setUp(self):
        previous=random.getstate(); self.addCleanup(random.setstate,previous)
        self.assets=AssetManager(); self.p=r.Player('Héros')

    def test_every_known_effect_has_explicit_art(self):
        self.assertTrue(set(PERMANENT_LABELS)<=set(EFFECT_ART))
        self.assertNotEqual(stat_effect_icon('pouv'),stat_effect_icon('perm_frag_atk_pct'))
        self.assertNotEqual(stat_effect_icon('dodge'),stat_effect_icon('spell_slots'))
        self.assertEqual(stat_effect_icon('future_effect'),DEFAULT_EFFECT_ART)

    def test_all_effect_crops_are_native_nonempty_cached_and_do_not_mutate_atlases(self):
        atlases=('wizard','warrior','items','tiles')
        before={name:pygame.image.tobytes(self.assets._atlas(name),'RGBA') for name in atlases}
        icons=list(EFFECT_ART.values())+[DEFAULT_EFFECT_ART]
        for icon in icons:
            with self.subTest(icon=icon), patch.object(self.assets,'_placeholder',side_effect=AssertionError('Placeholder')):
                actual=effect_icon(self.assets,icon,3)
                self.assertIs(actual,effect_icon(self.assets,icon,3))
                self.assertEqual(actual.get_size(),(24,24))
                self.assertGreater(actual.get_bounding_rect().width,0)
                if isinstance(icon,tuple):
                    kind,reference=icon
                    if kind=='atlas': atlas,rect=reference
                    elif kind=='item': atlas,rect=native_item_art(reference)
                    else:
                        atlas='wizard'; rect=({'Commun':0,'Rare':16,'Épique':32,'Légendaire':48}[reference],32,16,16)
                    expected=pygame.transform.scale(self.assets._atlas(atlas).subsurface(rect),(24,24))
                else:
                    if icon=='gold_medium':
                        expected=pygame.transform.scale(self.assets._atlas('warrior').subsurface((32,20,16,16)),(24,24))
                    else:
                        x,y=PROPS[icon]
                        expected=pygame.transform.scale(self.assets._crop('tiles',(x*8,y*8,8,8)),(24,24))
                self.assertEqual(pygame.image.tobytes(actual,'RGBA'),pygame.image.tobytes(expected,'RGBA'))
        self.assertEqual(before,{name:pygame.image.tobytes(self.assets._atlas(name),'RGBA') for name in atlases})

    def test_passive_and_equipment_effects_use_semantic_art_not_generic_source_icons(self):
        self.p.passive_specials={'dodge':.04,'spell_defense':2,'pouv':3}
        self.p.equip(r.RARE_ITEMS[0]._replace(special={'dodge':.02,'spell_defense':1}))
        before=deepcopy(vars(self.p)); rng=random.getstate()
        rows=permanent_rows(self.p)
        for name,_,_,icon,_ in rows:
            key=next(key for key,label in PERMANENT_LABELS.items() if label==name)
            self.assertEqual(icon,stat_effect_icon(key))
            self.assertNotIn(icon,('fragment','accessory','book','armor'))
        self.assertEqual(vars(self.p),before); self.assertEqual(random.getstate(),rng)

    def test_magic_rows_have_distinct_resource_protection_rune_and_stair_icons(self):
        rows=magic_rows(self.p,None)
        by_name={row[0]:row[3] for row in rows}
        self.assertEqual(by_name['Réserve de mana'],stat_effect_icon('spell_slots'))
        self.assertEqual(by_name['Puissance des sorts'],stat_effect_icon('spell_power'))
        self.assertEqual(by_name['Protection magique'],stat_effect_icon('spell_defense'))
        self.assertNotEqual(by_name['Rune de rappel'],by_name['Translocation'])
        self.assertEqual(by_name['Translocation'],'stairs_down')
        with patch.object(self.assets,'_placeholder',side_effect=AssertionError('Placeholder')):
            for row in rows: effect_icon(self.assets,row[3],3)

    def test_summon_uses_its_creature_and_cooldown_uses_actual_scroll_tier(self):
        for identity,expected in (('slime','slime'),('skeleton','skeleton'),('dragon','dragonnet'),('horde','skeleton'),('afterimage','knight')):
            self.p.summon={'id':identity,'hp':10,'max_hp':12,'name':'Allié'}
            rows=magic_rows(self.p,None)
            self.assertEqual(next(row[3] for row in rows if row[0]=='Invocation'),expected)
        self.p.summon_spell_cds={'summon_slime':3,'summon_dragon':1}
        rows=magic_rows(self.p,None)
        for sid in self.p.summon_spell_cds:
            spell=r._spell_by_id(sid)
            self.assertEqual(next(row[3] for row in rows if row[0]==spell.name),('scroll',spell.rarity))
        self.p.mage_core=True
        self.assertEqual(summon_icon({'id':'afterimage'},self.p),'mage')
        self.assertEqual(summon_icon({'source_sid':'summon_skeleton'},self.p),'skeleton')
        self.assertEqual(summon_icon({},self.p),('scroll','Épique'))

    def test_real_saved_altar_text_is_recognised_and_unknown_history_is_preserved(self):
        examples=[('Étage 3 — Bénédiction: +3 PV max (+10% de 30)','max_hp'),
                  ('Étage 4 — Bénédiction: +2 ATK (+12% de 10)','atk'),
                  ('Étage 5 — Bénédiction: +1 DEF (+12% de 5)','defense'),
                  ('Étage 6 — Bénédiction: +0.02 CRIT (+35% de 0.06)','crit'),
                  ('Étage 7 — Bénédiction: +2 POUV (+35% de 5)','pouv'),
                  ('Étage 8 — Bénédiction: +95 or, +1 ATK','greed'),
                  ('Étage 9 — Bénédiction: +1 combat de durée pour tous les fragments','frag_duration_bonus'),
                  ('Étage 10 — Malédiction(Majeure) Pacte de sang: +10 PV max / -2 DEF','lifesteal'),
                  ("Étage 11 — Malédiction Pacte d'ombre: +1 vision / -2 DEF",'cursed')]
        self.p.altar_history=[text for text,_ in examples]+['Ancien effet inconnu']
        before=deepcopy(self.p.altar_history)
        rows=altar_rows(self.p)
        for row,(_,key) in zip(rows,examples):
            self.assertEqual(row[3],stat_effect_icon(key))
        self.assertEqual(rows[-1][3],'altar')
        self.assertEqual(rows[-1][2],'Ancien effet inconnu')
        self.assertEqual(self.p.altar_history,before)
