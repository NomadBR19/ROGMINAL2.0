"""Small keyboard-accessible, pixel-aligned UI toolkit."""
from dataclasses import dataclass
from collections import OrderedDict
import math
import re
import pygame
from .skin import DungeonSkin

BG = (12, 14, 23)
PANEL = (25, 24, 31)
EDGE = (104, 73, 55)
TEXT = (225, 222, 210)
MUTED = (139, 151, 163)
GOLD = (225, 184, 101)
GREEN = (127, 192, 152)
RED = (218, 109, 119)
BLUE = (120, 175, 220)
PURPLE = (184, 137, 209)
RARITY = {'Commun': TEXT, 'Rare': BLUE, 'Épique': PURPLE, 'Légendaire': GOLD, 'Étrange': GREEN}


def clean(value):
    return re.sub(r'\x1b\[[0-9;]*[mHJ]', '', str(value)).replace('♥', '+').replace('▲', '+').replace('▼', '-')


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    value: object
    tip: str = ''
    enabled: bool = True


class UI:
    WHEEL_REPEAT_MS = 90

    def __init__(self, assets):
        self.assets = assets
        self.buttons = []
        self.focus = 0
        self.mouse = (-1, -1)
        self.hover_tip = ''
        self.hover_owner = None
        self.surface = None
        self._frames = {}
        self._skin = DungeonSkin(assets.root)
        self._text_cache = OrderedDict()
        self._translucent_panels = OrderedDict()
        self._pagination = {}
        self._last_wheel = None
        self.hud_regions = []
        self._tip_identity = None
        self._tip_since = 0
        self.elapsed = 0

    def frame(self,size,style='window',accent=None,opacity=255):
        """Cache native rails/corners separately from the fixed-size jewel."""
        key=(tuple(size),style,accent,opacity)
        if key not in self._frames:
            result=self._skin.frame(size,style,accent)
            if opacity != 255:
                result.set_alpha(opacity)
            self._frames[key]=result
            if len(self._frames)>128:
                self._frames={key:result}
        return self._frames[key]

    def begin(self, surface, mouse=(-1, -1)):
        self.surface = surface
        self.buttons = []
        self.mouse = mouse
        self.hover_tip = ''
        self.hover_owner = None
        self.hud_regions = []
        self.clear_pagination()

    def clear_pagination(self):
        """An overlay owns pagination as well as its visible buttons."""
        self._pagination.clear()

    def pagination(self, rect, owner, count, size, command, change, attribute='page', wheel_rect=None):
        """Register one bounded page controller shared by buttons and the wheel."""
        r = pygame.Rect(rect)
        last = max(0, (count - 1) // size)
        old = getattr(owner, attribute)
        page = max(0, min(last, old))
        if page != old:
            change(page - old)
        self._pagination[command] = (owner, attribute, last, change,
                                     pygame.Rect(wheel_rect) if wheel_rect is not None else None)
        counter_width = 40 if r.width < 250 else 56
        width = (r.width - counter_width) // 2
        self.button((r.x, r.y, width, r.height), 'Page précédente', (command, -1),
                    enabled=page > 0, text_size=9,
                    tip='Page précédente · molette vers le haut')
        self.text(f'{page + 1}/{last + 1}', r.x + width + 8, r.y + (r.height - 10)//2,
                  MUTED, 10, counter_width - 12)
        self.button((r.right - width, r.y, width, r.height), 'Page suivante', (command, 1),
                    enabled=page < last, text_size=9,
                    tip='Page suivante · molette vers le bas')

    def change_page(self, value, from_wheel=False):
        if not isinstance(value, tuple) or len(value) != 2 or value[0] not in self._pagination:
            return False
        owner, attribute, last, change, _ = self._pagination[value[0]]
        if not from_wheel:
            self._last_wheel = None
        old = getattr(owner, attribute)
        direction = (value[1] > 0) - (value[1] < 0)
        page = max(0, min(last, old + direction))
        if page != old:
            change(page - old)
        return True

    def scroll_pages(self, delta):
        if not self._pagination:
            return False
        command = next(iter(self._pagination))
        for candidate, (_, _, _, _, region) in self._pagination.items():
            if region is not None and region.collidepoint(self.mouse):
                command = candidate
                break
        direction = (delta > 0) - (delta < 0)
        if not direction:
            return True
        owner, attribute, _, _, _ = self._pagination[command]
        now = pygame.time.get_ticks()
        if self._last_wheel is not None:
            previous_owner, previous_attribute, previous_direction, previous_at = self._last_wheel
            if (owner is previous_owner and attribute == previous_attribute
                    and direction == previous_direction
                    and 0 <= now - previous_at < self.WHEEL_REPEAT_MS):
                return True
        # Keep this across redraws: a duplicate can arrive in the next frame.
        # Ignored echoes do not extend the delay during continuous scrolling.
        self._last_wheel = (owner, attribute, direction, now)
        self.change_page((command, -direction), from_wheel=True)
        return True

    def text(self, text, x, y, color=TEXT, size=12, max_width=None):
        # Cache the finished label, including clipping. Coordinates do not affect
        # its pixels; changing values, colours and widths each get their own key.
        key = (str(text), tuple(pygame.Color(color)), size, max_width)
        result = self._text_cache.get(key)
        if result is None:
            font = self.assets.font(size)
            text = clean(text)
            if max_width is not None:
                while text and font.size(text)[0] > max_width:
                    text = text[:-2] + '…' if len(text) > 2 else ''
            result = font.render(text, False, color)
            self._text_cache[key] = result
            if len(self._text_cache) > 512:
                self._text_cache.popitem(last=False)
        else:
            self._text_cache.move_to_end(key)
        self.surface.blit(result, (int(x), int(y)))
        return result.get_height()

    def wrap(self, text, x, y, width, color=TEXT, size=12, max_lines=100):
        font = self.assets.font(size)
        lines = []
        for para in clean(text).split('\n'):
            line = ''
            for word in para.split(' '):
                candidate = (line + ' ' + word).strip()
                if font.size(candidate)[0] > width and line:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        for i, line in enumerate(lines[:max_lines]):
            self.text(line, x, y + i * (size+3), color, size, width)
        return min(len(lines), max_lines)*(size+3)

    @staticmethod
    def _panel_style(rect):
        if rect.h <= 32:
            return 'button'
        if rect.h >= 90:
            return 'window' if rect.w >= 100 else 'slot'
        return 'panel'

    def panel(self, rect, color=PANEL, border=EDGE, style=None):
        r = pygame.Rect(rect)
        pygame.draw.rect(self.surface, color, r.inflate(-2,-2))
        self.surface.blit(self.frame(r.size,style or self._panel_style(r),
                                     None if border == EDGE else border),r)
        return r

    def translucent_panel(self, rect, opacity=220):
        r=pygame.Rect(rect)
        key=(r.size,opacity)
        layer = self._translucent_panels.get(key)
        if layer is None:
            layer=pygame.Surface(r.size,pygame.SRCALPHA)
            pygame.draw.rect(layer,(12,14,23,opacity),layer.get_rect().inflate(-2,-2))
            frame=self.frame(r.size,self._panel_style(r)).copy()
            frame.set_alpha(max(90,opacity))
            layer.blit(frame,(0,0))
            self._translucent_panels[key] = layer
            if len(self._translucent_panels) > 64:
                self._translucent_panels.popitem(last=False)
        else:
            self._translucent_panels.move_to_end(key)
        self.surface.blit(layer,r)
        return r

    def button(self, rect, label, value, tip='', enabled=True, accent=None, color=None, skin=True, text_size=12):
        r = pygame.Rect(rect)
        idx = len(self.buttons)
        hovered = r.collidepoint(self.mouse)
        active = enabled and (hovered or idx == self.focus)
        if skin:
            pygame.draw.rect(self.surface,(49,34,32) if active else (29,25,30),r.inflate(-2,-2))
            self.surface.blit(self.frame(r.size,'button',opacity=255 if active else 185 if enabled else 85),r)
        else:
            pygame.draw.rect(self.surface,(41,32,36) if active else (23,22,29),r)
            pygame.draw.rect(self.surface,(85,62,49) if active or accent else (43,36,37),r,1)
            if accent or active:
                pygame.draw.line(self.surface,accent or GOLD,(r.x+2,r.y+3),(r.x+2,r.bottom-4))
        label_width=min(r.w-16,self.assets.font(text_size).size(clean(label))[0])
        text_x=r.x+(r.w-label_width)//2 if skin else r.x+8
        self.text(label,text_x,r.y+(r.h-text_size)//2,
                  (color or accent or TEXT) if enabled else MUTED,text_size,r.w-16)
        self.buttons.append(Button(r, label, value, tip, enabled))
        if hovered and tip:
            self.hover_tip = tip

    def action_button(self,rect,label,value,tip='',enabled=True,emphasis=False):
        """A compact combat command with a keycap and optional emphasis."""
        r=pygame.Rect(rect)
        hovered=r.collidepoint(self.mouse)
        active=enabled and (hovered or len(self.buttons)==self.focus)
        key=(r.size,'action',active,enabled)
        if key not in self._frames:
            self._frames[key]=self._skin.action_face(r.size,active,enabled)
            if len(self._frames)>128:
                self._frames={key:self._frames[key]}
        self.surface.blit(self._frames[key],r)
        if enabled and emphasis:
            pygame.draw.rect(self.surface,GOLD,r.inflate(-2,-2),1)
        badge=pygame.Rect(r.x+5,r.centery-9,16,16)
        pygame.draw.rect(self.surface,(20,19,28),badge)
        edge=(GOLD if active or emphasis else EDGE) if enabled else (66,64,70)
        pygame.draw.rect(self.surface,edge,badge,1)
        shortcut=str(value).upper()
        key_width,key_height=self.assets.font(10).size(shortcut)
        self.text(shortcut,badge.centerx-key_width//2,badge.centery-key_height//2,
                  TEXT if enabled else MUTED,10)
        width,height=self.assets.font(12).size(clean(label))
        available=r.w-30
        x=r.x+25+(available-min(width,available))//2
        y=r.centery-height//2-1
        self.text(label,x,y+1,(24,16,27),12,available)
        self.text(label,x,y,(GOLD if emphasis else (255,255,255)) if enabled else MUTED,12,available)
        self.buttons.append(Button(r,label,value,tip,enabled))
        if hovered and tip:
            self.hover_tip=tip

    def bar(self, rect, current, maximum, color=GREEN):
        r = pygame.Rect(rect)
        pygame.draw.rect(self.surface, (37, 38, 48), r)
        fill = r.copy()
        fill.width = round(r.w * max(0, min(1, current/max(1, maximum))))
        pygame.draw.rect(self.surface, color, fill)

    def segmented_bar(self, rect, current, maximum, color, segments=12):
        r=pygame.Rect(rect)
        for i in range(segments):
            x=r.x+round(i*r.w/segments)
            width=max(1,round((i+1)*r.w/segments)-round(i*r.w/segments)-1)
            ratio=max(0,min(1,current/max(1,maximum)*segments-i))
            pygame.draw.rect(self.surface,(35,37,48),(x,r.y,width,r.h))
            if ratio:
                pygame.draw.rect(self.surface,color,(x,r.y,max(1,round(width*ratio)),r.h))
                pygame.draw.line(self.surface,tuple(min(255,c+35) for c in color),(x,r.y),(x+max(0,round(width*ratio)-1),r.y))

    def vitals(self, player, pos=(10,32), translucent=False):
        from ..core import rules
        x,y=pos
        if translucent:
            self.translucent_panel((x,y,136,42),opacity=65)
        else:
            self.panel((x,y,136,42))
        left,limit=rules._spell_casts_left(player),rules._spell_cast_limit(player)
        self.text(f'PV {player.hp}/{player.max_hp}',x+7,y+5,TEXT,10)
        self.segmented_bar((x+7,y+17,122,5),player.hp,player.max_hp,RED)
        self.text(f'Mana {left}/{limit}',x+7,y+24,BLUE,10)
        self.segmented_bar((x+75,y+27,54,5),left,limit,BLUE,segments=max(1,min(12,limit)))
        if pygame.Rect(x,y,136,42).collidepoint(self.mouse):
            self.hover_tip='Mana : recharge à la première visite d’un étage inconnu, ou avec une potion. Les retours ne rechargent pas.'

    def enchantment_frame(self, item, rect):
        """Blue pulse and moving glints, without surfaces or gameplay mutations."""
        from ..core.enchantments import bonuses
        if not bonuses(item):
            return
        rect = pygame.Rect(rect)
        pulse = (math.sin(self.elapsed*4)+1)/2
        color = (55+round(35*pulse), 130+round(70*pulse), 255)
        pygame.draw.rect(self.surface, (32, 63, 116), rect.inflate(2, 2), 1)
        pygame.draw.rect(self.surface, color, rect, 1)
        perimeter = max(1, 2*(rect.width+rect.height-2))
        for offset in (0, perimeter//2):
            step = int(self.elapsed*65+offset) % perimeter
            if step < rect.width:
                point = (rect.left+step, rect.top)
            elif step < rect.width+rect.height-1:
                point = (rect.right-1, rect.top+step-rect.width+1)
            elif step < 2*rect.width+rect.height-2:
                point = (rect.right-2-(step-rect.width-rect.height+1), rect.bottom-1)
            else:
                point = (rect.left, rect.bottom-2-(step-2*rect.width-rect.height+2))
            pygame.draw.circle(self.surface, (190, 237, 255), point, 1)

    def actor(self, name, center, scale=6, phase=0):
        """Springy portrait animation shared by menus and dialogue actors."""
        self._portrait(self.assets.sprite(name,scale), center, scale, phase)

    def animated_item(self, item, center, scale=3, phase=0):
        """Treasure items use the same bounce and sway as character portraits."""
        self._portrait(self.assets.item(item,scale,phase=self.elapsed+phase), center, scale, phase)

    def animated_scroll(self, rarity, center, scale=4):
        source=self.assets.scroll(rarity,scale)
        t=self.elapsed
        # A floating page turns gently about its vertical axis and swirls in air.
        width=round(source.get_width()*(.82+.18*math.cos(t*2.1)))
        sprite=pygame.transform.scale(source,(max(1,width),source.get_height()))
        sprite=pygame.transform.rotate(sprite,math.sin(t*1.8)*16)
        x,y=center
        self.surface.blit(sprite,sprite.get_rect(center=(round(x+math.sin(t*1.2)*2),round(y+math.sin(t*2.4)*3))))

    def hero(self, player, center, scale=6):
        self._portrait(self.assets.sprite('mage' if player.mage_core else 'knight',scale), center, scale, 0)

    def _portrait(self, source, center, scale, phase):
        t=self.elapsed+phase
        bounce=max(0,math.sin(t*4.5))*3
        squash=math.sin(t*4.5+.7)*.045
        sprite=pygame.transform.scale(source,(max(1,round(source.get_width()*(1+squash))),max(1,round(source.get_height()*(1-squash)))))
        sprite=pygame.transform.rotate(sprite,math.sin(t*2.8)*4)
        cx,cy=center
        pygame.draw.ellipse(self.surface,(10,12,19),(cx-scale*3,cy+scale*3,scale*6,5))
        rect = sprite.get_rect(center=(round(cx+math.sin(t*2.2)),round(cy-bounce)))
        self.surface.blit(sprite,rect)
        return rect

    def tooltip(self):
        now=pygame.time.get_ticks()
        # The owning widget is part of the identity: equal descriptions on two
        # different objects must still observe the full dwell delay.
        owner=next((tuple(b.rect) for b in self.buttons if b.rect.collidepoint(self.mouse) and b.tip==self.hover_tip),None)
        identity=(self.hover_tip,owner or self.hover_owner)
        if not self.hover_tip or identity!=self._tip_identity:
            self._tip_identity=identity if self.hover_tip else None
            self._tip_since=now
            return
        delay=250 if self.hover_owner and self.hover_owner[0]=='temporary_effect' else 1000
        if now-self._tip_since<delay:
            return
        font=self.assets.font(11)
        lines=[]
        for paragraph in clean(self.hover_tip).split('\n'):
            row=''
            for word in paragraph.split():
                candidate=(row+' '+word).strip()
                if font.size(candidate)[0]>268 and row:
                    lines.append(row); row=word
                else: row=candidate
            lines.append(row)
        lines=lines[:15]
        width=min(284,max(58,max((font.size(line)[0] for line in lines),default=0)+16))
        height=len(lines)*14+14
        x=min(self.surface.get_width()-width-8,max(8,self.mouse[0]+10))
        y=min(self.surface.get_height()-height-8,max(8,self.mouse[1]+14))
        self.panel((x,y,width,height),(16,19,29),GOLD)
        for i,line in enumerate(lines): self.text(line,x+8,y+7+i*14,TEXT,11,width-16)

    def event(self, event):
        if not self.buttons:
            return None
        self.focus %= len(self.buttons)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, button in enumerate(self.buttons):
                if button.rect.collidepoint(self.mouse) and button.enabled:
                    self.focus = i
                    return button.value
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_TAB:
                delta = -1 if getattr(event, 'mod', 0) & pygame.KMOD_SHIFT else 1
                self.focus = (self.focus+delta) % len(self.buttons)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                b = self.buttons[self.focus]
                return b.value if b.enabled else None
        return None
