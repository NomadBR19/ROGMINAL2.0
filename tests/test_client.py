"""Real SDL client flows with every file isolated from the user's data."""

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pygame

from rogminal.app import App
from rogminal.core import rules
from rogminal.core.save import load_settings


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="rogminal-client-")
        self.addCleanup(self.temporary.cleanup)
        environment = patch.dict(os.environ, {"ROGMINAL_DATA_DIR": self.temporary.name,
                                              "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"})
        environment.start()
        self.addCleanup(environment.stop)
        self.apps = []
        self.addCleanup(self.close_apps)
        self.app = self.make_app()

    def make_app(self):
        app = App(seed=421)
        self.apps.append(app)
        self.assertEqual(app.data_dir, Path(self.temporary.name))
        app.draw(1 / 60)
        return app

    def close_apps(self):
        for app in self.apps:
            if app.engine is not None and app.engine._runner is not None:
                app.engine._runner.close()
        pygame.quit()

    def render(self):
        self.app.draw(1 / 60)

    def key(self, key, redraw=True):
        self.app.event(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=""))
        self.app.event(pygame.event.Event(pygame.KEYUP, key=key))
        if redraw:
            self.render()

    def choose(self, value):
        """Select actual widgets with mouse input, without direct dispatch."""
        self.render()
        button = next((button for button in self.app.ui.buttons
                       if button.value == value and button.enabled), None)
        self.assertIsNotNone(button, f"Missing enabled button {value!r}")
        x,y = button.rect.center
        dest = self.app.destination
        scale = dest.width//640
        self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,
                                         pos=(dest.x+x*scale,dest.y+y*scale)))
        self.render()
        if value=='@new':
            self.assertEqual(self.app.scene,'class_select')
            self.choose(('@class','guerrier'))

    def test_default_and_corrupt_options_allow_launching(self):
        self.assertEqual(self.app.scene, "title")
        self.assertFalse(self.app.fullscreen)
        self.assertEqual(self.app.settings["scale"], 2)
        self.assertEqual(self.app.settings["music_volume"], 0.5)
        self.assertFalse(self.app.save_path.exists())
        self.app.settings_path.write_text("{truncated", encoding="utf-8")
        self.app = self.make_app()
        self.assertEqual(self.app.settings["scale"], 2)
        self.assertFalse(self.app.fullscreen)
        self.assertEqual(self.app.world.tile_size, 16)

    def test_options_scale_fullscreen_and_return_persist(self):
        self.choose("@options")
        self.assertEqual(self.app.scene, "options")
        self.choose(("@setting", "music_volume", 0.1))
        self.choose(("@setting", "sfx_volume", -0.1))
        self.choose(("@setting", "animation_speed", 0.5))
        self.choose(("@setting", "scale", 1))
        self.assertEqual(self.app.settings["scale"], 3)
        self.assertEqual(self.app.window.get_size(), (1920, 1080))
        self.key(pygame.K_F11)
        self.assertTrue(self.app.fullscreen)
        self.key(pygame.K_F11)
        self.assertFalse(self.app.fullscreen)
        self.assertEqual(self.app.window.get_size(), (1920, 1080))
        self.key(pygame.K_ESCAPE)
        self.assertEqual(self.app.scene, "title")
        saved = load_settings(self.app.settings_path, self.app.defaults)
        self.assertEqual((saved["music_volume"], saved["sfx_volume"], saved["animation_speed"]), (0.6, 0.6, 1.5))
        self.app = self.make_app()
        self.assertEqual(self.app.settings["scale"], 3)
        self.assertEqual(self.app.audio.music_volume, 0.6)
        self.assertEqual(self.app.effects.speed, 1.5)

    def test_options_from_pause_return_to_pause_then_game(self):
        self.choose("@new")
        self.key(pygame.K_ESCAPE)
        self.choose("@options")
        self.choose("@options_back")
        self.assertEqual(self.app.scene, "pause")
        self.choose("@resume")
        self.assertEqual(self.app.scene, "game")
        self.assertEqual(self.app.engine.request.kind, "explore")

    def test_f5_saves_exploration_rejects_open_service_and_continue_restores(self):
        self.key(pygame.K_F5)
        self.assertFalse(self.app.save_path.exists())
        self.choose("@new")
        self.app.engine.player.gold = 321
        original_grid = self.app.engine.state()["floors"][0].grid
        self.key(pygame.K_F5)
        self.assertTrue(self.app.save_path.is_file())
        previous = self.app.save_path.read_bytes()
        self.key(pygame.K_i)
        self.app.engine.player.gold = 999
        self.key(pygame.K_F5)
        self.assertEqual(self.app.save_path.read_bytes(), previous)
        self.assertEqual(self.app.engine.request.kind, "open_inventory")
        self.key(pygame.K_ESCAPE)
        self.key(pygame.K_ESCAPE)
        self.choose("@title")
        self.choose("@continue")
        self.assertEqual(self.app.scene, "game")
        self.assertEqual(self.app.engine.player.gold, 321)
        self.assertEqual(self.app.engine.state()["floors"][0].grid, original_grid)

    def test_bad_save_reports_error_without_starting_a_game(self):
        self.app.save_path.write_text("{broken", encoding="utf-8")
        self.choose("@continue")
        self.assertEqual(self.app.scene, "title")
        self.assertIsNone(self.app.engine)
        self.assertIn("impossible", self.app.notice.lower())

    def test_legacy_save_without_class_reopens_class_choice_and_keeps_progress(self):
        self.app.start()
        self.app.engine.player.gold=213
        state=self.app.engine.state()
        del state['village'].enchanters
        from rogminal.core.save import save_game
        save_game(self.app.save_path,state)
        self.app.scene='title'
        self.choose('@continue')
        self.assertEqual(self.app.scene,'class_select')
        self.choose(('@class','mage'))
        self.assertEqual(self.app.engine.player.gold,213)
        self.assertEqual(self.app.engine.player.klass,'Mage')
        self.assertTrue(self.app.engine.state()['village'].enchanters)

    def test_failed_save_keeps_previous_file_and_reports_error(self):
        self.choose("@new")
        self.key(pygame.K_F5)
        previous = self.app.save_path.read_bytes()
        with patch("rogminal.app.save_game", side_effect=OSError("disque indisponible")):
            self.key(pygame.K_F5)
        self.assertEqual(self.app.save_path.read_bytes(), previous)
        self.assertIn("impossible", self.app.notice.lower())

    def test_keyboard_zoom_is_smooth_bounded_and_persisted(self):
        self.choose("@new")
        renderer=self.app.world
        self.key(pygame.K_MINUS)
        self.assertIs(renderer,self.app.world)
        self.assertLess(renderer.zoom_target,16)
        self.assertGreater(renderer.zoom,renderer.zoom_target)
        for _ in range(80): self.key(pygame.K_MINUS,redraw=False)
        self.assertEqual(renderer.zoom_target,8)
        for _ in range(100): self.key(pygame.K_PLUS,redraw=False)
        self.assertEqual(renderer.zoom_target,32)
        self.key(pygame.K_MINUS)
        target=renderer.zoom_target
        self.app = self.make_app()
        self.assertAlmostEqual(self.app.world.zoom_target,target)
        self.assertAlmostEqual(self.app.settings["map_zoom"],target)

    def test_adjacent_workshop_craft_and_save_restore(self):
        self.choose("@new")
        state = self.app.engine.state()
        player = state["player"]
        rules.apply_player_class_choice(player, "mage")
        trainer = next(iter(state["village"].enchanters))
        state["pos"] = (trainer[0], trainer[1] + 1)
        player.last_move = (0, -1)
        fragment = next(item for item in rules.GEM_FRAGMENT_POOL if item.effect == "frag_def_pct")
        rules._add_consumable(player, fragment, qty=3)
        self.app.start(state)
        self.key(pygame.K_e)
        self.assertEqual(self.app.scene, "workshop")
        self.choose("@enchant")
        self.choose(("@form", "nova"))
        self.choose(("@essence", "givre"))
        self.choose("@craft")
        sid = "crafted_nova_givre"
        self.assertIn(sid, player.spell_scrolls)
        self.assertEqual(player.custom_spells[sid]["cost"], 3)
        self.assertEqual(rules._consumable_total_count(player), 0)
        self.choose("@workshop")
        self.choose("@resume")
        self.key(pygame.K_F5)
        self.app = self.make_app()
        self.choose("@continue")
        restored = self.app.engine.player
        self.assertIn(sid, restored.spell_scrolls)
        self.assertEqual(restored.custom_spells[sid]["essence"], "givre")
        self.assertEqual(self.app.engine.state()["pos"], state["pos"])

    def test_spellbook_favorite_reorder_destroy_confirmation(self):
        self.choose("@new")
        player = self.app.engine.player
        player.spellbook_unlocked = True
        player.spell_scrolls = ["pulse", "spark", "teleport"]
        self.key(pygame.K_g)
        self.assertEqual(self.app.engine.request.kind, "open_spellbook")
        self.choose(("@magic_select", 2))
        self.choose("f3")
        self.assertEqual(rules._favorite_spell_ids(player), ["teleport"])
        self.choose("r3 2")
        self.assertEqual(player.spell_scrolls, ["pulse", "teleport", "spark"])
        self.choose(("@magic_select", 1))
        name = rules._spell_by_id("teleport").name
        self.choose(("@spell_delete", name, "d2"))
        self.assertIsNotNone(self.app.magic.pending)
        self.key(pygame.K_ESCAPE)
        self.assertIsNone(self.app.magic.pending)
        self.assertIn("teleport", player.spell_scrolls)
        self.choose(("@spell_delete", name, "d2"))
        self.choose(("@spell_confirm", "d2"))
        self.assertEqual(player.spell_scrolls, ["pulse", "spark"])
        self.assertEqual(rules._favorite_spell_ids(player), [])
        self.choose("q")
        self.assertEqual(self.app.engine.request.kind, "explore")


if __name__ == "__main__":
    unittest.main()
