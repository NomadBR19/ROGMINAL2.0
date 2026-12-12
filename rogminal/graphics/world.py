"""Pixel-aligned dungeon view; all gameplay and visibility remain in the core."""
from __future__ import annotations

import math
from collections import deque
import pygame
from .assets import AssetManager
from .atmosphere import Atmosphere, SWAYING


class WorldRenderer:
    def __init__(self, assets=None, tile_size=16):
        self.assets = assets or AssetManager()
        tile_size=max(8.0,min(32.0,float(tile_size)))
        self.tile_size = max(8, int(tile_size) // 8 * 8)
        self.zoom = self.zoom_target = float(tile_size)
        self.animation_speed = 1.0
        self.ambience_intensity = 1.0
        self.reset()
        self._dim = pygame.Surface((self.tile_size, self.tile_size), pygame.SRCALPHA)
        self._dim.fill((3, 5, 14, 192))

    def set_tile_size(self, size):
        """Nearest-neighbour zoom levels: overview, normal, close."""
        size = min((8, 16, 24), key=lambda candidate: abs(candidate - int(size)))
        if size != self.tile_size:
            self.tile_size = size
            self.zoom = self.zoom_target = float(size)
            self.reset()
            self._dim = pygame.Surface((size, size), pygame.SRCALPHA)
            self._dim.fill((3, 5, 14, 192))

    def set_zoom(self, size, smooth=True, anchor=None):
        """Continuous on-screen pixels per cell; source pixels remain nearest-neighbour."""
        self.zoom_target = max(8.0, min(32.0, float(size)))
        if anchor is not None and self._screen_viewport is not None:
            view = self._screen_viewport
            factor = self.zoom / self.tile_size
            world = (pygame.Vector2(anchor) - self.origin) / factor
            relative = ((anchor[0] - view.x) / max(1, view.width),
                        (anchor[1] - view.y) / max(1, view.height))
            self._zoom_anchor = (world, relative)
        if not smooth:
            self.zoom = self.zoom_target

    def zoom_by(self, delta, anchor=None):
        self.set_zoom(self.zoom_target * (1.12 ** float(delta)), anchor=anchor)

    def begin_pan(self, point):
        self._panning = self._free_camera = True
        self._pan_point = pygame.Vector2(point)
        self._zoom_anchor = None

    def pan_to(self, point):
        if not self._panning:
            return
        point = pygame.Vector2(point)
        self.camera -= (point - self._pan_point) / (self.zoom / self.tile_size)
        self._pan_point = point

    def end_pan(self):
        self._panning = False

    def resume_follow(self):
        self._free_camera = self._panning = False
        self._zoom_anchor = None

    def reset(self):
        self._floor = None
        self._map_signature = None
        self._terrain_visual_signature = None
        self._sign_signature = None
        self.signs = []
        self._raw_map_signature = None
        self._doors_signature = None
        self._terrain = None
        self.camera = pygame.Vector2()
        self._visual = None
        self._origin = None
        self._target = None
        self._elapsed = 0.12
        self._shake = 0.0
        self._clock = 0.0
        self.atmosphere = Atmosphere()
        self._hit_regions = []
        self._npc_motion = {}
        self.decorations = []
        self.origin = (0, 0)
        self._decor_cells = set()
        self._blood_birth = {}
        self._backdrop = None
        self._themes = {}
        self._actor_cache = {}
        self.hover_point = None
        self._panning = self._free_camera = False
        self._pan_point = None
        self._screen_viewport = None
        self._cell_origin = None
        self._cell_size = None
        self._zoom_anchor = None
        self._zoom_surface = None
        self._scaled_surface = None
        self._village_cells = None
        self._fog_signature = None
        self._fog_surface = None
        self._vision_aura_cache = {}
        self._door_positions = set()
        self._topology = None
        self._follower_visual = None
        self._follower_target = None
        self._horde_floor = None
        self._horde_trail = []

    def _horde_positions(self, floor, pos, count, progress):
        """Follow previous grid steps, including corners, without cutting walls."""
        pos=tuple(pos)
        trail=self._horde_trail
        if self._horde_floor is not floor or not trail or abs(pos[0]-trail[0][0])+abs(pos[1]-trail[0][1])>1:
            self._horde_floor=floor
            trail=[pos]
        elif pos!=trail[0]:
            trail.insert(0,pos)
        while len(trail)<count+2:
            x,y=trail[-1]
            dx,dy=(x-trail[-2][0],y-trail[-2][1]) if len(trail)>1 else (-1,0)
            candidates=[(x+dx,y+dy),(x-1,y),(x,y+1),(x+1,y),(x,y-1)]
            following=next((p for p in candidates if p not in trail and 0<=p[1]<len(floor.grid) and 0<=p[0]<len(floor.grid[0]) and floor.grid[p[1]][p[0]]!='#'),trail[-1])
            trail.append(following)
        self._horde_trail=trail[:count+2]
        return [pygame.Vector2(trail[i+2]).lerp(trail[i+1],progress) for i in range(count)]

    def _room_themes(self, floor, base):
        """Prefer layout room metadata; detect broad interiors on legacy floors."""
        grid = self._topology if self._topology is not None else floor.grid
        height, width = len(grid), len(grid[0])
        if not getattr(floor,'is_village',False):
            self._themes={(x,y):base for y in range(height) for x in range(width)}
            return
        opened = {(x, y) for y, row in enumerate(grid) for x, cell in enumerate(row) if cell != "#"}
        regions = []
        for rect in getattr(floor, 'room_rects', ()):
            x, y, w, h = rect
            regions.append([(xx, yy) for yy in range(y, y + h) for xx in range(x, x + w)
                            if (xx, yy) in opened])
        cores = set() if regions else {p for p in opened if all((p[0] + dx, p[1] + dy) in opened
                                                               for dy in (-1, 0, 1) for dx in (-1, 0, 1))}
        while cores:
            root = min(cores, key=lambda p: (p[1], p[0]))
            stack, group = [root], []
            cores.remove(root)
            while stack:
                p = stack.pop()
                group.append(p)
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    other = (p[0] + dx, p[1] + dy)
                    if other in cores:
                        cores.remove(other)
                        stack.append(other)
            regions.append(group)
        if not regions:
            self._themes = {p: base for p in opened}
            return
        # Expand region ownership through floor cells; thin connecting corridors do
        # not merge the room cores, so each room keeps one coherent native palette.
        queue = deque()
        themes = {}
        owners = {}
        explicit = getattr(floor, 'room_themes', {})
        for index, region in enumerate(regions):
            try:
                theme = explicit[index]
                theme = {'stone': 0, 'crypt': 1, 'moss': 2}.get(theme, theme)
                theme = int(theme) % 3
            except (KeyError, IndexError, TypeError, ValueError):
                theme = (base + index) % 3
            for p in region:
                themes[p] = theme
                owners[p] = index
                queue.append(p)
        while queue:
            x, y = queue.popleft()
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                other = (x + dx, y + dy)
                if other in opened and other not in themes:
                    themes[other] = themes[(x, y)]
                    owners[other] = owners[(x, y)]
                    queue.append(other)
        for p in opened:
            themes.setdefault(p, base)
        # A wall takes the palette of its adjacent room, including outside corners.
        for y in range(height):
            for x in range(width):
                if (x, y) in themes:
                    continue
                neighbors = [(x + dx, y + dy) for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0),
                                                                       (1, 1), (-1, 1), (1, -1), (-1, -1))]
                adjacent = [p for p in neighbors if p in owners]
                # Village buildings border a very large outdoor room. Let the
                # enclosed, smaller room own all four walls of its building.
                selected = min(adjacent, key=lambda p: len(regions[owners[p]])) if adjacent else None
                themes[(x, y)] = themes[selected] if selected is not None else base
        self._themes = themes

    @staticmethod
    def _wall_mask(grid, x, y):
        """Floor exposure in L/R/U/D/UL/UR/DL/DR order, including diagonals."""
        height, width = len(grid), len(grid[0])
        return sum(1 << bit for bit, (dx, dy) in enumerate(
            ((-1, 0), (1, 0), (0, -1), (0, 1),
             (-1, -1), (1, -1), (-1, 1), (1, 1)))
            if 0 <= x + dx < width and 0 <= y + dy < height
            and grid[y + dy][x + dx] != '#')

    @staticmethod
    def _hash(x, y, depth):
        return ((x * 73856093) ^ (y * 19349663) ^ ((depth + 4) * 83492791)) & 0xffffffff

    def _decorate(self, floor, theme):
        """Dress passable room floors without changing movement, encounters or RNG."""
        grid = self._topology if self._topology is not None else floor.grid
        h, w, ts = len(grid), len(grid[0]), self.tile_size
        reserved = {getattr(floor, attr, None) for attr in ("start", "up", "down", "exit_sign_pos")}
        for attr in ("shops", "npcs", "sages", "enchanters", "treasures", "altars", "casinos", "class_trainers", "tutorials", "items", "locked_doors", "elites", "room_events"):
            reserved.update(getattr(floor, attr, ()))
        used = set()
        depth = int(getattr(floor, "depth", 0))
        village = getattr(floor, "is_village", False)
        from ..core.biomes import profile
        biome=profile(floor)
        plants=village or biome['plants']
        patch='water' if village else biome['patch']
        self.decorations = []

        def clear(cells):
            return all(0 < x < w - 1 and 0 < y < h - 1 and grid[y][x] != "#"
                       and (x, y) not in reserved and (x, y) not in used for x, y in cells)

        if patch == 'lava':
            from ..core.hazards import lava_layout
            for x, y in lava_layout(floor):
                self._terrain.blit(self.assets.decoration('lava', ts//8, variant=theme), (x*ts,y*ts))
                self.decorations.append(('lava', x, y))
                used.update((x+dx,y+dy) for dx in range(3) for dy in range(3))
            patch = None

        # TOI's example map uses (7,2) as a stream and (7,3) as its plank bridge.
        # Put one short stream inside a broad passable run; all cells stay walkable.
        runs = []
        for x in range(2, w - 2):
            run = []
            for y in range(1, h):
                if clear({(x - 1, y), (x, y), (x + 1, y)}):
                    run.append((x, y))
                else:
                    if len(run) >= 5:
                        runs.append(run)
                    run = []
            if len(run) >= 5:
                runs.append(run)
        if runs and (plants or patch=='lava'):
            run = min(runs, key=lambda cells: (-len(cells), self._hash(*cells[0], depth)))
            atlas = self.assets.terrain_atlas(theme)
            river = self.assets._crop(atlas, (64 if patch=='lava' else 56, 16, 8, 8))
            bridge = self.assets._crop(atlas, (56, 24, 8, 8))
            river = pygame.transform.scale(river, (ts, ts))
            bridge = pygame.transform.scale(bridge, (ts, ts))
            middle = len(run) // 2
            for index, (x, y) in enumerate(run):
                self._terrain.blit(bridge if index == middle else river, (x * ts, y * ts))
                self.decorations.append(("bridge" if index == middle else "lava_stream" if patch=='lava' else "river", x, y))
                used.add((x, y))

        for y in range(2, h - 3):
            for x in range(2, w - 3):
                roll = self._hash(x, y, depth)
                cells = {(xx, yy) for yy in range(y, y + 3) for xx in range(x, x + 3)}
                if patch and roll % 53 == 0 and clear(cells):
                    self._terrain.blit(self.assets.decoration(patch, ts // 8, variant=theme), (x * ts, y * ts))
                    used.update(cells)
                    self.decorations.append((patch, x, y))
        if patch and not any(kind == patch for kind, _, _ in self.decorations):
            candidates = []
            for y in range(2, h - 3):
                for x in range(2, w - 3):
                    cells = {(xx, yy) for yy in range(y, y + 3) for xx in range(x, x + 3)}
                    if clear(cells):
                        candidates.append((self._hash(x, y, depth), x, y, cells))
            if candidates:
                _, x, y, cells = min(candidates, key=lambda candidate: candidate[0])
                self._terrain.blit(self.assets.decoration(patch, ts // 8, variant=theme), (x * ts, y * ts))
                used.update(cells)
                self.decorations.append((patch, x, y))

        # Compose small, varied clusters like the supplied TOI map. Native
        # decals stay within room floors and never cover an interactive tile.
        palettes = {
            'stone': ('cracked_slabs', 'scattered_slabs', 'web', 'pebbles', 'barrel'),
            'snow': ('crystal', 'crystal_small', 'scattered_slabs', 'web', 'pebbles'),
            'overgrown': ('moss_slabs', 'reeds', 'grass', 'shrub'),
            'lava': ('cracked_slabs', 'web', 'barrel', 'pebbles'),
            'ruins': ('scattered_slabs', 'cracked_slabs', 'web', 'barrel'),
        }
        palette = palettes[biome.get('decor', biome['id'])]
        rooms = getattr(floor, 'room_rects', ())
        for index, (rx, ry, rw, rh) in enumerate(rooms):
            cells = [(x, y) for y in range(ry + 1, ry + rh - 1) for x in range(rx + 1, rx + rw - 1)
                     if clear({(x, y)})]
            cells.sort(key=lambda p: self._hash(*p, depth + index))
            for n, (x, y) in enumerate(cells[:max(3, min(8, rw * rh // 10))]):
                kind = palette[(index + n) % len(palette)]
                if kind not in SWAYING:
                    self._terrain.blit(self.assets.decoration(kind, ts // 8, variant=theme), (x * ts, y * ts))
                self.decorations.append((kind, x, y))
                used.add((x, y))
            # A flame is a wall fixture, not an object that blocks movement.
            wx, wy = rx + rw // 2, ry - 1
            if 0 < wy < h - 1 and (wx, wy) not in reserved and grid[wy][wx] == '#':
                self._terrain.blit(self.assets.decoration('torch', ts // 8, variant=theme), (wx * ts, wy * ts))
                self.decorations.append(('torch', wx, wy))
        for y in range(2, h - 1):
            for x in range(1, w - 1):
                if not clear({(x, y)}):
                    continue
                roll = self._hash(x, y, depth)
                kind = None
                local_theme = self._themes.get((x, y), theme)
                if plants and roll % 83 == 0 and clear({(x, y - 1), (x, y)}):
                    kind = "tree"
                elif roll % (11 if plants else 37) == 0:
                    available = ('grass','shrub','moss','tree') if plants else ('stone','rubble','pebbles','barrel')
                    kind = available[(roll // 11) % len(available)]
                    if kind=='tree' and not clear({(x,y-1),(x,y)}): kind='grass'
                if kind:
                    image = self.assets.decoration(kind, ts // 8, variant=theme)
                    if kind not in SWAYING:
                        self._terrain.blit(image, (x * ts, (y + 1) * ts - image.get_height()))
                    self.decorations.append((kind, x, y))
                    used.add((x, y))
                    if kind == 'tree':
                        used.add((x, y - 1))
        self._decor_cells = used
        self._blood_birth = {}

    def _hop(self, x, y, player=False):
        phase = 0 if player else (self._hash(x, y, 0) % 100) / 100 * math.tau
        return round(max(0, math.sin(self._clock * 5.5 + phase)) * max(1, self.tile_size // 8))

    def _actor(self, name, x, y, player=False, walking=False, animate=True):
        """Small native-pixel squash and sway phases, cached at each integer zoom."""
        phase = 0 if player else (self._hash(x, y, 0) % 100) / 100 * math.tau
        wave = math.sin(self._clock * (15 if walking else 5.5) + phase) if animate else 0
        hop = round(max(0, wave) * (2 if walking else 1)) * (self.tile_size // 8)
        squash = -1 if wave < -0.75 else 1 if walking and wave > 0.7 else 0
        key = (name, self.tile_size, squash)
        if key not in self._actor_cache:
            source = self.assets.sprite(name, 1)
            if squash:
                source = pygame.transform.scale(source, (8 - squash, 8 + squash))
            self._actor_cache[key] = pygame.transform.scale(source,
                (source.get_width() * self.tile_size // 8, source.get_height() * self.tile_size // 8))
        sway = (1 if wave > 0.75 else -1 if wave < -0.75 else 0) * (self.tile_size // 8)
        return self._actor_cache[key], hop, sway

    def cell_at(self, point):
        """Inverse of the actual rendered scaling, including zoom rounding."""
        if self._cell_origin is None or self._screen_viewport is None or not self._screen_viewport.collidepoint(point):
            return None
        x = math.floor((point[0]-self._cell_origin[0])/self._cell_size[0])
        y = math.floor((point[1]-self._cell_origin[1])/self._cell_size[1])
        if self._floor is not None and 0 <= y < len(self._floor.grid) and 0 <= x < len(self._floor.grid[y]):
            return x, y
        return None

    def hit(self, point):
        """Return the visible/memorised point of interest under a logical pixel."""
        for rect, details in reversed(self._hit_regions):
            if rect.collidepoint(point):
                return dict(details)
        return None

    def label(self, point):
        details = self.hit(point)
        return details["label"] if details else None

    def shake(self, amount=3):
        self._shake = max(self._shake, float(amount))

    def _build_terrain(self, floor):
        from ..core.biomes import profile
        biome = profile(floor)
        theme = 2 if getattr(floor, 'is_village', False) else biome['tiles']
        visual_signature = (biome['id'], theme)
        same_visual = visual_signature == self._terrain_visual_signature
        # Row copies compare in C and detect in-place map edits, without
        # rebuilding the architectural grid cell by cell on every frame.
        raw_signature = tuple(map(tuple, floor.grid))
        doors = frozenset(getattr(floor, 'locked_doors', ()))
        if (self._floor is floor and raw_signature == self._raw_map_signature
                and doors == self._doors_signature and same_visual):
            return
        self._raw_map_signature = raw_signature
        self._doors_signature = doors
        if self._floor is not floor:
            self._door_positions = set(getattr(floor, 'locked_doors', ()))
        else:
            self._door_positions.update(getattr(floor, 'locked_doors', ()))
        # Doors are overlays on a pre-existing passage. Opening one never changes
        # the architectural neighbourhood or causes other walls to change palette.
        grid = [["·" if (x, y) in self._door_positions else cell
                 for x, cell in enumerate(row)] for y, row in enumerate(floor.grid)]
        signature = tuple(tuple(row) for row in grid)
        if self._floor is floor and signature == self._map_signature and same_visual:
            return
        self._floor = floor
        self._map_signature = signature
        self._terrain_visual_signature = visual_signature
        self._topology = grid
        height, width = len(grid), len(grid[0])
        self._village_cells = {(x, y) for y in range(height) for x in range(width)} if getattr(floor, 'is_village', False) else None
        self._fog_signature = None
        ts = self.tile_size
        self._terrain = pygame.Surface((width * ts, height * ts))
        self._terrain.fill((7, 8, 15))
        self._room_themes(floor, theme)

        for y, row in enumerate(grid):
            for x, cell in enumerate(row):
                local_theme = self._themes.get((x, y), theme)
                if cell != "#":
                    # Deterministic decor never consumes gameplay RNG.
                    deco = (x * 37 + y * 17 + theme) % 13
                    kind = f"floor{deco}" if deco < 3 else "floor"
                else:
                    opened = self._wall_mask(grid, x, y)
                    if not opened:
                        continue
                    # Both horizontal faces share the native perspective. Compose
                    # vertical legs independently so thin/shared walls and T bends
                    # do not lose a branch when several neighbours are floors.
                    style = self._hash(x, 0 if opened & 12 else y, local_theme) % 4
                    tile = self.assets.connected_wall(opened, local_theme, ts // 8, style=style)
                    self._terrain.blit(tile, (x * ts, y * ts))
                    continue
                style = self._hash(x, y, local_theme) % 4
                self._terrain.blit(self.assets.tile(kind, local_theme, ts // 8, style=style), (x * ts, y * ts))
        self._decorate(floor, theme)
        self.atmosphere.prepare(floor, self.decorations)

    def draw(self, surface, floor, pos, player, viewport, dt):
        """Draw through a nearest-neighbour viewport, interpolating wheel zoom."""
        viewport = pygame.Rect(viewport)
        self._screen_viewport = viewport.copy()
        self.zoom += (self.zoom_target - self.zoom) * (1 - math.exp(-13 * max(0, dt)))
        settled = abs(self.zoom - self.zoom_target) < 0.015
        if settled:
            self.zoom = self.zoom_target
        factor = self.zoom / self.tile_size
        hover = self.hover_point
        if abs(factor - 1) < 0.0001:
            self._draw_native(surface, floor, pos, player, viewport, dt)
            self._cell_origin = self.origin
            self._cell_size = (self.tile_size, self.tile_size)
        else:
            size = (max(1, round(viewport.width / factor)), max(1, round(viewport.height / factor)))
            if self._zoom_surface is None or self._zoom_surface.get_size() != size:
                self._zoom_surface = pygame.Surface(size)
            if hover is not None:
                self.hover_point = ((hover[0] - viewport.x) / factor, (hover[1] - viewport.y) / factor)
            self._draw_native(self._zoom_surface, floor, pos, player, self._zoom_surface.get_rect(), dt)
            sx, sy = viewport.width/size[0], viewport.height/size[1]
            self._cell_origin = (viewport.x+self.origin[0]*sx, viewport.y+self.origin[1]*sy)
            self._cell_size = (self.tile_size*sx, self.tile_size*sy)
            previous_clip = surface.get_clip()
            surface.set_clip(viewport)
            if self._scaled_surface is None or self._scaled_surface.get_size() != viewport.size:
                self._scaled_surface = pygame.Surface(viewport.size)
            pygame.transform.scale(self._zoom_surface, viewport.size, self._scaled_surface)
            surface.blit(self._scaled_surface, viewport.topleft)
            surface.set_clip(previous_clip)
            self._hit_regions = [(pygame.Rect(viewport.x + round(rect.x * factor), viewport.y + round(rect.y * factor),
                                              max(1, round(rect.w * factor)), max(1, round(rect.h * factor))).clip(viewport), data)
                                 for rect, data in self._hit_regions]
            self.origin = (viewport.x + round(self.origin[0] * factor), viewport.y + round(self.origin[1] * factor))
            self.player_screen=(viewport.x+round(self.player_screen[0]*factor),viewport.y+round(self.player_screen[1]*factor))
        self.hover_point = hover
        if settled:
            self._zoom_anchor = None

    def _draw_native(self, surface, floor, pos, player, viewport, dt):
        viewport = pygame.Rect(viewport)
        dt = max(0.0, min(float(dt), 0.1))
        self._clock += dt*self.animation_speed
        floor_changed = self._floor is not floor
        if floor_changed:
            self._npc_motion.clear()
            self._free_camera = False
            self._follower_visual = self._follower_target = None
        self._build_terrain(floor)
        sign_signature = (id(floor), self._raw_map_signature, getattr(floor, 'down', None))
        if sign_signature != self._sign_signature:
            from .signs import for_floor
            self.signs = for_floor(floor)
            self._sign_signature = sign_signature
        ts = self.tile_size
        target = pygame.Vector2(pos) * ts
        previous_target = self._target if self._target is not None else target
        if floor_changed or self._visual is None or (target - previous_target).length() > ts * 2:
            self._visual = target.copy()
            self._origin = target.copy()
            self._target = target.copy()
            self._elapsed = 0.12
            self.camera = target + (ts // 2, ts // 2) - pygame.Vector2(viewport.size) / 2
        elif target != self._target:
            self._follower_target = self._target.copy()
            if not self._panning:
                self._free_camera = False
            self._origin = self._visual.copy()
            self._target = target.copy()
            self._elapsed = 0.0
        self._elapsed += dt
        blend = min(1.0, self._elapsed / 0.12)
        self._visual = self._origin.lerp(self._target, blend)
        desired = self._visual + (ts // 2, ts // 2) - pygame.Vector2(viewport.size) / 2
        if self._zoom_anchor is not None:
            world_point, relative = self._zoom_anchor
            self.camera = world_point - pygame.Vector2(relative[0] * viewport.width, relative[1] * viewport.height)
        elif not self._free_camera:
            self.camera += (desired - self.camera) * (1.0 - math.exp(-12.0 * dt))
        self.camera.x = min(max(0, self.camera.x), max(0, self._terrain.get_width() - viewport.width))
        self.camera.y = min(max(0, self.camera.y), max(0, self._terrain.get_height() - viewport.height))
        self._shake = max(0.0, self._shake - dt * 18)
        dx = round(math.sin(self._clock * 80) * self._shake)
        dy = round(math.cos(self._clock * 93) * self._shake / 2)
        centered_x = max(0, (viewport.width - self._terrain.get_width()) // 2)
        centered_y = max(0, (viewport.height - self._terrain.get_height()) // 2)
        ox = viewport.x + centered_x - round(self.camera.x) + dx
        oy = viewport.y + centered_y - round(self.camera.y) + dy
        self.origin = (ox, oy)
        previous_clip = surface.get_clip()
        surface.set_clip(viewport)
        surface.fill((0, 0, 0), viewport)
        if getattr(floor, "is_village", False):
            if self._backdrop is None or self._backdrop.get_size() != viewport.size:
                self._backdrop = pygame.Surface(viewport.size)
                self._backdrop.fill((9, 12, 17))
                for by in range(7, viewport.height, 16):
                    for bx in range(7, viewport.width, 16):
                        self._backdrop.set_at((bx, by), (14, 19, 24))
            surface.blit(self._backdrop, viewport.topleft)
        surface.blit(self._terrain, (ox, oy))

        visible = getattr(floor, "visible", set())
        discovered = getattr(floor, "discovered", set())
        if getattr(floor, "is_village", False):
            visible = discovered = self._village_cells
        # On the first frame the controller may not yet have refreshed the FOV.
        elif not discovered and not visible:
            visible = discovered = {(x, y) for y, row in enumerate(floor.grid) for x in range(len(row))
                                    if abs(x - pos[0]) + abs(y - pos[1]) <= 8}

        bounds = pygame.Rect(math.floor((viewport.x-ox)/ts)-1, math.floor((viewport.y-oy)/ts)-1,
                             math.ceil(viewport.width/ts)+3, math.ceil(viewport.height/ts)+3)
        self.atmosphere.update(dt*self.animation_speed, pos, visible, bounds, self.ambience_intensity)
        self.atmosphere.draw_decor(surface, self.assets, (ox, oy), ts, visible, discovered,
                                   self._terrain_visual_signature[1], self.ambience_intensity)
        self._draw_magic_runes(surface, floor, viewport, (ox, oy), discovered)

        entries = []
        self._hit_regions = []
        for attr, sprite, seen in (("shops", "merchant", "seen_shops"), ("sages", "sage", "seen_sages"),
                                   ("enchanters", "enchanter", None),
                                   ("items", "crate", None), ("treasures", "chest", "seen_treasures"),
                                   ("altars", "altar", "seen_altars"), ("casinos", "casino", "seen_casinos"),
                                   ("class_trainers", "trainer", None), ("tutorials", "guide", None),
                                   ("icon_guides", "guide", None), ("locked_doors", "door", "discovered")):
            for p in getattr(floor, attr, ()):
                boss_door=attr=='locked_doors' and floor.locked_doors[p]=='boss'
                entries.append((p,'lock' if boss_door else sprite,seen,attr))
        for p, npc in getattr(floor, "npcs", {}).items():
            entries.append((p, npc.get("role", "npc"), "seen_npcs", "npcs"))
        for attr in ("up", "down"):
            p = getattr(floor, attr, None)
            if p is not None:
                entries.append((p, "stairs_" + attr, "seen_stairs", attr))
        entries.extend((p, "guardian_map" if floor.depth==5 else "elite", "discovered", "elites") for p in getattr(floor, "elites", ()))
        for p, name, memory, attr in entries:
            if p not in visible and (memory is None or p not in getattr(floor, memory, ())):
                continue
            x, y = ox + p[0] * ts, oy + p[1] * ts
            if attr=='npcs':
                identity=floor.npcs[p].get('name',str(p))
                target=pygame.Vector2(p)*ts
                motion=self._npc_motion.get(identity)
                if motion is None:
                    motion=[target.copy(),target.copy(),target.copy(),.15]
                    self._npc_motion[identity]=motion
                elif target!=motion[2]:
                    motion[1]=motion[0].copy(); motion[2]=target.copy(); motion[3]=0
                motion[3]=min(.15,motion[3]+dt)
                t=motion[3]/.15
                motion[0]=motion[1].lerp(motion[2],t*t*(3-2*t))
                x,y=ox+round(motion[0].x),oy+round(motion[0].y)
            if not viewport.colliderect(pygame.Rect(x, y, ts, ts)):
                continue
            if p not in discovered:
                continue
            labels = {"shops": "Marchand", "sages": "Sorcier — parchemins", "enchanters": "Enchanteur — sorts et équipement", "items": "Objet au sol",
                      "treasures": "Trésor", "altars": "Sanctuaire", "casinos": "Casino",
                      "class_trainers": "Maître d'armes", "tutorials": "Guide du village",
                      "icon_guides": "Guide", "locked_doors": "Porte verrouillée",
                      "up": "Remonter", "down": "Descendre", "elites": "Ennemi d'élite",
                      "monsters": "Monstre", "npcs": "Voyageur"}
            label = labels.get(attr, "Point d'intérêt")
            if attr=='locked_doors' and name=='lock': label='Porte verrouillée — clé de boss'
            if attr == "npcs":
                label = getattr(floor, "npcs", {}).get(p, {}).get("name", label)
            self._hit_regions.append((pygame.Rect(x, y, ts, ts).clip(viewport),
                                      {"label": label, "kind": attr, "pos": tuple(p)}))
            if attr in ("elites", "treasures") and (attr == "elites" or p in getattr(floor, "boss_treasures", ())):
                pygame.draw.rect(surface, (143, 50, 63), (x, y, ts, ts), 1)
            actor = attr in ("shops", "npcs", "sages", "enchanters", "class_trainers", "tutorials", "icon_guides", "casinos", "elites", "monsters")
            if actor:
                pygame.draw.ellipse(surface, (7, 9, 15), (x + 1, y + ts - 2, ts - 2, 2))
                friendly = attr not in ("elites", "monsters")
                nearby = abs(p[0] - pos[0]) + abs(p[1] - pos[1]) <= 1
                hovered = self.hover_point is not None and pygame.Rect(x, y, ts, ts).collidepoint(self.hover_point)
                if friendly and p in visible and (nearby or hovered):
                    pygame.draw.ellipse(surface, (237, 208, 128), (x - 1, y + ts - 4, ts + 2, 6), 1)
                sprite, hop, sway = self._actor(name, *p, animate=p in visible)
                surface.blit(sprite, (x + (ts - sprite.get_width()) // 2 + sway,
                                      y + ts - sprite.get_height() - hop))
            else:
                hop = self._hop(*p) if attr in ('items', 'treasures') and p in visible else 0
                if hop:
                    pygame.draw.ellipse(surface, (7, 9, 15), (x + 2, y + ts - 2, ts - 4, 2))
                surface.blit(self.assets.sprite(name, ts // 8), (x, y - hop))
            if attr == "up":
                pygame.draw.line(surface, (146, 195, 218), (x + 2, y + 1), (x + ts - 3, y + 1))

        for p, event in getattr(floor, 'room_events', {}).items():
            kind, spent = event['kind'], event['spent']
            if p not in discovered or (kind == 'purse' and spent):
                continue
            if kind == 'trap' and not event.get('revealed', False) and not spent:
                continue
            x, y = ox + p[0] * ts, oy + p[1] * ts
            rect = pygame.Rect(x, y, ts, ts).clip(viewport)
            if not rect.width or not rect.height:
                continue
            name = ('gold_'+event.get('pile','small')) if kind=='purse' else kind + ('_spent' if spent else '')
            hop = self._hop(*p) if kind == 'purse' and p in visible else 0
            if hop:
                pygame.draw.ellipse(surface, (7, 9, 15), (x + 2, y + ts - 2, ts - 4, 2))
            surface.blit(self.assets.sprite(name, ts // 8), (x, y - hop))
            label = {'gold_small': 'Petite pile d’or', 'gold_medium': 'Pile d’or moyenne', 'gold_large': 'Grosse pile d’or',
                     'spring': 'Source claire — marcher dessus pour se soigner',
                     'spring_spent': 'Source claire épuisée',
                     'mana_spring': 'Source de mana — marcher dessus pour restaurer 2 mana',
                     'mana_spring_spent': 'Source de mana épuisée',
                     'trap': 'Piège repéré — danger', 'trap_spent': 'Piège épuisé'}[name]
            if kind=='purse': label+=f" · {event['gold']} or · marcher pour ramasser"
            self._hit_regions.append((rect, {'label': label, 'kind': 'room_event', 'pos': p, 'event': kind}))

        occupied = {p for p, _, _, _ in entries} | set(getattr(floor, 'room_events', ()))
        for sign in self.signs:
            p = sign['pos']
            if p not in discovered or p in occupied:
                continue
            x, y = ox+p[0]*ts, oy+p[1]*ts
            rect = pygame.Rect(x, y, ts, ts).clip(viewport)
            if rect.width and rect.height:
                surface.blit(self.assets.sprite(sign['sprite'], ts//8), (x, y))
                self._hit_regions.append((rect, dict(sign)))

        blood = getattr(floor, 'blood', {})
        self._blood_birth = {p: t for p,t in self._blood_birth.items() if p in blood}
        protected = occupied | self._decor_cells | {s['pos'] for s in self.signs}
        placed_blood = set()
        for p in blood:
            point = p
            impact = blood[p]
            if p in self._decor_cells and isinstance(impact,tuple) and len(impact)==2:
                x,y = impact
                point = next((q for q in ((x-1,y),(x,y+1),(x+1,y),(x,y-1))
                              if q in discovered and q not in protected and q not in placed_blood
                              and 0<=q[1]<len(floor.grid) and 0<=q[0]<len(floor.grid[q[1]])
                              and floor.grid[q[1]][q[0]]!='#'),p)
            if point not in discovered or point in protected or point in placed_blood:
                continue
            placed_blood.add(point)
            born = self._blood_birth.setdefault(p, self._clock)
            age = min(1, (self._clock-born)/.35)
            size = max(1, round(ts*(.65+.35*age)))
            mark = self.assets.sprite('blood', ts//8)
            if size != ts:
                mark = pygame.transform.scale(mark, (size,size))
            surface.blit(mark, (ox+point[0]*ts+(ts-size)//2, oy+point[1]*ts+(ts-size)//2))

        height, width = len(floor.grid), len(floor.grid[0])
        self.atmosphere.draw(surface, viewport, (ox, oy), ts, visible, self.ambience_intensity)
        if not getattr(floor, 'is_village', False):
            self._draw_fog(surface, visible, discovered, (ox, oy))
        if getattr(floor, 'reveal_monsters', False):
            self._draw_revealed_monsters(surface, floor, viewport, (ox, oy))

        px, py = ox + round(self._visual.x), oy + round(self._visual.y)
        summon = getattr(player, 'summon', None)
        if summon and summon.get('hp',1)>0 and summon.get('id',summon.get('sid')) in ('horde','summon_horde'):
            count=max(1,int(summon.get('horde_count',1)))
            positions=self._horde_positions(floor,pos,count,blend)
            for point in reversed(positions):
                cell=(round(point.x),round(point.y))
                if cell not in visible: continue
                fx,fy=ox+round(point.x*ts),oy+round(point.y*ts)
                follower,hop,sway=self._actor('horde',*cell,walking=blend<1)
                pygame.draw.ellipse(surface,(6,9,14),(fx+2,fy+ts-2,ts-4,2))
                surface.blit(follower,(fx+sway,fy+ts-follower.get_height()-hop))
        elif summon and summon.get('hp', 1) > 0:
            if self._follower_target is None:
                candidates = [(pos[0] - 1, pos[1]), (pos[0], pos[1] + 1), (pos[0] + 1, pos[1]), (pos[0], pos[1] - 1)]
                follow = next((p for p in candidates if 0 <= p[1] < height and 0 <= p[0] < width and floor.grid[p[1]][p[0]] != '#'), pos)
                self._follower_target = pygame.Vector2(follow) * ts
            if self._follower_visual is None:
                self._follower_visual = self._follower_target.copy()
            self._follower_visual += (self._follower_target - self._follower_visual) * (1 - math.exp(-10 * dt))
            cell = (round(self._follower_visual.x / ts), round(self._follower_visual.y / ts))
            if cell in visible:
                sid = str(summon.get('id', summon.get('sid', 'slime'))).replace('summon_', '')
                if sid == 'afterimage':
                    sid = 'afterimage_mage' if 'mage' in getattr(player, 'klass', '').lower() else 'afterimage_knight'
                fx, fy = ox + round(self._follower_visual.x), oy + round(self._follower_visual.y)
                follower,hop,sway=self._actor(sid,*cell,walking=blend<1)
                pygame.draw.ellipse(surface,(6,9,14),(fx+2,fy+ts-2,ts-4,2))
                surface.blit(follower,(fx+sway,fy+ts-follower.get_height()-hop))
        else:
            self._horde_trail=[]
        pygame.draw.ellipse(surface, (7, 9, 15), (px + 2, py + ts - 4, ts - 4, 4))
        klass = "mage" if "mage" in str(getattr(player, "klass", "")).lower() else "knight"
        sprite, hop, sway = self._actor(klass, *pos, player=True, walking=blend < 1)
        player_rect=sprite.get_rect(topleft=(px+(ts-sprite.get_width())//2+sway,
                                             py+ts-sprite.get_height()-hop))
        surface.blit(sprite,player_rect)
        self.player_screen=player_rect.center
        surface.set_clip(previous_clip)

    def _draw_magic_runes(self, surface, floor, viewport, origin, discovered):
        """Animated room veils and mark rune; rendering never mutates state."""
        ts = self.tile_size
        ox, oy = origin
        pulse = (math.sin(self._clock * 2.8) + 1) / 2
        colors = {'rune_vitality': (54, 214, 119), 'rune_power': (58, 132, 255)}
        for sid, rune in getattr(floor, 'magic_runes', {}).items():
            color = colors.get(sid)
            if color is None:
                continue
            veil = pygame.Surface((ts, ts), pygame.SRCALPHA)
            veil.fill((*color, 30 + round(18 * pulse)))
            for cell in rune.get('cells', ()):
                if cell not in discovered:
                    continue
                x, y = ox + cell[0] * ts, oy + cell[1] * ts
                if viewport.colliderect((x, y, ts, ts)):
                    surface.blit(veil, (x, y))
            anchor = rune.get('anchor')
            if anchor in discovered:
                x, y = ox + anchor[0] * ts, oy + anchor[1] * ts
                radius = max(2, round(ts * (.22 + .05 * pulse)))
                pygame.draw.circle(surface, (*color, 220), (x + ts // 2, y + ts // 2), radius, 1)
        anchor = getattr(floor, 'recall_rune', getattr(floor, 'teleport_rune', None))
        if anchor is not None and anchor in discovered:
            x, y = ox + anchor[0] * ts, oy + anchor[1] * ts
            center = (x + ts // 2, y + ts // 2)
            radius = max(3, round(ts * (.27 + .06 * pulse)))
            pygame.draw.circle(surface, (186, 95, 255), center, radius, 1)
            pygame.draw.circle(surface, (88, 178, 255), center, max(1, radius - 2), 1)

    def _draw_revealed_monsters(self, surface, floor, viewport, origin):
        """Vision des rois identifies encounters on already discovered tiles."""
        from ..core import rules
        ts = self.tile_size
        ox, oy = origin
        discovered = getattr(floor, 'discovered', set())
        definitions = {monster['id']: monster for monster in rules.MONSTER_DEFS}
        monster_kinds = rules._ensure_floor_monster_kinds(floor)
        aura = self._vision_aura_cache.get(ts)
        if aura is None:
            aura = pygame.Surface((ts, ts), pygame.SRCALPHA)
            pygame.draw.ellipse(aura, (132, 77, 214, 105), (0, ts // 3, ts, max(2, ts * 2 // 3)), 1)
            self._vision_aura_cache[ts] = aura
        enemies = [(p, False) for p in getattr(floor, 'monsters', ())]
        enemies += [(p, True) for p in getattr(floor, 'elites', ())]
        for p, elite in enemies:
            if p not in discovered:
                continue
            guardian = elite and floor.depth==5
            monster_id = monster_kinds.get(tuple(p))
            monster = definitions.get(monster_id)
            if monster is None:
                continue
            label = 'Gardien de la Cloche' if guardian else monster['name'] + (' (élite)' if elite else '')
            x, y = ox + p[0] * ts, oy + p[1] * ts
            rect = pygame.Rect(x, y, ts, ts).clip(viewport)
            if not rect.width or not rect.height:
                continue
            surface.blit(aura, (x, y))
            sprite, hop, sway = self._actor("guardian_map" if guardian else monster_id, *p, animate=True)
            surface.blit(sprite, (x + (ts - sprite.get_width()) // 2 + sway,
                                  y + ts - sprite.get_height() - hop))
            self._hit_regions.append((rect, {'label': label, 'kind': 'monsters', 'pos': tuple(p)}))

    def _draw_fog(self, surface, visible, discovered, origin):
        # The fog changes on game decisions, while the camera animates at 60 Hz.
        # Freeze the sets so in-place discoveries also invalidate the overlay.
        signature = (frozenset(visible), frozenset(discovered))
        size = self._terrain.get_size()
        if self._fog_surface is None or self._fog_surface.get_size() != size:
            self._fog_surface = pygame.Surface(size, pygame.SRCALPHA)
            self._fog_signature = None
        if signature != self._fog_signature:
            self._fog_surface.fill((0, 0, 0, 255))
            ts = self.tile_size
            for x, y in discovered:
                color = (0, 0, 0, 0) if (x, y) in visible else (3, 5, 14, 192)
                self._fog_surface.fill(color, (x * ts, y * ts, ts, ts))
            self._fog_signature = signature
        surface.blit(self._fog_surface, origin)

