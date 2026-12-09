"""Cached, nearest-neighbour access to the supplied TOI and Chare atlases.

Asset sources, transformations and licences are listed in CREDITS.md.
All coordinates below are zero-based; missing artwork lives in _placeholder only.
"""
from __future__ import annotations

import os
from pathlib import Path
import struct
import unicodedata
import re
import zlib
from collections import OrderedDict
from .item_art import DETAIL_ICONS, native_item_art

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame


BACKGROUND = (14, 7, 27)
CHARACTERS = {
    # User-approved roles from the reference "asset to mob.png".
    "player": (8, 3), "knight": (8, 3), "chevalier": (8, 3), "guerrier": (8, 3),
    "slime": (4, 0), "goblin": (0, 4),
    "gobelin": (0, 4), "bat": (6, 4), "chauve-souris": (6, 4),
    "skeleton": (5, 0), "squelette": (5, 0), "esprit": (4, 2),
    "diable": (0, 5), "dragon": (4, 4), "dragonnet": (4, 4),
    "merchant": (1, 0), "marchand": (1, 0), "enchanter": (5, 1), "enchanteur": (5, 1),
    "sage": (4, 1), "sorcier": (4, 1), "npc": (0, 2), "healer": (0, 2),
    "contract": (1, 2), "lore": (3, 2), "icons": (7, 3),
    "trainer": (6, 3), "recycler": (6, 3), "guide": (3, 3), "elite": (0, 0), "boss": (0, 0),
    "afterimage": (8, 3), "horde": (5, 0),
    "casino": (2, 0),
}
PROPS = {
    "chest": (13, 1), "treasure": (13, 1), "coin": (12, 1),
    "stairs": (22, 1), "stairs_down": (22, 1), "stairs_up": (21, 1),
    "door": (21, 2), "lock": (22, 2), "barrel": (15, 7),
    "potion": (17, 8), "mana": (21, 8), "poison": (19, 7),
    "weapon": (17, 10), "fire_weapon": (18, 10), "bow": (19, 10),
    "staff": (22, 10), "key": (11, 1), "boss_key": (12, 1), "altar": (6, 8),
    "ring": (17, 1), "accessory": (17, 1),
    "fragment": (11, 11), "ice_fragment": (10, 11),
    "web": (1, 5), "plant": (8, 11), "tree": (6, 15),
    "crate": (15, 7), "blood": (8, 5), "stone": (1, 3),
    "sign_left": (20, 1), "sign_right": (20, 1),
    # Exact TOI cells designated in "asset to event.png".
    "purse": (15, 1), "spring": (21, 3), "spring_spent": (21, 4),
    "mana_spring": (22, 3), "mana_spring_spent": (22, 4),
    "trap": (7, 5), "trap_spent": (6, 5),
}
DECORATIONS = {
    "lava": (104, 24, 24, 24), "ice": (128, 24, 24, 24),
    "tree": (48, 120, 8, 16), "water": (80, 24, 24, 24),
    "pond": (80, 48, 24, 32), "moss": (24, 24, 8, 8),
    "grass": (24, 32, 8, 8), "shrub": (64, 88, 8, 8),
    "stone": (8, 24, 8, 8), "carved_stone": (16, 88, 8, 8),
    "rubble": (24, 16, 8, 8), "blood": (64, 40, 8, 8),
    "web": (8, 40, 8, 8), "barrel": (120, 56, 8, 8),
    "rubble_small": (152, 8, 8, 8),
    "pebbles": (32, 32, 8, 8), "cracked_slabs": (16, 16, 8, 8),
    "scattered_slabs": (24, 16, 8, 8), "crystal": (80, 88, 8, 8),
    "crystal_small": (88, 88, 8, 8), "moss_slabs": (24, 128, 8, 8),
    "reeds": (32, 136, 8, 8), "torch": (80, 8, 8, 8),
}


def _font_codepoints(path):
    """Read the supplied font's Unicode cmap once, without an extra dependency."""
    data = Path(path).read_bytes()
    count = struct.unpack_from(">H", data, 4)[0]
    for i in range(count):
        tag, _, offset, _ = struct.unpack_from(">4sIII", data, 12 + 16 * i)
        if tag != b"cmap":
            continue
        records = struct.unpack_from(">H", data, offset + 2)[0]
        points = set()
        for j in range(records):
            platform, encoding, sub = struct.unpack_from(">HHI", data, offset + 4 + 8 * j)
            if platform not in (0, 3):
                continue
            start = offset + sub
            fmt = struct.unpack_from(">H", data, start)[0]
            if fmt == 4:
                segments = struct.unpack_from(">H", data, start + 6)[0] // 2
                ends = struct.unpack_from(">" + "H" * segments, data, start + 14)
                starts = struct.unpack_from(">" + "H" * segments, data, start + 16 + segments * 2)
                deltas = struct.unpack_from(">" + "h" * segments, data, start + 16 + segments * 4)
                ranges_start = start + 16 + segments * 6
                ranges = struct.unpack_from(">" + "H" * segments, data, ranges_start)
                for index, (low, high) in enumerate(zip(starts, ends)):
                    for cp in range(low, min(high, 65534) + 1):
                        if ranges[index]:
                            address = ranges_start + index * 2 + ranges[index] + (cp - low) * 2
                            glyph = struct.unpack_from(">H", data, address)[0]
                            if glyph:
                                glyph = (glyph + deltas[index]) & 65535
                        else:
                            glyph = (cp + deltas[index]) & 65535
                        if glyph:
                            points.add(cp)
            elif fmt == 12:
                groups = struct.unpack_from(">I", data, start + 12)[0]
                for k in range(groups):
                    low, high, _ = struct.unpack_from(">III", data, start + 16 + 12 * k)
                    points.update(range(low, high + 1))
        return points
    return set(range(32, 127))


class PixelFont:
    """DungeonFont first; keep French/symbol text readable if a glyph is absent."""
    def __init__(self, primary, fallback, codepoints):
        self.primary = primary
        self.fallback = fallback
        self.codepoints = codepoints

    def _for(self, text):
        return self.primary if all(ord(char) in self.codepoints or char in "\n\t" for char in text) else self.fallback

    def size(self, text):
        return self._for(text).size(text)

    def render(self, text, antialias, color, background=None, **kwargs):
        return self._for(text).render(text, antialias, color, background, **kwargs)

    def metrics(self, text):
        return self._for(text).metrics(text)

    def __getattr__(self, name):
        return getattr(self.primary, name)


def _normalise(name):
    return "".join(c for c in unicodedata.normalize("NFKD", str(name)).lower()
                   if not unicodedata.combining(c))


class AssetManager:
    """Load each atlas/font once; callers must treat returned surfaces as immutable."""

    def __init__(self, root=None):
        self.root = Path(root) if root else Path(__file__).resolve().parents[2]
        self._atlases = {}
        self._cache = {}
        self._glints = OrderedDict()
        self._fonts = {}
        self._font_characters = None
        self.missing = set()

    def _atlas(self, name):
        if name not in self._atlases:
            if name == 'item_details':
                sheet = pygame.Surface((len(DETAIL_ICONS) * 16, 16), pygame.SRCALPHA)
                for column, (glyph, palette) in enumerate(DETAIL_ICONS.values()):
                    for y, row in enumerate(glyph):
                        for x, pixel in enumerate(row):
                            if pixel == '.':
                                continue
                            color = palette[int(pixel) - 1]
                            rgb = (color >> 16, (color >> 8) & 255, color & 255)
                            sheet.fill((*rgb, 255), (column*16 + x*2, y*2, 2, 2))
                self._atlases[name] = sheet
                return sheet
            path = self.root / {"tiles": "toi/tileset.png", "chars": "chare_static/chars.png", "items": "assets/atlases/equipment.png",
                                "tiles_variant": "assets/atlases/terrain.png",
                                "warrior": "warrior-items__asset.png",
                                "wizard": "xevin-wizard-items__asset.png",
                                "weapons": "assets/atlases/weapons.png"}[name]
            try:
                # No convert_alpha dependency on a pre-existing display: useful in tests.
                self._atlases[name] = pygame.image.load(str(path))
            except (OSError, pygame.error):
                self._atlases[name] = None
                self.missing.add(str(path))
        return self._atlases[name]

    @staticmethod
    def _scale(surface, scale):
        factor = max(1, int(scale))
        return surface if factor == 1 else pygame.transform.scale(surface, (8 * factor, 8 * factor))

    def _crop(self, atlas, rect, transparent=True):
        source = self._atlas(atlas)
        if source is None or not source.get_rect().contains(pygame.Rect(rect)):
            self.missing.add((atlas, tuple(rect)))
            return self._placeholder("missing")
        result = pygame.Surface((8, 8), pygame.SRCALPHA)
        result.blit(source, (0, 0), rect)
        if transparent and atlas != 'tiles_variant':
            result.set_colorkey(BACKGROUND)
        return result

    @staticmethod
    def _placeholder(name):
        """Centralised, intentionally simple icons for absent artwork."""
        icon = pygame.Surface((8, 8), pygame.SRCALPHA)
        gold = (223, 184, 96)
        white = (194, 205, 215)
        if name == "armor":
            pygame.draw.polygon(icon, white, ((2, 1), (5, 1), (7, 3), (6, 5), (5, 4), (5, 7), (2, 7), (2, 4), (1, 5), (0, 3)))
            pygame.draw.line(icon, (93, 115, 146), (3, 3), (3, 6))
        elif name in ("book", "spell", "grimoire"):
            pygame.draw.rect(icon, (91, 69, 122), (1, 1, 6, 6))
            pygame.draw.rect(icon, gold, (1, 1, 6, 6), 1)
            pygame.draw.line(icon, white, (3, 3), (5, 3))
            pygame.draw.line(icon, white, (3, 5), (5, 5))
        elif name == "heart":
            pygame.draw.polygon(icon, (217, 77, 90), ((0, 2), (2, 1), (4, 3), (6, 1), (7, 2), (7, 4), (4, 7), (0, 4)))
        else:
            pygame.draw.polygon(icon, gold, ((4, 0), (7, 4), (4, 7), (0, 4)))
            pygame.draw.rect(icon, (113, 83, 134), (3, 2, 2, 3))
        return icon

    def sprite(self, name, scale=1):
        name = _normalise(name)
        key = ("sprite", name, max(1, int(scale)))
        if key not in self._cache:
            guardian = {'guardian_map':'gardien-carte.png',
                        'guardian_combat':'gardien-combat.png',
                        'guardian_charge':'gardien-combat-vibration.png',
                        'guardian_relic':'clochette-icone.png'}.get(name)
            if guardian:
                path=self.root/'assets'/'guardian'/guardian
                try:
                    icon=pygame.image.load(str(path))
                except (OSError, pygame.error):
                    self.missing.add(str(path))
                    icon=self._placeholder('missing')
                self._cache[key]=self._scale(icon,scale)
                return self._cache[key]
            if name in ('gold_small','gold_medium','gold_large','scroll'):
                if name=='scroll':
                    atlas=self._atlas('wizard'); rect=(16,32,16,16)
                else:
                    column={'gold_small':1,'gold_medium':2,'gold_large':3}[name]
                    atlas=self._atlas('warrior'); rect=(column*16,20,16,16)
                icon=atlas.subsurface(rect).copy() if atlas is not None else self._placeholder('book' if name=='scroll' else 'coin')
                size=8*max(1,int(scale))
                self._cache[key]=pygame.transform.scale(icon,(size,size))
                return self._cache[key]
            if name in ('afterimage_mage', 'afterimage_knight'):
                icon=pygame.Surface((8,8),pygame.SRCALPHA)
                icon.blit(self.sprite(name.removeprefix('afterimage_')),(0,0))
                for y in range(8):
                    for x in range(8):
                        pixel=icon.get_at((x,y))
                        if pixel.a:
                            light=max(pixel.r,pixel.g,pixel.b)
                            icon.set_at((x,y),(int(light*.35),int(light*.7),max(120,light),140))
            elif name == 'mage':
                # User's blue hooded sprite sits outside the original Chare grid.
                icon = self._crop("chars", (121, 8, 8, 8))
            elif name in CHARACTERS:
                x, y = CHARACTERS[name]
                icon = self._crop("chars", (8 + x * 12, 8 + y * 12, 8, 8))
            elif name == "sign_right":
                # Mirror horizontally: the wooden post always stays upright.
                icon = pygame.transform.flip(self.sprite("sign_left"), True, False)
            elif name in ('sign_up','sign_down'):
                icon=self.sprite('sign_left').copy()
                pygame.draw.rect(icon,(89,55,43),(0,0,8,5))
                points=[(3,0),(0,3),(2,3),(2,4),(4,4),(4,3),(6,3)]
                if name=='sign_down': points=[(x,4-y) for x,y in points]
                pygame.draw.polygon(icon,(199,143,92),points)
            elif name in PROPS:
                x, y = PROPS[name]
                icon = self._crop("tiles", (x * 8, y * 8, 8, 8))
            else:
                icon = self._placeholder(name)
            self._cache[key] = self._scale(icon, scale)
        return self._cache[key]

    @staticmethod
    def terrain_atlas(variant):
        return 'tiles_variant' if int(variant) % 7 >= 4 else 'tiles'

    def tile(self, kind, variant=0, scale=1, style=0):
        kind = _normalise(kind)
        theme = int(variant) % 7
        atlas = self.terrain_atlas(theme)
        style = int(style) % 4
        key = ("tile", kind, theme, max(1, int(scale)), style)
        if key not in self._cache:
            row = (1, 8, 15, 15, 1, 8, 15)[theme]
            column = 4 if style == 0 else style
            walls = {"wall": (column, row), "wall_top": (column, row), "wall_bottom": (column, row),
                     "wall_left": (0, row + 1 + style % 2), "wall_right": (5, row + 1 + style % 2),
                     "wall_tl": (0, row), "wall_tr": (5, row),
                     "wall_bl": (0, row + 3), "wall_br": (5, row + 3),
                     "wall_inner_ul": (1, row + 5), "wall_inner_dl": (2, row + 5),
                     "wall_inner_dr": (3, row + 5), "wall_inner_ur": (4, row + 5),
                     "wall_pillar": (2, row + 3)}
            if kind.startswith("floor"):
                icon = pygame.Surface((8, 8), pygame.SRCALPHA)
                icon.fill(((23, 19, 29), (31, 40, 57), (15, 28, 31), (22, 23, 32),
                           (34, 24, 26), (24, 32, 49), (18, 35, 36))[theme])
                if kind != "floor":
                    idx = int(kind[-1]) if kind[-1].isdigit() else 1
                    prop = self._crop(atlas, ((1 + idx % 4) * 8, (row + 1) * 8, 8, 8))
                    prop.set_alpha(115)
                    icon.blit(prop, (0, 0))
            elif kind in walls:
                x, y = walls[kind]
                icon = self._crop(atlas, (x * 8, y * 8, 8, 8), transparent=False)
            else:
                icon = self.sprite(kind)
            if theme==3:
                icon=icon.copy()
                for y in range(8):
                    for x in range(8):
                        p=icon.get_at((x,y))
                        if p.g>35 and p.g>p.r*1.15 and p.g>p.b*.95:
                            shade=round(p.g*.8)
                            icon.set_at((x,y),(shade,shade+3,min(255,shade+13),p.a))
            self._cache[key] = self._scale(icon, scale)
        return self._cache[key]

    def connected_wall(self, opened, variant=0, scale=1, style=0):
        """Join native wall halves using all eight floor neighbours.

        Bits are left, right, up, down, upper-left, upper-right, lower-left,
        lower-right. A shared wall can expose both sides, and a junction can
        have two vertical legs: neither case fits a single corner sprite.
        """
        theme, scale, style = int(variant) % 7, max(1, int(scale)), int(style) % 4
        key = ('connected_wall', opened, theme, scale, style)
        if key not in self._cache:
            left, right, up, down, ul, ur, dl, dr = (
                bool(opened & (1 << bit)) for bit in range(8))
            if left and right and up and down:
                icon = self.tile('wall_pillar', theme, style=style)
            else:
                icon = pygame.Surface((8, 8), pygame.SRCALPHA)
                icon.fill(self.tile('wall_tl', theme).get_at((0, 0)))
                horizontal = up or down
                for x, side, upper, lower, vertical, corner in (
                        (0, left, ul, dl, 'wall_right', 'wall_br'),
                        (4, right, ur, dr, 'wall_left', 'wall_bl')):
                    above = not up and (side or upper)
                    below = not down and (side or lower)
                    half = pygame.Rect(x, 0, 4, 8)
                    if below:
                        icon.blit(self.tile(vertical, theme, style=style), half, half)
                        if horizontal:
                            top = pygame.Rect(x, 0, 4, 4)
                            icon.blit(self.tile('wall_top', theme, style=style), top, top)
                    elif horizontal:
                        icon.blit(self.tile('wall_top', theme, style=style), half, half)
                    elif above:
                        icon.blit(self.tile(corner, theme, style=style), half, half)
            self._cache[key] = self._scale(icon, scale)
        return self._cache[key]

    def decoration(self, name, scale=1, variant=0):
        """Native multi-cell scenery, kept separate from logical tile collision."""
        scale = max(1, int(scale))
        atlas_name = self.terrain_atlas(variant)
        key = ("decoration", name, scale, atlas_name)
        if key not in self._cache:
            rect = pygame.Rect(DECORATIONS.get(name, DECORATIONS["grass"]))
            atlas = self._atlas(atlas_name)
            if atlas is None or not atlas.get_rect().contains(rect):
                return self.sprite("missing", scale)
            image = pygame.Surface(rect.size, pygame.SRCALPHA)
            image.blit(atlas, (0, 0), rect)
            if atlas_name == 'tiles':
                image.set_colorkey(BACKGROUND)
            if scale > 1:
                image = pygame.transform.scale(image, (rect.width * scale, rect.height * scale))
            self._cache[key] = image
        return self._cache[key]

    def scroll(self, rarity='Commun', scale=1):
        # Four native scrolls, ordered by tier, on row 2 of the Wizard atlas.
        column={'Commun':0,'Rare':1,'Épique':2,'Légendaire':3}.get(rarity,0)
        scale=max(1,int(scale))
        key=('scroll',column,scale)
        if key not in self._cache:
            atlas=self._atlas('wizard')
            source=atlas.subsurface((column*16,32,16,16)) if atlas is not None else self._placeholder('book')
            self._cache[key]=pygame.transform.scale(source,(8*scale,8*scale))
        return self._cache[key]

    def atlas_icon(self, atlas_name, rect, scale=1):
        """Cache an explicit native UI crop, preserving its colours and alpha."""
        rect=tuple(rect); scale=max(1,int(scale))
        key=('atlas_icon',atlas_name,rect,scale)
        if key not in self._cache:
            atlas=self._atlas(atlas_name)
            if atlas is not None and atlas.get_rect().contains(pygame.Rect(rect)):
                source=atlas.subsurface(rect).copy()
            else:
                self.missing.add((atlas_name,rect))
                source=self._placeholder('missing')
            self._cache[key]=pygame.transform.scale(source,(8*scale,8*scale))
        return self._cache[key]

    def item(self, item, scale=1, *, phase=0):
        """Native pixels under non-destructive rarity and magical veils."""
        rarity=getattr(item,'rarity','Commun')
        colors={'Rare':(75,168,255),'Épique':(192,100,247),'Légendaire':(255,201,87)}
        equipment=getattr(item,'slot',None) in ('weapon','armor','accessory')
        from ..core.rules import is_magic_item
        magical=equipment and is_magic_item(item)
        if (rarity not in colors or not equipment) and not magical:
            return self.base_item(item,scale)
        base=self.base_item(item,2)
        frame=int(phase*8)%16
        scale=max(1,int(scale))
        key=(id(base),rarity,magical,frame,scale)
        if key not in self._glints:
            icon=pygame.Surface((16,16),pygame.SRCALPHA)
            icon.blit(base,(0,0))
            for y in range(16):
                for x in range(16):
                    pixel=icon.get_at((x,y))
                    if not pixel.a: continue
                    rgb=list(pixel[:3])
                    if magical:
                        # A translucent blue wash preserves the source artwork;
                        # unlike the old palette replacement it keeps hue,
                        # highlights and every native alpha value intact.
                        blue=(56,142,255)
                        alpha=.16+.05*((frame+x+y)%16)/15
                        if max(rgb)<45: alpha*=.35
                        rgb=[round(value*(1-alpha)+color*alpha) for value,color in zip(rgb,blue)]
                    if rarity in colors and equipment:
                        tint=colors[rarity]
                        band=(x+y-frame*2)%32
                        shine=max(0,1-abs(band-8)/5)
                        alpha=.10+.24*shine
                        if max(rgb)<55: alpha*=.25
                        rgb=[round(value*(1-alpha)+color*alpha) for value,color in zip(rgb,tint)]
                    icon.set_at((x,y),(*rgb,pixel.a))
            self._glints[key]=pygame.transform.scale(icon,(8*scale,8*scale))
            if len(self._glints)>384: self._glints.popitem(last=False)
        self._glints.move_to_end(key)
        return self._glints[key]

    def base_item(self, item, scale=1):
        if hasattr(item, 'sid'):
            return self.scroll(item.rarity, scale)
        kind = _normalise(getattr(item, "slot", getattr(item, "type", "")))
        name = _normalise(getattr(item, "name", item))
        name = re.sub(r' \+\d+$', '', name)
        native = native_item_art(name)
        if native:
            atlas_name, rect = native
            key = ('native_item', atlas_name, rect, max(1, int(scale)))
            if key not in self._cache:
                atlas = self._atlas(atlas_name)
                if atlas is not None and atlas.get_rect().contains(pygame.Rect(rect)):
                    icon = atlas.subsurface(rect).copy()
                    size = 8 * max(1, int(scale))
                    self._cache[key] = pygame.transform.scale(icon, (size, size))
            if key in self._cache:
                return self._cache[key]
        # The equipment sheet is an 11 x 7 atlas of transparent 16 px cells.
        groups = (
            (('bouclier', 'pavois', 'targe', 'egide'), [(5,1),(6,1),(7,1),(8,1),(9,1)]),
            (('hache',), [(8,0),(9,0),(10,0),(0,1),(1,1)]),
            (('marteau', 'massette', 'massue'), [(2,1),(3,1),(4,1),(5,2)]),
            (('couteau', 'dague', 'griffe'), [(1,0),(1,2),(2,2)]),
            (('epieu', 'lance', 'pique'), [(6,0),(7,0),(1,3)]),
            (('sceptre', 'baton', 'relique'), [(2,3),(3,3),(4,3),(5,3),(6,3),(7,3)]),
            (('arc',), [(10,1),(0,2)]),
            (('epee', 'lame', 'rapiere', 'tranche'), [(0,0),(2,0),(3,0),(4,0),(5,0),(8,2),(9,2),(0,3)]),
            (('couronne',), [(4,4)]),
            (('heaume', 'casque', 'chapeau'), [(3,4),(8,4)]),
            (('bottes',), [(0,4),(5,4),(9,4),(2,5)]),
            (('cuissots', 'pantalon'), [(1,4),(6,4),(10,4),(3,5)]),
            (('plastron', 'cuirasse', 'armure', 'armature', 'cotte', 'haubert'), [(2,4),(7,4),(0,5),(4,5)]),
            (('cape', 'manteau', 'voile'), [(1,5)]),
            (('potion', 'elixir', 'fiole', 'ether', 'tonique', 'panacee', 'rosee'), [(9,3),(10,3)]),
            (('poudre',), [(6,5),(10,5)]),
        )
        choices = next((cells for words, cells in groups if any(word in name for word in words)), None)
        if choices is None and kind == 'weapon': choices = [(0,0),(2,0),(4,0)]
        if choices:
            seed = zlib.crc32(name.encode('utf-8'))
            cell = choices[seed % len(choices)]
            key = ('item', cell, max(1,int(scale)))
            if key not in self._cache:
                atlas = self._atlas('items')
                if atlas is None: return self.sprite(kind or 'potion',scale)
                icon = atlas.subsurface((cell[0]*16,cell[1]*16,16,16)).copy()
                size=8*max(1,int(scale))
                self._cache[key]=pygame.transform.scale(icon,(size,size))
            return self._cache[key]
        if kind in ("weapon", "armor", "accessory"):
            icon = kind
            if kind == "weapon":
                icon = "bow" if "arc" in name else "staff" if any(k in name for k in ("baton", "sceptre")) else "weapon"
        elif any(k in name for k in ("potion", "elixir", "tonique", "baume", "remede")) or hasattr(item, "effect"):
            icon = "mana" if any(k in name for k in ("mana", "sort", "ether")) else "potion"
        elif any(k in name for k in ("fragment", "essence")):
            icon = "fragment"
        else:
            icon = "book"
        return self.sprite(icon, scale)

    def font(self, size):
        size = max(6, int(size))
        if size not in self._fonts:
            if not pygame.font.get_init():
                pygame.font.init()
            path = pygame.font.match_font("consolas,dejavusansmono,couriernew,monospace")
            self._fonts[size] = pygame.font.Font(path, size)
        return self._fonts[size]

    def display_font(self,size):
        """Reserve the supplied decorative face for the title logo."""
        key=('display',int(size))
        if key not in self._fonts:
            path=self.root/'DungeonFont.ttf'
            self._fonts[key]=pygame.font.Font(str(path),int(size)) if path.is_file() else self.font(size)
        return self._fonts[key]
