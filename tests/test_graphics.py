"""Headless rendering checks: pixel fidelity, information visibility, state safety."""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.world import WorldRenderer


def floor_fixture(width=8, height=8):
    cells = {(x, y) for y in range(height) for x in range(width)}
    return SimpleNamespace(grid=[["·"] * width for _ in range(height)], depth=0,
                           visible=set(cells), discovered=set(cells), shops=set(),
                           seen_shops=set(), npcs={}, up=None, down=None,
                           locked_doors={}, monsters=set(), elites=set())


class GraphicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        if pygame.display.get_surface() is None:
            pygame.display.set_mode((160, 128))

    def setUp(self):
        self.assets = AssetManager()
        self.renderer = WorldRenderer(self.assets, tile_size=16)
        self.surface = pygame.Surface((128, 128))
        self.viewport = self.surface.get_rect()
        self.player = SimpleNamespace(klass="Chevalier")

    def draw(self, floor, pos=(0, 0), viewport=None):
        self.renderer.draw(self.surface, floor, pos, self.player, viewport or self.viewport, 1 / 60)

    def test_integer_scale_preserves_every_source_pixel(self):
        source = self.assets.sprite("knight")
        scaled = self.assets.sprite("knight", 3)
        self.assertEqual(scaled.get_size(), (24, 24))
        for y in range(8):
            for x in range(8):
                for dy in range(3):
                    for dx in range(3):
                        self.assertEqual(source.get_at((x, y)), scaled.get_at((x * 3 + dx, y * 3 + dy)))

    def test_atlases_and_fonts_are_cached(self):
        self.assertIs(self.assets.sprite("mage", 2), self.assets.sprite("mage", 2))
        self.assertIs(self.assets.tile("wall", 2, 2), self.assets.tile("wall", 2, 2))
        self.assertIs(self.assets.font(12), self.assets.font(12))
        self.assertFalse(self.assets.missing)

    def test_item_atlas_keeps_transparency_and_stable_variants_across_upgrades(self):
        from rogminal.core import rules as r
        sword=r.Item('Lame de test','weapon',0,3,0,0,'Rare','',None)
        icon=self.assets.item(sword,2)
        self.assertEqual(icon.get_size(),(16,16))
        self.assertIs(icon,self.assets.item(r.upgrade_item(sword),2))
        self.assertIs(icon,self.assets.item(sword,2))
        other=self.assets.item(sword._replace(rarity='Commun'),2)
        self.assertNotEqual(pygame.image.tobytes(icon,'RGBA'),pygame.image.tobytes(other,'RGBA'))
        for y in range(16):
            for x in range(16):
                self.assertEqual(icon.get_at((x,y)).a,other.get_at((x,y)).a)
        self.assertEqual(icon.get_at((0,0)).a,0)
        self.assertIn('items',self.assets._atlases)
        self.assertFalse(self.assets.missing)

    def test_fog_unknown_black_explored_dim_visible_bright(self):
        floor = floor_fixture()
        floor.visible = {(0, 0), (1, 0)}
        floor.discovered = {(0, 0), (1, 0), (2, 0)}
        self.draw(floor)
        lit = self.surface.get_at((16 + 15, 15))
        dim = self.surface.get_at((32 + 15, 15))
        black = self.surface.get_at((48 + 15, 15))
        self.assertGreater(sum(lit[:3]), sum(dim[:3]))
        self.assertGreater(sum(dim[:3]), 0)
        self.assertEqual(tuple(black[:3]), (0, 0, 0))

    def test_poi_memory_is_preserved_without_revealing_unknown(self):
        floor = floor_fixture()
        floor.shops = {(2, 2), (4, 4)}
        floor.visible = {(0, 0)}
        floor.discovered = {(0, 0), (2, 2)}
        floor.seen_shops = {(2, 2)}
        self.draw(floor)
        self.assertEqual(self.renderer.label((2 * 16 + 4, 2 * 16 + 4)), "Marchand")
        self.assertIsNone(self.renderer.hit((4 * 16 + 4, 4 * 16 + 4)))
        remembered = pygame.image.tobytes(self.surface.subsurface((32, 32, 16, 16)), "RGB")
        floor.seen_shops.clear()
        self.draw(floor)
        without_memory = pygame.image.tobytes(self.surface.subsurface((32, 32, 16, 16)), "RGB")
        self.assertNotEqual(remembered, without_memory)
        self.assertIsNone(self.renderer.label((36, 36)))

    def test_hidden_normal_monsters_do_not_leak_through_tooltip(self):
        floor = floor_fixture()
        floor.monsters = {(3, 3)}
        self.draw(floor)
        self.assertIsNone(self.renderer.hit((52, 52)))

    def test_opening_door_preserves_neighbor_walls_and_static_terrain(self):
        floor = floor_fixture()
        floor.grid[3][3] = "#"
        floor.locked_doors = {(3, 3): {"type": "normal"}}
        self.draw(floor)
        closed = self.renderer._terrain
        self.assertEqual(self.renderer.label((3 * 16 + 4, 3 * 16 + 4)), 'Porte verrouillée')
        self.draw(floor)
        self.assertIs(self.renderer._terrain, closed)
        before = pygame.image.tobytes(closed, "RGB")
        floor.grid[3][3] = "·"
        floor.locked_doors.clear()
        self.draw(floor)
        self.assertIs(self.renderer._terrain, closed)
        self.assertEqual(pygame.image.tobytes(self.renderer._terrain, "RGB"), before)
        self.assertIsNone(self.renderer.label((3 * 16 + 4, 3 * 16 + 4)))

    def test_camera_clamps_to_map_edges_even_after_teleport(self):
        floor = floor_fixture(20, 20)
        viewport = pygame.Rect(0, 0, 128, 96)
        self.draw(floor, (0, 0), viewport)
        self.assertEqual(tuple(self.renderer.camera), (0.0, 0.0))
        self.draw(floor, (19, 19), viewport)
        self.assertEqual(tuple(self.renderer.camera), (320 - 128, 320 - 96))
        self.draw(floor_fixture(2, 2), (1, 1), viewport)
        self.assertEqual(tuple(self.renderer.camera), (0.0, 0.0))

    def test_rendering_does_not_advance_gameplay_random_or_mutate_fog(self):
        floor = floor_fixture()
        initial_rng = random.getstate()
        initial_fog = (floor.visible.copy(), floor.discovered.copy())
        with patch("pygame.image.load", wraps=pygame.image.load) as load:
            self.draw(floor)
            loads_after_first_frame = load.call_count
            for _ in range(20):
                self.draw(floor)
            self.assertEqual(load.call_count, loads_after_first_frame)
        self.assertEqual(initial_rng, random.getstate())
        self.assertEqual(initial_fog, (floor.visible, floor.discovered))

    def test_native_zoom_centers_complete_original_map(self):
        floor = floor_fixture(48, 20)
        renderer = WorldRenderer(self.assets, 8)
        canvas = pygame.Surface((640, 360))
        renderer.draw(canvas, floor, (0, 0), self.player, (0, 26, 640, 310), 1 / 60)
        self.assertEqual(renderer.tile_size, 8)
        self.assertEqual(renderer.origin, (128, 101))
        self.assertEqual(tuple(renderer.camera), (0, 0))
        renderer.set_tile_size(16)
        renderer.draw(canvas, floor, (47, 19), self.player, (0, 26, 640, 310), 1 / 60)
        self.assertEqual(renderer._terrain.get_size(), (768, 320))
        self.assertEqual(tuple(renderer.camera), (128, 10))
        renderer.set_tile_size(24)
        renderer.draw(canvas, floor, (47, 19), self.player, (0, 26, 640, 310), 1 / 60)
        self.assertEqual(renderer._terrain.get_size(), (1152, 480))

    def test_room_topology_uses_four_corners_and_native_tmx_horizontal_faces(self):
        grid = [list("#####"), list("#...#"), list("#...#"), list("#...#"), list("#####")]
        expected = {(0, 0): 128, (4, 0): 64, (0, 4): 32, (4, 4): 16,
                    (2, 0): 200, (2, 4): 52, (0, 2): 162, (4, 2): 81}
        for pos, mask in expected.items():
            self.assertEqual(WorldRenderer._wall_mask(grid, *pos), mask)
        floor = floor_fixture(5, 5)
        floor.grid = grid
        self.renderer._build_terrain(floor)
        terrain = self.renderer._terrain
        top = pygame.image.tobytes(terrain.subsurface((32, 0, 16, 16)), "RGB")
        bottom = pygame.image.tobytes(terrain.subsurface((32, 64, 16, 16)), "RGB")
        self.assertEqual(top, bottom, 'TOI sample uses the same perspective face north and south')

    def test_body_font_is_classic_and_decorative_face_is_separate(self):
        font = self.assets.font(12)
        title = self.assets.display_font(12)
        self.assertIsNot(font, title)
        self.assertTrue(all(metric is not None for metric in font.metrics("Étage à découvrir")))
        self.assertIs(title, self.assets.display_font(12))

    def test_scenery_is_deterministic_and_does_not_change_grid(self):
        floor = floor_fixture(48, 20)
        floor.is_village = True
        grid = [row[:] for row in floor.grid]
        renderer = WorldRenderer(self.assets, 8)
        canvas = pygame.Surface((640, 360))
        renderer.draw(canvas, floor, (0, 0), self.player, canvas.get_rect(), 1 / 60)
        expected = list(renderer.decorations)
        self.assertTrue(any(kind == "water" for kind, _, _ in expected))
        self.assertTrue(any(kind == "tree" for kind, _, _ in expected))
        renderer.reset()
        renderer.draw(canvas, floor, (0, 0), self.player, canvas.get_rect(), 1 / 60)
        self.assertEqual(renderer.decorations, expected)
        self.assertEqual(floor.grid, grid)
        self.assertTrue(any(kind == 'bridge' for kind, _, _ in expected))

    def test_enclosed_room_keeps_one_palette_on_all_four_walls(self):
        floor = floor_fixture(15, 15)
        floor.is_village=True
        for n in range(4, 11):
            floor.grid[4][n] = floor.grid[10][n] = '#'
            floor.grid[n][4] = floor.grid[n][10] = '#'
        floor.grid[10][7] = '·'
        self.renderer._build_terrain(floor)
        themes = self.renderer._themes
        self.assertGreater(len(set(themes.values())), 1)
        self.assertEqual(len({themes[p] for p in ((7, 4), (6, 10), (4, 7), (10, 7))}), 1)

    def test_actor_animation_preserves_source_and_uses_integer_zoom(self):
        source = self.assets.sprite('npc', 1)
        original = pygame.image.tobytes(source, 'RGBA')
        phases = set()
        for frame in range(20):
            self.renderer._clock = frame / 15
            image, hop, sway = self.renderer._actor('npc', 2, 3, walking=True)
            phases.add((image.get_size(), hop, sway))
            self.assertEqual(image.get_width() % 2, 0)
            self.assertEqual(image.get_height() % 2, 0)
        self.assertGreater(len(phases), 2)
        self.assertEqual(pygame.image.tobytes(source, 'RGBA'), original)

    def test_shared_and_diagonal_walls_keep_both_vertical_faces(self):
        for mask in (3, 64 | 128, 16 | 32 | 64 | 128):
            tile = self.assets.connected_wall(mask)
            for x, name in ((0, 'wall_right'), (4, 'wall_left')):
                half = pygame.Rect(x, 0, 4, 8)
                self.assertEqual(pygame.image.tobytes(tile.subsurface(half), 'RGBA'),
                                 pygame.image.tobytes(self.assets.tile(name).subsurface(half), 'RGBA'))

    def test_all_floor_neighbourhoods_keep_required_junction_legs(self):
        offsets = ((-1, 0), (1, 0), (0, -1), (0, 1),
                   (-1, -1), (1, -1), (-1, 1), (1, 1))
        for mask in range(256):
            grid = [list('###') for _ in range(3)]
            for bit, (dx, dy) in enumerate(offsets):
                if mask & (1 << bit):
                    grid[1 + dy][1 + dx] = '.'
            self.assertEqual(WorldRenderer._wall_mask(grid, 1, 1), mask)
            for theme in range(7):
                tile = self.assets.connected_wall(mask, theme)
                self.assertIs(tile, self.assets.connected_wall(mask, theme))
                # A wall below this cell must receive each exposed vertical
                # side, even when another floor also creates a horizontal bend.
                if not mask & 8:
                    for x, exposed, native in ((1, mask & (1 | 64), 'wall_right'),
                                               (5, mask & (2 | 128), 'wall_left')):
                        if exposed:
                            self.assertEqual(tile.get_at((x, 5)),
                                             self.assets.tile(native, theme).get_at((x, 5)),
                                             (mask, theme, x))

    def test_t_junction_joins_horizontal_face_to_both_lower_legs(self):
        tile = self.assets.connected_wall(1 | 2 | 4)
        top = pygame.Rect(0, 0, 8, 4)
        self.assertEqual(pygame.image.tobytes(tile.subsurface(top), 'RGBA'),
                         pygame.image.tobytes(self.assets.tile('wall_top').subsurface(top), 'RGBA'))
        for x, name in ((1, 'wall_right'), (5, 'wall_left')):
            self.assertEqual(tile.get_at((x, 5)), self.assets.tile(name).get_at((x, 5)))

    def test_wheel_zoom_is_smooth_and_hover_tracks_scaled_poi(self):
        floor = floor_fixture(20, 20)
        floor.shops = {(10, 10)}
        self.draw(floor, (10, 10))
        self.renderer.zoom_by(1)
        self.draw(floor, (10, 10))
        first = self.renderer.zoom
        self.assertGreater(first, 16)
        self.assertLess(first, self.renderer.zoom_target)
        self.draw(floor, (10, 10))
        self.assertGreater(self.renderer.zoom, first)
        self.renderer.set_zoom(19.5, smooth=False)
        self.draw(floor, (10, 10))
        shop_rect = next(rect for rect, details in self.renderer._hit_regions if details['kind'] == 'shops')
        self.assertEqual(self.renderer.label(shop_rect.center), 'Marchand')
        self.assertEqual(self.renderer.zoom, 19.5)

    def test_free_camera_drag_does_not_move_player_and_movement_resumes_follow(self):
        floor = floor_fixture(40, 30)
        self.draw(floor, (15, 15))
        initial = self.renderer.camera.copy()
        self.renderer.begin_pan((60, 60))
        self.renderer.pan_to((92, 76))
        self.renderer.end_pan()
        self.draw(floor, (15, 15))
        self.assertEqual(self.renderer.camera, initial - (32, 16))
        self.assertEqual(self.renderer._target, pygame.Vector2(15, 15) * 16)
        self.draw(floor, (16, 15))
        self.assertFalse(self.renderer._free_camera)

    def test_summon_follows_previous_player_cell_without_changing_state(self):
        floor = floor_fixture(20, 20)
        self.player.summon = {'id': 'slime', 'hp': 10}
        self.draw(floor, (5, 5))
        self.assertIsNotNone(self.renderer._follower_visual)
        self.draw(floor, (6, 5))
        for _ in range(30):
            self.draw(floor, (6, 5))
        self.assertLess((self.renderer._follower_visual - pygame.Vector2(5, 5) * 16).length(), 0.2)
        self.assertEqual(self.player.summon, {'id': 'slime', 'hp': 10})

    def test_dungeon_icons_use_real_key_and_crate_sprites(self):
        from rogminal.graphics.assets import PROPS
        self.assertEqual(PROPS['key'], (11, 1))
        self.assertEqual(PROPS['boss_key'], (12, 1))
        self.assertEqual(PROPS['crate'], (15, 7))

    def test_map_has_one_direction_sign_and_no_blank_sign_decorations(self):
        floor=floor_fixture(12,12)
        floor.down=(10,10)
        floor.start=(1,1)
        with patch.object(self.assets,'sprite',wraps=self.assets.sprite) as sprite:
            self.draw(floor,floor.down)
        self.assertEqual(len(self.renderer.signs),1)
        self.assertTrue(any(call.args[0].startswith('sign_') for call in sprite.call_args_list))
        self.assertFalse(any(kind in ('rubble_small','carved_stone') for kind,_,_ in self.renderer.decorations))
        floor.visible=floor.discovered={(1,1)}
        self.draw(floor)
        self.assertFalse(any(details['kind']=='signs' for _,details in self.renderer._hit_regions))

    def test_sign_mirrors_native_left_arrow_without_rotating_its_post(self):
        with patch('pygame.transform.rotate',side_effect=AssertionError('Sign rotated')):
            left=self.assets.sprite('sign_left')
            right=self.assets.sprite('sign_right')
        native=self.assets._crop('tiles',(160,8,8,8))
        self.assertEqual(pygame.image.tobytes(left,'RGBA'),pygame.image.tobytes(native,'RGBA'))
        for y in range(8):
            for x in range(8):
                self.assertEqual(right.get_at((x,y)),left.get_at((7-x,y)))

    def test_distinct_enchanter_is_drawn_and_targetable(self):
        floor=floor_fixture()
        floor.enchanters={(2,2)}
        self.draw(floor)
        hit=self.renderer.hit((36,36))
        self.assertEqual(hit['kind'],'enchanters')
        self.assertIn('Enchanteur',hit['label'])

    def test_boss_door_draws_toi_lock_and_normal_door_keeps_wood(self):
        floor=floor_fixture()
        floor.locked_doors={(2,2):'normal',(3,3):'boss'}
        floor.grid[2][2]=floor.grid[3][3]='#'
        with patch.object(self.assets,'sprite',wraps=self.assets.sprite) as sprite:
            self.draw(floor)
        sprite.assert_any_call('door',2)
        sprite.assert_any_call('lock',2)
        self.assertIn('boss',self.renderer.label((52,52)))

    def test_dungeon_biome_unifies_legacy_room_palettes(self):
        floor=floor_fixture(15,8)
        floor.room_rects=[(1,1,5,5),(9,1,5,5)]
        floor.room_themes={0:2,1:1}
        self.renderer._build_terrain(floor)
        self.assertEqual(set(self.renderer._themes.values()),{0})

    def test_each_biome_uses_one_palette_and_only_matching_decorations(self):
        from rogminal.core import rules as r
        from rogminal.core.biomes import BIOMES
        state=random.getstate(); self.addCleanup(random.setstate,state)
        for depth,biome in enumerate(BIOMES):
            random.seed(731+depth)
            floor=r.Floor(depth,graphical=True)
            self.renderer._build_terrain(floor)
            self.assertEqual(set(self.renderer._themes.values()),{biome['tiles']})
            kinds={k for k,x,y in self.renderer.decorations}
            if not biome['plants']:
                self.assertFalse(kinds & {'grass','shrub','tree','moss','water','river'})
            else: self.assertTrue(kinds & {'tree','shrub','grass'})
            if biome['patch']: self.assertIn(biome['patch'],kinds)

    def test_vitals_background_keeps_the_map_visible(self):
        from rogminal.ui.widgets import UI
        from rogminal.core import rules as r
        ui=UI(self.assets)
        self.surface.fill((150,190,210)); ui.begin(self.surface)
        ui.vitals(r.Player('Test'),(0,0),translucent=True)
        color=self.surface.get_at((4,36))
        self.assertGreater(color.r,70)
        self.assertGreater(color.g,100)

    def test_player_screen_projection_matches_fractional_zoom(self):
        floor=floor_fixture(40,30)
        self.renderer.set_zoom(19.5,smooth=False)
        self.draw(floor,(15,15))
        ratio=self.renderer.zoom/self.renderer.tile_size
        native=self.renderer._visual
        # Actor bounce can offset its visual center by a few native pixels.
        expected=(self.renderer.origin[0]+(native.x+8)*ratio,
                  self.renderer.origin[1]+(native.y+8)*ratio)
        self.assertLess(pygame.Vector2(self.renderer.player_screen).distance_to(expected),7)


if __name__ == "__main__":
    unittest.main()
