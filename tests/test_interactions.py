"""Adjacent NPC reach, actor collision and native stairs/doors/pickups."""

import unittest
from unittest.mock import patch

from rogminal.core import Engine, rules
from rogminal.core.interactions import ACTOR_COLLECTIONS, actor_at, nearest_interaction


def no_event(player, depth):
    if False:
        yield
    return None


class InteractionTests(unittest.TestCase):
    def setUp(self):
        self.engine = Engine(73)
        self.engine.start()
        self.addCleanup(lambda: self.engine._runner.close())
        self.state = self.engine.state()
        self.player = self.state["player"]
        self.village = self.state["village"]
        for name in ACTOR_COLLECTIONS:
            setattr(self.village, name, {} if name == "npcs" else set())
        self.village.npcs = {(11, 10): {"name": "À droite", "role": "lore"},
                             (9, 10): {"name": "À gauche", "role": "lore"}}
        for y in range(8, 12):
            for x in range(8, 13):
                self.village.grid[y][x] = rules.FLOOR
        self.state["pos"] = (10, 10)
        self.engine.start(self.state)

    def test_explicit_target_then_facing_then_cardinal_fallback(self):
        self.player.last_move = (-1, 0)
        self.assertEqual(nearest_interaction(self.village, (10, 10), self.player), (9, 10))
        self.assertEqual(nearest_interaction(self.village, (10, 10), self.player, (11, 10)), (11, 10))
        self.player.interaction_target = (11, 10)
        self.assertEqual(nearest_interaction(self.village, (10, 10), self.player), (11, 10))
        self.assertTrue(hasattr(self.player, "interaction_target"))  # UI queries are read-only.
        del self.player.interaction_target
        self.player.last_move = (0, -1)
        self.assertEqual(nearest_interaction(self.village, (10, 10), self.player), (11, 10))

    def test_remote_diagonal_and_invalid_mouse_targets_do_not_extend_reach(self):
        self.village.npcs[(12, 10)] = {"name": "Loin", "role": "lore"}
        self.village.npcs[(11, 11)] = {"name": "Diagonal", "role": "lore"}
        self.player.last_move = (1, 0)
        for target in ((12, 10), (11, 11), (99, 99), "11,10", (True, 10)):
            with self.subTest(target=target):
                self.assertEqual(nearest_interaction(self.village, (10, 10), self.player, target), (11, 10))

    def test_e_talks_to_adjacent_selected_npc_without_moving_and_consumes_target(self):
        self.player.last_move = (0, -1)
        self.player.interaction_target = (11, 10)
        request = self.engine.advance(("action", "e"))
        self.assertEqual(request.kind, "open_lore_mentor")
        self.assertEqual(request.context["npc_name"], "À droite")
        self.assertFalse(hasattr(self.player, "interaction_target"))
        self.assertEqual(self.engine.presentation.world["player_pos"], (10, 10))
        self.assertEqual(self.engine.advance("").kind, "explore")
        self.assertEqual(self.engine.state()["pos"], (10, 10))

    def test_bumping_npc_blocks_without_dialogue_until_e_is_pressed(self):
        with patch.object(self.village, "tick_npcs", wraps=self.village.tick_npcs) as tick:
            request = self.engine.advance(("move", (1, (1, 0))))
        self.assertEqual(request.kind, "explore")
        self.assertEqual(self.engine.presentation.world["player_pos"], (10, 10))
        self.assertEqual(self.player.last_move, (1, 0))
        tick.assert_not_called()
        request = self.engine.advance(("action", "e"))
        self.assertEqual(request.kind, "open_lore_mentor")
        self.assertEqual(request.context["npc_name"], "À droite")

    def test_multi_step_movement_stops_before_actor_without_opening_service(self):
        self.village.npcs.pop((9, 10))
        self.state["pos"] = (8, 10)
        self.engine.start(self.state)
        with patch.object(self.village, "tick_npcs", wraps=self.village.tick_npcs) as tick:
            request = self.engine.advance(("move", (6, (1, 0))))
        self.assertEqual(request.kind, "explore")
        self.assertEqual(self.engine.presentation.world["player_pos"], (10, 10))
        self.assertEqual(tick.call_count, 2)

    def dungeon(self):
        floor = self.state["floors"][0]
        for name in ACTOR_COLLECTIONS:
            setattr(floor, name, {} if name == "npcs" else set())
        floor.monsters.clear()
        floor.elites.clear()
        floor.items.clear()
        floor.treasures.clear()
        floor.altars.clear()
        floor.locked_doors.clear()
        for y in (9, 10, 11):
            for x in (9, 10, 11, 12, 13):
                floor.grid[y][x] = rules.FLOOR
        self.state.update(cur=0, pos=(10, 10))
        return floor

    def test_bumping_dungeon_merchant_does_not_trigger_encounter_or_move(self):
        floor = self.dungeon()
        floor.shops = {(11, 10)}
        self.engine.start(self.state)
        before_hp = self.player.hp
        with patch.object(rules, "maybe_trigger_event", side_effect=AssertionError("Actor collision caused an event")):
            request = self.engine.advance(("move", (1, (1, 0))))
        self.assertEqual(request.kind, "explore")
        self.assertEqual(self.engine.presentation.world["player_pos"], (10, 10))
        self.assertEqual(self.player.hp, before_hp)
        self.assertEqual(self.engine.advance(("action", "e")).kind, "open_shop")

    def test_actor_occupancy_excludes_altars_stairs_doors_and_treasure(self):
        floor = self.dungeon()
        floor.altars = {(11, 10)}
        self.assertFalse(actor_at(floor, (11, 10)))
        self.assertEqual(nearest_interaction(floor, (10, 10), self.player), (11, 10))
        floor.altars.clear()
        floor.down = (11, 10)
        floor.locked_doors[(11, 10)] = "boss"
        floor.treasures = {(11, 10)}
        self.assertFalse(actor_at(floor, (11, 10)))
        self.assertIsNone(nearest_interaction(floor, (10, 10), self.player))

    def test_e_does_not_open_adjacent_chest_or_consume_door_key(self):
        floor = self.dungeon()
        floor.treasures = {(11, 10)}
        floor.locked_doors[(11, 10)] = "normal"
        floor.grid[10][11] = rules.WALL
        before_keys = self.player.normal_keys
        self.engine.start(self.state)
        self.assertEqual(self.engine.advance(("action", "e")).kind, "explore")
        self.assertIn((11, 10), floor.treasures)
        self.assertIn((11, 10), floor.locked_doors)
        self.assertEqual(self.player.normal_keys, before_keys)
        self.assertEqual(self.engine.advance(("move", (1, (1, 0)))).kind, "explore")
        self.assertNotIn((11, 10), floor.locked_doors)
        self.assertEqual(self.player.normal_keys, before_keys - 1)
        self.assertEqual(self.engine.state()["pos"], (11, 10))

    def test_treasure_pick_returns_directly_to_exploration_with_exact_item(self):
        for chest_type in ('normal','boss'):
            with self.subTest(chest_type=chest_type):
                floor=self.dungeon()
                floor.treasures={(11,10)}
                floor.treasure_types={(11,10):chest_type}
                floor.boss_treasures={(11,10)} if chest_type=='boss' else set()
                self.player.inventory=[]
                self.engine.start(self.state)
                with patch.object(rules,'maybe_trigger_event',no_event):
                    request=self.engine.advance(('move',(1,(1,0))))
                self.assertEqual(request.kind,'open_treasure_choice')
                expected=request.context['choices'][0]
                request=self.engine.advance('1')
                self.assertEqual(request.kind,'explore')
                self.assertEqual(self.player.inventory,[expected])
                self.assertNotIn((11,10),floor.treasures)
                self.assertNotIn((11,10),floor.boss_treasures)

    def test_stairs_require_same_tile_and_transition_position_remains_correct(self):
        floor = self.dungeon()
        floor.down = (11, 10)
        self.engine.start(self.state)
        self.assertEqual(self.engine.advance(("action", "e")).kind, "explore")
        self.assertEqual(self.engine.state()["cur"], 0)
        with patch.object(rules, "maybe_trigger_event", no_event):
            self.assertEqual(self.engine.advance(("move", (1, (1, 0)))).kind, "explore")
        request = self.engine.advance(("action", "e"))
        self.assertEqual(request.kind, "choose_stair_destination")
        self.assertEqual(self.engine.advance("1").kind, "explore")
        state = self.engine.state()
        self.assertEqual(state["cur"], 1)
        self.assertEqual(state["pos"], state["floors"][1].up or state["floors"][1].start)

    def test_adjacent_dungeon_quest_uses_npc_target_coordinates(self):
        floor = self.dungeon()
        quest = rules.make_quest("slay", 1, (11, 10), "Guide", 0)
        floor.npcs = {(11, 10): {"name": "Guide", "quest": quest}}
        self.engine.start(self.state)
        request = self.engine.advance(("action", "e"))
        self.assertEqual(request.kind, "game_loop")
        self.assertEqual(request.context["interaction_pos"], (11, 10))
        self.assertEqual(request.context["pos"], (10, 10))
        self.assertEqual(self.engine.advance("o").mode, "ack")
        self.assertEqual(self.player.quests_active[0].giver_pos, (11, 10))


if __name__ == "__main__":
    unittest.main()
