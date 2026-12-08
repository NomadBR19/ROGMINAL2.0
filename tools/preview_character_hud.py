"""Preview the real temporary HUD and every redesigned hero tab safely."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['SDL_AUDIODRIVER']='dummy'
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pygame
from rogminal.app import App
from rogminal.core import rules as r
from rogminal.ui.character import EFFECT_ART, PERMANENT_LABELS
from rogminal.ui.status_effects import effect_icon


def main():
    output=Path(__file__).resolve().parents[1]/'artifacts'
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='rogminal-character-hud-') as directory:
        os.environ['ROGMINAL_DATA_DIR']=directory
        app=App(seed=112)
        def capture(name):
            app.transition=0; app.draw(0)
            pygame.image.save(pygame.transform.scale(app.canvas,(1280,720)),output/name)
        try:
            app.start(klass='mage',choose_starter=False)
            state=app.engine.state(); state.update(cur=0,pos=state['floors'][0].start)
            app.start(state); player=app.engine.player
            for item in (r.RARE_ITEMS[0],r.EPIC_ITEMS[1],r.LEGENDARY_ITEMS[0]):
                player.equip(item)
            player.hp=round(player.max_hp*.65); player.level=8; player.xp=24
            player.max_depth_reached=18
            player.passive_specials.update(perm_frag_atk_pct=.12,perm_frag_def_pct=.08,perm_frag_spell_pct=.18,perm_frag_crit_flat=.03)
            player.temp_buffs={'atk':7,'turns':3}
            player.next_combat_buffs={'atk_pct':.12,'def_pct':.15,'spell_pct':.18,'crit_flat':.04,'fights_left':2}
            player.active_explore_spells={'clairvoyance':2,'arcane_skin':3,'warding_mist':1,'focus_sigil':4}
            player.floor_specials={'fov_bonus':2,'spell_defense':3,'spell_crit':.03,'spell_power':.15}
            floor=app.engine.presentation.world['floor']; pos=app.engine.presentation.world['player_pos']
            floor.reveal_monsters=True; floor.darkness=True
            floor.magic_runes={'rune_power':{'cells':{pos},'power':3},'rune_vitality':{'cells':{pos}}}
            player.room_rune_power_bonus=3
            player.altar_history=['Bénédiction : la vitalité augmente de 10 %.',
                                  'Malédiction : vos dégâts physiques diminuent de 5 %.',
                                  'Bénédiction : régénération +2 PV en combat.']*4
            player.blessings_count=8; player.curses_count=4
            capture('hud-temporary-full.png')
            point=app.ui.hud_regions[0].center
            with patch.object(app,'mouse',return_value=point):
                with patch('pygame.time.get_ticks',return_value=10000): app.draw(0)
                with patch('pygame.time.get_ticks',return_value=10250): capture('hud-temporary-hover.png')
            app.advance(('action','c'))
            for tab,name in enumerate(('overview','temporary','altars','magic','permanent')):
                app.management.handle(('@tab',tab))
                capture(f'character-{name}.png')
            app.management.handle(('@tab',1)); app.management.handle(('@detail',2))
            capture('character-temporary-page3.png')
            app.advance('')
            player.active_explore_spells={'clairvoyance':2,'arcane_skin':3}
            player.next_combat_buffs={'atk_pct':.12,'fights_left':2}
            floor.reveal_monsters=False; floor.darkness=False; floor.magic_runes={}
            player.room_rune_power_bonus=0
            capture('hud-temporary.png')
            engine=app.engine
            engine._runner.close(); engine._runner=r.fight(player,0,monster_id='goblin')
            engine.request=None; engine.done=False; engine.advance()
            capture('hud-temporary-combat.png')
            # Inspect every semantic association, including rarer item traits.
            board=pygame.Surface((640,360))
            board.fill((17,20,30)); ui=app.ui; ui.begin(board)
            ui.text('EFFETS · ASSETS NATIFS',14,12,(225,184,101),17)
            for index,(key,icon) in enumerate(EFFECT_ART.items()):
                x=8+(index%4)*160; y=42+(index//4)*38
                ui.surface.blit(effect_icon(app.assets,icon,3),(x+4,y+4))
                label=PERMANENT_LABELS.get(key,{'max_hp':'Vitalité','atk':'Attaque','defense':'Défense','crit':'Chance critique'}.get(key,key))
                ui.wrap(label,x+33,y+3,120,size=10,max_lines=2)
            pygame.image.save(pygame.transform.scale(board,(1280,720)),output/'character-effect-assets.png')
        finally:
            app.engine._runner.close(); pygame.quit()


if __name__=='__main__': main()
