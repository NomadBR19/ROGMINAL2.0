"""Render a reproducible weather contact sheet and optional animated preview."""
import argparse
import os
from pathlib import Path
import random
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

import pygame
from rogminal.core import rules
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.world import WorldRenderer


def preview(output, animated=False):
    pygame.init()
    rng_state = random.getstate()
    try:
        assets = AssetManager()
        player = SimpleNamespace(klass='Guerrier')
        scenes = []
        for biome, label, depth in (('snow', 'NEIGE / CRISTAUX', 1),
                                    ('overgrown', 'PLUIE / EAU / FEUILLAGES', 2),
                                    ('lava', 'LAVE / BRAISES', 3),
                                    ('emerald', 'RAYONS / POLLEN / FEUILLES', 7)):
            random.seed(42)
            floor = rules.Floor(depth, graphical=True)
            floor.biome = biome
            floor.visible = floor.discovered = {(x, y) for y, row in enumerate(floor.grid) for x in range(len(row))}
            world = WorldRenderer(assets)
            world._build_terrain(floor)
            wanted = {'snow': 'ice', 'overgrown': 'water', 'lava': 'lava', 'emerald': 'water'}[biome]
            decoration = next(((x+1, y+1) for kind, x, y in world.decorations if kind == wanted), floor.start)
            scenes.append((world, floor, decoration, label))
        canvas = pygame.Surface((960, 540))
        frames = []
        for frame in range(80):
            for index, (world, floor, pos, label) in enumerate(scenes):
                x, y = index%2*480, index//2*270
                world.draw(canvas, floor, pos, player, pygame.Rect(x, y+24, 480, 246), 1/20)
                canvas.fill((13, 16, 27), (x, y, 480, 24))
                canvas.blit(assets.font(14).render(label, False, (235, 218, 160)), (x+12, y+5))
            if animated:
                from PIL import Image
                frames.append(Image.frombytes('RGB', canvas.get_size(), pygame.image.tobytes(canvas, 'RGB')))
        output.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(canvas, str(output.with_suffix('.png')))
        if frames:
            frames[0].save(output.with_suffix('.gif'), save_all=True, append_images=frames[1:], duration=50, loop=0)
    finally:
        random.setstate(rng_state)
        pygame.quit()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('artifacts/ambience-preview.png'))
    parser.add_argument('--gif', action='store_true', help='Requires optional Pillow; runtime game uses pygame only.')
    args = parser.parse_args()
    preview(args.output, args.gif)
