"""Regression checks against the preserved, functional terminal rules."""
import ast
import contextlib
import inspect
import io
import random
import unittest
from pathlib import Path
from unittest.mock import patch

import rpg_roguelike_terminal as reference
from rogminal.core import Engine, Presentation, Request
from rogminal.core import rules
from rogminal.core.protocol import _CURRENT


def run_service(service, choose):
    """Drive a decision service without any display or terminal input."""
    view = Presentation()
    token = _CURRENT.set(view)
    try:
        value = None
        for _ in range(2000):
            try:
                request = service.send(value)
            except StopIteration as result:
                return result.value, view
            if not isinstance(request, Request):
                raise AssertionError(request)
            value = choose(request)
        raise AssertionError("Service did not finish within the decision budget")
    finally:
        _CURRENT.reset(token)


class CoreExtractionTests(unittest.TestCase):
    def test_complete_original_rule_suite(self):
        def acknowledge(request):
            self.assertEqual(request.mode, "ack")
            return ""
        run_service(rules.run_tests(), acknowledge)

    def test_no_terminal_io_or_sleep(self):
        tree = ast.parse(Path(rules.__file__).read_text(encoding="utf-8"))
        prohibited = {"input", "print", "read_command", "pause"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, prohibited)
            if isinstance(node, ast.Import):
                self.assertFalse({x.name for x in node.names} & {"pygame", "msvcrt", "ctypes", "time"})
        self.assertFalse(inspect.isgeneratorfunction(rules.Player.gain_xp))

    def test_generation_and_contents_identical(self):
        fields = ("grid", "start", "up", "down", "monsters", "items", "locked_doors", "elites", "treasures", "casinos", "altars", "sages")
        for seed, depth in ((11, 0), (27, 3), (48, 5), (122, 15)):
            random.seed(seed)
            expected = reference.Floor(depth)
            random.seed(seed)
            actual = rules.Floor(depth)
            for field in fields:
                self.assertEqual(getattr(actual, field), getattr(expected, field), (seed, depth, field))

    def test_loot_and_prices_identical(self):
        for depth in (0, 5, 12, 25):
            random.seed(392 + depth)
            expected = [reference.random_item(depth, reference.DummyPlayer()) for _ in range(40)]
            random.seed(392 + depth)
            actual = [rules.random_item(depth, rules.DummyPlayer()) for _ in range(40)]
            self.assertEqual(actual, expected)
            self.assertEqual([rules.price_of(i) for i in actual], [reference.price_of(i) for i in expected])

    def test_engine_menus_and_restore_at_exploration(self):
        engine = Engine(seed=918)
        self.assertEqual(engine.start().kind, "explore")
        for action, kind in (("i", "open_inventory"), ("j", "journal"), ("c", "open_stats_interface")):
            request = engine.advance(("action", action))
            self.assertEqual(request.kind, kind)
            self.assertTrue(engine.presentation.panels)
            self.assertIsInstance(engine.presentation.panels[0], dict)
            with self.assertRaises(RuntimeError):
                engine.state()
            value = "q" if request.mode == "choice" else ""
            self.assertEqual(engine.advance(value).kind, "explore")
        state = engine.state()
        restored = Engine().start(state)
        self.assertEqual(restored.kind, "explore")
        self.assertIs(restored.context["player"], engine.player)
        self.assertEqual(restored.context["pos"], state["pos"])

    def test_class_choice_and_dungeon_stair(self):
        engine = Engine(37)
        engine.start()
        state = engine.state()
        self.assertTrue(rules.apply_player_class_choice(state["player"], "mage"))
        state["pos"] = next(iter(state["village"].class_trainers))
        engine.start(state)
        request = engine.advance(("action", "e"))
        self.assertEqual(request.kind, "open_recycling_workshop")
        engine.advance("q")
        self.assertEqual(engine.player.klass, "Mage")
        state = engine.state()
        state["pos"] = state["village"].down
        engine.start(state)
        self.assertEqual(engine.advance(("action", "e")).kind, "choose_village_destination")
        self.assertEqual(engine.advance("1").kind, "explore")
        self.assertEqual(engine.state()["cur"], 0)

    def test_rng_isolation_between_engines(self):
        outer = random.getstate()
        first = Engine(91)
        second = Engine(91)
        first.start()
        second.start()
        self.assertEqual(random.getstate(), outer)
        self.assertEqual(first.state()["floors"][0].grid, second.state()["floors"][0].grid)
        self.assertEqual(first.state()["rng_state"], second.state()["rng_state"])

    def test_combat_formula_and_rewards_match_reference(self):
        old = reference.Player("Test")
        new = rules.Player("Test")
        old.atk = new.atk = 1000
        old.max_hp = new.max_hp = old.hp = new.hp = 1000
        random.seed(38)
        with contextlib.redirect_stdout(io.StringIO()), patch("builtins.input", return_value="1"), patch("time.sleep"):
            expected = reference.fight(old, 3)
        random.seed(38)
        actual, view = run_service(rules.fight(new, 3), lambda r: "" if r.mode == "ack" else "1")
        self.assertEqual(actual, expected)
        for attribute in ("hp", "max_hp", "level", "xp", "atk", "defense", "gold", "normal_keys", "inventory", "consumables", "spell_scrolls"):
            self.assertEqual(getattr(new, attribute), getattr(old, attribute), attribute)
        self.assertIs(view.combat["player"], new)
        self.assertIn("name", view.combat)

    def test_spell_service_preserves_cost_and_effect(self):
        player = rules.Player("Mage", klass="Mage")
        player.spell_scrolls = ["clairvoyance"]
        floor = rules.Floor(3)
        result = rules._cast_explore_spell(player, "clairvoyance", floor, floor.start)
        self.assertTrue(result[1])
        self.assertEqual(player.spells_cast_this_floor, rules._spell_slot_cost("clairvoyance"))
        self.assertGreater(player.active_explore_spells["clairvoyance"], 0)
        self.assertGreater(player.floor_specials["fov_bonus"], 0)


if __name__ == "__main__":
    unittest.main()
