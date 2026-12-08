"""Render the actual mage screens using isolated temporary saves."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['SDL_AUDIODRIVER']='dummy'
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pygame
from unittest.mock import patch
from rogminal.app import App
from rogminal.core import rules, services, casino
from rogminal.core.mage_content import additions


def main():
    output=Path(__file__).resolve().parents[1]/'artifacts'
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='rogminal-mage-preview-') as directory:
        os.environ['ROGMINAL_DATA_DIR']=directory
        app=App(seed=713)
        def capture(name):
            app.transition=0
            app.draw(1/60)
            pygame.image.save(pygame.transform.scale(app.canvas,(1280,720)),str(output/name))
        def service(runner):
            engine=app.engine
            engine._runner.close(); engine._runner=runner
            engine.request=None; engine.done=False
            engine.presentation.combat=None
            engine.advance()
        try:
            app.start(klass='mage')
            capture('mage-starter.png')
            app.advance('1')
            player=app.engine.player
            service(rules.open_sage_spell_offer(player,15))
            capture('mage-sorcerer.png')
            service(rules.open_treasure_choice(player,20,'boss'))
            capture('mage-boss-rewards.png')
            player.gold=200
            service(services.loot_casino(player,20))
            with patch.object(casino,'roll',return_value=rules._spell_by_id('spark')):
                app.engine.advance('1')
            app.casino.sync(app.engine.request); app.casino.age=4
            capture('mage-casino-scroll.png')
            sheet=pygame.Surface((960,640)); sheet.fill((13,16,27))
            app.ui.begin(sheet,(-1,-1))
            app.ui.text('16 NOUVEAUX ÉQUIPEMENTS MAGIQUES',20,16,(245,210,120),22)
            for index,item in enumerate(additions()):
                x=20+(index%4)*235; y=58+(index//4)*143
                app.ui.panel((x,y,225,132))
                sheet.blit(app.assets.item(item,5),(x+10,y+10))
                app.ui.wrap(item.name,x+56,y+10,164,size=13,max_lines=2)
                app.ui.text(item.rarity+' · '+item.slot,x+10,y+55,size=11)
                from rogminal.ui.management import item_effects
                app.ui.wrap(item_effects(item),x+10,y+76,204,size=11,max_lines=3)
            pygame.image.save(sheet,str(output/'mage-new-equipment.png'))
        finally:
            if app.engine._runner: app.engine._runner.close()
            pygame.quit()
    print('Mage previews saved in artifacts/')


if __name__=='__main__': main()
