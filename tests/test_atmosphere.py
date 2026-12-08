"""Weather and footsteps stay visual, bounded, map-anchored and optional."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

from copy import deepcopy
from pathlib import Path
import random
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame
from rogminal.app import App
from rogminal.core import save
from rogminal.graphics.atmosphere import Atmosphere
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.world import WorldRenderer


def floor_fixture(biome='stone'):
    cells = {(x, y) for x in range(32) for y in range(20)}
    return SimpleNamespace(grid=[['·']*32 for _ in range(20)], depth=0, biome=biome,
                           visible=cells.copy(), discovered=cells.copy(), start=(2, 2), down=None)


class AtmosphereTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        self.addCleanup(pygame.quit)
        self.floor = floor_fixture()
        self.atmosphere = Atmosphere()
        self.bounds = pygame.Rect(0, 0, 32, 20)

    def update(self, pos, dt=.05, intensity=1):
        self.atmosphere.update(dt, pos, self.floor.visible, self.bounds, intensity)

    def test_steps_use_surface_and_do_not_repeat_on_idle_or_teleport(self):
        self.atmosphere.prepare(self.floor, [('water', 3, 3), ('ice', 7, 3), ('grass', 11, 3)])
        for destination, expected in (((3, 3), 'water'), ((7, 3), 'ice'), ((11, 3), 'grass'), ((15, 3), 'dust')):
            self.atmosphere.particles.clear()
            self.update((destination[0]-1, destination[1]), dt=0)
            self.update(destination, dt=0)
            self.assertEqual({p.kind for p in self.atmosphere.particles}, {expected})
            self.assertEqual(len(self.atmosphere.particles), 6)
            self.update(destination, dt=0)
            self.assertEqual(len(self.atmosphere.particles), 6)
            self.update((25, 15), dt=0)
            self.assertEqual(len(self.atmosphere.particles), 6)
        self.floor.biome = 'snow'
        self.atmosphere.prepare(self.floor, [])
        self.atmosphere.particles.clear()
        self.update((24, 15), dt=0)
        self.assertEqual({p.kind for p in self.atmosphere.particles}, {'snow'})

    def test_floor_transition_and_disabled_mode_clear_old_effects(self):
        self.atmosphere.prepare(self.floor, [])
        self.update((2, 2)); self.update((3, 2))
        self.assertTrue(self.atmosphere.particles)
        other = floor_fixture('snow')
        self.atmosphere.prepare(other, [])
        self.assertFalse(self.atmosphere.particles)
        self.update((4, 2))
        self.assertFalse(self.atmosphere.particles)
        self.update((5, 2))
        self.assertTrue(self.atmosphere.particles)
        self.update((6, 2), intensity=0)
        self.assertFalse(self.atmosphere.particles)
        self.update((6, 2))
        self.assertFalse(self.atmosphere.particles)

    def test_embers_only_emit_from_visible_nearby_sources_and_stay_bounded(self):
        self.atmosphere.prepare(self.floor, [('lava', 3, 3), ('torch', 7, 3), ('lava', 26, 15)])
        self.floor.visible = {(7, 3)}
        self.update((2, 2), dt=.15)
        self.assertTrue(self.atmosphere.particles)
        self.assertTrue(all(7 <= p.pos.x < 8 and p.kind == 'ember' for p in self.atmosphere.particles))
        self.floor.visible.clear()
        for _ in range(20): self.update((2, 2), dt=.2)
        self.assertFalse(self.atmosphere.particles)
        for i in range(1000): self.update((2+i%2, 2), dt=0)
        self.assertLessEqual(len(self.atmosphere.particles), Atmosphere.MAX_PARTICLES)

    def test_weather_is_distinct_and_animated_without_touching_gameplay(self):
        assets = AssetManager()
        renderer = WorldRenderer(assets)
        surface = pygame.Surface((320, 240))
        player = SimpleNamespace(klass='Guerrier')
        outputs = []
        for biome in ('snow', 'overgrown', 'lava', 'emerald', 'stone'):
            floor = floor_fixture(biome)
            before = deepcopy(vars(floor))
            rng_state = random.getstate()
            renderer.draw(surface, floor, (6, 6), player, surface.get_rect(), .05)
            first = pygame.image.tobytes(surface, 'RGB')
            for _ in range(12): renderer.draw(surface, floor, (6, 6), player, surface.get_rect(), .05)
            outputs.append(pygame.image.tobytes(surface, 'RGB'))
            self.assertNotEqual(first, outputs[-1])
            self.assertEqual(vars(floor), before)
            self.assertEqual(random.getstate(), rng_state)
        self.assertEqual(len(set(outputs)), len(outputs))

    def test_particles_follow_camera_origin_and_nearest_neighbour_zoom(self):
        self.atmosphere.prepare(self.floor, [])
        self.update((4, 4)); self.update((5, 4))
        a = pygame.Surface((160, 160)); a.fill((0, 0, 0))
        b = a.copy()
        # Isolate transient particles from analytical background weather.
        self.floor.visible = {(5, 4)}
        self.atmosphere.draw(a, a.get_rect(), (0, 0), 16, self.floor.visible)
        self.atmosphere.draw(b, b.get_rect(), (16, 16), 16, self.floor.visible)
        self.assertEqual(pygame.image.tobytes(a.subsurface((80, 64, 16, 16)), 'RGB'),
                         pygame.image.tobytes(b.subsurface((96, 80, 16, 16)), 'RGB'))
        self.assertNotEqual(pygame.image.tobytes(a, 'RGB'), bytes(160*160*3))
        renderer = WorldRenderer()
        renderer.draw(a, self.floor, (5, 4), SimpleNamespace(klass='Guerrier'), a.get_rect(), .05)
        renderer.draw(a, self.floor, (6, 4), SimpleNamespace(klass='Guerrier'), a.get_rect(), .05)
        world_positions = [tuple(p.pos) for p in renderer.atmosphere.particles]
        self.assertTrue(world_positions)
        for zoom in (8, 24, 32):
            renderer.set_zoom(zoom, smooth=False)
            renderer.draw(a, self.floor, (6, 4), SimpleNamespace(klass='Guerrier'), a.get_rect(), 0)
            self.assertEqual([tuple(p.pos) for p in renderer.atmosphere.particles], world_positions)

    def test_fog_and_viewport_hide_weather_without_removing_static_scenery(self):
        renderer = WorldRenderer()
        surface = pygame.Surface((320, 240)); surface.fill((20, 30, 40))
        floor = floor_fixture('snow')
        floor.visible = floor.discovered = {(2, 2), (3, 2)}
        viewport = pygame.Rect(0, 24, 320, 192)
        player = SimpleNamespace(klass='Guerrier')
        for _ in range(10): renderer.draw(surface, floor, (2, 2), player, viewport, .05)
        self.assertEqual(surface.get_at((10, 10))[:3], (20, 30, 40))
        self.assertEqual(surface.get_at((310, 210))[:3], (0, 0, 0))
        # Disabling ambience leaves all decorations in the scene.
        floor.visible = floor.discovered = {(x, y) for x in range(32) for y in range(20)}
        renderer.ambience_intensity = 0
        with patch.object(renderer.atmosphere, 'draw_decor', wraps=renderer.atmosphere.draw_decor) as decor:
            renderer.draw(surface, floor, (2, 2), player, viewport, .05)
        decor.assert_called_once()
        self.assertFalse(renderer.atmosphere.particles)

    def test_animation_speed_changes_atmosphere_clock_not_step_interpolation(self):
        floor = floor_fixture('snow')
        player = SimpleNamespace(klass='Guerrier')
        surface = pygame.Surface((320, 240))
        worlds = [WorldRenderer(), WorldRenderer()]
        for world, speed in zip(worlds, (.5, 2)):
            world.animation_speed = speed
            world.draw(surface, floor, (2, 2), player, surface.get_rect(), .05)
            world.draw(surface, floor, (3, 2), player, surface.get_rect(), .05)
        self.assertEqual(worlds[1].atmosphere.clock, worlds[0].atmosphere.clock*4)
        self.assertEqual(worlds[0]._visual, worlds[1]._visual)

    def test_option_mouse_toggle_persists_and_clamps(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'ROGMINAL_DATA_DIR': directory}):
            app = App(seed=42)
            app.scene = 'options'
            app.draw(.05)
            for _ in range(2):
                button = next(b for b in app.ui.buttons if b.value == ('@setting', 'ambience_intensity', -.5))
                scale = app.destination.width/640
                point = tuple(round(v*scale) for v in button.rect.center)
                app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point))
                app.draw(.05)
            self.assertEqual(app.settings['ambience_intensity'], 0)
            self.assertEqual(app.world.ambience_intensity, 0)
            self.assertEqual(save.load_settings(app.settings_path, app.defaults)['ambience_intensity'], 0)
            path = Path(directory)/'bounded.json'
            save.save_settings(path, {'ambience_intensity': 5})
            self.assertEqual(save.load_settings(path)['ambience_intensity'], 1)


if __name__ == '__main__':
    unittest.main()
