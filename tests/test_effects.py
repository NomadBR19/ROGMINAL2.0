"""Effects must remain visual, bounded, distinct, and optional on silent systems."""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import pygame
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.audio import AudioManager
from rogminal.graphics.effects import CombatVisual, Effects


class EffectsTests(unittest.TestCase):
    def test_player_anchor_moves_every_effect_with_camera_without_mutating_positions(self):
        pygame.font.init()
        assets=AssetManager(); effects=Effects(seed=1)
        effects.emit('spell',(0,0),'Soin',form='nova',source=(0,0),anchor='player')
        effects.update(.1)
        a=pygame.Surface((320,220)); b=a.copy()
        a.fill((0,0,0)); b.fill((0,0,0))
        effects.draw(a,assets,{'player':(90,120)})
        effects.draw(b,assets,{'player':(170,140)})
        self.assertEqual(pygame.image.tobytes(a.subsurface((40,60,100,110)),'RGB'),
                         pygame.image.tobytes(b.subsurface((120,80,100,110)),'RGB'))
        self.assertEqual(tuple(effects.casts[0].target),(0,0))

    def test_level_up_is_visible_longer_than_an_impact(self):
        effects=Effects()
        effects.emit('level',(120,120),'NIVEAU 2 !')
        effects.update(.9)
        self.assertTrue(effects.floats)
        self.assertTrue(any(c.form=='level' for c in effects.casts))
        self.assertGreaterEqual(effects.floats[0].size,20)

    def test_emission_does_not_consume_gameplay_rng(self):
        expected = random.getstate()
        effects = Effects(seed=123)
        for kind in ("damage", "crit", "heal", "poison", "spell", "level", "treasure"):
            effects.emit(kind, (440, 180), "12")
            effects.update(1 / 60)
        self.assertEqual(random.getstate(), expected)

    def test_every_effect_expires_without_blocking(self):
        effects = Effects()
        for kind in ("damage", "crit", "heal", "poison", "spell", "level", "treasure"):
            effects.emit(kind, (440, 180), "12")
        self.assertTrue(effects.active)
        effects.update(2.1)
        self.assertFalse(effects.active)

    def test_forms_and_essences_have_distinct_pixels(self):
        assets = AssetManager()
        frames = set()
        for form in ("trait", "orbe", "nova"):
            for essence in ("braise", "givre", "vide", "stellaire"):
                effects = Effects(seed=7)
                effects.emit("spell", (440, 180), form=form, essence=essence)
                effects.update(0.1)
                frame = pygame.Surface((640, 360))
                frame.fill((0, 0, 0))
                effects.draw(frame, assets)
                pixels = pygame.image.tobytes(frame, "RGB")
                self.assertTrue(any(pixels))
                frames.add(pixels)
        self.assertEqual(len(frames), 12)

    def test_attack_flash_dodge_and_death_finish(self):
        visual = CombatVisual()
        visual.attack()
        visual.damage("monster", 15, crit=True)
        visual.update(0.12)
        self.assertGreater(visual.offset("player")[0], 0)
        self.assertGreater(visual.flash("monster"), 0)
        visual.dodge("monster")
        visual.update(0.1)
        self.assertGreater(visual.offset("monster")[0], 0)
        visual.death("monster")
        visual.update(0.31)
        self.assertEqual(visual.alpha("monster"), 0)
        self.assertEqual(visual.alpha("player"), 255)
        self.assertEqual(visual.offset("player"), (0, 0))
        self.assertEqual(visual.shake, (0, 0))

    def test_effect_count_remains_bounded_with_fast_inputs(self):
        effects = Effects()
        for _ in range(1000):
            effects.emit("spell", (440, 180), "12", form="orbe")
        self.assertLessEqual(len(effects.particles), 320)
        self.assertLessEqual(len(effects.floats), 24)
        self.assertLessEqual(len(effects.casts), 16)


class AudioTests(unittest.TestCase):
    def test_no_audio_files_does_not_open_audio_device(self):
        with tempfile.TemporaryDirectory() as directory:
            audio = AudioManager(root=directory)
            with patch("pygame.mixer.init") as init:
                self.assertFalse(audio.available)
                self.assertFalse(audio.play("attack"))
                self.assertFalse(audio.play_music())
                init.assert_not_called()

    def test_corrupt_optional_file_is_ignored_and_not_retried(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.wav"
            path.write_bytes(b"Not audio")
            audio = AudioManager(paths={"attack": path})
            with patch.object(audio, "_ready", return_value=True), patch("pygame.mixer.Sound", side_effect=pygame.error("invalid audio")) as loader:
                self.assertFalse(audio.play("attack"))
                self.assertFalse(audio.play("attack"))
                self.assertEqual(loader.call_count, 1)

    def test_volume_values_are_clamped(self):
        audio = AudioManager()
        audio.set_volumes(music=-1, sfx=9)
        self.assertEqual(audio.music_volume, 0)
        self.assertEqual(audio.sfx_volume, 1)


if __name__ == "__main__":
    unittest.main()
