"""Persistent altar offers, progressive chests and single-use room gold."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')

from copy import deepcopy
from collections import Counter
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import Mock, patch

import pygame
from rogminal.core import rules as r, treasures, room_events, save, equipment
from rogminal.core.engine import Engine
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.signs import for_floor


class RewardUpdateTests(unittest.TestCase):
    def setUp(self):
        state=random.getstate()
        self.addCleanup(random.setstate,state)
        random.seed(921)
        self.player=r.Player('Test')
        self.player.streamlined=True

    def test_altar_cancel_and_invalid_input_keep_the_same_offers(self):
        runner=r.open_altar(self.player,5)
        self.addCleanup(runner.close)
        request=next(runner)
        options=deepcopy(request.context['altar_options'])
        state=random.getstate()
        for _ in range(4):
            confirm=runner.send('q')
            self.assertEqual(confirm.site,3007)
            request=runner.send('n')
            self.assertEqual(request.site,2996)
            self.assertEqual(request.context['altar_options'],options)
            request=runner.send('invalid')
            self.assertEqual(request.context['altar_options'],options)
        self.assertEqual(random.getstate(),state)
        runner.send('q')
        self.assertEqual(runner.send('o').mode,'ack')
        with self.assertRaises(StopIteration) as done: runner.send('')
        self.assertTrue(done.exception.value)

    def test_altar_offers_survive_save_and_reentry(self):
        engine=Engine(112); engine.start()
        self.addCleanup(engine._runner.close)
        roll=Mock(side_effect=[{'name':'A'},{'name':'B'}])
        offers=treasures.altar_options(engine.player,4,roll)
        self.assertEqual(roll.call_count,2)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'save.json'
            save.save_game(path,engine.state())
            restored=save.load_game(path)['player']
        never=Mock(side_effect=AssertionError('Altar rerolled'))
        self.assertEqual(treasures.altar_options(restored,4,never),offers)

    def test_chest_progression_rates_and_immutable_pool(self):
        ranks={'Commun':0,'Rare':1,'Épique':2,'Légendaire':3}
        original=deepcopy(equipment.pool(self.player))
        scores={}
        for depth in (1,5,6,10,11,20,30):
            for kind in ('normal','locked','boss'):
                random.seed(112)
                counts=Counter()
                for _ in range(600):
                    choices=treasures.chest_choices(self.player,depth,kind)
                    self.assertEqual(len(choices),4 if kind=='boss' else 3)
                    counts.update(it.rarity for it in choices)
                    if depth<=20 or kind!='boss':
                        self.assertTrue(all(r._item_upgrade_level(it)==0 for it in choices))
                total=counts.total()
                with self.subTest(depth=depth,kind=kind):
                    if depth<=5:
                        if kind=='boss':
                            self.assertLessEqual(counts['Commun']/total,.5)
                        else:
                            self.assertGreater(counts['Commun']/total,.93)
                        self.assertGreater(counts['Rare'],0)
                        self.assertEqual(counts['Épique']+counts['Légendaire'],0)
                    elif depth<=10:
                        if kind=='boss':
                            self.assertLessEqual(counts['Commun']/total,.5)
                        else:
                            self.assertGreater(counts['Commun']/total,.55)
                        self.assertGreater(counts['Épique'],0)
                        self.assertLess(counts['Épique']/total,.025)
                        self.assertEqual(counts['Légendaire'],0)
                    elif depth<=20:
                        self.assertGreater(counts['Rare']/total,.54)
                        self.assertGreater(counts['Épique']/total,.015)
                        self.assertLess(counts['Épique']/total,.15)
                        self.assertLess(counts['Légendaire']/total,.01)
                scores[depth,kind]=sum(ranks[rarity]*n for rarity,n in counts.items())/total
            # Boss keys provide better rewards than ordinary chests.
            self.assertLess(scores[depth,'normal'],scores[depth,'boss'])
        for kind in ('normal','locked','boss'):
            for early,late in zip((1,5,6,10,11,20),(5,6,10,11,20,30)):
                if kind=='boss' and early==1:
                    self.assertLessEqual(scores[early,kind],scores[late,kind])
                else:
                    self.assertLess(scores[early,kind],scores[late,kind])
        self.assertEqual(equipment.pool(self.player),original)

    def test_chest_depth_gates_and_infinite_dungeon_weights(self):
        for kind in ('normal','locked','boss'):
            previous=(0,0,0)
            for depth in range(101):
                weights=treasures.chest_rarity_weights(depth,kind)
                self.assertTrue(all(w>=0 for w in weights))
                self.assertGreater(sum(weights),0)
                if depth<=5: self.assertEqual(weights[2:],(0,0))
                if depth<=10: self.assertEqual(weights[3],0)
                chances=tuple(sum(weights[i:])/sum(weights) for i in (1,2,3))
                self.assertTrue(all(a<=b+1e-12 for a,b in zip(previous,chances)))
                previous=chances
            self.assertEqual(treasures.chest_rarity_weights(-1,kind),
                             treasures.chest_rarity_weights(1,kind))
            self.assertEqual(treasures.chest_rarity_weights(10000,kind),weights)
            self.assertEqual(len(treasures.chest_choices(self.player,10000,kind)),
                             4 if kind=='boss' else 3)

    def test_boss_reinforcement_starts_at_21_and_respects_common_cap(self):
        draw=treasures.random.choices
        for rarity in ('Commun','Rare','Épique','Légendaire'):
            with patch.object(treasures.random,'choices',side_effect=lambda population,**kw:
                              [rarity] if population==treasures.CHEST_RARITIES else draw(population,**kw)):
                for depth in (20,21):
                    choices=treasures.chest_choices(self.player,depth,'boss')
                    self.assertTrue(all(r._item_upgrade_level(it)==int(depth==21 and it.rarity!='Commun')
                                        for it in choices))

    def test_ordinary_and_locked_chests_can_still_offer_only_common(self):
        draw=treasures.random.choices
        for kind in ('normal','locked'):
            with patch.object(treasures.random,'choices',side_effect=lambda population,**kw:
                              ['Commun'] if population==treasures.CHEST_RARITIES else draw(population,**kw)):
                runner=r.open_treasure_choice(self.player,1,chest_type=kind)
                self.addCleanup(runner.close)
                request=next(runner)
                choices=request.context['choices']
                self.assertTrue(all(it.rarity=='Commun' for it in choices))
                # Invalid input must not reroll the chest.
                self.assertEqual(runner.send('invalid').context['choices'],choices)
                with self.assertRaises(StopIteration): runner.send('1')
                self.assertIs(self.player.inventory[-1],choices[0])

    def test_every_boss_chest_guarantees_two_rare_or_better_choices(self):
        for depth in (0,1,5,6,9,10,11,20,21,50,10000):
            random.seed(905)
            slots=Counter()
            for _ in range(400):
                choices=treasures.chest_choices(self.player,depth,'boss')
                self.assertEqual(len(choices),4)
                self.assertGreaterEqual(sum(it.rarity in ('Rare','Épique','Légendaire') for it in choices),2)
                if depth<=5:
                    self.assertTrue(all(it.rarity in ('Commun','Rare') for it in choices))
                if depth<=10:
                    self.assertFalse(any(it.rarity=='Légendaire' for it in choices))
                slots.update(i for i,it in enumerate(choices) if it.rarity!='Commun')
            self.assertTrue(all(slots[i]>100 for i in range(4)))

    def test_boss_guarantee_repairs_bad_rolls_and_preserves_better_loot(self):
        for natural in (['Commun']*4, ['Rare','Commun','Commun','Commun'],
                        ['Épique','Commun','Commun','Commun'],
                        ['Légendaire','Épique','Rare','Commun']):
            with patch.object(treasures.random,'choices',side_effect=[[rarity] for rarity in natural]):
                result=treasures.boss_rarities(20)
            self.assertGreaterEqual(sum(rarity!='Commun' for rarity in result),2)
            for before,after in zip(natural,result):
                if before!='Commun': self.assertEqual(before,after)
                else: self.assertIn(after,('Commun','Rare'))
            if all(rarity=='Commun' for rarity in natural):
                self.assertEqual(Counter(result),{'Commun':2,'Rare':2})

    def test_two_rare_offers_still_award_only_one_selected_item(self):
        # Even four common rolls must produce two rare choices in the real service.
        draw=treasures.random.choices
        with patch.object(treasures.random,'choices',side_effect=lambda population,**kw:
                          ['Commun'] if population==treasures.CHEST_RARITIES else draw(population,**kw)):
            runner=r.open_treasure_choice(self.player,5,chest_type='boss')
            self.addCleanup(runner.close)
            request=next(runner)
        choices=request.context['choices']
        self.assertEqual(sum(it.rarity=='Rare' for it in choices),2)
        self.assertEqual(runner.send('invalid').context['choices'],choices)
        picked=next(i for i,it in enumerate(choices) if it.rarity=='Rare')
        before=len(self.player.inventory)
        with self.assertRaises(StopIteration): runner.send(str(picked+1))
        self.assertEqual(len(self.player.inventory),before+1)
        self.assertIs(self.player.inventory[-1],choices[picked])

    def test_key_rooms_have_one_to_three_piles_and_keep_boss_chest_identity(self):
        kinds=set()
        for seed in range(35):
            random.seed(seed)
            floor=r.Floor(5+seed%10,graphical=True)
            for room in floor.locked_rooms:
                kinds.add(room['kind'])
                x,y,w,h=room['rect']
                events=[e for (xx,yy),e in floor.room_events.items() if x<=xx<x+w and y<=yy<y+h]
                self.assertIn(len(events),(1,2,3))
                self.assertTrue(all(e['kind']=='purse' and e['gold']>0 and e['pile'] in ('small','medium','large') for e in events))
                self.assertEqual(floor.treasure_types[room['chest']],'locked' if room['kind']=='normal' else 'boss')
                self.assertEqual(floor.locked_doors[room['door']],room['kind'])
            before=deepcopy(floor.room_events); state=random.getstate()
            treasures.prepare_floor(floor)
            self.assertEqual(floor.room_events,before)
            self.assertEqual(random.getstate(),state)
        self.assertEqual(kinds,{'normal','boss'})

    def test_gold_increases_with_depth_and_room_value(self):
        for depth in (0,10):
            values=[]
            for kind in (None,'normal','boss'):
                rng=random.Random(413)
                values.append(sum(treasures.gold_event(depth,rng,kind)['gold'] for _ in range(200)))
            self.assertLess(values[0],values[1]); self.assertLess(values[1],values[2])
            if depth==0: early=values
            else: self.assertTrue(all(a<b for a,b in zip(early,values)))

    def test_saved_spent_piles_never_refill_and_old_closed_rooms_migrate(self):
        engine=Engine(18); engine.start()
        self.addCleanup(engine._runner.close)
        floor=r.Floor(6,graphical=True)
        self.assertTrue(floor.locked_rooms)
        old_rooms=deepcopy(floor.locked_rooms)
        for room in old_rooms:
            x,y,w,h=room['rect']
            floor.room_events={pos:e for pos,e in floor.room_events.items() if not (x<=pos[0]<x+w and y<=pos[1]<y+h)}
            if room['kind']=='normal': floor.treasure_types[room['chest']]='normal'
        del floor.locked_rooms; del floor.key_gold_prepared
        treasures.prepare_floor(floor)
        self.assertEqual(len(floor.locked_rooms),len(old_rooms))
        x,y,w,h=floor.locked_rooms[0]['rect']
        pos=next(pos for pos,e in floor.room_events.items() if x<=pos[0]<x+w and y<=pos[1]<y+h)
        amount=floor.room_events[pos]['gold']
        before=engine.player.gold
        room_events.step(floor,pos,engine.player)
        self.assertEqual(engine.player.gold,before+amount)
        state=engine.state(); state['floors']={6:floor}
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'save.json'; save.save_game(path,state)
            restored=save.load_game(path)
        saved=restored['floors'][6]
        treasures.prepare_floor(saved)
        self.assertFalse(room_events.step(saved,pos,restored['player']))
        self.assertEqual(restored['player'].gold,before+amount)
        self.assertEqual(saved.room_events,floor.room_events)

    def test_exit_sign_is_reserved_from_loot_and_lava(self):
        for seed in range(40):
            random.seed(seed)
            floor=r.Floor(seed,graphical=True)
            sign,=for_floor(floor)
            x,y=sign['pos']; dx,dy=sign['direction']
            self.assertEqual((x+dx,y+dy),floor.down)
            self.assertEqual(abs(dx)+abs(dy),1)
            self.assertNotIn((x,y),floor.room_events)
            for attr in room_events.OCCUPANTS:
                self.assertNotIn((x,y),getattr(floor,attr,()))
            self.assertNotIn((x,y),getattr(floor,'lava_cells',set()))

    def test_gold_sprites_use_exact_reference_cells(self):
        pygame.init(); self.addCleanup(pygame.quit)
        assets=AssetManager()
        atlas=assets._atlas('warrior')
        images=[]
        for column,size in enumerate(('small','medium','large'),1):
            expected=atlas.subsurface((column*16,20,16,16))
            sprite=assets.sprite('gold_'+size,2)
            data=pygame.image.tobytes(sprite,'RGBA')
            self.assertEqual(data,pygame.image.tobytes(expected,'RGBA'))
            images.append(data)
        self.assertEqual(len(set(images)),3)


if __name__=='__main__': unittest.main()
