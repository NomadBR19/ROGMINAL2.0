"""New gear, native scrolls, NPC assignments and non-destructive rarity sheen."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import random
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

import pygame
from rogminal.core import equipment, rules, weapon_pack
from rogminal.core.save import _encode, _decode
from rogminal.graphics.assets import AssetManager
from rogminal.ui.widgets import UI
from rogminal.ui.magic import MagicUI
from rogminal.core.protocol import Request


class CatalogueRefreshTests(unittest.TestCase):
    def setUp(self):
        self.assets=AssetManager()

    def test_new_gear_is_unique_balanced_and_roundtrips_with_runes_and_upgrades(self):
        pool=equipment.graphical_pool()
        names=[equipment.art_key(item.name) for item in pool]
        self.assertEqual(len(names),len(set(names)))
        previous=[i for i in pool if equipment.art_key(i.name) not in
                  {equipment.art_key(name) for _,name,_ in weapon_pack.ENTRIES}]
        old_names={equipment.art_key(i.name) for i in rules.ALL_ITEMS}|{equipment.art_key(row[0]) for row in equipment.WEAPONS}
        additions=[i for i in pool if equipment.art_key(i.name) not in old_names and not (i.special or {}).get('_innate')]
        self.assertGreater(len(additions),50)
        self.assertTrue(previous)
        caps={'Commun':3,'Rare':5,'Épique':7,'Légendaire':9}
        for item in additions:
            self.assertGreater(item.atk_bonus,0)
            self.assertLessEqual(item.atk_bonus,caps[item.rarity])
            self.assertLessEqual(item.crit_bonus,.06)
            saved=rules.upgrade_item(item)._replace(special={'regen':1,'_casino':True})
            self.assertEqual(_decode(_encode(saved)),saved)
        for item in rules.ALL_ITEMS:
            if not equipment.art_key(item.name).startswith("brassards d'acier"):
                self.assertIn(item,pool)

    def test_veil_preserves_native_alpha_and_changes_over_time_without_mutation(self):
        sample=rules.RARE_ITEMS[0]
        before=deepcopy(sample)
        state=random.getstate()
        base=self.assets.base_item(sample,2)
        native=pygame.image.tobytes(base,'RGBA')
        variants=[]
        for rarity in ('Commun','Rare','Épique','Légendaire'):
            item=sample._replace(rarity=rarity)
            first=self.assets.item(item,2,phase=0)
            later=self.assets.item(item,2,phase=.75)
            variants.append(pygame.image.tobytes(first,'RGBA'))
            self.assertEqual(variants[-1][3::4],native[3::4])
            if rarity=='Commun': self.assertEqual(variants[-1],native)
            else: self.assertNotEqual(variants[-1],pygame.image.tobytes(later,'RGBA'))
        self.assertEqual(len(set(variants)),4)
        self.assertEqual(pygame.image.tobytes(base,'RGBA'),native)
        self.assertEqual(sample,before)
        self.assertEqual(random.getstate(),state)

    def test_animation_cache_is_bounded(self):
        sample=rules.RARE_ITEMS[0]
        for rarity in ('Rare','Épique','Légendaire'):
            for scale in (2,3,4,6,8,9,10,11,12):
                for frame in range(16):
                    self.assets.item(sample._replace(rarity=rarity),scale,phase=frame/8)
        self.assertLessEqual(len(self.assets._glints),384)

    def test_four_scrolls_and_two_npcs_use_exact_reference_pixels(self):
        source=self.assets._atlas('wizard')
        for column,rarity in enumerate(('Commun','Rare','Épique','Légendaire')):
            self.assertEqual(pygame.image.tobytes(self.assets.scroll(rarity,2),'RGBA'),
                pygame.image.tobytes(source.subsurface((column*16,32,16,16)),'RGBA'))
        for name,cell in (('casino',(2,0)),('trainer',(6,3))):
            expected=self.assets._crop('chars',(8+cell[0]*12,8+cell[1]*12,8,8))
            self.assertEqual(pygame.image.tobytes(self.assets.sprite(name),'RGBA'),pygame.image.tobytes(expected,'RGBA'))

    def test_spellbook_selects_scroll_for_selected_spell_and_animates_it(self):
        player=rules.Player('Test')
        player.spell_scrolls=[spell.sid for spell in rules.SPELLS[:4]]
        ui=UI(self.assets)
        surface=pygame.Surface((640,360))
        request=Request('open_spellbook',{'player':player})
        magic=MagicUI()
        magic.selected=2
        with patch.object(ui,'animated_scroll',wraps=ui.animated_scroll) as scroll:
            ui.begin(surface)
            magic.draw(ui,request)
            self.assertEqual(scroll.call_args.args[0],rules.SPELLS[2].rarity)
        frames=[]
        for elapsed in (0,.7):
            surface.fill((0,0,0)); ui.elapsed=elapsed
            ui.animated_scroll('Rare',(320,180),6)
            frames.append(pygame.image.tobytes(surface,'RGB'))
        self.assertNotEqual(*frames)
