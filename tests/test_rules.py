"""Gameplay regression checks against the retained terminal reference."""

import ast
import contextlib
import inspect
import io
import random
import unittest

import rpg_roguelike_terminal as baseline
from rogminal.core import rules
from rogminal.core.services import canonical_fragment


def drain(generator):
    if not inspect.isgenerator(generator):
        return generator
    try:
        next(generator)
        while True:
            generator.send("")
    except StopIteration as stopped:
        return stopped.value


class RulesRegressionTests(unittest.TestCase):
    def setUp(self):
        previous = random.getstate()
        self.addCleanup(random.setstate, previous)
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def test_balance_and_content_are_preserved(self):
        for name in ("BALANCE", "COMMON_ITEMS", "RARE_ITEMS", "EPIC_ITEMS", "LEGENDARY_ITEMS",
                     "CURSED_ODDITIES", "CONSUMABLE_POOL", "HIGH_TIER_POTIONS", "GEM_FRAGMENT_POOL", "SPELLS"):
            with self.subTest(name=name):
                expected=getattr(baseline,name)
                if name=='BALANCE': expected={**expected, 'casino_upgrade_break_chance': .02}
                if name=='GEM_FRAGMENT_POOL': expected=[canonical_fragment(item) for item in expected]
                if name=='SPELLS':
                    expected=[spell._replace(name='Invocation des morts') if spell.sid=='call_of_dead' else spell
                              for spell in expected]
                self.assertEqual(getattr(rules, name), expected)
        self.assertEqual(len(rules.SPELLS), 24)

    def test_seeded_generation_matches_reference(self):
        for seed, depth in ((0, 0), (1, 1), (42, 3), (913, 5), (19, 15)):
            with self.subTest(seed=seed, depth=depth):
                random.seed(seed)
                expected = baseline.Floor(depth)
                random.seed(seed)
                actual = rules.Floor(depth)
                for name in ("grid", "start", "up", "down", "npcs", "shops", "sages", "monsters", "items",
                             "treasures", "boss_treasures", "treasure_types", "locked_doors", "elites", "altars", "casinos"):
                    self.assertEqual(getattr(actual, name), getattr(expected, name), name)
                self.assertTrue(baseline._bfs_path_exists(actual.grid, actual.start, actual.down))
                self.assertEqual(actual.grid[actual.start[1]][actual.start[0]], rules.FLOOR)

    def test_village_services_and_checkpoint_progression(self):
        village = rules.VillageFloor()
        self.assertEqual(village.grid, baseline.VillageFloor().grid)
        self.assertEqual(rules._village_checkpoint_depths(12), [0, 5, 10, 12])
        player = rules.Player("Test")
        self.assertTrue(rules.apply_player_class_choice(player, "mage"))
        self.assertEqual((player.max_hp, player.atk, player.defense), (24, 6, 2))
        self.assertTrue(player.spellbook_unlocked)
        self.assertFalse(rules.apply_player_class_choice(player, "guerrier"))
        player.village_casino_unlocked = True
        rules.refresh_village_features(village, player)
        self.assertTrue(village.casinos)
        lore = next(pos for pos, npc in village.npcs.items() if npc["role"] == "lore")
        for _ in range(30):
            village.tick_npcs(village.start)
        self.assertEqual(village.npcs[lore]["role"], "lore")

    def test_combat_damage_and_monster_scaling_match_reference(self):
        for seed in range(30):
            for specials in ({}, {"flat_def_pen": 5, "bonus_crit": 0.15}, {"glass": True}):
                random.seed(seed)
                old_attacker = baseline.Character("A", 50, 20, 8, 0.2)
                old_defender = baseline.Character("B", 30, 7, 12)
                expected = baseline.compute_damage(old_attacker, old_defender, specials)
                random.seed(seed)
                actual = rules.compute_damage(rules.Character("A", 50, 20, 8, 0.2),
                                              rules.Character("B", 30, 7, 12), specials)
                self.assertEqual(actual, expected)
        for depth in (0, 3, 12, 50):
            for elite in (False, True):
                self.assertEqual(rules.scale_monster(rules.MONSTER_DEFS[0].copy(), rules.Player("P"), depth, elite),
                                 baseline.scale_monster(baseline.MONSTER_DEFS[0].copy(), baseline.Player("P"), depth, elite))

    def test_seeded_loot_and_shop_stock_match_reference(self):
        for depth in (0, 5, 15):
            for name in ("random_item", "random_boss_item"):
                random.seed(720 + depth)
                expected = [getattr(baseline, name)(depth, baseline.Player("P")) for _ in range(12)]
                random.seed(720 + depth)
                actual = [getattr(rules, name)(depth, rules.Player("P")) for _ in range(12)]
                self.assertEqual(actual, expected)
            random.seed(90 + depth)
            expected = baseline.shop_stock_for_depth(depth)
            random.seed(90 + depth)
            self.assertEqual(rules.shop_stock_for_depth(depth), [canonical_fragment(item) for item in expected])
        for item in rules.COMMON_ITEMS + rules.RARE_ITEMS + rules.CONSUMABLE_POOL:
            # namedtuple classes differ between modules; rebuild using the reference class.
            old_class = baseline.Consumable if isinstance(item, rules.Consumable) else baseline.Item
            self.assertEqual(rules.price_of(item), baseline.price_of(old_class(*item)))

    def test_equipping_replaces_bonuses_and_preserves_old_item(self):
        player = rules.Player("P")
        original = (player.max_hp, player.atk, player.defense, player.crit)
        first = rules.Item("A", "weapon", 3, 2, 1, 0.01, "Rare", "", {"lifesteal": 0.1})
        second = rules.Item("B", "weapon", 6, 4, 2, 0.02, "Rare", "", {"lifesteal": 0.2})
        player.equip(first)
        player.equip(second)
        self.assertEqual(player.inventory, [first])
        self.assertIs(player.equipment["weapon"], second)
        for value, base, bonus in zip((player.max_hp, player.atk, player.defense, player.crit), original, (6, 4, 2, 0.02)):
            self.assertAlmostEqual(value, base + bonus)
        self.assertAlmostEqual(player.all_specials()["lifesteal"], 0.2)

    def test_consumables_stack_use_and_sale(self):
        player = rules.Player("P")
        potion = rules.CONSUMABLE_POOL[0]
        self.assertEqual(rules._add_consumable(player, potion, qty=4), 4)
        self.assertEqual(rules._consumable_slots_used(player), 2)
        self.assertEqual(rules._consumable_total_count(player), 4)
        rules._consume_consumable_at(player, 0)
        before = player.gold
        sold, quantity, gold = rules._sell_consumable_at(player, 0, qty=None)
        # The bag compacts equal potions after consumption: the three remaining
        # units form one stack before the sale.
        self.assertEqual((sold, quantity), (potion, 3))
        self.assertEqual(player.gold, before + gold)
        self.assertEqual(rules._consumable_total_count(player), 0)
        self.assertEqual(rules._sell_consumable_at(player, 99), (None, 0, 0))

    def test_five_fragments_convert_to_one_permanent_bonus(self):
        player = rules.Player("P")
        fragment = rules.GEM_FRAGMENT_POOL[0]
        for _ in range(5):
            self.assertEqual(rules._add_consumable(player, fragment), 1)
        self.assertEqual(rules._consumable_total_count(player), 0)
        self.assertAlmostEqual(player.passive_specials["perm_frag_atk_pct"], 0.06)
        for _ in range(3):
            rules._add_consumable(player, rules.GEM_FRAGMENT_POOL[1])
        self.assertEqual(player.passive_specials.get("perm_frag_def_pct", 0), 0)

    def test_recycling_remainders_and_full_bag_are_transactional(self):
        first, remainder = rules._recycle_yield_counts([rules.COMMON_ITEMS[0]], {"Commun": 0})
        second, remainder = rules._recycle_yield_counts(rules.COMMON_ITEMS[1:3], remainder)
        self.assertEqual((first, second, remainder), ({}, {"Commun": 1}, {"Commun": 0}))
        player = rules.Player("P")
        player.inventory = [rules.RARE_ITEMS[0]]
        player.consumables_limit = 0
        preview = rules._recycle_selection_preview(player, [0])
        okay, _ = rules._apply_recycling(player, preview)
        self.assertFalse(okay)
        self.assertEqual(player.inventory, [rules.RARE_ITEMS[0]])
        self.assertEqual(rules._consumable_total_count(player), 0)

    def test_upgrade_caps_do_not_charge_blocked_purchase(self):
        player = rules.Player("P")
        item = rules.Item("Lame +1", "weapon", 0, 4, 0, 0.01, "Rare", "", None)
        player.equip(item)
        player.gold = 123
        result = rules._casino_upgrade_equipped_item(player, "weapon", 40, 0.1)
        self.assertEqual(result["status"], "blocked_cap")
        self.assertEqual(player.gold, 123)
        self.assertEqual(player.equipment["weapon"], item)
        self.assertEqual(rules._item_upgrade_limit(item), 1)
        self.assertEqual(rules._item_upgrade_limit(item._replace(rarity="Commun")), 0)
        self.assertEqual(rules._item_upgrade_limit(item._replace(rarity="Épique")), 2)
        self.assertEqual(rules._item_upgrade_limit(item._replace(rarity="Légendaire")), 4)

    def test_quest_rewards_are_once_only_and_flee_does_not_advance(self):
        player = rules.Player("P")
        player.quests_active = [rules.Quest(1, "slay", "slime", 1, 0, 0, (1, 1), "N", 1, 7, "Active")]
        drain(rules._apply_combat_quest_progress(player, "fled", "slime"))
        self.assertEqual(player.quests_active[0].progress, 0)
        before = player.gold
        drain(rules._apply_combat_quest_progress(player, "win", "slime"))
        self.assertEqual(player.gold, before + 7)
        self.assertEqual(player.quests_active, [])
        self.assertEqual(len(player.quests_done), 1)
        drain(rules.maybe_autocomplete_quests(player))
        self.assertEqual(player.gold, before + 7)

    def test_spell_costs_favorites_and_context(self):
        player = rules.Player("P", "Mage")
        self.assertGreaterEqual(rules._spell_cast_limit(player), 3)
        self.assertEqual([rules._spell_slot_cost(sid) for sid in ("pulse", "gild_touch", "prospection")], [0, 2, 3])
        player.spell_scrolls = ["prospection"]
        player.spells_cast_this_floor = rules._spell_cast_limit(player) - 1
        self.assertFalse(player.can_cast_spell())
        player.spell_scrolls = ["pulse", "spark", "teleport"]
        self.assertTrue(player.can_cast_spell())
        rules._toggle_spell_favorite(player, "spark")
        rules._toggle_spell_favorite(player, "teleport")
        self.assertTrue(rules._move_spell_scroll(player, 3, 1))
        self.assertEqual(rules._favorite_spell_ids(player), ["teleport", "spark"])
        self.assertFalse(rules._spell_usable_in_context("teleport", "combat"))
        self.assertTrue(rules._spell_usable_in_context("teleport", "explore"))

    def test_summon_dismissal_and_floor_cooldowns(self):
        player = rules.Player("P")
        player.summon = rules._summon_from_spell(player, "summon_afterimage")
        self.assertFalse(player.summon["can_attack"])
        self.assertAlmostEqual(player.summon["guard_ratio"], 0.8)
        player.summon_spell_cds["summon_afterimage"] = 2
        rules._dismiss_active_summon(player)
        self.assertIsNone(player.summon)
        self.assertEqual(player.summon_spell_cds["summon_afterimage"], 2)
        player.reset_floor_magic()
        self.assertEqual(player.summon_spell_cds["summon_afterimage"], 1)
        player.reset_floor_magic()
        self.assertNotIn("summon_afterimage", player.summon_spell_cds)

    def test_rules_do_not_read_terminal_or_sleep(self):
        tree = ast.parse(inspect.getsource(rules))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, ("input", "print"))
                if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                    self.assertNotIn((node.func.value.id, node.func.attr), (("time", "sleep"), ("os", "system")))
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [entry.name for entry in node.names]
                if isinstance(node, ast.ImportFrom):
                    names.append(node.module or "")
                self.assertFalse(any(name.startswith("pygame") for name in names))


if __name__ == "__main__":
    unittest.main()
