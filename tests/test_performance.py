"""Performance regressions checked by behaviour/work counts, never FPS limits."""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import tempfile
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import pygame
from rogminal.app import App
from rogminal.core import favorites, rules
from rogminal.core.protocol import Presentation
from rogminal.core.save import load_game, save_game
from rogminal.ui.widgets import RED


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="rogminal-performance-")
        self.addCleanup(temporary.cleanup)
        environment = patch.dict(os.environ, {"ROGMINAL_DATA_DIR": temporary.name,
                                              "SDL_VIDEODRIVER": "dummy",
                                              "SDL_AUDIODRIVER": "dummy"})
        environment.start()
        self.addCleanup(environment.stop)
        self.app = App(seed=42)
        self.app.start(klass="guerrier")
        self.app.transition = 0
        self.addCleanup(self.close)

    def close(self):
        self.app.engine._runner.close()
        pygame.quit()

    def test_unchanged_game_saves_once_then_next_action_saves_again(self):
        app = self.app
        app.autosave_enabled = True
        with patch("rogminal.app.save_game", wraps=save_game) as write:
            app.elapsed = 6
            app.maybe_autosave()
            self.assertEqual(write.call_count, 1)
            for i in range(600):
                app.elapsed += 1 / 60
                app.maybe_autosave()
            self.assertEqual(write.call_count, 1)
            app.advance(("action", "i"))
            app.maybe_autosave()
            self.assertEqual(write.call_count, 1)
            app.advance("q")
            self.assertEqual(write.call_count, 2)
            self.assertFalse(app._save_dirty)
            self.assertEqual(load_game(app.save_path)["pos"], app.engine.state()["pos"])

    def test_failed_autosave_is_throttled_and_keeps_previous_save(self):
        app = self.app
        app.save()
        previous = app.save_path.read_bytes()
        app.engine.player.gold += 7
        app._save_dirty = True
        app.autosave_enabled = True
        with patch("rogminal.app.save_game", side_effect=OSError("disque indisponible")) as write:
            app.elapsed = 6
            app.maybe_autosave()
            for _ in range(120):
                app.elapsed += 1 / 60
                app.maybe_autosave()
                app.save(False)  # Safe-point triggers also honour the backoff.
            self.assertEqual(write.call_count, 1)
            self.assertTrue(app._save_dirty)
            self.assertEqual(app.save_path.read_bytes(), previous)
            app.elapsed = 11
            app.maybe_autosave()
            self.assertEqual(write.call_count, 2)
        # A deliberate F5 retry works immediately, even during the backoff.
        self.assertTrue(app.save())
        self.assertFalse(app._save_dirty)
        self.assertEqual(load_game(app.save_path)["player"].gold, app.engine.player.gold)

    def test_title_never_periodically_resaves_abandoned_session(self):
        app = self.app
        app.autosave_enabled = True
        app.scene = "title"
        app.elapsed = 100
        with patch("rogminal.app.save_game") as write:
            app.maybe_autosave()
        write.assert_not_called()
        self.assertFalse(app.save_path.exists())

    def test_leaving_game_retries_failed_save_without_waiting(self):
        app = self.app
        app.autosave_enabled = True
        app.elapsed = 6
        with patch("rogminal.app.save_game", side_effect=OSError("disque indisponible")):
            app.maybe_autosave()
        app.dispatch("@title")
        self.assertFalse(app._save_dirty)
        self.assertTrue(app.save_path.exists())
        self.assertEqual(app.scene, "title")

    def test_favorites_and_key_binding_are_saved_after_a_clean_save(self):
        app = self.app
        item = rules.CONSUMABLE_POOL[0]
        rules._add_consumable(app.engine.player, item)
        app.save()
        app.dispatch(("@favorite_consumable", item))
        self.assertTrue(app._save_dirty)
        app.save()
        token = favorites.consumable_token(item)
        app.favorites.visible = True
        app.favorites.binding_token = token
        app.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F1, unicode=""))
        self.assertTrue(app._save_dirty)
        app.autosave_enabled = True
        app.elapsed = 6
        app.maybe_autosave()
        restored = load_game(app.save_path)["player"]
        self.assertEqual(favorites.token_for_key(restored, "f1"), token)

    def test_crafting_marks_progress_for_periodic_save(self):
        app = self.app
        fragment = next(item for item in rules.GEM_FRAGMENT_POOL if item.effect == "frag_def_pct")
        rules._add_consumable(app.engine.player, fragment, qty=3)
        app.magic.form, app.magic.essence = "nova", "givre"
        app.scene = "craft"
        app.save()
        app.dispatch("@craft")
        self.assertTrue(app._save_dirty)
        app.autosave_enabled = True
        app.elapsed = 6
        app.maybe_autosave()
        self.assertIn("crafted_nova_givre", load_game(app.save_path)["player"].spell_scrolls)

    def test_camera_drag_ends_on_focus_loss_or_release_in_menu(self):
        app = self.app
        for event in (pygame.event.Event(pygame.WINDOWFOCUSLOST),
                      pygame.event.Event(pygame.MOUSEBUTTONUP, button=3, pos=(30, 30))):
            app.world.begin_pan((10, 10))
            app.scene = "pause"
            app.event(event)
            camera = app.world.camera.copy()
            app.world.pan_to((150, 150))
            self.assertEqual(app.world.camera, camera)
            self.assertFalse(app.world._panning)

    def test_large_bag_prices_only_selected_item_when_selling(self):
        app = self.app
        app.engine.player.inventory = list(rules.COMMON_ITEMS) * 100
        app.advance(("action", "i"))
        with patch.object(rules, "_sell_value", wraps=rules._sell_value) as price:
            app.draw(1 / 60)
            price.assert_not_called()
            request = SimpleNamespace(kind="open_shop", context={})
            app.management.tab = 1
            app.management.selected = 7
            app.management.items(app.ui, app.engine.player, request)
            price.assert_called_once_with(app.engine.player.inventory[7])
            self.assertEqual(len(app.management.entries), 1800)

    def test_text_cache_updates_values_colours_and_width_and_is_bounded(self):
        ui = self.app.ui
        ui.begin(self.app.canvas)
        original_font = self.app.assets.font(12)
        font = Mock(wraps=original_font)
        with patch.object(self.app.assets, "font", return_value=font):
            ui.text("PV 10/20", 0, 0)
            ui.text("PV 10/20", 10, 10)
            self.assertEqual(font.render.call_count, 1)
            ui.text("PV 11/20", 0, 0)
            ui.text("PV 11/20", 0, 0, RED)
            ui.text("PV 11/20", 0, 0, RED, max_width=18)
            self.assertEqual(font.render.call_count, 4)
            self.assertLessEqual(original_font.size(font.render.call_args.args[0])[0], 18)
            for i in range(600):
                ui.text(f"Log {i}", 0, 0)
        self.assertLessEqual(len(ui._text_cache), 512)

    def test_fog_matches_cell_rendering_and_updates_in_place(self):
        renderer = self.app.world
        renderer._terrain = pygame.Surface((128, 128))
        discovered = {(x, y) for y in range(6) for x in range(8)}
        visible = {(1, 1), (2, 1)}
        for origin in ((0, 0), (-11, 7), (9, -15)):
            actual = pygame.Surface((128, 128))
            actual.fill((120, 160, 200))
            expected = actual.copy()
            for y in range(8):
                for x in range(8):
                    rect = (origin[0] + x * 16, origin[1] + y * 16, 16, 16)
                    if (x, y) not in discovered:
                        pygame.draw.rect(expected, (0, 0, 0), rect)
                    elif (x, y) not in visible:
                        expected.blit(renderer._dim, rect)
            renderer._draw_fog(actual, visible, discovered, origin)
            self.assertEqual(pygame.image.tobytes(actual, "RGB"), pygame.image.tobytes(expected, "RGB"))
            discovered.add((1, 6))
            visible.add((1, 6))
        self.assertEqual(renderer._fog_surface.get_at((16, 96)).a, 0)

    def test_in_place_map_edit_rebuilds_terrain_and_reveals_no_unknown_cells(self):
        app = self.app
        state = app.engine.state()
        floor = state["floors"][0]
        state.update(cur=0, pos=floor.start)
        app.start(state)
        app.draw(1 / 60)
        terrain = app.world._terrain
        # Change an unrelated cell without replacing the floor or grid object.
        xx, yy = next((xx, yy) for yy, row in enumerate(floor.grid) for xx, cell in enumerate(row)
                      if cell == "#" and (xx, yy) not in floor.locked_doors)
        floor.grid[yy][xx] = rules.FLOOR
        app.draw(1 / 60)
        self.assertIsNot(terrain, app.world._terrain)
        self.assertEqual(app.world._topology[yy][xx], rules.FLOOR)
        if (xx, yy) not in floor.discovered:
            self.assertEqual(app.world._fog_surface.get_at((xx * 16, yy * 16)), (0, 0, 0, 255))

    def test_reused_display_buffer_matches_nearest_neighbour_after_resize(self):
        app = self.app
        app.draw(1 / 60)
        buffer = app._display_surface
        app.draw(1 / 60)
        self.assertIs(buffer, app._display_surface)
        expected = pygame.transform.scale(app.canvas, app.destination.size)
        self.assertEqual(pygame.image.tobytes(buffer, "RGB"), pygame.image.tobytes(expected, "RGB"))
        app.event(pygame.event.Event(pygame.VIDEORESIZE, w=1920, h=1080))
        app.draw(1 / 60)
        self.assertEqual(app._display_surface.get_size(), (1920, 1080))
        self.assertIsNot(buffer, app._display_surface)

    def test_title_reuses_cached_static_art(self):
        app = self.app
        app.scene = "title"
        veil, logo = app._title_veil, app._title_logo
        app.draw(1 / 60)
        app.draw(1 / 60)
        self.assertIs(app._title_veil, veil)
        self.assertIs(app._title_logo, logo)

    def test_combat_stage_tiles_are_built_once_and_reused(self):
        app = self.app
        player = app.engine.player
        monster = rules.Character("Slime", 20, 3, 1, 0)
        presentation = Presentation()
        presentation.show_combat(player, monster, 'Slime', 2)
        request = SimpleNamespace(kind="fight", mode="choice",
                                  context={"mdef": {"id": "slime"}, "turn_idx": 1,
                                           "combat_state": {}, "poison_turns": 0})
        with patch.object(app.assets, "tile", wraps=app.assets.tile) as tile:
            for _ in range(2):
                app.ui.begin(app.canvas)
                app.battle.draw(app.ui, request, presentation, app.elapsed)
        self.assertEqual(tile.call_count, 1)

    def test_save_serializes_sets_without_json_encoding_every_member(self):
        with patch("rogminal.core.save.json.dumps", wraps=json.dumps) as dumps:
            save_game(self.app.save_path, self.app.engine.state())
        self.assertEqual(dumps.call_count, 1)


if __name__ == "__main__":
    unittest.main()
