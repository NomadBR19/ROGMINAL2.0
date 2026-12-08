"""Exercise complete saves, corruption handling and deterministic continuation."""

import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from rogminal.core import rules
from rogminal.core.engine import Engine
from rogminal.core import save


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.random_state = random.getstate()
        random.seed(417)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.addCleanup(random.setstate, self.random_state)
        self.path = Path(self.temporary.name) / "slot.json"
        player = rules.Player("Aélis", "Mage")
        village = rules.VillageFloor()
        self.state = {"player": player, "village": village, "floors": [],
                      "cur": -1, "pos": village.start}

    def test_complete_domain_roundtrip(self):
        player = self.state["player"]
        floor = rules.Floor(0)
        self.state.update(floors=[floor], cur=0, pos=floor.start)
        player.equip(rules.RARE_ITEMS[0])
        player.inventory.extend([rules.COMMON_ITEMS[0], rules.CURSED_ODDITIES[-1]])
        rules._add_consumable(player, rules.CONSUMABLE_POOL[0], qty=4)
        rules._add_consumable(player, rules.GEM_FRAGMENT_POOL[0], qty=3)
        player.quests_active.append(rules.make_quest("slay", 2, (7, 3), "Guide", 0))
        player.quests_done.append(player.quests_active[0]._replace(status="Done", progress=9))
        player.spell_scrolls = ["pulse", "summon_slime", "teleport"]
        player.spell_favorites = ["teleport"]
        player.summon = rules._summon_from_spell(player, "summon_slime")
        player.summon_spell_cds = {"summon_slime": 3}
        player.sage_depths_visited = {3, 8}
        player.shop_access_count = {-1: 1, 0: 2, 12: 1}
        player.altar_dynamic_effects = [{"attr": "atk", "pct": 0.1, "applied": 1.0,
                                        "kind": "gain", "min_delta": 1.0}]
        player.custom_spells = [{"name": "Orbe de givre", "form": "orb", "essence": "frost"}]
        floor.locked_doors[(7, 4)] = "boss"
        floor.discovered.update({floor.start, (7, 4)})
        self.state["extra"] = {"spell": rules.SPELLS[0], "monster": rules.Character("Slime", 8, 3, 1),
                               "literal": {"type": "Spell", "items": [None, False, 1, 2.5]}}
        save.save_game(self.path, self.state, seed=417)
        restored = save.load_game(self.path)
        self.assertEqual(save._encode(restored["player"]), save._encode(player))
        self.assertEqual(save._encode(restored["floors"]), save._encode([floor]))
        self.assertEqual(save._encode(restored["village"]), save._encode(self.state["village"]))
        self.assertEqual(save._encode(restored["extra"]), save._encode(self.state["extra"]))
        self.assertIsInstance(restored["player"].inventory[0], rules.Item)
        self.assertIsInstance(restored["player"].consumables[0]["item"], rules.Consumable)
        self.assertIsInstance(restored["player"].quests_active[0], rules.Quest)
        self.assertIsInstance(restored["extra"]["spell"], rules.Spell)
        self.assertIsInstance(restored["extra"]["monster"], rules.Character)
        self.assertEqual(restored["player"].shop_access_count[12], 1)
        self.assertEqual(restored["floors"][0].locked_doors[(7, 4)], "boss")
        self.assertEqual(restored["seed"], 417)
        self.assertEqual(restored["pos"], floor.start)
        self.assertIn("Aélis", self.path.read_text(encoding="utf-8"))

    def test_random_sequence_continues_exactly(self):
        save.save_game(self.path, self.state, seed=912)
        expected = [random.random() for _ in range(20)]
        random.seed(200)
        restored = save.load_game(self.path)
        self.assertEqual([random.random() for _ in range(20)], expected)
        self.assertEqual(restored["seed"], 912)

    def test_engine_private_random_stream_survives_reload(self):
        engine = Engine(seed=552)
        engine.start()
        save.save_game(self.path, engine.state(), seed=engine.seed)
        loaded = Engine(seed=999)
        loaded.start(save.load_game(self.path))
        # NPCs move stochastically during village movement. Identical decisions
        # must produce identical positions and RNG state after reload.
        for delta in ((1, 0), (0, -1), (-1, 0), (0, 1)):
            action = ("move", (1, delta))
            engine.advance(action)
            loaded.advance(action)
        self.assertEqual(save._encode(engine.state()), save._encode(loaded.state()))

    def test_loading_does_not_run_random_domain_constructors(self):
        save.save_game(self.path, self.state)
        with patch.object(rules.Player, "__init__", side_effect=AssertionError("constructor")):
            self.assertEqual(save.load_game(self.path)["player"].name, "Aélis")

    def test_atomic_replace_failure_keeps_previous_save_and_cleans_temp(self):
        save.save_game(self.path, self.state)
        previous = self.path.read_bytes()
        self.state["player"].gold += 99
        with patch.object(save.os, "replace", side_effect=OSError("disk failure")):
            with self.assertRaises(OSError):
                save.save_game(self.path, self.state)
        self.assertEqual(self.path.read_bytes(), previous)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_unsupported_data_does_not_overwrite_previous_save(self):
        save.save_game(self.path, self.state)
        previous = self.path.read_bytes()
        self.state["callback"] = lambda: None
        with self.assertRaises(save.SaveError):
            save.save_game(self.path, self.state)
        self.assertEqual(self.path.read_bytes(), previous)

    def test_rejects_unknown_version_without_touching_random_state(self):
        save.save_game(self.path, self.state)
        document = json.loads(self.path.read_text(encoding="utf-8"))
        document["version"] = 999
        self.path.write_text(json.dumps(document), encoding="utf-8")
        before = random.getstate()
        with self.assertRaises(save.SaveError):
            save.load_game(self.path)
        self.assertEqual(random.getstate(), before)

    def test_rejects_truncated_json(self):
        self.path.write_text('{"format": "rogminal-save",', encoding="utf-8")
        with self.assertRaises(save.SaveError):
            save.load_game(self.path)

    def test_rejects_out_of_map_player_position(self):
        self.state["pos"] = (-1, 4000)
        with self.assertRaises(save.SaveError):
            save.save_game(self.path, self.state)

    def test_rejects_unrecognized_classes_and_special_attributes(self):
        for encoded in (
            {"type": "os.system", "fields": {}},
            {"type": "Player", "fields": {"__class__": "os.system"}},
            {"type": "Player", "fields": {"equip": "override method"}},
            {"type": "Spell", "fields": {}},
        ):
            with self.subTest(encoded=encoded), self.assertRaises(save.SaveError):
                save._decode(encoded)

    def test_rejects_invalid_random_state_without_changing_process_rng(self):
        save.save_game(self.path, self.state)
        document = json.loads(self.path.read_text(encoding="utf-8"))
        document["random_state"] = save._encode((3, (), None))
        self.path.write_text(json.dumps(document), encoding="utf-8")
        before = random.getstate()
        with self.assertRaises(save.SaveError):
            save.load_game(self.path)
        self.assertEqual(random.getstate(), before)

    def test_nested_non_string_dictionary_keys_and_empty_sets(self):
        value = {(1, 4): {9: (set(), (), [False, None])}, "type": "dict"}
        self.assertEqual(save._decode(save._encode(value)), value)

    def test_settings_defaults_and_roundtrip(self):
        self.assertEqual(save.load_settings(self.path), save.DEFAULT_SETTINGS)
        save.save_settings(self.path, {"fullscreen": True, "scale": 2, "volume": 0.25,
                                       "animation_speed": 1.5, "music_volume": 0.1})
        settings = save.load_settings(self.path)
        self.assertTrue(settings["fullscreen"])
        self.assertEqual(settings["scale"], 2)
        self.assertEqual(settings["volume"], 0.25)
        self.assertEqual(settings["animation_speed"], 1.5)
        self.assertEqual(settings["music_volume"], 0.1)
        self.assertNotIn("version", settings)

    def test_corrupt_settings_are_nonfatal_and_values_are_bounded(self):
        self.path.write_text("broken", encoding="utf-8")
        self.assertEqual(save.load_settings(self.path), save.DEFAULT_SETTINGS)
        save.save_settings(self.path, {"fullscreen": "yes", "volume": 99, "scale": -5,
                                       "animation_speed": 100, "sound": False})
        result = save.load_settings(self.path)
        self.assertFalse(result["fullscreen"])
        self.assertFalse(result["sound"])
        self.assertEqual((result["volume"], result["scale"], result["animation_speed"]), (1.0, 1, 3.0))


if __name__ == "__main__":
    unittest.main()
