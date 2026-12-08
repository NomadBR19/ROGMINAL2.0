"""Reproducible visual review, with a temporary save/settings directory."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['SDL_AUDIODRIVER']='dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pygame
from PIL import Image
from rogminal.app import App
from rogminal.core import casino, equipment, rules, services, weapon_pack
from rogminal.core.protocol import Request
from rogminal.ui.widgets import RARITY, TEXT, MUTED

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts'


def frame(surface):
    return Image.frombytes('RGB',surface.get_size(),pygame.image.tobytes(surface,'RGB'))


def gif(name,frames):
    frames[0].save(OUT/name,save_all=True,append_images=frames[1:],duration=50,loop=0)


def previews():
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='rogminal-preview-') as data, patch.dict(os.environ,{'ROGMINAL_DATA_DIR':data}):
        app=App(seed=17)
        try:
            app.start(klass='guerrier'); app.transition=0
            player=app.engine.player
            player.gold=250
            app.engine._runner.close()
            app.engine._runner=services.loot_casino(player,20)
            app.engine.request=None; app.engine.done=False
            app.engine.advance(); app.draw(0)
            pygame.image.save(app.canvas,str(OUT/'casino-ten-menu.png'))
            examples=[rules.COMMON_ITEMS[0],rules.RARE_ITEMS[0],rules.EPIC_ITEMS[0]]
            with patch.object(casino,'roll',side_effect=[examples[i] for i in (0,0,1,0,0,2,0,0,1,0)]):
                app.advance('10')
            frames=[]
            for _ in range(100):
                app.elapsed+=.05; app.draw(.05)
                frames.append(frame(app.canvas))
            gif('casino-ten.gif',frames)
            pygame.image.save(app.canvas,str(OUT/'casino-ten.png'))

            player.spell_scrolls=[next(s.sid for s in rules.SPELLS if s.rarity==rarity) for rarity in RARITY if rarity!='Étrange']
            book=Request('open_spellbook',{'player':player})
            app.magic.selected=2
            app.ui.begin(app.canvas)
            app.magic.draw(app.ui,book)
            pygame.image.save(app.canvas,str(OUT/'spellbook-scroll.png'))

            frames=[]
            for index in range(60):
                app.ui.begin(app.canvas); app.ui.elapsed=index*.05
                app.canvas.fill((15,17,27))
                app.ui.text('PARCHEMINS & VOILES DE RARETÉ',24,17,(225,184,101),19)
                for column,rarity in enumerate(tuple(RARITY)[:4]):
                    x=85+column*157
                    app.ui.text(rarity,x-53,53,RARITY[rarity],13)
                    app.ui.animated_scroll(rarity,(x,110),7)
                    for row,template in enumerate((rules.RARE_ITEMS[0],rules.COMMON_ITEMS[1],rules.COMMON_ITEMS[2])):
                        app.ui.animated_item(template._replace(rarity=rarity),(x,186+row*66),5)
                frames.append(frame(app.canvas))
            gif('rarity-scrolls.gif',frames)

            pool={equipment.art_key(item.name):item for item in equipment.graphical_pool()}
            count=len(weapon_pack.ENTRIES)
            surface=pygame.Surface((1200,50+((count+9)//10)*83))
            surface.fill((15,17,27)); app.ui.begin(surface)
            app.ui.text(f'{count} SPRITES — CATALOGUE CORRIGÉ',15,12,(225,184,101),21)
            for index,(number,name,_) in enumerate(weapon_pack.ENTRIES):
                item=pool[equipment.art_key(name)]
                x=(index%10)*120; y=50+(index//10)*83
                surface.blit(app.assets.item(item,5),(x+40,y))
                app.ui.text(f'{number:03} · {item.rarity}',x+3,y+42,RARITY[item.rarity],10,115)
                app.ui.wrap(name,x+3,y+55,114,TEXT,10,max_lines=2)
            pygame.image.save(surface,str(OUT/'weapon-catalogue.png'))

            restored=('Hache de bûcheron','Hache de garde','Hache du volcan','Hache du conquérant',
                      'Hache équilibrée','Bâton de noisetier','Bâton de pèlerin','Faux des ombres')
            surface=pygame.Surface((800,245)); surface.fill((15,17,27)); app.ui.begin(surface)
            app.ui.text('VISUELS RESTAURÉS',16,12,(225,184,101),19)
            for index,name in enumerate(restored):
                x=16+(index%4)*196; y=50+(index//4)*95
                item=pool[equipment.art_key(name)]
                surface.blit(app.assets.item(item,6),(x+65,y))
                app.ui.wrap(name,x,y+55,186,RARITY[item.rarity],12,max_lines=2)
            pygame.image.save(surface,str(OUT/'weapons-restored.png'))

            surface=pygame.Surface((400,170)); surface.fill((15,17,27)); app.ui.begin(surface)
            for name,x,label in (('casino',65,'Casino'),('trainer',265,'Recycleur')):
                surface.blit(app.assets.sprite(name,8),(x,30))
                app.ui.text(label,x-9,117,TEXT,15)
            pygame.image.save(surface,str(OUT/'npc-update.png'))
            old={equipment.art_key(i.name) for i in rules.ALL_ITEMS}|{equipment.art_key(row[0]) for row in equipment.WEAPONS}
            added=[i for i in pool.values() if equipment.art_key(i.name) not in old]
            print(f'{count} sprites du pack actifs ; {len(added)} nouveaux objets ; {count-len(added)} associations existantes.')
            print(f'Aperçus : {OUT}')
        finally:
            app.engine._runner.close()
            pygame.quit()


if __name__=='__main__': previews()
