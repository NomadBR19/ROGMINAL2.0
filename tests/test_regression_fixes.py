"""Behavioral coverage for four defects retained in the terminal reference."""

import random
import re
import unittest
from unittest.mock import patch

from rogminal.core import Engine, Presentation, Request, rules
from rogminal.core.protocol import _CURRENT


def win_fight(greed, seed=132):
    player = rules.Player("Greed test")
    player.atk = 1000
    player.hp = player.max_hp = 1000
    player.gold = 0
    player.passive_specials["greed"] = greed
    presentation = Presentation()
    token = _CURRENT.set(presentation)
    random.seed(seed)
    fight = rules.fight(player, 3)
    try:
        value = None
        for _ in range(20):
            try:
                request = fight.send(value)
            except StopIteration as result:
                if result.value[0] != "win":
                    raise AssertionError(result.value)
                return player, presentation
            if not isinstance(request, Request):
                raise AssertionError(request)
            value = "" if request.mode == "ack" else "1"
        raise AssertionError("Combat failed to terminate")
    finally:
        fight.close()
        _CURRENT.reset(token)


class RegressionFixTests(unittest.TestCase):
    def setUp(self):
        previous = random.getstate()
        self.addCleanup(random.setstate, previous)

    def test_greed_is_actually_credited_and_matches_victory_message(self):
        ordinary, _ = win_fight(0)
        greedy, view = win_fight(0.5)
        self.assertGreater(ordinary.gold, 0)
        self.assertEqual(greedy.gold, int(ordinary.gold * 1.5))
        reward = next(re.search(r"\+(\d+) OR", line) for line in view.logs if " XP," in line)
        self.assertIsNotNone(reward)
        self.assertEqual(int(reward.group(1)), greedy.gold)

    def test_mutual_kill_is_a_death_even_when_thorns_finish_the_monster(self):
        player = rules.Player("Mutual kill")
        player.hp = 1
        player.passive_specials["thorns"] = 1000
        presentation = Presentation()
        token = _CURRENT.set(presentation)
        combat = rules.fight(player, 0, monster_id="slime")
        try:
            request = next(combat)
            self.assertEqual(request.kind, "fight")
            with patch.object(rules, "compute_damage", side_effect=[(1, False), (100, False)]):
                with self.assertRaises(StopIteration) as stopped:
                    combat.send("1")
            self.assertEqual(stopped.exception.value, "dead")
            self.assertEqual(player.hp, 0)
            self.assertLessEqual(presentation.combat["monster"].hp, 0)
            self.assertFalse(any("Victoire" in line for line in presentation.logs))
        finally:
            combat.close()
            _CURRENT.reset(token)

    def test_lethal_trap_ends_game_before_loot_or_next_movement(self):
        engine = Engine(seed=662)
        engine.start()
        state = engine.state()
        floor = state["floors"][0]
        x, y = floor.start
        dx, dy = next((dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if floor.grid[y + dy][x + dx] == rules.FLOOR)
        destination = (x + dx, y + dy)
        floor.monsters.clear()
        floor.elites.clear()
        floor.treasures.clear()
        floor.items = {destination}
        floor.room_events = {destination: {'kind': 'trap', 'spent': False, 'revealed': False, 'reveal_roll': .9}}
        state.update(cur=0, pos=floor.start)
        state["player"].hp = 1
        inventory = list(state["player"].inventory)
        engine.start(state)
        # The placed trap resolves before any random encounter or second step.
        with patch.object(rules, "maybe_trigger_event", side_effect=AssertionError('Encounter after death')):
            request = engine.advance(("move", (2, (dx, dy))))
            self.assertIsNone(request)
            self.assertEqual(engine.player.hp, 0)
        self.assertTrue(floor.room_events[destination]['spent'])
        self.assertTrue(engine.done)
        self.assertEqual(engine.result, "dead")
        self.assertIn(destination, floor.items)
        self.assertEqual(state["player"].inventory, inventory)

    def test_nonlethal_trap_keeps_exploration_available(self):
        engine = Engine(seed=663)
        engine.start()
        state = engine.state()
        floor = state["floors"][0]
        x, y = floor.start
        dx, dy = next((dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if floor.grid[y + dy][x + dx] == rules.FLOOR)
        for collection in (floor.monsters, floor.elites, floor.items, floor.treasures):
            collection.clear()
        state.update(cur=0, pos=floor.start)
        destination=(x+dx,y+dy)
        floor.room_events = {destination: {'kind': 'trap', 'spent': False, 'revealed': False, 'reveal_roll': .9}}
        before = state["player"].hp
        engine.start(state)
        with patch.object(rules.random, "random", return_value=0.0):
            request = engine.advance(("move", (1, (dx, dy))))
        self.assertEqual(request.kind, "explore")
        self.assertEqual(engine.player.hp, before - 2)
        self.assertFalse(engine.done)
        engine._runner.close()

    def test_upgrade_improves_base_stats_without_changing_enchantment(self):
        item = rules.Item("Maudite", "weapon", 0, 4, 1, 0.01, "Étrange", "",
                          {"cursed": True, "glass": False, "thorns": 2, "greed": 0.10})
        improved = rules.upgrade_item(item)
        self.assertIs(improved.special["cursed"], True)
        self.assertIs(improved.special["glass"], False)
        self.assertEqual(improved.special["thorns"], 2)
        self.assertAlmostEqual(improved.special["greed"], 0.10)
        self.assertGreater(improved.atk_bonus,item.atk_bonus)
        self.assertEqual(item.special["thorns"], 2)

    def test_fragment_batch_matches_individual_insertions(self):
        fragment = rules.GEM_FRAGMENT_POOL[0]
        for quantity in (2, 4, 5, 6, 10, 13):
            with self.subTest(quantity=quantity):
                bulk = rules.Player("Bulk")
                one_by_one = rules.Player("Separate")
                accepted = rules._add_consumable(bulk, fragment, qty=quantity)
                individual = sum(rules._add_consumable(one_by_one, fragment) for _ in range(quantity))
                self.assertEqual(accepted, individual)
                self.assertEqual(rules._consumable_stacks(bulk), rules._consumable_stacks(one_by_one))
                self.assertEqual(bulk.passive_specials, one_by_one.passive_specials)
                self.assertEqual(rules._consumable_total_count(bulk), quantity % 5)
                self.assertAlmostEqual(bulk.passive_specials.get("perm_frag_atk_pct", 0), 0.06 * (quantity // 5))

    def test_fragment_batch_reuses_slot_freed_by_conversion(self):
        player = rules.Player("Single slot")
        player.consumables_limit = 1
        fragment = rules.GEM_FRAGMENT_POOL[0]
        self.assertEqual(rules._add_consumable(player, fragment, qty=12), 12)
        self.assertEqual(rules._consumable_slots_used(player), 1)
        self.assertEqual(rules._consumable_total_count(player), 2)
        self.assertAlmostEqual(player.passive_specials["perm_frag_atk_pct"], 0.12)

    def test_fragment_batch_respects_bag_capacity(self):
        player = rules.Player("Full bag")
        player.consumables_limit = 1
        rules._add_consumable(player, rules.CONSUMABLE_POOL[0], qty=3)
        self.assertEqual(rules._add_consumable(player, rules.GEM_FRAGMENT_POOL[0], qty=12), 0)
        self.assertEqual(rules._consumable_total_count(player), 3)
        self.assertNotIn("perm_frag_atk_pct", player.passive_specials)


if __name__ == "__main__":
    unittest.main()
