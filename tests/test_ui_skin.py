"""Native frame proportions remain intact when windows grow."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
import unittest
from unittest.mock import patch
import pygame
from rogminal.graphics.assets import AssetManager
from rogminal.ui.widgets import UI


class UISkinTests(unittest.TestCase):
    def setUp(self):
        self.ui = UI(AssetManager())

    def test_window_growth_preserves_all_native_corner_pixels(self):
        atlas = self.ui._skin.atlas
        for width, height in ((120, 100), (624, 294)):
            frame = self.ui.frame((width, height))
            self.assertIs(frame, self.ui.frame((width, height)))
            for sx, sy, dx, dy in ((24, 72, 0, 0), (41, 72, width-7, 0),
                                   (24, 89, 0, height-7), (41, 89, width-7, height-7)):
                native = pygame.Surface((7, 7), pygame.SRCALPHA)
                native.blit(atlas, (0, 0), (sx, sy, 7, 7))
                self.assertEqual(pygame.image.tobytes(frame.subsurface((dx, dy, 7, 7)), 'RGBA'),
                                 pygame.image.tobytes(native, 'RGBA'))

    def test_jewel_does_not_stretch_across_the_top_rail(self):
        for width in (120, 624):
            frame = self.ui.frame((width, 160))
            decorated = [x for x in range(8, width-8) if frame.get_at((x, 7)).a]
            self.assertTrue(decorated)
            self.assertTrue(all((width-8)//2 <= x < (width-8)//2+8 for x in decorated))
            self.assertEqual(frame.get_at((width//2, 80)).a, 0)

    def test_compact_combat_button_has_white_label_and_visible_shortcut(self):
        surface = pygame.Surface((240, 70))
        self.ui.begin(surface)
        self.ui.focus = -1
        rect = pygame.Rect(16, 10, 96, 28)
        with patch.object(self.ui.assets, 'sprite') as sprite, \
                patch.object(self.ui, 'text', wraps=self.ui.text) as text:
            self.ui.action_button(rect, 'Sorts', '3')
        sprite.assert_not_called()
        # All actions use the interface's near-neutral charcoal background.
        face_color = surface.get_at((rect.x+23, rect.centery))[:3]
        self.assertLessEqual(max(face_color)-min(face_color), 10)
        self.assertEqual([call.args[0] for call in text.call_args_list], ['3', 'Sorts', 'Sorts'])
        label, x, y, foreground, size, _ = text.call_args.args
        self.assertEqual(foreground, (255, 255, 255))
        width, height = self.ui.assets.font(size).size(label)
        self.assertLessEqual(abs(x+width/2-(rect.x+25+(rect.w-30)/2)), 1)
        self.assertLessEqual(abs(y+height/2-rect.centery), 1)
        self.assertLessEqual(x+width, rect.right-5)
        self.assertEqual(self.ui.buttons[0].label, 'Sorts')
        self.assertEqual(self.ui.buttons[0].value, '3')

    def test_combat_button_hover_focus_and_activation(self):
        rect = pygame.Rect(16, 10, 96, 28)
        normal = self.ui._skin.action_face(rect.size).get_at((23, rect.h//2))[:3]
        for hovered, focused, enabled in ((False, False, True), (True, False, True),
                                          (False, True, True), (True, True, False)):
            with self.subTest(hovered=hovered, focused=focused, enabled=enabled):
                surface = pygame.Surface((240, 70))
                self.ui.begin(surface, rect.center if hovered else (-1, -1))
                self.ui.focus = 0 if focused else -1
                self.ui.action_button(rect, 'Attaquer', '1', 'Une attaque.', enabled=enabled)
                pixel = surface.get_at((rect.x+23, rect.centery))[:3]
                if not enabled:
                    self.assertTrue(all(actual < base for actual, base in zip(pixel, normal)))
                elif hovered or focused:
                    self.assertTrue(all(actual > base for actual, base in zip(pixel, normal)))
                else:
                    self.assertEqual(pixel, normal)
                if hovered:
                    self.assertEqual(self.ui.hover_tip, 'Une attaque.')
                    click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1)
                    self.assertEqual(self.ui.event(click), '1' if enabled else None)
                if focused:
                    key = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
                    self.assertEqual(self.ui.event(key), '1' if enabled else None)

    def test_compact_button_has_depth_and_thin_native_rail(self):
        size = (96, 28)
        face = self.ui._skin.action_face(size)
        top, bottom = face.get_at((50, 5)), face.get_at((50, 21))
        self.assertTrue(all(a > b for a, b in zip(top[:3], bottom[:3])))
        native = pygame.Surface((96, 27), pygame.SRCALPHA)
        rail = self.ui.frame((96, 27), 'button').copy()
        rail.set_alpha(175)
        native.blit(rail, (0, 0))
        self.assertEqual(pygame.image.tobytes(face.subsurface((0, 0, 96, 1)), 'RGBA'),
                         pygame.image.tobytes(native.subsurface((0, 0, 96, 1)), 'RGBA'))
        self.assertEqual(face.get_at((50, 27))[:3], (6, 7, 13))

    def test_combat_button_face_is_cached_per_visual_state(self):
        surface = pygame.Surface((240, 70))
        rect = pygame.Rect(16, 10, 96, 28)
        with patch.object(self.ui._skin, 'action_face', wraps=self.ui._skin.action_face) as draw:
            for focused in (False, False, True, True):
                self.ui.begin(surface)
                self.ui.focus = 0 if focused else -1
                self.ui.action_button(rect, 'Attaquer', '1')
            self.assertEqual(draw.call_count, 2)

    def test_all_action_labels_and_shortcuts_fit_the_compact_button(self):
        for label, value in (('Attaquer', '1'), ('Spéciale', '2'), ('Sorts', '3'),
                             ('Objet', '4'), ('Favoris', 'f'), ('Fuir', 'q')):
            with self.subTest(label=label):
                self.ui.begin(pygame.Surface((120, 50)))
                rect = pygame.Rect(10, 10, max(76, self.ui.assets.font(12).size(label)[0]+34), 28)
                with patch.object(self.ui, 'text', wraps=self.ui.text) as text:
                    self.ui.action_button(rect, label, value)
                self.assertEqual(text.call_args_list[0].args[0], value.upper())
                _, x, y, _, size, available = text.call_args.args
                width, height = self.ui.assets.font(size).size(label)
                self.assertLessEqual(width, available, 'The action must not be truncated')
                self.assertGreaterEqual(x, rect.x+25)
                self.assertLessEqual(x+width, rect.right-5)
                self.assertGreaterEqual(y, rect.top)
                self.assertLessEqual(y+height, rect.bottom)
