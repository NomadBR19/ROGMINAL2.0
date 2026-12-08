"""Stable unified favorites, native action routing and floating UI behavior."""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from pathlib import Path
import tempfile
import unittest

import pygame

from rogminal.core import Engine, Request
from rogminal.core import favorites as f, rules as r, save
from rogminal.graphics.assets import AssetManager
from rogminal.ui.favorites import FavoritesUI
from rogminal.ui.magic import MagicUI
from rogminal.ui.widgets import UI


def exploring_engine():
    engine = Engine(903)
    engine.start()
    for _ in range(8):
        if engine.request.kind == "explore":
            return engine
        engine.advance("" if engine.request.mode == "ack" else "1")
    raise AssertionError("Could not reach exploration")


class FavoriteTests(unittest.TestCase):
    def setUp(self):
        self.engine = exploring_engine()
        self.player = self.engine.player
        self.player.spellbook_unlocked = True
        self.player.spell_scrolls = ["pulse", "spark", "mending", "teleport"]
        self.potion = r.Consumable("Potion favorite", "heal", 15, "Commun", "Restaure 15 PV.")

    def tearDown(self):
        if self.engine._runner:
            self.engine._runner.close()

    def start_combat(self):
        self.player.hp = 450
        self.player.max_hp = 500
        self.engine._runner.close()
        self.engine._runner = r.fight(self.player, 0)
        self.engine.request = None
        self.engine.done = False
        self.engine.advance()
        monster = self.engine.presentation.combat["monster"]
        monster.hp = monster.max_hp = 500
        monster.atk = 10
        return monster

    def test_unifies_spells_and_consumables_without_spellbook_requirement(self):
        f.toggle_spell(self.player, "pulse")
        f.toggle_consumable(self.player, self.potion)
        r._add_consumable(self.player, self.potion, 2)
        entries = f.entries(self.player, "combat")
        self.assertEqual([entry["kind"] for entry in entries], ["spell", "consumable"])
        self.assertEqual(entries[1]["quantity"], 2)
        self.player.spellbook_unlocked = False
        entries = f.entries(self.player, "combat")
        self.assertFalse(entries[0]["usable"])
        self.assertTrue(entries[1]["usable"])

    def test_stable_identity_distinguishes_items_with_same_name(self):
        other = self.potion._replace(power=30)
        self.assertNotEqual(f.consumable_token(other), f.consumable_token(self.potion))
        self.assertEqual(f.consumable_token(self.potion), f.consumable_token(self.potion._replace()))

    def test_reassignment_is_unique_and_reserved_keys_do_not_mutate(self):
        f.toggle_spell(self.player, "pulse")
        f.toggle_consumable(self.player, self.potion)
        spell = f.spell_token("pulse")
        potion = f.consumable_token(self.potion)
        self.assertTrue(f.bind(self.player, spell, "1")[0])
        self.assertTrue(f.bind(self.player, potion, "&")[0])
        self.assertEqual(f.token_for_key(self.player, "1"), potion)
        self.assertEqual(f.key_for_token(self.player, spell), "")
        before = dict(self.player.favorite_bindings)
        self.assertFalse(f.bind(self.player, potion, "F5")[0])
        self.assertEqual(self.player.favorite_bindings, before)
        self.assertTrue(f.bind(self.player, potion, "F2")[0])
        self.assertIsNone(f.token_for_key(self.player, "1"))
        self.assertEqual(f.token_for_key(self.player, "f2"), potion)

    def test_deleted_favorite_or_scroll_releases_its_binding(self):
        f.toggle_spell(self.player, "pulse")
        f.bind(self.player, f.spell_token("pulse"), "1")
        self.player.spell_scrolls.remove("pulse")
        self.assertEqual(f.entries(self.player), [])
        self.assertIsNone(f.token_for_key(self.player, "1"))
        f.toggle_consumable(self.player, self.potion)
        token = f.consumable_token(self.potion)
        f.bind(self.player, token, "2")
        self.assertTrue(f.remove(self.player, token))
        self.assertIsNone(f.token_for_key(self.player, "2"))

    def test_depleted_consumable_keeps_binding_and_returns_after_restock(self):
        f.toggle_consumable(self.player, self.potion)
        token = f.consumable_token(self.potion)
        f.bind(self.player, token, "1")
        before = self.engine.request
        rng_before = self.engine.state()["rng_state"]
        self.assertFalse(f.activate(self.engine, token)[0])
        self.assertIs(self.engine.request, before)
        self.assertEqual(self.engine.state()["rng_state"], rng_before)
        self.assertEqual(f.token_for_key(self.player, "1"), token)
        r._add_consumable(self.player, self.potion, 1)
        self.assertTrue(f.entries(self.player)[0]["usable"])

    def test_explore_consumable_uses_correct_stack_after_reordering(self):
        other = self.potion._replace(name="Autre potion", power=1)
        self.player.consumables = [{"item": other, "qty": 1}, {"item": self.potion, "qty": 2}]
        f.toggle_consumable(self.player, self.potion)
        self.player.hp = self.player.max_hp - 20
        before = self.player.hp
        self.assertTrue(f.activate(self.engine, f.consumable_token(self.potion))[0])
        self.assertEqual(self.player.hp, before + 15)
        self.assertEqual(self.engine.request.kind, "explore")
        stacks = r._consumable_stacks(self.player)
        self.assertEqual([(stack["item"], stack["qty"]) for stack in stacks], [(other, 1), (self.potion, 1)])

    def test_exploration_spell_uses_updated_spellbook_position(self):
        self.player.hp = self.player.max_hp - 10
        f.toggle_spell(self.player, "mending")
        self.player.spell_scrolls = ["mending", "teleport", "spark", "pulse"]
        before = self.player.hp
        submitted = []
        def advance(value):
            submitted.append(value)
            return self.engine.advance(value)
        self.assertTrue(f.activate(self.engine, f.spell_token("mending"), advance)[0])
        self.assertEqual(submitted, [("quick_spell", 1)])
        self.assertGreater(self.player.hp, before)
        self.assertEqual(self.player.spells_cast_this_floor, 1)

    def test_combat_only_spell_rejected_during_exploration_without_decision(self):
        f.toggle_spell(self.player, "spark")
        before = self.engine.request
        self.assertFalse(f.activate(self.engine, f.spell_token("spark"))[0])
        self.assertIs(self.engine.request, before)

    def test_combat_spell_uses_one_native_turn(self):
        f.toggle_spell(self.player, "pulse")
        monster = self.start_combat()
        before = monster.hp
        turn = self.engine.request.context["turn_idx"]
        self.assertTrue(f.activate(self.engine, f.spell_token("pulse"))[0])
        self.assertLess(monster.hp, before)
        self.assertEqual(self.engine.request.kind, "fight")
        self.assertEqual(self.engine.request.context["turn_idx"], turn + 1)
        self.assertEqual(self.player.spells_cast_this_floor, 0)

    def test_combat_consumable_uses_one_native_turn_and_one_unit(self):
        r._add_consumable(self.player, self.potion, 2)
        f.toggle_consumable(self.player, self.potion)
        self.start_combat()
        turn = self.engine.request.context["turn_idx"]
        self.assertTrue(f.activate(self.engine, f.consumable_token(self.potion))[0])
        self.assertEqual(self.engine.request.kind, "fight")
        self.assertEqual(self.engine.request.context["turn_idx"], turn + 1)
        self.assertEqual(r._consumable_total_count(self.player), 1)

    def test_save_roundtrip_keeps_bindings_and_consumable_catalog(self):
        f.toggle_consumable(self.player, self.potion)
        f.toggle_spell(self.player, "mending")
        token = f.consumable_token(self.potion)
        f.bind(self.player, token, "4")
        f.bind(self.player, f.spell_token("mending"), "2")
        r._add_consumable(self.player, self.potion, 3)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "favorites.json"
            save.save_game(path, self.engine.state())
            loaded = save.load_game(path)["player"]
        self.assertEqual(f.token_for_key(loaded, "4"), token)
        self.assertEqual(f.token_for_key(loaded, "2"), f.spell_token("mending"))
        self.assertEqual(f.entries(loaded)[1]["quantity"], 3)


class FavoriteUITests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        self.ui = UI(AssetManager())
        self.canvas = pygame.Surface((640, 360))
        self.ui.begin(self.canvas)
        self.player = r.Player("UI")
        self.player.spellbook_unlocked = True
        self.player.spell_scrolls = ["pulse", "mending"]
        f.toggle_spell(self.player, "mending")
        self.menu = FavoritesUI()

    def tearDown(self):
        pygame.quit()

    def test_floating_panel_clears_background_buttons_and_toggles(self):
        self.ui.button((500, 100, 90, 20), "Fond", "unexpected")
        self.assertTrue(self.menu.toggle())
        self.menu.draw(self.ui, self.player)
        self.assertTrue(self.ui.buttons)
        self.assertTrue(all(isinstance(button.value, tuple) and button.value[0].startswith("@favorite_") for button in self.ui.buttons))
        self.assertTrue(all(button.rect.right <= 302 for button in self.ui.buttons))
        self.assertFalse(self.menu.toggle())

    def test_assignment_capture_respects_reserved_keys_cancel_and_unbind(self):
        token = f.spell_token("mending")
        self.menu.toggle()
        self.menu.handle(("@favorite_bind", token), self.player)
        self.assertTrue(self.menu.capture_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5), self.player))
        self.assertEqual(self.menu.binding_token, token)
        self.menu.capture_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F2), self.player)
        self.assertIsNone(self.menu.binding_token)
        self.assertEqual(f.token_for_key(self.player, "f2"), token)
        self.menu.handle(("@favorite_bind", token), self.player)
        self.menu.capture_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DELETE), self.player)
        self.assertIsNone(f.token_for_key(self.player, "f2"))
        self.menu.handle(("@favorite_bind", token), self.player)
        self.menu.capture_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), self.player)
        self.assertIsNone(self.menu.binding_token)
        self.assertTrue(self.menu.visible)

    def test_page_change_selects_an_item_visible_on_the_new_page(self):
        for index in range(6):
            item = r.Consumable(f"Potion {index}", "heal", index + 1, "Commun", "")
            f.toggle_consumable(self.player, item)
        self.menu.toggle()
        self.menu.draw(self.ui, self.player)
        old = self.menu.selected
        self.menu.handle(("@favorite_page", 1), self.player)
        self.menu.draw(self.ui, self.player)
        self.assertNotEqual(self.menu.selected, old)
        self.assertEqual(self.menu.selected, f.entries(self.player)[5]["token"])

    def test_spellbook_has_fav_state_and_no_favorites_tab(self):
        MagicUI().draw(self.ui, Request("open_spellbook", {"player": self.player}))
        tabs = [button.label for button in self.ui.buttons if isinstance(button.value, tuple) and button.value[0] == "@magic_tab"]
        self.assertEqual(tabs, ["Connus", "Façonnés", "Fragments"])
        self.assertTrue(any(button.label.startswith("FAV") for button in self.ui.buttons))


if __name__ == "__main__":
    unittest.main()
