"""Dedicated village roles, native reinforcement and safe NPC placement."""

from copy import deepcopy
import random
import unittest
from unittest.mock import patch

from rogminal.core import Engine, rules
from rogminal.core.interactions import ACTOR_COLLECTIONS, prepare_floor_actors, safe_actor_cell
from rogminal.core.services import enchant_equipment, open_enchanter, unequip


class ServiceTests(unittest.TestCase):
    def setUp(self):
        previous = random.getstate()
        self.addCleanup(random.setstate, previous)
        self.player = rules.Player("Artisane")
        self.player.gold = 1000

    def equipped(self, cursed=False):
        item = rules.Item("Lame runique", "weapon", 4, 3, 1, 0.01,
                          "Étrange" if cursed else "Rare", "Test",
                          {"cursed": True} if cursed else None)
        self.player.equip(item)
        return item

    def test_tessa_is_absent_in_new_village_and_retired_on_resume(self):
        engine=Engine(71)
        engine.start()
        self.addCleanup(lambda:engine._runner.close())
        state=engine.state()
        village=state['village']
        self.assertFalse(any(npc.get('role')=='icons' for npc in village.npcs.values()))
        old_pos=(22,14)
        village.npcs[old_pos]={'name':'Tessa','role':'icons'}
        village.npc_home[old_pos]=old_pos
        village.seen_npcs.add(old_pos)
        engine.start(state)
        self.assertNotIn(old_pos,village.npcs)
        self.assertNotIn(old_pos,village.npc_home)
        self.assertNotIn(old_pos,village.seen_npcs)
        self.assertTrue(any(npc.get('role')=='healer' for npc in village.npcs.values()))

    def test_trainer_recycles_and_enchanter_has_own_service(self):
        engine = Engine(219)
        engine.start()
        self.addCleanup(lambda: engine._runner.close())
        state = engine.state()
        village = state["village"]
        trainer = next(iter(village.class_trainers))
        state["pos"] = (trainer[0], trainer[1] + 1)
        engine.start(state)
        self.assertEqual(engine.advance(("action", "e")).kind, "open_recycling_workshop")
        engine.advance("q")
        state = engine.state()
        enchanter = next(iter(village.enchanters))
        state["pos"] = (enchanter[0], enchanter[1] - 1)
        state["player"].last_move = (0, 1)
        engine.start(state)
        request = engine.advance(("action", "e"))
        self.assertEqual((request.kind, request.context["stage"]), ("open_enchanter", "menu"))
        engine.advance("q")
        self.player = engine.player
        self.equipped()
        self.player.enchanter_action = "upgrade"
        request = engine.advance(("action", "e"))
        self.assertEqual(request.kind, "enchant_equipment")
        self.assertFalse(hasattr(self.player, "enchanter_action"))

    def test_core_enchanter_can_craft_without_frontend(self):
        rules._add_consumable(self.player, rules.GEM_FRAGMENT_POOL[0], qty=1)
        service = open_enchanter(self.player)
        self.addCleanup(service.close)
        self.assertEqual(next(service).context["stage"], "menu")
        self.assertEqual(service.send("1").context["stage"], "form")
        self.assertEqual(service.send("1").context["stage"], "essence")
        self.assertEqual(service.send("1").context["stage"], "confirm")
        self.assertEqual(service.send("o").mode, "ack")
        self.assertIn("crafted_trait_braise", self.player.spell_scrolls)
        self.assertEqual(rules._consumable_total_count(self.player), 0)

    def test_reinforcement_uses_native_price_caps_and_transaction(self):
        old = self.equipped()
        service = enchant_equipment(self.player)
        self.addCleanup(service.close)
        request = next(service)
        cost = request.context["upgrade_cost"]
        self.assertEqual(service.send("1").context["stage"], "confirm")
        before = self.player.gold
        with patch.object(rules.random, "random", return_value=1.0):
            request = service.send("o")
        self.assertEqual(request.context["result"]["status"], "upgraded")
        self.assertEqual(self.player.gold, before - cost)
        self.assertEqual(self.player.equipment["weapon"], rules.upgrade_item(old))
        service.send("")
        before = self.player.gold
        self.assertEqual(service.send("1").mode, "ack")
        self.assertEqual(self.player.gold, before)

    def test_reinforcement_cancellation_and_cursed_fragment_guard(self):
        old = self.equipped(cursed=True)
        service = enchant_equipment(self.player)
        self.addCleanup(service.close)
        next(service)
        service.send("1")
        before = deepcopy(vars(self.player))
        self.assertEqual(service.send("n").context["stage"], "item")
        self.assertEqual(vars(self.player), before)
        rules._add_consumable(self.player, rules.GEM_FRAGMENT_POOL[0], qty=1)
        service.send("1")
        self.assertEqual(service.send("o").context["stage"], "guard")
        with patch.object(rules.random, "random", return_value=0.0):
            request = service.send("o")
        self.assertEqual(request.context["result"]["status"], "guarded")
        self.assertEqual(self.player.equipment["weapon"], old)
        self.assertEqual(rules._consumable_total_count(self.player), 0)

    def test_unequip_checks_capacity_and_restores_stats_without_duplicate_item(self):
        baseline = (self.player.max_hp, self.player.atk, self.player.defense, self.player.crit)
        old = self.equipped()
        self.player.inventory_limit = 0
        before = deepcopy(vars(self.player))
        self.assertFalse(unequip(self.player, "weapon")[0])
        self.assertEqual(vars(self.player), before)
        self.player.inventory_limit = 1
        self.assertTrue(unequip(self.player, "weapon")[0])
        self.assertEqual(self.player.inventory, [old])
        self.assertIsNone(self.player.equipment["weapon"])
        for got, expected in zip((self.player.max_hp, self.player.atk, self.player.defense, self.player.crit), baseline):
            self.assertAlmostEqual(got, expected)
        self.assertLessEqual(self.player.hp, self.player.max_hp)
        self.assertFalse(unequip(self.player, "weapon")[0])
        self.assertEqual(self.player.inventory, [old])

    def test_inventory_exposes_unequip_command(self):
        old = self.equipped()
        service = rules.open_inventory(self.player)
        self.addCleanup(service.close)
        next(service)
        self.assertEqual(service.send("uweapon").kind, "open_inventory")
        self.assertIsNone(self.player.equipment["weapon"])
        self.assertEqual(self.player.inventory, [old])

    def test_generated_service_actors_have_room_interiors_and_do_not_block_stairs(self):
        for seed in range(24):
            with self.subTest(seed=seed):
                random.seed(seed)
                floor = rules.Floor(seed % 16)
                original_grid = deepcopy(floor.grid)
                prepare_floor_actors(floor, floor.start)
                positions = {pos for field in ACTOR_COLLECTIONS for pos in getattr(floor, field, ())}
                self.assertEqual(floor.grid, original_grid)
                self.assertFalse(getattr(floor, "nonblocking_actors", set()))
                for pos in positions:
                    self.assertTrue(safe_actor_cell(floor, pos, positions - {pos}))
                # Blocking all service actors must still leave stairs reachable.
                blocked = deepcopy(floor.grid)
                for x, y in positions:
                    blocked[y][x] = rules.WALL
                self.assertTrue(rules._bfs_path_exists(blocked, floor.start, floor.down))

    def test_wandering_villagers_stay_in_safe_room_cells(self):
        village = rules.VillageFloor()
        prepare_floor_actors(village, village.start)
        for _ in range(150):
            village.tick_npcs(village.start)
            occupied = {pos for field in ACTOR_COLLECTIONS for pos in getattr(village, field, ())}
            for pos in village.npcs:
                self.assertTrue(safe_actor_cell(village, pos, occupied - {pos}))

    def test_graphical_rooms_with_locked_rooms_keep_actors_safe_and_exit_reachable(self):
        for seed in range(24):
            with self.subTest(seed=seed):
                random.seed(seed + 500)
                floor = rules.Floor((seed % 3) * 5, graphical=True)
                prepare_floor_actors(floor, floor.start)
                self.assertTrue(floor.graphical)
                self.assertIn(len(floor.room_rects), range(10,15))
                self.assertEqual((len(floor.grid[0]),len(floor.grid)),(72,36))
                positions = {pos for field in ACTOR_COLLECTIONS for pos in getattr(floor, field, ())}
                self.assertFalse(getattr(floor, "nonblocking_actors", set()))
                blocked = deepcopy(floor.grid)
                for x, y in positions:
                    self.assertTrue(safe_actor_cell(floor, (x, y), positions - {(x, y)}))
                    blocked[y][x] = rules.WALL
                self.assertTrue(rules._bfs_path_exists(blocked, floor.start, floor.down))


if __name__ == "__main__":
    unittest.main()
