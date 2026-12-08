"""Real combat and camera input must preserve an automatic walk destination."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
import tempfile
import unittest
from unittest.mock import patch

import pygame
from rogminal.app import App
from rogminal.core import navigation, room_events, rules


def quiet_events(*args):
    yield from ()


class AutoWalkResumeTests(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env=patch.dict(os.environ,{'ROGMINAL_DATA_DIR':directory.name})
        env.start(); self.addCleanup(env.stop)
        events=patch.object(rules,'maybe_trigger_event',quiet_events)
        events.start(); self.addCleanup(events.stop)
        self.app=App(seed=621); self.app.start(klass='guerrier')
        self.addCleanup(pygame.quit)
        self.addCleanup(lambda:self.app.engine._runner and self.app.engine._runner.close())
        state=self.app.engine.state(); self.floor=state['floors'][0]
        for attr in room_events.OCCUPANTS:
            getattr(self.floor,attr,set()).clear()
        self.floor.room_events={}; self.floor.lava_cells=set(); self.floor.lava_patches=[]
        self.floor.discovered={(x,y) for y,row in enumerate(self.floor.grid) for x in range(len(row))}
        state.update(cur=0,pos=self.floor.start)
        self.app.start(state); self.app.transition=0
        start=self.app.engine.state()['pos']
        self.target=next((x,y) for y,row in enumerate(self.floor.grid) for x,cell in enumerate(row)
                         if cell!='#' and len(navigation.route(self.floor,start,(x,y)))==4)
        self.path=navigation.route(self.floor,start,self.target)
        self.app.draw(0)

    def key(self,key,unicode=''):
        self.app.event(pygame.event.Event(pygame.KEYDOWN,key=key,unicode=unicode))
        self.app.event(pygame.event.Event(pygame.KEYUP,key=key))

    def click(self,point,button=1):
        rect=self.app.destination; scale=rect.width//640
        self.app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=button,
            pos=(rect.x+point[0]*scale,rect.y+point[1]*scale)))

    def tick(self):
        self.app.elapsed+=.2
        self.app.step_walk()
        self.app.draw(0)

    def begin_fight(self,target=None):
        self.floor.elites={self.path[0]}
        self.app.walk_to(target or self.target)
        self.assertEqual(self.app.engine.request.kind,'fight')
        self.assertTrue(self.app._walk_combat)
        self.app.draw(0)

    def win(self):
        self.app.engine.presentation.combat['monster'].hp=1
        self.key(pygame.K_1,'1')
        self.assertEqual(self.app.engine.request.mode,'ack')
        self.app.draw(0)
        button=next(b for b in self.app.ui.buttons if b.value=='')
        self.click(button.rect.center)
        self.assertEqual(self.app.engine.request.kind,'explore')

    def test_combat_inputs_damage_and_victory_keep_destination_then_resume(self):
        self.app.engine.player.spell_scrolls=['spark']
        self.app.engine.player.spellbook_unlocked=True
        self.begin_fight()
        monster=self.app.engine.presentation.combat['monster']
        monster.hp=monster.max_hp=1000
        hp=self.app.engine.player.hp
        with patch.object(rules,'compute_damage',return_value=(2,False)):
            self.key(pygame.K_1,'1')
        self.assertLess(self.app.engine.player.hp,hp)
        self.key(pygame.K_3,'3')
        self.assertEqual(self.app.engine.request.kind,'_cast_combat_spell')
        self.tick()
        self.assertEqual(self.app._walk_target,self.target)
        self.key(pygame.K_ESCAPE)
        self.assertEqual(self.app.engine.request.kind,'fight')
        request=self.app.engine.request
        with patch.object(self.app,'advance',wraps=self.app.advance) as advance:
            for _ in range(4): self.tick()
            advance.assert_not_called()
        self.assertIs(self.app.engine.request,request)
        self.win()
        self.assertEqual(self.app.engine.state()['pos'],self.path[0])
        for _ in range(6): self.tick()
        self.assertEqual(self.app.engine.state()['pos'],self.target)
        self.assertIsNone(self.app._walk_target)

    def test_combat_on_final_cell_finishes_without_an_extra_step(self):
        self.begin_fight(self.path[0])
        self.win()
        with patch.object(self.app,'advance',wraps=self.app.advance) as advance:
            for _ in range(3): self.tick()
            advance.assert_not_called()
        self.assertEqual(self.app.engine.state()['pos'],self.path[0])
        self.assertIsNone(self.app._walk_target)

    def test_wheel_keyboard_and_hud_zoom_do_not_cancel_route(self):
        self.app.walk_to(self.target)
        remaining=list(self.app._walk_route)
        for amount in (1,-1):
            self.app.event(pygame.event.Event(pygame.MOUSEWHEEL,y=amount,x=0))
            self.assertEqual(list(self.app._walk_route),remaining)
        for button in (4,5):
            self.click((320,200),button)
            self.assertEqual(list(self.app._walk_route),remaining)
        for key in (pygame.K_PLUS,pygame.K_MINUS,pygame.K_EQUALS,pygame.K_KP_PLUS,pygame.K_KP_MINUS):
            self.key(key)
            self.assertEqual(list(self.app._walk_route),remaining)
        for value in ('@zoom_in','@zoom_out'):
            self.app.draw(0)
            button=next(b for b in self.app.ui.buttons if b.value==value)
            self.click(button.rect.center)
            self.assertEqual(list(self.app._walk_route),remaining)
        for _ in range(5): self.tick()
        self.assertEqual(self.app.engine.state()['pos'],self.target)

    def test_lost_focus_during_combat_cancels_pending_resume(self):
        self.begin_fight()
        self.app.event(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        self.assertIsNone(self.app._walk_target)
        self.win()
        for _ in range(4): self.tick()
        self.assertEqual(self.app.engine.state()['pos'],self.path[0])

    def test_death_during_combat_clears_destination(self):
        self.begin_fight()
        self.app.engine.player.hp=1
        self.app.engine.presentation.combat['monster'].hp=1000
        with patch.object(rules,'compute_damage',return_value=(100,False)):
            self.key(pygame.K_1,'1')
        self.assertTrue(self.app.engine.done)
        self.assertIsNone(self.app._walk_target)
        self.assertEqual(self.app.scene, 'death')
        self.app.draw(0)
        self.assertEqual([button.value for button in self.app.ui.buttons], ['@new', '@title'])
        self.app.dispatch('@new')
        self.assertEqual(self.app.scene, 'class_select')

    def test_draw_recovers_a_dead_player_left_on_a_gameplay_screen(self):
        self.app.engine.player.hp = 0
        self.assertFalse(self.app.engine.done)
        self.app.draw(0)
        self.assertTrue(self.app.engine.done)
        self.assertEqual(self.app.engine.result, 'dead')
        self.assertEqual(self.app.scene, 'death')
        self.assertEqual([button.value for button in self.app.ui.buttons], ['@new', '@title'])

    def test_unreachable_destination_after_combat_cancels_route(self):
        self.begin_fight()
        x,y=self.target
        self.floor.grid[y][x]='#'
        self.win()
        self.tick()
        self.assertIsNone(self.app._walk_target)
        self.assertEqual(self.app.engine.state()['pos'],self.path[0])

    def test_fleeing_returns_to_the_remaining_route(self):
        self.begin_fight()
        with patch.object(rules.random,'random',return_value=0):
            self.key(pygame.K_ESCAPE)
        self.assertEqual(self.app.engine.request.kind,'explore')
        self.floor.elites.clear()
        for _ in range(6): self.tick()
        self.assertEqual(self.app.engine.state()['pos'],self.target)

    def test_combat_fade_starts_once_without_restarting_each_turn(self):
        self.begin_fight()
        self.assertEqual(self.app.transition,.75)
        self.app.draw(.1)
        remaining=self.app.transition
        self.app.engine.presentation.combat['monster'].hp=1000
        self.key(pygame.K_1,'1')
        self.assertEqual(self.app.transition,remaining)

    def test_floor_and_village_changes_start_short_fades(self):
        state=self.app.engine.state(); state['pos']=self.floor.down
        self.app.start(state); self.app.transition=0
        self.app.advance(('action','e'))
        self.app.draw(0)
        self.app.advance('1')
        self.assertEqual(self.app.engine.state()['cur'],1)
        self.assertEqual(self.app.transition,.75)
        for _ in range(8): self.app.draw(.1)
        self.assertEqual(self.app.transition,0)
        self.app.advance(('action','e'))
        options=self.app.engine.request.context['options']
        village=next(str(i+1) for i,option in enumerate(options) if option[0]=='village')
        self.app.advance(village)
        self.assertEqual(self.app.engine.state()['cur'],-1)
        self.assertEqual(self.app.transition,.75)

    def test_fade_passes_through_black_and_releases_its_snapshot(self):
        self.app.canvas.fill((200,0,0))
        self.app.begin_transition()
        self.app.canvas.fill((0,200,0))
        self.app.draw_transition(0)
        self.assertEqual(self.app.canvas.get_at((0,0))[:3],(200,0,0))
        self.app.canvas.fill((0,200,0))
        self.app.draw_transition(.225)
        self.assertEqual(self.app.canvas.get_at((0,0))[:3],(0,0,0))
        self.app.canvas.fill((0,200,0))
        self.app.draw_transition(.525)
        self.assertEqual(self.app.canvas.get_at((0,0))[:3],(0,200,0))
        self.assertIsNone(self.app._transition_source)

    def test_mage_uses_blue_hooded_chare_sprite_and_matching_afterimage(self):
        assets=self.app.assets
        expected=assets._crop('chars',(121,8,8,8))
        self.assertEqual(pygame.image.tobytes(assets.sprite('mage'),'RGBA'),pygame.image.tobytes(expected,'RGBA'))
        ghost=assets.sprite('afterimage_mage')
        for y in range(8):
            for x in range(8):
                opaque=expected.get_at((x,y))[:3]!=(14,7,27)
                self.assertEqual(ghost.get_at((x,y)).a>0,opaque)
