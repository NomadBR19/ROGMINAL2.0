"""Real input actions, movement damage, native equipment and saved hazards."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')

from copy import deepcopy
from pathlib import Path
import random
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame
from rogminal.app import App
from rogminal.core import equipment, favorites, hazards, navigation, room_events, rules
from rogminal.core.engine import Engine
from rogminal.core.save import save_game, load_game
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.world import WorldRenderer


def empty_floor():
    grid=[list('############')]+[list('#..........#') for _ in range(10)]+[list('############')]
    return SimpleNamespace(grid=grid,depth=3,biome='stone',room_rects=[(1,1,10,10)],
                           start=(1,1),up=(1,1),down=(10,10),treasures=set(),treasure_types={},
                           visible={(x,y) for y in range(12) for x in range(12)},
                           discovered={(x,y) for y in range(12) for x in range(12)})


class HazardTests(unittest.TestCase):
    def setUp(self):
        previous=random.getstate()
        self.addCleanup(random.setstate,previous)
        random.seed(610)

    def test_navigation_avoids_unexplored_cells_walls_and_actors(self):
        floor=empty_floor()
        floor.shops={(3,2)}
        floor.grid[3][3]='#'
        floor.visible.remove((4,2))
        floor.discovered.remove((4,2))
        path=navigation.route(floor,(2,2),(5,2))
        self.assertTrue(path)
        for a,b in zip([(2,2)]+path,path):
            self.assertEqual(abs(a[0]-b[0])+abs(a[1]-b[1]),1)
        self.assertFalse(set(path)&{(3,2),(3,3),(4,2)})
        for target in ((3,2),(3,3),(4,2),(-1,0),(12,12),(2,2)):
            self.assertFalse(navigation.route(floor,(2,2),target))

    def test_navigation_can_cross_discovered_cells_outside_current_sight(self):
        floor=empty_floor()
        floor.visible={(2,2)}
        floor.discovered={(x,2) for x in range(2,9)}
        path=navigation.route(floor,(2,2),(8,2))
        self.assertEqual(path,[(x,2) for x in range(3,9)])
        for cell in path:
            self.assertNotIn(cell,floor.visible)
            self.assertTrue(navigation.can_walk(floor,cell))

    def test_discovered_destination_does_not_allow_crossing_unknown_cells(self):
        floor=empty_floor()
        floor.visible={(2,2)}
        floor.discovered={(2,2),(3,2),(5,2),(6,2)}
        self.assertFalse(navigation.route(floor,(2,2),(6,2)))
        self.assertFalse(navigation.route(floor,(2,2),(4,2)))
        floor.discovered.add((4,2))
        self.assertEqual(navigation.route(floor,(2,2),(6,2)),[(3,2),(4,2),(5,2),(6,2)])

    def test_blood_threshold_frequency_healing_and_adjacent_decal(self):
        floor=empty_floor()
        player=rules.Player('Test')
        player.max_hp=100
        player.hp=26
        for _ in range(6): hazards.step(floor,(5,5),player)
        self.assertFalse(getattr(floor,'blood',{}))
        player.hp=25
        for _ in range(2): hazards.step(floor,(5,5),player)
        self.assertFalse(getattr(floor,'blood',{}))
        original=deepcopy(floor.grid)
        hazards.step(floor,(5,5),player)
        self.assertEqual(len(floor.blood),1)
        x,y=next(iter(floor.blood))
        self.assertEqual(abs(x-5)+abs(y-5),1)
        player.heal(20)
        for _ in range(6): hazards.step(floor,(5,5),player)
        self.assertEqual(len(floor.blood),1)
        self.assertEqual(player.bleeding_steps,0)
        self.assertEqual(floor.grid,original)

    def test_traps_splatter_once_without_replacing_protected_cells(self):
        floor=empty_floor()
        floor.room_events={(5,5):{'kind':'trap','spent':False,'damage':2}}
        floor.lava_cells={(4,5)}
        floor.treasures={(5,6)}
        player=rules.Player('Test')
        hp=player.hp
        self.assertTrue(room_events.step(floor,(5,5),player))
        self.assertEqual(player.hp,hp-2)
        self.assertEqual(set(floor.blood),{(6,5)})
        self.assertFalse(room_events.step(floor,(5,5),player))
        self.assertEqual(player.hp,hp-2)

    def test_extra_traps_and_forced_rare_room_have_central_chest(self):
        floor=empty_floor()
        room_events.populate(floor,rng=random.Random(10))
        kinds=[v['kind'] for v in floor.room_events.values()]
        self.assertGreater(kinds.count('trap'),kinds.count('purse'))
        rare=empty_floor()
        rng=random.Random(10)
        with patch.object(rng,'random',return_value=0):
            room_events.populate(rare,rng=rng)
        x,y,w,h=rare.trap_room
        center=(x+w//2,y+h//2)
        self.assertIn(center,rare.treasures)
        self.assertNotIn(center,rare.room_events)
        for dy in (-1,0,1):
            for dx in (-1,0,1):
                if dx or dy: self.assertEqual(rare.room_events[(center[0]+dx,center[1]+dy)]['kind'],'trap')

    def test_lava_damage_per_step_saves_and_death_stop_movement(self):
        engine=Engine(643)
        engine.start()
        self.addCleanup(engine._runner.close)
        state=engine.state(); floor=state['floors'][0]
        x,y=floor.start
        delta=next((dx,dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)) if floor.grid[y+dy][x+dx]!='#')
        target=(x+delta[0],y+delta[1])
        for attr in room_events.OCCUPANTS: getattr(floor,attr,set()).clear()
        floor.room_events={}; floor.lava_cells={target}; floor.lava_patches=[]
        state.update(cur=0,pos=floor.start)
        engine.start(state)
        self.addCleanup(lambda:engine._runner.close())
        hp=engine.player.hp
        with patch.object(rules.random,'random',return_value=1):
            engine.advance(('move',(1,delta)))
            self.assertEqual(engine.player.hp,hp-1)
            engine.advance(('move',(1,(-delta[0],-delta[1]))))
            engine.advance(('move',(1,delta)))
        self.assertEqual(engine.player.hp,hp-2)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'save.json'
            save_game(path,engine.state())
            restored=load_game(path)
        self.assertEqual(restored['floors'][0].blood,floor.blood)
        self.assertEqual(restored['floors'][0].lava_cells,{target})
        restored.update(pos=floor.start)
        restored['player'].hp=1
        engine.start(restored)
        engine.advance(('move',(3,delta)))
        self.assertTrue(engine.done)
        self.assertEqual(engine.result,'dead')
        self.assertEqual(engine.player.hp,0)

    def test_lava_rendering_matches_damaging_cells_and_is_read_only(self):
        pygame.display.init(); pygame.display.set_mode((640,360))
        self.addCleanup(pygame.quit)
        floor=rules.Floor(3,graphical=True)
        before=deepcopy(vars(floor)); rng=random.getstate()
        renderer=WorldRenderer(); renderer._build_terrain(floor)
        shown={(x+dx,y+dy) for kind,x,y in renderer.decorations if kind=='lava'
               for dx in range(3) for dy in range(3)}
        self.assertTrue(shown)
        self.assertEqual(shown,floor.lava_cells)
        self.assertEqual(before,vars(floor))
        self.assertEqual(random.getstate(),rng)

    def test_new_weapons_loot_shop_and_retired_item_migration(self):
        player=rules.Player('Test'); player.streamlined=True
        expected={row[0] for row in equipment.WEAPONS}
        from rogminal.core.weapon_pack import ENTRIES
        expected.update(name for _,name,_ in ENTRIES)
        seen=set()
        # Check eligibility directly: a larger catalogue made the old 2,500-roll
        # sample miss valid legendary items depending on unrelated RNG state.
        for item in equipment.graphical_pool():
            if item.name not in expected: continue
            def choose(options, player):
                self.assertIn(item,options)
                return item
            with patch.object(rules,'weighted_choice_by_rarity',return_value=item.rarity), patch.object(equipment,'choose',side_effect=choose), patch.object(rules.enchantments,'roll',side_effect=lambda value,player:value):
                seen.add(rules.random_item(9,player).name)
        self.assertTrue(expected <= seen)
        self.assertFalse(any('Brassards' in name for name in seen))
        shop={it.name for _ in range(30) for it in rules.shop_stock_for_depth(9,player)}
        self.assertTrue(shop & expected)
        self.assertFalse(any('Brassards' in name for name in shop))
        old=next(it for it in rules.ALL_ITEMS if 'Brassards' in it.name)
        old=rules.upgrade_item(old)._replace(special={'regen':2})
        player.inventory=[old]; player.equipment['armor']=old
        player.shop_stocks={'shop':{'stock':[old]}}
        equipment.migrate(player)
        replacement=player.inventory[0]
        self.assertEqual(replacement.name,'Cotte d’acier +1')
        self.assertEqual(replacement[1:7],old[1:7])
        self.assertEqual(replacement.special,old.special)
        self.assertEqual(player.equipment['armor'],replacement)
        self.assertEqual(player.shop_stocks['shop']['stock'],[replacement])


class MouseInputTests(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory(prefix='rogminal-input-')
        self.addCleanup(directory.cleanup)
        env=patch.dict(os.environ,{'ROGMINAL_DATA_DIR':directory.name})
        env.start(); self.addCleanup(env.stop)
        self.app=App(seed=621); self.app.start(klass='mage')
        self.app.advance('1')
        self.addCleanup(pygame.quit)
        self.addCleanup(lambda:self.app.engine._runner.close())
        self.app.draw(1/60)

    def click(self,point):
        dest=self.app.destination; scale=dest.width//640
        self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,
                                         pos=(dest.x+point[0]*scale,dest.y+point[1]*scale)))
        self.app.draw(1/60)

    def favorite_double_click(self,token):
        self.app.favorites.toggle(); self.app.draw(1/60)
        button=next(b for b in self.app.ui.buttons if b.value==('@favorite_select',token))
        self.click(button.rect.center)
        self.assertTrue(self.app.favorites.visible)
        self.click(button.rect.center)

    def test_favorite_double_click_consumes_one_potion_and_casts_one_spell(self):
        player=self.app.engine.player
        potion=rules.Consumable('Potion test','heal',5,'Commun','Soigne.')
        player.consumables=[]; rules._add_consumable(player,potion,3)
        favorites.toggle_consumable(player,potion)
        player.hp=player.max_hp-20; hp=player.hp
        self.favorite_double_click(favorites.consumable_token(potion))
        self.assertEqual(player.hp,hp+5)
        self.assertEqual(player.consumables[0]['qty'],2)
        self.assertFalse(self.app.favorites.visible)
        player.spell_scrolls=['mending']; player.spellbook_unlocked=True
        favorites.toggle_spell(player,'mending')
        count=player.spells_cast_this_floor
        self.favorite_double_click(favorites.spell_token('mending'))
        self.assertEqual(player.spells_cast_this_floor,count+1)
        self.assertFalse(self.app.favorites.visible)

    def test_unusable_spell_double_click_leaves_resources_and_turn_unchanged(self):
        player=self.app.engine.player
        player.spell_scrolls=['spark']; player.spellbook_unlocked=True
        favorites.toggle_spell(player,'spark')
        before=(player.hp,player.spells_cast_this_floor,self.app.engine.state()['pos'])
        self.favorite_double_click(favorites.spell_token('spark'))
        self.assertEqual((player.hp,player.spells_cast_this_floor,self.app.engine.state()['pos']),before)
        self.assertTrue(self.app.favorites.visible)

    def test_combat_favorite_double_click_uses_exactly_one_turn(self):
        player=self.app.engine.player
        player.max_hp=500; player.hp=450
        potion=rules.Consumable('Potion combat','heal',20,'Commun','Soigne.')
        player.consumables=[]; rules._add_consumable(player,potion,3)
        favorites.toggle_consumable(player,potion)
        engine=self.app.engine
        engine._runner.close(); engine._runner=rules.fight(player,0)
        engine.request=None; engine.advance()
        monster=engine.presentation.combat['monster']
        monster.max_hp=monster.hp=500; monster.atk=10
        with patch.object(player,'take_damage',wraps=player.take_damage) as damage:
            self.favorite_double_click(favorites.consumable_token(potion))
            self.assertEqual(damage.call_count,1)
        self.assertEqual(player.consumables[0]['qty'],2)
        self.assertEqual(engine.request.kind,'fight')

    def test_map_double_click_moves_and_new_input_cancels_route(self):
        view=self.app.engine.presentation.world; floor=view['floor']; start=view['player_pos']
        target=next(p for y,row in enumerate(floor.grid) for x,cell in enumerate(row)
                    if cell!='#' and (p:=(x,y)) and 3<=len(navigation.route(floor,start,p))<=5
                    and self.app.world._screen_viewport.collidepoint(self.screen_cell(p)))
        point=self.screen_cell(target)
        self.click(point)
        self.assertEqual(self.app.engine.state()['pos'],start)
        self.click(point)
        self.assertNotEqual(self.app.engine.state()['pos'],start)
        self.assertTrue(self.app._walk_route)
        self.app.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_i,unicode='i'))
        self.assertFalse(self.app._walk_route)
        self.assertEqual(self.app.engine.request.kind,'open_inventory')

    def screen_cell(self,cell):
        origin=self.app.world._cell_origin; size=self.app.world._cell_size
        return tuple(round(origin[i]+(cell[i]+.5)*size[i]) for i in (0,1))

    def test_automatic_route_completes_and_stops_on_damage(self):
        view=self.app.engine.presentation.world; floor=view['floor']; start=view['player_pos']
        floor.npcs={}
        target=next((x,y) for y,row in enumerate(floor.grid) for x,cell in enumerate(row)
                    if cell!='#' and len(navigation.route(floor,start,(x,y)))==4)
        self.app.walk_to(target)
        for _ in range(6):
            self.app.elapsed+=.2; self.app.step_walk()
        self.assertEqual(self.app.engine.state()['pos'],target)
        self.assertFalse(self.app._walk_route)
        path=navigation.route(floor,target,start)
        floor.lava_cells={path[0]}
        hp=self.app.engine.player.hp
        self.app.walk_to(start)
        self.assertEqual(self.app.engine.player.hp,hp-1)
        self.assertEqual(self.app.engine.state()['pos'],path[0])
        self.assertFalse(self.app._walk_route)

    def test_blood_preserves_water_and_other_decorations(self):
        floor=self.app.engine.presentation.world['floor']; world=self.app.world
        protected=next((x+1,y+1) for kind,x,y in world.decorations if kind=='water')
        floor.blood={protected:True}
        before=deepcopy(floor.grid)
        with patch.object(self.app.assets,'sprite',wraps=self.app.assets.sprite) as sprite:
            self.app.draw(1/60)
            self.assertNotIn('blood',[c.args[0] for c in sprite.call_args_list])
        self.assertEqual(floor.grid,before)
        # A stored impact beside the water can use another adjacent ground cell.
        impact=(protected[0]+1,protected[1])
        alternate=(impact[0]+1,impact[1])
        floor.blood={protected:impact}
        world._decor_cells.discard(alternate)
        floor.grid[alternate[1]][alternate[0]]='.'
        with patch.object(self.app.assets,'sprite',wraps=self.app.assets.sprite) as sprite:
            self.app.draw(1/60)
            self.assertIn('blood',[c.args[0] for c in sprite.call_args_list])
        floor.blood={self.app.engine.state()['pos']:True}
        world._decor_cells.discard(self.app.engine.state()['pos'])
        with patch.object(self.app.assets,'sprite',wraps=self.app.assets.sprite) as sprite:
            self.app.draw(1/60)
            self.assertIn('blood',[c.args[0] for c in sprite.call_args_list])

    def test_cell_picking_during_fractional_zoom_and_after_resize(self):
        world=self.app.world
        pos=self.app.engine.state()['pos']
        for zoom in (8,13.7,23.3,32):
            world.set_zoom(zoom,smooth=False)
            for _ in range(30):
                self.app.draw(1/60)
                center=world._screen_viewport.center
                cell=world.cell_at(center)
                if cell is not None:
                    self.assertEqual(world.cell_at(self.screen_cell(cell)),cell)
            self.assertEqual(world.cell_at(self.screen_cell(pos)),pos)
        self.app.event(pygame.event.Event(pygame.VIDEORESIZE,w=1500,h=900))
        self.app.draw(1/60)
        self.assertEqual(world.cell_at(self.screen_cell(pos)),pos)
        self.assertIsNone(world.cell_at((-20,-20)))

    def test_equipped_weapon_is_only_carried_in_combat(self):
        player=self.app.engine.player
        weapon=equipment.graphical_pool()[-1]
        player.equipment['weapon']=weapon
        with patch.object(self.app.assets,'item',wraps=self.app.assets.item) as draw:
            self.app.draw(1/60)
            self.assertFalse(any(c.args[0] is weapon for c in draw.call_args_list))
            draw.reset_mock()
            self.app.advance(('action','i')); self.app.draw(1/60)
            self.assertFalse(any(c.args[0] is weapon for c in draw.call_args_list))
            self.app.engine._runner.close()
            self.app.engine._runner=rules.fight(player,0)
            self.app.engine.request=None
            self.app.engine.advance()
            draw.reset_mock(); self.app.draw(1/60)
            self.assertTrue(any(c.args[0] is weapon for c in draw.call_args_list))


if __name__=='__main__': unittest.main()
