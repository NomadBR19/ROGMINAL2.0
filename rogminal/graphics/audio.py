"""Optional local audio. No files means silence, without requiring an audio device."""
from __future__ import annotations

from pathlib import Path
import pygame


EVENTS = ("move", "attack", "damage", "crit", "spell", "potion", "purchase", "chest", "level", "stairs", "guardian_warn")
ALIASES = {"critical": "crit", "buy": "purchase", "shop": "purchase", "treasure": "chest",
           "level-up": "level", "levelup": "level", "step": "move", "stair": "stairs", "heal": "potion"}


class AudioManager:
    def __init__(self, root=None, paths=None):
        if isinstance(root, dict) and paths is None:
            paths, root = root, None
        self.root = Path(root) if root else Path(__file__).resolve().parents[2] / "assets" / "audio"
        self.paths = {str(key): Path(value) for key, value in (paths or {}).items()}
        self.music_volume = 0.5
        self.sfx_volume = 0.7
        self.enabled = True
        self._sounds = {}
        self._failed = set()
        self._audio_failed = False
        self._music = None
        for kind in EVENTS:
            if kind not in self.paths:
                for suffix in (".wav", ".ogg", ".mp3"):
                    candidate = self.root / "sfx" / (kind + suffix)
                    if candidate.is_file():
                        self.paths[kind] = candidate
                        break

    @property
    def available(self):
        return any(path.is_file() for path in self.paths.values())

    def _ready(self):
        if not self.enabled or self._audio_failed:
            return False
        if not pygame.mixer.get_init():
            try:
                pygame.mixer.init()
            except pygame.error:
                self._audio_failed = True
                return False
        return True

    def set_volumes(self, music=None, sfx=None):
        if music is not None:
            self.music_volume = min(1.0, max(0.0, float(music)))
        if sfx is not None:
            self.sfx_volume = min(1.0, max(0.0, float(sfx)))
        for sound in self._sounds.values():
            sound.set_volume(self.sfx_volume)
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(self.music_volume)

    def play(self, kind):
        kind = ALIASES.get(kind, kind)
        path = self.paths.get(kind)
        if path is None or not path.is_file() or kind in self._failed or self.sfx_volume <= 0:
            return False
        if not self._ready():
            return False
        if kind not in self._sounds:
            try:
                self._sounds[kind] = pygame.mixer.Sound(str(path))
                self._sounds[kind].set_volume(self.sfx_volume)
            except (OSError, pygame.error):
                self._failed.add(kind)
                return False
        try:
            return self._sounds[kind].play() is not None
        except pygame.error:
            return False

    def play_music(self, name="theme", loops=-1, fade_ms=0):
        names = (name, "theme") if name != "theme" else ("theme",)
        candidates = []
        for cue in names:
            override = self.paths.get("music" if cue == "theme" else "music:" + cue)
            if override is not None:
                candidates.append(override)
            candidates.append(self.root / "music" / cue)
            candidates.extend(self.root / "music" / (cue + suffix)
                              for suffix in (".ogg", ".mp3", ".wav"))
        for path in candidates:
            if not path.is_file() or path in self._failed:
                continue
            if not self._ready():
                return False
            if self._music == path and pygame.mixer.music.get_busy():
                return True
            try:
                pygame.mixer.music.load(str(path))
                pygame.mixer.music.set_volume(self.music_volume)
                pygame.mixer.music.play(loops, fade_ms=fade_ms)
                self._music = path
                return True
            except (OSError, pygame.error):
                self._failed.add(path)
        return False

    def stop(self):
        if pygame.mixer.get_init():
            pygame.mixer.stop()
            pygame.mixer.music.stop()
        self._music = None
