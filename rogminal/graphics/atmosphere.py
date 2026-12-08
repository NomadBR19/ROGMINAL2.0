"""World-space pixel ambience, independent of turns, saves and gameplay RNG."""
from dataclasses import dataclass
import math
import random

import pygame

from ..core.biomes import profile


SWAYING = frozenset(('tree', 'grass', 'shrub', 'reeds', 'crystal', 'crystal_small'))


@dataclass
class Mote:
    pos: pygame.Vector2
    velocity: pygame.Vector2
    color: tuple
    life: float
    kind: str = 'dust'
    age: float = 0


class Atmosphere:
    MAX_PARTICLES = 160

    def __init__(self):
        self.floor = None
        self.clock = 0.0
        self.particles = []
        self.materials = {}
        self.emitters = []
        self.swaying = []
        self._sprites = {}
        self._layer = None
        self._rng = random.Random(1741)
        self._last_pos = None
        self._emission = 0.0
        self.biome = 'stone'

    @staticmethod
    def phase(x, y):
        return ((x*73856093) ^ (y*19349663)) & 0xffff

    def prepare(self, floor, decorations):
        if self.floor is not floor:
            self.particles.clear()
            self._last_pos = None
            self.clock = self._emission = 0
        self.floor = floor
        self.biome = 'village' if getattr(floor, 'is_village', False) else profile(floor)['id']
        self.materials = {}
        self.emitters = []
        self.swaying = []
        for kind, x, y in decorations:
            if kind in SWAYING:
                self.swaying.append((kind, x, y))
            if kind in ('water', 'lava', 'ice', 'river', 'lava_stream', 'torch'):
                size = 3 if kind in ('water', 'lava', 'ice') else 1
                for yy in range(y, y+size):
                    for xx in range(x, x+size):
                        self.materials[xx, yy] = kind
                        if kind != 'ice':
                            self.emitters.append((kind, xx, yy))
            elif kind in ('grass', 'shrub', 'reeds'):
                self.materials[x, y] = 'grass'

    def material_at(self, pos):
        return self.materials.get(tuple(pos), 'snow' if self.biome in ('snow', 'ivory') else 'dust')

    def _spawn(self, pos, kind):
        rng = self._rng
        color = {'dust': (191, 162, 115), 'snow': (218, 237, 244),
                 'ice': (160, 222, 243), 'water': (109, 202, 232),
                 'grass': (152, 190, 85), 'ember': (255, 164, 63)}[kind]
        velocity = pygame.Vector2(rng.uniform(-.7, .7), rng.uniform(-1.5, -.4))
        self.particles.append(Mote(pygame.Vector2(pos), velocity, color,
                                   rng.uniform(.35, .7) if kind != 'ember' else rng.uniform(.6, 1.4), kind))
        del self.particles[:-self.MAX_PARTICLES]

    def update(self, dt, pos, visible, bounds, intensity=1):
        dt = max(0, min(.2, dt))
        pos = tuple(pos)
        if intensity <= 0:
            self.particles.clear()
            self._last_pos = pos
            self._emission = 0
            return
        self.clock += dt
        for p in self.particles:
            p.age += dt
            p.pos += p.velocity*dt
            p.velocity.y += (-.4 if p.kind == 'ember' else 4)*dt
        self.particles[:] = [p for p in self.particles if p.age < p.life]
        # Only actual adjacent steps emit: no trail on teleport, load or camera pan.
        if self._last_pos is not None and sum(abs(a-b) for a, b in zip(pos, self._last_pos)) == 1:
            material = self.material_at(pos)
            kind = {'river': 'water', 'lava': 'ember', 'lava_stream': 'ember', 'torch': 'dust'}.get(material, material)
            for _ in range(6 if intensity >= .75 else 3):
                self._spawn((pos[0]+.5, pos[1]+.85), kind)
        self._last_pos = pos
        self._emission += dt
        if self._emission >= .12:
            self._emission %= .12
            sources = [(kind, x, y) for kind, x, y in self.emitters
                       if kind in ('lava', 'lava_stream', 'torch') and (x, y) in visible
                       and bounds.collidepoint(x, y)]
            # Sample only a bounded number, even on large lava fields.
            for kind, x, y in self._rng.sample(sources, min(len(sources), 5 if intensity >= .75 else 2)):
                self._spawn((x+self._rng.uniform(.2, .8), y+.5), 'ember')

    def draw_decor(self, surface, assets, origin, tile_size, visible, discovered, variant, intensity):
        """Move existing native sprites; their ground tiles remain cached."""
        ts = tile_size
        for kind, x, y in self.swaying:
            if (x, y) not in discovered:
                continue
            rect = pygame.Rect(origin[0]+x*ts-ts, origin[1]+(y-2)*ts, ts*3, ts*3)
            if not surface.get_clip().colliderect(rect):
                continue
            phase = self.phase(x, y)/1000
            sway = round(math.sin(self.clock*2+phase)) if intensity > 0 and (x, y) in visible else 0
            key = (kind, ts, variant, sway)
            if key not in self._sprites:
                source = assets.decoration(kind, ts//8, variant=variant)
                sprite = pygame.Surface((source.get_width()+ts//4, source.get_height()), pygame.SRCALPHA)
                # Two bands bend the crown while keeping the base rooted.
                half = source.get_height()//2
                sprite.blit(source, (ts//8+sway*ts//8, 0), (0, 0, source.get_width(), half))
                sprite.blit(source, (ts//8, half), (0, half, source.get_width(), source.get_height()-half))
                self._sprites[key] = sprite
                if len(self._sprites) > 192:
                    self._sprites = {key: sprite}
            image = self._sprites[key]
            # Room decorations are top-aligned; trees are rooted at the cell foot.
            py = (y+1)*ts-image.get_height() if kind == 'tree' else y*ts
            surface.blit(image, (origin[0]+x*ts-ts//8, origin[1]+py))

    def draw(self, surface, viewport, origin, ts, visible, intensity=1):
        if intensity <= 0:
            return
        if self._layer is None or self._layer.get_size() != viewport.size:
            self._layer = pygame.Surface(viewport.size, pygame.SRCALPHA)
        layer = self._layer
        layer.fill((0, 0, 0, 0))
        ox, oy = origin[0]-viewport.x, origin[1]-viewport.y
        clock = self.clock
        left, top = math.floor(-ox/ts), math.floor(-oy/ts)
        right, bottom = math.ceil((viewport.width-ox)/ts), math.ceil((viewport.height-oy)/ts)

        # Broad, restrained light shafts. Fog is applied by the renderer afterward.
        if self.biome in ('village', 'emerald', 'ivory', 'ruins'):
            for x in range(left//13*13, right+1, 13):
                drift = math.sin(clock*.18+x)*ts*.4
                px = round(ox+x*ts+drift)
                alpha = round((9+3*math.sin(clock*.5+x))*intensity)
                pygame.draw.polygon(layer, (255, 229, 160, alpha),
                                    ((px, 0), (px+ts, 0), (px+ts*7, viewport.height), (px+ts*3, viewport.height)))

        # Water glints, concentric ripples and pulsating firelight stay at sources.
        for kind, x, y in self.emitters:
            if (x, y) not in visible or not left-2 <= x <= right+2 or not top-2 <= y <= bottom+2:
                continue
            phase = self.phase(x, y)
            cx, cy = round(ox+(x+.5)*ts), round(oy+(y+.5)*ts)
            wave = (clock*.7+phase/1000)%1
            if kind in ('lava', 'lava_stream', 'torch'):
                radius = round(ts*(.8+.15*math.sin(clock*5+phase)))
                pygame.draw.circle(layer, (255, 110, 35, round(18*intensity)), (cx, cy), radius)
                if kind != 'torch':
                    pygame.draw.line(layer, (255, 189, 70, round(110*(1-wave)*intensity)),
                                     (cx, cy), (cx+max(1, round(wave*ts*.4)), cy), max(1, ts//16))
            elif phase%3 == 0:
                radius = max(1, round(wave*ts*.5))
                pygame.draw.ellipse(layer, (134, 221, 240, round(110*(1-wave)*intensity)),
                                    (cx-radius, cy-radius//2, radius*2+1, radius+1), 1)

        # Analytical weather in world coordinates: panning/zooming cannot drag it.
        snow = self.biome in ('snow', 'ivory')
        rain = self.biome == 'overgrown'
        leaves = self.biome in ('village', 'emerald')
        spacing = 3 if snow or rain else 4
        budget = 260 if intensity >= .75 else 110
        drawn = 0
        for gy in range(top//spacing-1, bottom//spacing+1):
            for gx in range(left//spacing-1, right//spacing+1):
                seed = self.phase(gx, gy)
                if (intensity < .75 and seed%2) or drawn >= budget:
                    continue
                speed = 8 if rain else .7 if snow else .18
                wx = gx*spacing+(seed%997)/997*spacing+math.sin(clock*.7+seed)*(.05 if rain else .35)
                wy = gy*spacing+((seed%613)/613*spacing+clock*speed)%spacing
                if (math.floor(wx), math.floor(wy)) not in visible:
                    continue
                px, py = round(ox+wx*ts), round(oy+wy*ts)
                if not -ts <= px < viewport.width+ts or not -ts <= py < viewport.height+ts:
                    continue
                drawn += 1
                if rain:
                    pygame.draw.line(layer, (135, 191, 216, 115), (px, py), (px-2, py+max(3, ts//2)))
                    if (clock*2+seed/1000)%1 < .12:
                        pygame.draw.line(layer, (157, 209, 225, 100), (px-2, py+ts//2), (px+2, py+ts//2))
                elif snow:
                    size = max(1, ts//10) if seed%3 else max(1, ts//8)
                    pygame.draw.rect(layer, (221, 238, 249, 145+seed%80), (px, py, size, size))
                elif leaves and seed%3 == 0:
                    # Tumbling tiny leaf tiles, changing orientation in the breeze.
                    width, height = (3, 1) if math.sin(clock*3+seed) > 0 else (1, 3)
                    pygame.draw.rect(layer, (179, 193, 94, 155), (px, py, width, height))
                else:
                    color = (255, 172, 81) if self.biome == 'lava' else (211, 202, 163)
                    pygame.draw.rect(layer, (*color, round(80+50*math.sin(clock+seed))), (px, py, 1, 1))

        for p in self.particles:
            if (math.floor(p.pos.x), math.floor(p.pos.y)) not in visible:
                continue
            alpha = round(220*(1-p.age/p.life))
            px, py = round(ox+p.pos.x*ts), round(oy+p.pos.y*ts)
            size = max(1, ts//10)
            if p.kind == 'water':
                pygame.draw.line(layer, (*p.color, alpha), (px, py), (px, py+size+1))
            else:
                pygame.draw.rect(layer, (*p.color, alpha), (px, py, size, size))
        surface.blit(layer, viewport.topleft)
