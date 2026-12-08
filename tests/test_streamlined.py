"""The graphical convenience profile preserves progression and sold stock."""

from copy import deepcopy
from pathlib import Path
import random
import tempfile
import unittest

from rogminal.core import Engine, magic, rules, save


def leave(service):
    try:
        service.send("q")
    except StopIteration:
        return
    raise AssertionError("Shop did not close")


class StreamlinedGameplayTests(unittest.TestCase):
    def setUp(self):
        previous = random.getstate()
        self.addCleanup(random.setstate, previous)
        random.seed(876)
        self.player = rules.Player("Visiteuse", "Mage")
        self.player.streamlined = True
        self.player.gold = 100_000

    def test_engine_enables_profile_for_new_and_loaded_players(self):
        vanilla = rules.Player("Vanilla")
        self.assertFalse(getattr(vanilla, "streamlined", False))
        engine = Engine(165)
        engine.start()
        self.assertTrue(engine.player.streamlined)
        state = engine.state()
        state["player"].streamlined = False
        engine.start(state)
        self.assertTrue(engine.player.streamlined)
        self.assertIsInstance(engine.player.shop_stocks, dict)

    def test_regular_stacks_hold_99_without_bag_slot_limit(self):
        potion = rules.CONSUMABLE_POOL[0]
        self.player.consumables_limit = 1
        self.assertEqual(rules._add_consumable(self.player, potion, qty=101), 101)
        self.assertEqual(rules._consumable_total_count(self.player), 101)
        self.assertEqual(rules._consumable_slots_used(self.player), 2)
        self.assertEqual(rules._stack_max_for_consumable(potion, self.player), 99)
        vanilla = rules.Player("Vanilla")
        vanilla.consumables_limit = 1
        self.assertEqual(rules._add_consumable(vanilla, potion, qty=101), 3)
        self.assertEqual(rules._stack_max_for_consumable(potion), 3)

    def test_fragment_conversion_is_manual_with_native_permanent_bonus(self):
        from rogminal.core.services import convert_fragments
        fragment = rules.GEM_FRAGMENT_POOL[0]
        self.assertEqual(rules._stack_max_for_consumable(fragment, self.player), 99)
        self.assertEqual(rules._add_consumable(self.player, fragment, qty=13), 13)
        self.assertEqual(rules._consumable_total_count(self.player), 13)
        self.assertNotIn('perm_frag_atk_pct', self.player.passive_specials)
        self.assertTrue(convert_fragments(self.player, fragment, True)[0])
        self.assertEqual(rules._consumable_total_count(self.player), 2)
        self.assertAlmostEqual(self.player.passive_specials["perm_frag_atk_pct"], 0.12)

    def test_revisiting_shop_does_not_reroll_or_spend_random_numbers(self):
        service = rules.open_shop(self.player, 8)
        first = next(service)
        self.assertEqual(first.kind, "open_shop")
        original_stock = deepcopy(first.context["stock"])
        original_spell = first.context["shop_spell_sid"]
        leave(service)
        previous_rng = random.getstate()
        for _ in range(4):
            service = rules.open_shop(self.player, 8)
            request = next(service)
            self.assertEqual(request.context["stock"], original_stock)
            self.assertEqual(request.context["shop_spell_sid"], original_spell)
            self.assertEqual(random.getstate(), previous_rng)
            leave(service)
        self.assertEqual(len(self.player.shop_stocks), 1)

    def test_bought_item_key_and_spell_remain_sold_after_reopening(self):
        service = rules.open_shop(self.player, 8)
        first = next(service)
        original_stock = list(first.context["stock"])
        spell = first.context["shop_spell_sid"]
        self.assertIsNotNone(spell)
        after_item = service.send("1")
        self.assertEqual(after_item.context["stock"], original_stock[1:])
        after_key = service.send("k")
        self.assertEqual(after_key.context["normal_key_stock"], 0)
        after_spell = service.send("p")
        self.assertIsNone(after_spell.context["shop_spell_sid"])
        self.assertIn(spell, self.player.spell_scrolls)
        leave(service)
        after_purchase_gold = self.player.gold
        service = rules.open_shop(self.player, 8)
        reopened = next(service)
        self.assertEqual(reopened.context["stock"], original_stock[1:])
        self.assertEqual(reopened.context["normal_key_stock"], 0)
        self.assertIsNone(reopened.context["shop_spell_sid"])
        service.send("k")
        service.send("p")
        self.assertEqual(self.player.gold, after_purchase_gold)
        leave(service)

    def test_counter_floor_and_village_progression_have_separate_stock(self):
        for depth, label in ((1, "Marchand"), (2, "Marchand"), (1, "Autre comptoir")):
            service = rules.open_shop(self.player, depth, shop_label=label)
            next(service)
            leave(service)
        self.assertEqual(len(self.player.shop_stocks), 3)
        for checkpoint in (0, 1):  # Both use effective depth 5: checkpoint distinguishes them.
            self.player.max_depth_reached = checkpoint
            service = rules.open_village_shop(self.player)
            request = next(service)
            self.assertEqual(request.kind, "open_shop")
            self.assertEqual(request.context["depth"], 5)
            leave(service)
        self.assertIn(("Comptoir du village", 5, 0), self.player.shop_stocks)
        self.assertIn(("Comptoir du village", 5, 1), self.player.shop_stocks)

    def test_village_shop_opens_directly_and_keeps_casino_service(self):
        service = rules.open_village_shop(self.player)
        request = next(service)
        self.assertEqual(request.kind, "open_shop")
        stock = list(request.context["stock"])
        before = self.player.gold
        request = service.send("b")
        self.assertEqual(request.kind, "open_village_casino_broker")
        request = service.send("o")
        self.assertEqual(request.mode, "ack")
        request = service.send("")
        self.assertEqual(request.kind, "open_shop")
        self.assertEqual(request.context["stock"], stock)
        self.assertTrue(self.player.village_casino_unlocked)
        self.assertEqual(self.player.gold, before - 500)
        leave(service)

    def test_dungeon_shop_ignores_exhausted_access_quota(self):
        engine = Engine(162)
        engine.start()
        state = engine.state()
        floor = state["floors"][0]
        from rogminal.core.interactions import prepare_floor_actors
        prepare_floor_actors(floor,floor.start)
        state.update(cur=0, pos=next(iter(floor.shops)))
        state["player"].shop_access_count[0] = 99
        engine.start(state)
        before = engine.player.gold
        for _ in range(4):
            self.assertEqual(engine.advance(("action", "e")).kind, "open_shop")
            self.assertEqual(engine.advance("q").kind, "explore")
        self.assertEqual(engine.player.gold, before)
        self.assertEqual(len(engine.player.shop_stocks), 1)

    def test_stock_purchases_and_large_potion_stack_survive_json_roundtrip(self):
        engine = Engine(173)
        engine.start()
        state = engine.state()
        state["player"] = self.player
        rules._add_consumable(self.player, rules.CONSUMABLE_POOL[0], qty=50)
        service = rules.open_shop(self.player, 8)
        next(service)
        service.send("k")
        leave(service)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "shops.json"
            save.save_game(path, state)
            restored = save.load_game(path)
        loaded = restored["player"]
        self.assertEqual(loaded.shop_stocks, self.player.shop_stocks)
        self.assertEqual(rules._consumable_total_count(loaded), 50)
        service = rules.open_shop(loaded, 8)
        request = next(service)
        self.assertEqual(request.context["normal_key_stock"], 0)
        self.assertIsInstance(request.context["stock"][0], (rules.Item, rules.Consumable))
        leave(service)

    def test_recycling_and_crafting_probes_preserve_profile_stack_limits(self):
        self.player.consumables_limit = 2
        potion = rules.CONSUMABLE_POOL[0]
        fragment = rules.GEM_FRAGMENT_POOL[0]
        rules._add_consumable(self.player, potion, qty=30)
        self.assertTrue(rules._can_store_recycle_fragments(self.player, [fragment]))
        rules._add_consumable(self.player, fragment, qty=1)
        self.assertTrue(magic.preview(self.player, "trait", "braise")["can_craft"])
        self.assertTrue(magic.craft(self.player, "trait", "braise")[0])
        self.assertEqual(rules._consumable_stacks(self.player), [{"item": potion, "qty": 30}])


if __name__ == "__main__":
    unittest.main()
