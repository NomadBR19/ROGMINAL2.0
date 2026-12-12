"""Protect authentic icon associations and the optional licensed weapon input."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pygame

from rogminal.core import rules
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.item_art import native_item_art


class OriginalItemPacksTests(unittest.TestCase):
    def test_selected_newc_variants_match_original_atlas_regions(self):
        assets = AssetManager()
        view = assets._atlas('items')
        self.assertEqual(view.get_size(), (176, 112))
        variants = {
            'Armature de cuir': (2, 4), 'Armure écailleuse': (0, 5),
            'Bottes usées': (0, 4), 'Bottes renforcées': (5, 4),
            'Bottes du vent': (2, 5), 'Couronne ancienne': (4, 4),
            'Élixir majeur': (9, 3), 'Panacée souveraine': (10, 3),
        }
        items = {item.name: item for item in (*rules.ALL_ITEMS, *rules.CONSUMABLE_POOL,
                                              *rules.HIGH_TIER_POTIONS)}
        for name, (column, row) in variants.items():
            with self.subTest(name=name):
                rect = (column * 16, row * 16, 16, 16)
                self.assertEqual(native_item_art(name), ('items', rect))
                raw = pygame.image.tobytes(view.subsurface(rect), 'RGBA')
                self.assertEqual(pygame.image.tobytes(assets.base_item(items[name], 2), 'RGBA'), raw)
                self.assertTrue(any(raw[3::4]))

    def test_local_dante_sheet_takes_priority_without_becoming_a_requirement(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp) / 'assets' / 'atlases'
            directory.mkdir(parents=True)
            regular = pygame.Surface((80, 384), pygame.SRCALPHA)
            regular.fill((180, 90, 30))
            pygame.image.save(regular, directory / 'weapons.png')
            changed = pygame.Surface((80, 384), pygame.SRCALPHA)
            changed.fill((90, 45, 170))
            optional = directory / 'dante-weapons.png'
            self.assertEqual(AssetManager(tmp)._atlas('weapons').get_at((0, 0))[:3], (180, 90, 30))
            pygame.image.save(changed, optional)
            self.assertEqual(AssetManager(tmp)._atlas('weapons').get_at((0, 0))[:3], (90, 45, 170))
            optional.write_bytes(b'bad image')
            self.assertEqual(AssetManager(tmp)._atlas('weapons').get_at((0, 0))[:3], (180, 90, 30))
