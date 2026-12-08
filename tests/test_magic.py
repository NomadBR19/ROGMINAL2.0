"""Crafted magic is transactional and uses the native combat/spellbook rules."""

from copy import deepcopy
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from rogminal.core import Engine, magic, rules, save


class CraftedMagicTests(unittest.TestCase):
    def setUp(self):
        self.previous_rng = random.getstate()
        self.addCleanup(random.setstate, self.previous_rng)
        random.seed(327)
        self.player = rules.Player("Artisane", "Mage")
        self.player.spell_scrolls = []

    def fragments(self, effect, quantity, rarity="Commun"):
        fragment = next(item for item in rules.GEM_FRAGMENT_POOL
                        if item.effect == effect and item.rarity == rarity)
        rules._add_consumable(self.player, fragment, qty=quantity)
        return fragment

    def crafted(self, form, essence):
        recipe = magic.preview(self.player, form, essence)
        self.fragments(recipe["fragment_effect"], recipe["cost"])
        self.assertTrue(magic.craft(self.player, form, essence)[0])
        return rules._spell_by_id(recipe["sid"])

    def cast_service(self, spell, *, choose="1", specials=None, combat_state=None):
        self.player.spell_scrolls = [spell.sid]
        monster = rules.Character("Cible", 500, 12, 6)
        state = {} if combat_state is None else combat_state
        service = rules._cast_combat_spell(self.player, monster, 1, specials or {}, state)
        try:
            request = next(service)
        except StopIteration as stopped:
            return stopped.value, monster, state
        self.assertEqual(request.kind, "_cast_combat_spell")
        try:
            with patch.object(rules.random, "random", return_value=1.0):
                service.send(choose)
        except StopIteration as stopped:
            return stopped.value, monster, state
        self.fail("A spell unexpectedly required more than one choice")

    def test_twelve_stable_recipes_leave_native_spell_pool_intact(self):
        recipes = magic.recipes()
        self.assertEqual(len(recipes), 12)
        self.assertEqual(len({recipe["sid"] for recipe in recipes}), 12)
        self.assertEqual(len(rules.SPELLS), 24)
        self.assertFalse(any(spell.sid.startswith("crafted_") for spell in rules.SPELLS))
        for recipe in recipes:
            spell = rules._spell_by_id(recipe["sid"])
            self.assertIsInstance(spell, rules.Spell)
            self.assertEqual(spell.kind, "combat")
            self.assertEqual(rules._spell_slot_cost(spell), recipe["slot_cost"])
            self.assertTrue(rules._spell_usable_in_context(spell.sid, "combat"))
            self.assertFalse(rules._spell_usable_in_context(spell.sid, "explore"))
            self.assertIn("FAÇONNÉ", rules._spell_effect_details(spell, self.player))
        recipes[0]["power"] = 999
        self.assertNotEqual(magic.recipes()[0]["power"], 999)

    def test_preview_is_read_only_and_does_not_advance_random(self):
        self.fragments("frag_def_pct", 3)
        before = deepcopy(vars(self.player))
        rng = random.getstate()
        preview = magic.preview(self.player, "nova", "givre")
        self.assertEqual(vars(self.player), before)
        self.assertEqual(random.getstate(), rng)
        self.assertEqual((preview["available"], preview["cost"]), (3, 3))
        self.assertTrue(preview["can_craft"])
        self.assertLessEqual(preview["damage_min"], preview["damage_max"])

    def test_craft_combines_rarities_and_prefers_common_fragments(self):
        rare = self.fragments("frag_atk_pct", 2, "Rare")
        common = self.fragments("frag_atk_pct", 2)
        before_specials = dict(self.player.passive_specials)
        self.assertEqual(magic.preview(self.player, "nova", "braise")["available"], 4)
        okay, _ = magic.craft(self.player, "nova", "braise")
        self.assertTrue(okay)
        self.assertEqual(rules._consumable_stacks(self.player), [{"item": rare, "qty": 1}])
        self.assertEqual(self.player.passive_specials, before_specials)
        self.assertIn("crafted_nova_braise", self.player.custom_spells)
        self.assertEqual(self.player.custom_spells["crafted_nova_braise"]["form"], "nova")
        self.assertNotIn(common, [stack["item"] for stack in self.player.consumables])

    def test_missing_fragments_unknown_recipe_and_duplicates_do_not_mutate(self):
        self.fragments("frag_spell_pct", 1)
        before = deepcopy(vars(self.player))
        self.assertFalse(magic.craft(self.player, "nova", "vide")[0])
        self.assertEqual(vars(self.player), before)
        self.assertFalse(magic.craft(self.player, "unknown", "vide")[0])
        self.assertEqual(vars(self.player), before)
        self.assertTrue(magic.craft(self.player, "trait", "vide")[0])
        self.fragments("frag_spell_pct", 1)
        before = deepcopy(vars(self.player))
        self.assertFalse(magic.craft(self.player, "trait", "vide")[0])
        self.assertEqual(vars(self.player), before)
        self.assertTrue(magic.preview(self.player, "trait", "vide")["known"])
        self.assertFalse(magic.preview(self.player, "trait", "vide")["can_craft"])

    def test_native_fragment_conversion_is_still_available(self):
        self.fragments("frag_atk_pct", 5)
        self.assertAlmostEqual(self.player.passive_specials["perm_frag_atk_pct"], 0.06)
        self.assertEqual(magic.preview(self.player, "trait", "braise")["available"], 0)
        self.assertFalse(magic.craft(self.player, "trait", "braise")[0])

    def test_native_cast_charges_once_and_matches_preview_for_all_twelve_spells(self):
        for recipe in magic.recipes():
            form, essence = recipe["form"], recipe["essence"]
            with self.subTest(form=form, essence=essence):
                self.player.spells_cast_this_floor = 0
                spell = self.crafted(form, essence)
                preview = magic.preview(self.player, form, essence)
                result, monster, _ = self.cast_service(spell)
                self.assertTrue(result[0])
                self.assertEqual(self.player.spells_cast_this_floor, preview["slot_cost"])
                dealt = monster.max_hp - monster.hp
                self.assertGreaterEqual(dealt, preview["damage_min"])
                self.assertLessEqual(dealt, preview["damage_max"])

    def test_cancel_and_unaffordable_cast_preserve_slots_and_target(self):
        spell = self.crafted("nova", "givre")
        result, monster, state = self.cast_service(spell, choose="q")
        self.assertFalse(result[0])
        self.assertEqual(self.player.spells_cast_this_floor, 0)
        self.assertEqual(monster.hp, monster.max_hp)
        self.assertEqual(state, {})
        self.player.spells_cast_this_floor = rules._spell_cast_limit(self.player) - 1
        before = self.player.spells_cast_this_floor
        result, monster, _ = self.cast_service(spell)
        self.assertFalse(result[0])
        self.assertEqual(self.player.spells_cast_this_floor, before)
        self.assertEqual(monster.hp, monster.max_hp)

    def test_givre_and_vide_use_existing_two_turn_debuff_fields(self):
        for essence, stat in (("givre", "weaken"), ("vide", "def_shred")):
            with self.subTest(essence=essence):
                self.player.spells_cast_this_floor = 0
                spell = self.crafted("trait", essence)
                result, _, state = self.cast_service(spell)
                self.assertTrue(result[0])
                self.assertEqual(state[f"enemy_{stat}_turns"], 2)
                self.assertGreaterEqual(state[f"enemy_{stat}_amount"], 1)

    def test_stellaire_heals_without_exceeding_maximum(self):
        spell = self.crafted("trait", "stellaire")
        self.player.hp = self.player.max_hp - 1
        result, monster, _ = self.cast_service(spell)
        self.assertTrue(result[0])
        self.assertEqual(self.player.hp, self.player.max_hp)
        self.assertLess(monster.hp, monster.max_hp)

    def test_critical_and_fragment_multiplier_use_native_damage_factors(self):
        spell = self.crafted("trait", "braise")
        enemy = rules.Character("Cible", 500, 1, 0)
        with patch.object(rules, "_spell_damage_roll", return_value=10):
            magic.cast(self.player, enemy, spell,
                       {"spell_damage": 2, "frag_spell_mult": 1.5}, {}, True)
        self.assertEqual(enemy.max_hp - enemy.hp, int(int((10 + 2) * 1.5) * 1.65))
        self.assertEqual(self.player.spells_cast_this_floor, 0)  # The caller owns payment.

    def test_crafted_spell_roundtrip_restores_favorite_and_can_cast(self):
        engine = Engine(300)
        engine.start()
        state = engine.state()
        state["player"] = self.player
        spell = self.crafted("orbe", "vide")
        rules._toggle_spell_favorite(self.player, spell.sid)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "crafted.json"
            save.save_game(path, state)
            loaded = save.load_game(path)
        self.player = loaded["player"]
        self.assertIn(spell.sid, self.player.custom_spells)
        self.assertEqual(rules._favorite_spell_ids(self.player), [spell.sid])
        self.assertEqual(rules._spell_by_id(spell.sid), spell)
        result, monster, _ = self.cast_service(spell)
        self.assertTrue(result[0])
        self.assertLess(monster.hp, monster.max_hp)


if __name__ == "__main__":
    unittest.main()
