"""Inspect native wall tiles and reproduce narrow wall junctions safely."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pygame
from rogminal.graphics.assets import AssetManager
from rogminal.graphics.world import WorldRenderer


def legacy_wall_kind(grid, x, y):
    """Previous one-sprite selector, retained only for the before/after board."""
    mask = WorldRenderer._wall_mask(grid, x, y)
    left, right, up, down = (bool(mask & (1 << bit)) for bit in range(4))
    if left and right and up and down:
        return 'wall_pillar'
    if down:
        return 'wall_inner_dr' if right and not left else 'wall_inner_dl' if left and not right else 'wall_top'
    if up:
        return 'wall_inner_ur' if right and not left else 'wall_inner_ul' if left and not right else 'wall_bottom'
    if right:
        return 'wall_left'
    if left:
        return 'wall_right'
    for bit, name in ((7, 'wall_tl'), (6, 'wall_tr'), (5, 'wall_bl'), (4, 'wall_br')):
        if mask & (1 << bit):
            return name
    return None


def main():
    pygame.init()
    assets = AssetManager()
    names = ('wall_top', 'wall_bottom', 'wall_left', 'wall_right',
             'wall_tl', 'wall_tr', 'wall_bl', 'wall_br',
             'wall_inner_ul', 'wall_inner_dl', 'wall_inner_dr', 'wall_inner_ur',
             'wall_pillar')
    board = pygame.Surface((640, 380))
    board.fill((12, 14, 23))
    font = pygame.font.SysFont('consolas', 13)
    for index, name in enumerate(names):
        x, y = (index % 4) * 160, (index // 4) * 94
        board.blit(assets.tile(name, 0, 8), (x + 46, y + 22))
        board.blit(font.render(name, False, (225, 222, 210)), (x + 2, y + 2))
    output = Path(__file__).resolve().parents[1] / 'artifacts'
    output.mkdir(exist_ok=True)
    pygame.image.save(board, output / 'wall-native-connections.png')
    layouts = (
        ('Shared wall / T junction', (
            '###########', '#....#....#', '#....#....#',
            '#....#....#', '##.####.###', '#.........#', '###########')),
        ('Staggered rooms / elbow', (
            '###########', '#....######', '#....#....#',
            '#....#....#', '###.##....#', '###.......#', '###########')),
        ('Diagonal contacts / cross', (
            '###########', '#....#....#', '#....#....#',
            '###########', '#....#....#', '#....#....#', '###########')),
    )
    comparison = pygame.Surface((1080, 760))
    comparison.fill((12, 14, 23))
    comparison.blit(font.render('BEFORE', False, (225, 222, 210)), (20, 8))
    comparison.blit(font.render('AFTER', False, (225, 222, 210)), (550, 8))
    for index, (label, rows) in enumerate(layouts):
        y = 30 + index * 242
        comparison.blit(font.render(label, False, (225, 184, 101)), (20, y))
        grid = [list(row) for row in rows]
        for column, connected in enumerate((False, True)):
            terrain = pygame.Surface((len(rows[0]) * 8, len(rows) * 8))
            terrain.fill((7, 8, 15))
            for yy, row in enumerate(grid):
                for xx, cell in enumerate(row):
                    if cell != '#':
                        tile = assets.tile('floor')
                    else:
                        kind = legacy_wall_kind(grid, xx, yy)
                        if kind is None:
                            continue
                        tile = (assets.connected_wall(WorldRenderer._wall_mask(grid, xx, yy))
                                if connected else assets.tile('wall_top' if kind == 'wall_bottom' else kind))
                    terrain.blit(tile, (xx * 8, yy * 8))
            comparison.blit(pygame.transform.scale(terrain, (440, 224)), (20 + column * 530, y + 18))
    pygame.image.save(comparison, output / 'wall-connections-before-after.png')
    pygame.quit()


if __name__ == '__main__':
    main()
