"""Regression coverage for the six actions from the current todolist."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from rogminal.core import favorites, rules, Request
from rogminal.core.protocol import Presentation
from rogminal.ui.management import Management, item_description


class OctoberTodolistTests(unittest.TestCase):
    def gear(self, name="Relique", level=0, rarity="Légendaire", special=None):
        suffix = f" +{level}" if level else ""
        return rules.Item(name + suffix, "weapon", 2, 5, 1, .02, rarity,
                          "Une relique de test.", special)

    def test_recall_favorite_is_blocked_during_a_chest_choice(self):
        player = rules.Player("Mage", "Mage")
        player.spell_scrolls = ["recall"]
        favorites.toggle_spell(player, "recall")
        step = Mock()
        engine = SimpleNamespace(
            request=Request("open_treasure_choice", {"player": player}),
            player=player,
        )
        accepted, message = favorites.activate(
            engine, favorites.spell_token("recall"), advance=step)
        self.assertFalse(accepted)
        self.assertIn("décision", message)
        step.assert_not_called()

    def test_call_of_dead_is_legendary(self):
        self.assertEqual(rules._spell_by_id("call_of_dead").rarity, "Légendaire")

    def test_legendary_cap_unlocks_one_rank_each_five_floors_after_twenty(self):
        item = self.gear(level=4)
        player = rules.Player("Héros")
        for depth, cap, allowed in ((20, 4, False), (24, 4, False),
                                    (25, 5, True), (29, 5, True),
                                    (30, 6, True)):
            with self.subTest(depth=depth):
                player.max_depth_reached = depth
                self.assertEqual(rules._item_upgrade_limit(item, player), cap)
                self.assertEqual(rules._can_upgrade_item(item, player), allowed)

    def test_inventory_description_keeps_every_enchantment_visible(self):
        item = self.gear(special={"regen": 3, "thorns": 4, "spell_slots": 2})
        description = item_description(item, rules.Player("Héros"), compare=False)
        for value in ("3", "4", "2"):
            self.assertIn(value, description)
        self.assertIn("EFFETS", description)

    def test_merchant_selection_is_persistent_and_sale_is_atomic(self):
        manager = Management()
        manager.handle(("@sell_pick", 0, 1))
        manager.handle(("@page", 1))
        manager.handle(("@sell_pick", 8, 9))
        self.assertEqual(manager.sale, {1, 9})

        player = rules.Player("Marchandage")
        items = [self.gear(name=f"Objet {index}", rarity="Rare") for index in range(4)]
        player.inventory = list(items)
        before = player.gold
        sold, total = rules._sell_inventory_selection(player, [0, 2])
        self.assertEqual(sold, [items[0], items[2]])
        self.assertEqual(player.inventory, [items[1], items[3]])
        self.assertEqual(player.gold, before + total)
        snapshot = (list(player.inventory), player.gold)
        self.assertEqual(rules._sell_inventory_selection(player, [0, 99]), ([], 0))
        self.assertEqual((player.inventory, player.gold), snapshot)

    def test_combat_feed_exposes_the_complete_current_turn(self):
        view = Presentation(combat={"monster": object()})
        view.log("ancien tour")
        view.start_combat_turn()
        lines = [f"action {index}" for index in range(8)]
        for line in lines:
            view.log(line)
        self.assertEqual(view.current_combat_logs(), lines)


if __name__ == "__main__":
    unittest.main()
