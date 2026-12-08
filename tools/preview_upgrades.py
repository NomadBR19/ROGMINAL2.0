"""Capture real reinforcement results without touching user saves."""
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
from rogminal.core import rules, services


def main():
    output=Path(__file__).resolve().parents[1]/'artifacts'
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='rogminal-upgrades-') as directory:
        os.environ['ROGMINAL_DATA_DIR']=directory
        app=App(seed=112)
        try:
            app.start(klass='guerrier',choose_starter=False)
            app.transition=0
            item=rules.upgrade_item(rules.upgrade_item(rules.LEGENDARY_ITEMS[0]))
            for status,roll in (('upgraded',1),('broke',0),('guarded',0)):
                player=app.engine.player
                player.equip(item._replace(special={**(item.special or {}),'cursed':True}) if status=='guarded' else item)
                player.gold=1000
                player.consumables=[{'item':rules.GEM_FRAGMENT_POOL[0],'qty':1}]
                engine=app.engine
                engine._runner.close(); engine._runner=services.enchant_equipment(player)
                engine.request=None; engine.done=False; engine.advance()
                app.draw(0)
                app.advance('1'); app.draw(0)
                if status=='upgraded':
                    pygame.image.save(pygame.transform.scale(app.canvas,(1280,720)),output/'upgrade-confirm.png')
                with patch.object(rules.random,'random',return_value=roll):
                    app.advance('o')
                    if status=='guarded': app.advance('o')
                app.draw(0)
                started=app.elapsed
                for age in (0,.5,.75,1.3):
                    app.elapsed=started+age/app.settings['animation_speed']
                    app.transition=0; app.draw(0)
                    pygame.image.save(pygame.transform.scale(app.canvas,(1280,720)),output/f'upgrade-{status}-{age:g}.png')
        finally:
            app.engine._runner.close(); pygame.quit()


if __name__=='__main__': main()
