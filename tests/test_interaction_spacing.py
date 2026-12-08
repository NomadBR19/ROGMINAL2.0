"""New/loaded maps and wandering actors keep distinct interaction targets apart."""
from copy import deepcopy
import random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from rogminal.core import rules, treasures
from rogminal.core.interactions import (POINT_COLLECTIONS, interaction_points, prepare_floor_actors,
                                        layout_signature, separated)


class InteractionSpacingTests(unittest.TestCase):
    def setUp(self):
        state=random.getstate(); self.addCleanup(random.setstate,state)

    def assert_spaced(self,floor):
        positions=sorted(interaction_points(floor))
        for i,pos in enumerate(positions):
            self.assertTrue(separated(pos,positions[i+1:]),(floor.depth,pos,positions))

    def test_generated_maps_keep_all_targets_apart_and_key_prizes_in_rooms(self):
        for seed in range(100):
            random.seed(seed)
            floor=rules.Floor(seed%26,graphical=True)
            self.assert_spaced(floor)
            for room in floor.locked_rooms:
                self.assertEqual(floor.locked_doors[room['door']],room['kind'])
                self.assertIn(room['chest'],floor.treasures)
                x,y,w,h=room['rect']; cx,cy=room['chest']
                self.assertTrue(x<=cx<x+w and y<=cy<y+h)
            before=deepcopy(vars(floor)); state=random.getstate()
            prepare_floor_actors(floor,floor.start)
            self.assertEqual(vars(floor),before)
            self.assertEqual(random.getstate(),state)

    def test_loaded_adjacent_doors_are_repaired_without_changing_grid_or_keys(self):
        random.seed(355)
        with patch.object(treasures,'door_position_available',return_value=True), \
                patch.object(rules,'prepare_floor_actors'):
            floor=rules.Floor(49,graphical=True)
        doors=list(floor.locked_doors)
        self.assertFalse(separated(doors[0],doors[1:]))
        grid=deepcopy(floor.grid); kinds=sorted(floor.locked_doors.values())
        prizes=deepcopy(floor.treasure_types)
        prepare_floor_actors(floor,floor.start)
        self.assert_spaced(floor)
        self.assertEqual(floor.grid,grid)
        self.assertEqual(sorted(floor.locked_doors.values()),kinds)
        self.assertEqual(floor.treasure_types,prizes)

    def test_actor_repair_updates_active_quest_memory_and_preserves_rng(self):
        floor=SimpleNamespace(depth=0,start=(2,2),up=None,down=(17,17),grid=[['·']*20 for _ in range(20)])
        for field in POINT_COLLECTIONS: setattr(floor,field,{} if field in ('npcs','locked_doors') else set())
        old=(6,6)
        quest=rules.make_quest('slay',0,old,'Test',0)
        floor.npcs={old:{'name':'Test','quest':quest}}
        floor.altars={(5,5)}
        floor.seen_npcs={old}
        floor.npc_home={old:old}
        player=rules.Player('Test'); player.quests_active=[quest]
        before=random.getstate()
        prepare_floor_actors(floor,(2,2),player)
        self.assert_spaced(floor)
        new=next(iter(floor.npcs))
        self.assertNotEqual(new,old)
        self.assertEqual(floor.npcs[new]['quest'].giver_pos,new)
        self.assertEqual(player.quests_active[0].giver_pos,new)
        self.assertEqual(floor.seen_npcs,{new})
        self.assertEqual(floor.npc_home,{new:new})
        self.assertEqual(random.getstate(),before)
        self.assertEqual(floor.actor_layout_signature,layout_signature(floor))

    def test_wandering_npcs_respect_altar_casino_and_stair_spacing(self):
        village=rules.VillageFloor()
        player=rules.Player('Test'); player.village_casino_unlocked=True
        rules.refresh_village_features(village,player)
        village.altars={(20,10)}
        prepare_floor_actors(village,village.start)
        for _ in range(250):
            village.tick_npcs(village.start)
            self.assert_spaced(village)


if __name__=='__main__': unittest.main()
