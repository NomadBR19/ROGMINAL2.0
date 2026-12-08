"""Render review sheets for the supplied item packs and three TOI variants."""
import os
from pathlib import Path
import random
import sys

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pygame
from rogminal.core import rules
from rogminal.core.biomes import profile
from rogminal.debug import catalogue
from rogminal.graphics.assets import AssetManager, _normalise
from rogminal.graphics.item_art import native_item_art
from rogminal.graphics.world import WorldRenderer


def main():
    pygame.init()
    assets = AssetManager()
    directory = ROOT / 'artifacts'
    directory.mkdir(exist_ok=True)
    items = [item for item in catalogue() if native_item_art(_normalise(item.name))]
    sheet = pygame.Surface((1000, ((len(items)+3)//4)*72))
    sheet.fill((20, 21, 31))
    for index, item in enumerate(items):
        x, y = (index % 4)*250, (index // 4)*72
        sheet.blit(assets.item(item, 5), (x+5, y+12))
        words = item.name.split()
        lines = ['']
        for word in words:
            if assets.font(12).size(lines[-1]+' '+word)[0] > 185:
                lines.append(word)
            else:
                lines[-1] = (lines[-1]+' '+word).strip()
        for line, text in enumerate(lines):
            sheet.blit(assets.font(12).render(text, False, (220, 215, 200)), (x+52, y+15+line*15))
    pygame.image.save(sheet, str(directory / 'new-item-packs.png'))
    maps = pygame.Surface((640, 3*360))
    player = rules.Player('Aperçu')
    for index, depth in enumerate((5, 6, 7)):
        random.seed(420)
        floor = rules.Floor(depth, graphical=True)
        floor.discovered = floor.visible = {(x,y) for y,row in enumerate(floor.grid) for x in range(len(row))}
        surface = pygame.Surface((640, 360))
        renderer = WorldRenderer(assets, tile_size=16)
        center = floor.room_rects[0]
        pos = (center[0]+center[2]//2, center[1]+center[3]//2)
        renderer.draw(surface, floor, pos, player, pygame.Rect(0, 28, 640, 332), 1)
        surface.fill((20, 21, 31), (0, 0, 640, 28))
        surface.blit(assets.font(16).render(profile(floor)['name'], False, (235, 203, 128)), (12, 7))
        maps.blit(surface, (0, index*360))
    pygame.image.save(maps, str(directory / 'new-toi-biomes.png'))
    assert not assets.missing, assets.missing
    print(f'{len(items)} item mappings and three biomes rendered in {directory}')
    pygame.quit()


if __name__ == '__main__':
    main()
