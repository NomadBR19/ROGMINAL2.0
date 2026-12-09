"""Supplied atlases: native pixels, stable associations and saved floor styles."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

from pathlib import Path
import random
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame

from rogminal.core import equipment, rules
from rogminal.core.biomes import profile
from rogminal.core.engine import Engine
from rogminal.core.save import save_game, load_game
from rogminal.debug import catalogue
from rogminal.graphics.assets import AssetManager, _normalise
from rogminal.graphics.item_art import ITEM_ART
from rogminal.graphics.world import WorldRenderer


class AssetPackTests(unittest.TestCase):
    def setUp(self):
        self.assets = AssetManager()
        state = random.getstate()
        self.addCleanup(random.setstate, state)
        # Native art also covers legacy equipment still found in old saves.
        self.items = {_normalise(i.name).replace('’', "'"): i
                      for i in (*rules.ALL_ITEMS, *catalogue())}
        old_armor = self.items["brassards d'acier"]
        player = SimpleNamespace(inventory=[old_armor], equipment={})
        equipment.migrate(player)
        migrated, = player.inventory
        self.items[equipment.art_key(migrated.name)] = migrated

    def test_every_association_exists_and_preserves_native_rgba(self):
        self.assertTrue(set(ITEM_ART) <= set(self.items))
        for name, (atlas, rect) in ITEM_ART.items():
            with self.subTest(name=name):
                image = self.assets.base_item(self.items[name], 2)
                source = self.assets._atlas(atlas)
                self.assertTrue(source.get_rect().contains(pygame.Rect(rect)))
                actual=pygame.image.tobytes(image, 'RGBA')
                original=pygame.image.tobytes(source.subsurface(rect), 'RGBA')
                # Magical colour is now a transparent render-time veil. The
                # cached base sprite remains the exact supplied artwork.
                self.assertEqual(actual,original)
                self.assertTrue(image.get_bounding_rect().width)
        self.assertFalse(self.assets.missing)

    def test_weapon_sheet_matches_catalogue_numbering(self):
        from rogminal.core.weapon_pack import ENTRIES
        excluded={26,27,28,29,30,41,46,93,105,107,108,109,111,112,113,115,116,117,119,120}
        self.assertEqual({n for n,_,_ in ENTRIES},set(range(1,121))-excluded)
        sheet = self.assets._atlas('weapons')
        self.assertEqual(sheet.get_size(), (80, 384))
        for number,name,_ in ENTRIES:
            item=self.items[_normalise(name).replace('’',"'")]
            icon=self.assets.base_item(item,2)
            row, column = divmod(number - 1, 5)
            source = sheet.subsurface((16 * column, 16 * row, 16, 16))
            self.assertTrue(source.get_bounding_rect().width, name)
            self.assertEqual(pygame.image.tobytes(icon,'RGBA'),pygame.image.tobytes(source,'RGBA'),name)

    def test_upgrade_and_typographic_apostrophes_keep_the_same_art(self):
        for name in ('epee equilibree', 'baton runique', "anneau d'eclair"):
            item = self.items[name]
            original = self.assets.item(item, 2)
            self.assertIs(original, self.assets.item(rules.upgrade_item(item), 2))
            self.assertIs(original, self.assets.item(item._replace(name=item.name.replace('’', "'")), 2))
        ring = self.assets.item(self.items['anneau terne'], 2)
        book = self.assets.item(self.items['codex fragmente'], 2)
        self.assertNotEqual(pygame.image.tobytes(ring, 'RGBA'), pygame.image.tobytes(book, 'RGBA'))

    def test_packs_load_once_and_rendering_does_not_mutate_catalogue_or_rng(self):
        before = repr(catalogue())
        rng = random.getstate()
        with patch('pygame.image.load', wraps=pygame.image.load) as read:
            for _ in range(2):
                for scale in (2, 3):
                    for name in ITEM_ART:
                        self.assets.item(self.items[name], scale)
            self.assertEqual(read.call_count, 4)
        self.assertEqual(repr(catalogue()), before)
        self.assertEqual(random.getstate(), rng)

    def test_variant_walls_and_decor_use_supplied_atlas(self):
        atlas = self.assets._atlas('tiles_variant')
        for theme, row in ((4, 1), (5, 8), (6, 15)):
            icon = self.assets.tile('wall_top', theme)
            self.assertEqual(pygame.image.tobytes(icon, 'RGBA'),
                             pygame.image.tobytes(atlas.subsurface((32, row*8, 8, 8)), 'RGBA'))
            self.assertIs(icon, self.assets.tile('wall_top', theme))
        water = self.assets.decoration('water', variant=6)
        self.assertEqual(pygame.image.tobytes(water, 'RGBA'),
                         pygame.image.tobytes(atlas.subsurface((80, 24, 24, 24)), 'RGBA'))
        self.assertIsNone(water.get_colorkey())

    def test_floor_theme_change_invalidates_only_the_visual_cache(self):
        floor = rules.Floor(5, graphical=True)
        renderer = WorldRenderer(self.assets)
        grid = repr(floor.grid)
        rng = random.getstate()
        renderer._build_terrain(floor)
        original = renderer._terrain
        renderer._build_terrain(floor)
        self.assertIs(renderer._terrain, original)
        floor.biome = 'emerald'
        renderer._build_terrain(floor)
        self.assertIsNot(renderer._terrain, original)
        self.assertEqual(set(renderer._themes.values()), {6})
        self.assertEqual(repr(floor.grid), grid)
        self.assertEqual(random.getstate(), rng)
        self.assertFalse(self.assets.missing)

    def test_new_biomes_survive_save_load_without_map_or_style_changes(self):
        engine = Engine(42)
        engine.start()
        self.addCleanup(engine._runner.close)
        state = engine.state()
        state['floors'] = [rules.Floor(depth, graphical=True) for depth in range(8)]
        with tempfile.TemporaryDirectory(prefix='rogminal-atlases-') as directory:
            path = Path(directory) / 'save.json'
            save_game(path, state)
            loaded = load_game(path)
        for depth in (5, 6, 7):
            before, after = state['floors'][depth], loaded['floors'][depth]
            self.assertEqual(profile(before), profile(after))
            self.assertEqual(before.grid, after.grid)
            first, second = WorldRenderer(self.assets), WorldRenderer(self.assets)
            first._build_terrain(before)
            second._build_terrain(after)
            self.assertEqual(pygame.image.tobytes(first._terrain, 'RGB'),
                             pygame.image.tobytes(second._terrain, 'RGB'))


if __name__ == '__main__':
    unittest.main()
