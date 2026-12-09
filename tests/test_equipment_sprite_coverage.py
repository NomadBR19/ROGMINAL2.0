"""Equipment keeps its native icon across inventories and upgrades."""
import os
import unittest

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from rogminal.core import equipment, rules
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.item_art import native_item_art


class EquipmentSpriteCoverageTests(unittest.TestCase):
    def test_graphical_and_legacy_equipment_have_nonempty_native_art(self):
        assets = AssetManager()
        slots = {'weapon', 'armor', 'accessory'}
        items = {equipment.art_key(item.name): item
                 for item in (*rules.ALL_ITEMS, *equipment.graphical_pool())
                 if item.slot in slots}
        self.assertGreaterEqual(len(items), 200)
        for item in items.values():
            with self.subTest(item=item.name):
                art = native_item_art(item.name)
                self.assertIsNotNone(art)
                atlas_name, bounds = art
                atlas = assets._atlas(atlas_name)
                self.assertIsNotNone(atlas)
                self.assertTrue(atlas.get_rect().contains(pygame.Rect(bounds)))
                base = assets.base_item(item, 2)
                self.assertGreater(pygame.mask.from_surface(base).count(), 0)
                upgraded = rules.upgrade_item(item)
                self.assertEqual(pygame.image.tobytes(base, 'RGBA'),
                                 pygame.image.tobytes(assets.base_item(upgraded, 2), 'RGBA'))
