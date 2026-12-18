"""Regression coverage for the first chapter and save replacement."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame

from rogminal.app import App
from rogminal.core import favorites, rules as r
from rogminal.core.save import load_game
from rogminal.ui.dialogs import dialog_content
from rogminal.ui.widgets import GOLD


class FirstChapterTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="rogminal first chapter "))
        self.enterContext(patch.dict(os.environ, {'ROGMINAL_DATA_DIR':directory}))
        self.app = App(seed=42)
        self.addCleanup(pygame.quit)

    def click(self, value, *, enabled=True):
        app = self.app
        app.draw(1/60)
        button = next(b for b in app.ui.buttons if b.value == value)
        self.assertEqual(button.enabled, enabled)
        x,y = button.rect.center
        scale=app.destination.width//640
        pos=app.destination.x+x*scale,app.destination.y+y*scale
        app.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=pos))

    def test_title_continue_restores_mage_exactly_where_saved(self):
        a = self.app
        self.click('@continue', enabled=False)
        self.assertEqual(a.scene, 'title')
        self.assertIsNone(a.engine)

        self.click('@new')
        self.click(('@class', 'mage'))
        a.advance('1')  # starter scroll
        state = a.engine.state()
        village = state['village']
        borin = next(pos for pos, npc in village.npcs.items() if npc['name'] == 'Borin')
        dx, dy = next((dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if village.grid[borin[1]+dy][borin[0]+dx] == r.FLOOR
                      and not r.actor_at(village, (borin[0]+dx, borin[1]+dy)))
        state['pos'] = borin[0]+dx, borin[1]+dy
        state['player'].interaction_target = borin
        a.start(state)
        a.advance(('action', 'e'))
        self.assertEqual(a.engine.request.kind, 'open_village_contract_npc')
        a.advance('o')
        if a.engine.request.mode == 'ack':
            a.advance('')
        state = a.engine.state()
        state['pos'] = village.down
        a.start(state)
        a.advance(('action', 'e'))
        a.advance('1')
        state = a.engine.state()
        depth = state['cur']
        self.assertGreaterEqual(depth, 0)
        floor = state['floors'][depth]
        tile = next((x, y) for y, row in enumerate(floor.grid) for x, cell in enumerate(row)
                    if cell == r.FLOOR and (x, y) != state['pos'] and not r.actor_at(floor, (x, y)))
        # Save at a distinctive interior tile, not the default arrival.
        state['pos'] = tile
        a.start(state)
        self.assertEqual(a.engine.request.kind, 'explore')
        a.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5, unicode='', mod=0))
        saved = a.save_path.read_bytes()
        a.engine._runner.close()
        pygame.quit()

        self.app = fresh = App(seed=975)
        self.assertEqual(fresh.scene, 'title')
        self.assertFalse(fresh.autosave_enabled)
        self.click('@continue')
        self.assertEqual(fresh.scene, 'game')
        resumed = fresh.engine.state()
        self.assertEqual(fresh.engine.request.kind, 'explore')
        self.assertEqual((resumed['cur'], resumed['pos']), (depth, tile))
        self.assertEqual(fresh.engine.player.klass, 'Mage')
        self.assertEqual([(q.type, q.target, q.progress, q.giver_pos)
                          for q in fresh.engine.player.quests_active],
                         [('guardian_intro', 5, 0, borin)])
        self.assertEqual(fresh.save_path.read_bytes(), saved)
        self.assertFalse(fresh.backup_path.exists())

    def test_existing_party_requires_confirmation_and_keeps_recoverable_copy(self):
        a=self.app
        self.click('@new')
        self.click(('@class','guerrier'))
        a.engine.player.gold=191
        self.assertTrue(a.save())
        original=a.save_path.read_bytes()
        a.dispatch('@pause')
        self.click('@title')
        self.click('@new')
        self.assertEqual(a.scene,'confirm_new')
        self.click('@cancel_new')
        self.assertEqual(a.scene,'title')
        self.assertEqual(a.save_path.read_bytes(),original)
        self.assertFalse(a.backup_path.exists())

        self.click('@new')
        self.click('@confirm_new')
        self.click(('@class','guerrier'))
        self.assertEqual(a.save_path.read_bytes(),original)
        with patch('rogminal.app.backup_game',side_effect=OSError('disque plein')):
            self.assertFalse(a.save())
        self.assertEqual(a.save_path.read_bytes(),original)
        self.assertTrue(a.save())
        self.assertEqual(a.backup_path.read_bytes(),original)
        self.assertNotEqual(load_game(a.save_path)['player'].gold,191)
        self.assertTrue(a.save())
        self.assertEqual(a.backup_path.read_bytes(),original)

    def test_mage_has_an_offensive_option_even_on_exploration_roll(self):
        with patch.object(r,'_pick_spell_ids',return_value=['rune_vitality','clairvoyance','warding_mist']):
            self.app.start(klass='mage')
        req=self.app.engine.request
        self.assertEqual(req.kind,'mage_starter')
        self.assertEqual(req.context['picks'],['rune_vitality','clairvoyance','pulse'])

    def test_skipping_floor_five_does_not_skip_the_chapter(self):
        a = self.app
        a.start(klass='mage')
        a.advance('1')

        def travel(stair, choice):
            state = a.engine.state()
            floor = state['village'] if state['cur'] == -1 else state['floors'][state['cur']]
            # Resume on the stair to exercise the real destination menu without
            # random fights on the way. Depth is set only by the game itself.
            state['pos'] = getattr(floor, stair)
            a.start(state)
            a.advance(('action', 'e'))
            self.assertIn(a.engine.request.kind, ('choose_stair_destination',
                                                 'choose_village_destination'))
            a.advance(choice)

        travel('down', '1')
        travel('down', '3')
        travel('down', '3')
        self.assertEqual(a.engine.state()['cur'], 6)
        self.assertNotIn(5, a.engine.player.visited_magic_floors)
        travel('up', '3')  # The third option on the upward stair is the village.
        self.assertEqual(a.engine.state()['cur'], -1)
        self.assertTrue(a.save())
        state = load_game(a.save_path)
        p = state['player']
        self.assertEqual(p.max_depth_reached, 6)
        self.assertFalse(getattr(p, 'guardian_defeated', False))
        self.assertFalse(p.quests_active)

        village = state['village']
        borin = next(z for z, npc in village.npcs.items() if npc['name'] == 'Borin')
        dx, dy = next((dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if village.grid[borin[1]+dy][borin[0]+dx] == r.FLOOR
                      and not r.actor_at(village, (borin[0]+dx, borin[1]+dy)))
        state['pos'] = borin[0]+dx, borin[1]+dy
        p.interaction_target = borin
        a.start(state)
        a.advance(('action', 'e'))
        self.assertEqual(a.engine.request.kind, 'open_village_contract_npc')
        offer = a.engine.request.context['quest']
        self.assertEqual((offer.type, offer.target, offer.progress), ('guardian_intro', 5, 0))
        a.advance('o')
        if a.engine.request.mode == 'ack':
            a.advance('')
        self.assertEqual([q.type for q in a.engine.player.quests_active], ['guardian_intro'])

        travel('down', '2')  # The village well still offers the skipped floor 5.
        self.assertEqual(a.engine.state()['cur'], 5)
        self.assertTrue(a.engine.state()['floors'][5].elites)

    def test_late_intro_coexists_with_an_already_accepted_later_contract(self):
        a = self.app
        for defeated in (False, True):
            with self.subTest(defeated=defeated):
                a.start(klass='mage')
                a.advance('1')
                state = a.engine.state()
                p = state['player']
                p.max_depth_reached = 10
                p.guardian_defeated = defeated
                village = state['village']
                borin = next(z for z, npc in village.npcs.items() if npc['name'] == 'Borin')
                later = r.make_village_contract(p, borin, 'Borin')
                p.quests_active.append(later)
                dx, dy = next((dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                              if village.grid[borin[1]+dy][borin[0]+dx] == r.FLOOR
                              and not r.actor_at(village, (borin[0]+dx, borin[1]+dy)))
                state['pos'] = borin[0]+dx, borin[1]+dy

                def speak(state):
                    state['player'].interaction_target = borin
                    a.start(state)
                    a.advance(('action', 'e'))

                speak(state)
                offer = a.engine.request.context['quest']
                self.assertEqual((offer.type, offer.target, offer.progress),
                                 ('guardian_intro', 5, int(defeated)))
                a.advance('o')
                if a.engine.request.mode == 'ack':
                    a.advance('')
                self.assertEqual(p.quests_active, [later, offer])
                speak(a.engine.state())
                self.assertEqual(a.engine.request.mode, 'ack')
                if defeated:
                    self.assertEqual([q.type for q in p.quests_done], ['guardian_intro'])
                    self.assertEqual(p.quests_active, [later])
                else:
                    self.assertEqual(p.quests_active, [later, offer])

    def test_borin_to_guardian_and_return_after_reload(self):
        a=self.app
        a.start(klass='guerrier')
        v=a.engine.state()['village']
        borin=next(p for p,npc in v.npcs.items() if npc['name']=='Borin')
        def near_borin(state):
            pos=(borin[0]-1,borin[1])
            state.update(cur=-1,pos=pos)
            state['player'].interaction_target=borin
            a.start(state)
            a.advance(('action','e'))
            self.assertEqual(a.engine.request.kind,'open_village_contract_npc')

        near_borin(a.engine.state())
        a.advance('o')
        if a.engine.request.mode=='ack':
            a.advance('')
        p=a.engine.player
        q=p.quests_active[0]
        self.assertEqual((q.type,q.target,q.progress),('guardian_intro',5,0))

        # Build the real seeded floor, and resume one step before its elite.
        # Extra HP and a deterministic hit keep this a flow test, not a balance test.
        state=a.engine.state()
        floor=r.Floor(5,graphical=True)
        adj=((0,1),(0,-1),(1,0),(-1,0))
        elite=next(iter(floor.elites))
        dx,dy=next((x,y) for x,y in adj if floor.grid[elite[1]-y][elite[0]-x]==r.FLOOR)
        state['floors']=dict(enumerate(state['floors'])) if isinstance(state['floors'],list) else state['floors']
        state['floors'][5]=floor
        state.update(cur=5,pos=(elite[0]-dx,elite[1]-dy))
        state['player'].hp=state['player'].max_hp=400
        a.start(state)
        a.advance(('move',(1,(dx,dy))))
        self.assertEqual(a.engine.request.kind,'fight')
        self.assertTrue(a.engine.request.context['guardian'])
        a.draw(1/60)
        self.assertEqual(a.audio._music.stem,'boss')

        with patch.object(r,'compute_damage',return_value=(6,False)):
            a.advance('1')
            a.advance('1')
            self.assertTrue(a.engine.request.context['guardian_charge'])
            a.transition=0  # Read the stable combat frame, not the transition veil.
            a.draw(1/60)
            guard = next(button for button in a.ui.buttons if button.value=='5')
            self.assertEqual(a.canvas.get_at((guard.rect.left+1, guard.rect.top+1))[:3], GOLD)
            hp=a.engine.player.hp
            potion = r.Consumable('Potion favorite', 'heal', 20, 'Commun', '')
            r._add_consumable(a.engine.player, potion, 1)
            favorites.toggle_consumable(a.engine.player, potion)
            token = favorites.consumable_token(potion)
            self.assertTrue(favorites.bind(a.engine.player, token, '5')[0])
            event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_5, unicode='5', mod=0)
            a.event(event)
            self.assertTrue(any('la garde amortit' in line.lower() for line in a.engine.presentation.logs[-3:]))
            self.assertEqual(r._consumable_total_count(a.engine.player), 1)
            self.assertLess(hp-a.engine.player.hp,6)
            # The favorite still works outside the turn that advertises Garde.
            with patch.object(a, 'activate_favorite') as activate:
                a.event(event)
                activate.assert_called_once_with(token)
            self.assertFalse(a.engine.request.context['guardian_charge'])
        with patch.object(r,'compute_damage',return_value=(10000,False)), \
             patch.object(r,'maybe_trigger_event',return_value=iter(())):
            a.advance('1')
            for _ in range(12):
                if a.engine.request.kind=='explore':
                    break
                a.advance('q' if a.engine.request.mode=='choice' else '')
        self.assertEqual(a.engine.request.kind,'explore')
        self.assertTrue(a.engine.player.guardian_defeated)
        self.assertEqual(a.engine.player.quests_active[0].progress,1)
        self.assertTrue(a.save())

        near_borin(load_game(a.save_path))
        player=a.engine.player
        self.assertIn('Premier chapitre terminé',' '.join(dialog_content(a.engine.request,a.engine.presentation)[1]))
        self.assertEqual([q.type for q in player.quests_done],['guardian_intro'])
        gold=player.gold
        a.advance('')
        near_borin(a.engine.state())
        self.assertEqual(a.engine.player.gold,gold)
        self.assertEqual(a.engine.request.context['quest'].type,'milestone_boss')

    def test_guardian_victory_returns_to_exploration_before_ordinary_ambush(self):
        a = self.app
        a.start(klass='mage')
        a.advance('1')  # starter scroll
        state = a.engine.state()
        village = state['village']
        borin = next(pos for pos, npc in village.npcs.items() if npc['name'] == 'Borin')
        state['pos'] = (borin[0]-1, borin[1])
        state['player'].interaction_target = borin
        a.start(state)
        a.advance(('action', 'e'))
        self.assertEqual(a.engine.request.kind, 'open_village_contract_npc')
        a.advance('o')
        if a.engine.request.mode == 'ack':
            a.advance('')

        state = a.engine.state()
        floor = r.Floor(5, graphical=True)
        self.assertFalse(getattr(floor, 'reveal_monsters', False))
        elite = next(iter(floor.elites))
        boss_chests = set(floor.boss_treasures)
        self.assertTrue(boss_chests)
        dx, dy = next((dx, dy) for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0))
                      if floor.grid[elite[1]-dy][elite[0]-dx] == r.FLOOR
                      and (elite[0]-dx, elite[1]-dy) not in floor.monsters)
        approach = (elite[0]-dx, elite[1]-dy)
        if isinstance(state['floors'], list):
            state['floors'] = dict(enumerate(state['floors']))
        state['floors'][5] = floor
        state.update(cur=5, pos=approach)
        state['player'].hp = 3
        a.start(state)
        keys = a.engine.player.boss_keys
        gold = a.engine.player.gold

        trigger_event = r.maybe_trigger_event

        def force_ambush(player, depth):
            event = trigger_event(player, depth)
            # Force only the ordinary encounter roll, not rewards or combat RNG.
            with patch.object(r.random, 'random', side_effect=(0.0, 0.9)):
                warning = next(event)
            yield warning
            try:
                next(event)
            except StopIteration as result:
                return result.value
            self.fail('Unexpected second prompt in the encounter warning')

        with patch.object(r, 'maybe_trigger_event', side_effect=force_ambush) as roll:
            a.advance(('move', (1, (dx, dy))))
            self.assertEqual(a.engine.request.kind, 'fight')
            self.assertTrue(a.engine.request.context['guardian'])
            # Make this a victory-boundary test, not a balance test.
            with patch.object(r, 'compute_damage', return_value=(10_000, False)):
                a.advance('1')
            self.assertEqual((a.engine.request.kind, a.engine.request.mode), ('fight', 'ack'))
            a.advance('')
            self.assertEqual(a.engine.request.kind, 'explore',
                             f"Unexpected request: {a.engine.request.mode}, "
                             f"guardian={a.engine.request.context.get('guardian')}, "
                             f"ordinary rolls={roll.call_count}")
            roll.assert_not_called()
            self.assertNotIn(elite, floor.elites)
            self.assertTrue(a.engine.player.guardian_defeated)
            self.assertEqual(a.engine.player.boss_keys, keys + 1)
            self.assertGreater(a.engine.player.gold, gold)
            self.assertTrue(any('Retournez voir Borin' in line for line in a.engine.presentation.logs))
            self.assertTrue(a.save())
            saved = load_game(a.save_path)
            self.assertEqual((saved['cur'], saved['pos']), (5, elite))
            self.assertEqual(saved['player'].boss_keys, keys + 1)
            self.assertEqual(saved['floors'][5].boss_treasures, boss_chests)
            self.assertEqual([(q.type, q.progress) for q in saved['player'].quests_active],
                             [('guardian_intro', 1)])

            a.advance(('move', (1, (-dx, -dy))))
            roll.assert_called_once_with(a.engine.player, 5)
            # The graphical client logs the warning and opens the fight itself.
            self.assertTrue(any('mauvais pressentiment' in line
                                for line in a.engine.presentation.logs))
            self.assertEqual(a.engine.request.kind, 'fight')
            self.assertFalse(a.engine.request.context['guardian'])
