"""SDL event loop and scene orchestration; simulation only advances on input."""
import argparse
import os
from pathlib import Path
from collections import deque
import random
import time
import sys
import pygame

from .core.engine import Engine
from .core import rules
from .core.save import load_game,save_game,load_settings,save_settings,backup_game,SaveError
from .graphics.assets import AssetManager
from .graphics.world import WorldRenderer
from .graphics.effects import Effects
from .graphics.audio import AudioManager
from .ui.widgets import UI, BG, PANEL, TEXT, MUTED, GOLD, GREEN, RED, BLUE, RARITY
from .ui.dialogs import Dialogs
from .ui.management import Management
from .ui.combat import CombatUI
from .ui.casino import CasinoUI
from .ui.magic import MagicUI
from .ui.favorites import FavoritesUI
from .ui.enchantments import EnchantmentsUI
from .ui.upgrade import UpgradeUI
from .core import favorites


def number_key(event):
    """Top row (including AZERTY physical keys) and numeric keypad."""
    if event.type!=pygame.KEYDOWN: return None
    keys={getattr(pygame,f'K_KP{i}'):i for i in range(10)}
    if event.key in keys: return keys[event.key]
    if pygame.K_0<=event.key<=pygame.K_9: return event.key-pygame.K_0
    scan=getattr(event,'scancode',-1)
    if 30<=scan<=39: return (scan-29)%10
    char=getattr(event,'unicode','')
    return int(char) if char in '0123456789' and len(char)==1 else None


class App:
    def __init__(self, seed=None, debug_all=False):
        pygame.init()
        default_dir=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'ROGMINAL' if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]/'user_data'
        self.data_dir=Path(os.environ.get('ROGMINAL_DATA_DIR',str(default_dir)))
        if debug_all:
            self.data_dir=self.data_dir/'debug-all'
        self.save_path=self.data_dir/'save.json'
        self.backup_path=self.data_dir/'save.previous.json'
        self._backup_on_next_save=False
        self._new_game_origin='title'
        self._replace_confirmed=False
        self.settings_path=self.data_dir/'settings.json'
        self.defaults={'scale':2,'fullscreen':False,'music_volume':0.5,'sfx_volume':0.7,'animation_speed':1.0,'ambience_intensity':1.0,'map_zoom':16.0,'view_revision':0}
        self.settings=load_settings(self.settings_path,self.defaults)
        if self.settings['view_revision']<3:
            self.settings['map_zoom']=16
            self.settings['view_revision']=3
        self.fullscreen=self.settings['fullscreen']
        scale=self.settings['scale']
        self.window = pygame.display.set_mode((0,0) if self.fullscreen else (640*scale,360*scale),pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE)
        pygame.display.set_caption('ROGMINAL — Les profondeurs du Seuil')
        pygame.key.set_repeat(220,130)
        self.canvas = pygame.Surface((640, 360))
        self.upgrade=UpgradeUI()
        self._display_surface = None
        self.assets = AssetManager()
        self._title_logo=self.assets.display_font(42).render('R O G M I N A L',False,GOLD)
        self.ui = UI(self.assets)
        self.dialogs = Dialogs()
        self.management = Management()
        self.battle = CombatUI()
        self.casino = CasinoUI()
        self.magic = MagicUI()
        self.favorites = FavoritesUI()
        self.enchantments = EnchantmentsUI()
        self.world = WorldRenderer(self.assets,tile_size=self.settings['map_zoom'])
        self.effects = Effects()
        self.audio = AudioManager()
        self.audio.set_volumes(self.settings['music_volume'],self.settings['sfx_volume'])
        self.effects.speed=self.settings['animation_speed']
        self._music_cue = None
        self.clock = pygame.time.Clock()
        self.engine = None
        self.seed = seed
        self.scene = 'title'
        self.running = True
        self.elapsed = 0
        self.last_move = 0
        self.notice = ''
        self.notice_until = 0
        self.loot_notices=[]
        self.viewport = pygame.Rect(0, 26, 640, 310)
        self.destination = pygame.Rect(0, 0, 1280, 720)
        self.title_floor = rules.Floor(0,graphical=True)
        self.title_floor.discovered = {(x, y) for y in range(rules.MAP_H) for x in range(rules.MAP_W)}
        self.title_player = rules.Player('Voyageur')
        self.options_return='title'
        self.last_save=0
        self._last_save_attempt=0
        self._save_retry_after=0
        self._save_dirty=False
        self.autosave_enabled=False
        self.transition=0
        self._transition_duration=.25
        self._transition_source=None
        self._transition_veil=pygame.Surface((640,360),pygame.SRCALPHA)
        self._title_veil=pygame.Surface((640,360),pygame.SRCALPHA)
        self._title_veil.fill((8,10,18,190))
        self._modal_shade=pygame.Surface((640,360),pygame.SRCALPHA)
        self._modal_shade.fill((4,5,10,190))
        self.pending_state=None
        self._held_menu_keys=set()
        self._walk_route=deque()
        self._walk_floor=None
        self._walk_target=None
        self._walk_combat=False
        self._next_walk_at=0
        self._map_click=None
        self._map_click_at=-1000

    def start(self, state=None, klass=None, choose_starter=True):
        self._backup_on_next_save=False
        self.cancel_walk()
        self._map_click=None
        if self.engine and self.engine._runner:
            self.engine._runner.close()
        self.engine = Engine(seed=self.seed)
        self.engine.start(state)
        if klass:
            # Class choice is made before the first village frame. Preserve the
            # engine's isolated random stream for the Mage's starter scroll.
            previous_rng=random.getstate()
            random.setstate(self.engine._rng_state)
            rules.apply_player_class_choice(self.engine.player,klass)
            self.engine._rng_state=random.getstate()
            random.setstate(previous_rng)
            if not state and klass.lower() == 'mage' and choose_starter:
                self.engine.offer_mage_starter()
        self.scene = 'game'
        self.world.reset()
        self.favorites.close()
        self.ui.focus = 0
        self.ui.buttons=[]
        self.notice=''
        self.loot_notices=[]
        self.effects.clear()
        self.begin_transition(.22,previous_frame=False)
        self._save_dirty=True
        self._last_save_attempt=self.elapsed
        self._save_retry_after=0

    def notify(self, message, color=GOLD):
        self.notice = message
        self.notice_color = color
        self.notice_until = self.elapsed + 4

    def begin_transition(self, duration=.75, previous_frame=True):
        """A short fade through black, using a snapshot of the outgoing scene."""
        self.transition=self._transition_duration=duration
        self._transition_source=self.canvas.copy() if previous_frame else None

    def draw_transition(self, dt):
        if self.transition<=0:
            self._transition_source=None
            return
        self.transition=max(0,self.transition-max(0,dt)*self.settings['animation_speed'])
        progress=1-self.transition/self._transition_duration
        if self._transition_source is not None and progress<.3:
            self.canvas.blit(self._transition_source,(0,0))
            alpha=round(255*progress/.3)
        else:
            alpha=round(255*(1-progress)/(.7 if self._transition_source is not None else 1))
        self._transition_veil.fill((0,0,0,max(0,min(255,alpha))))
        self.canvas.blit(self._transition_veil,(0,0))
        if self.transition==0: self._transition_source=None

    def possessions(self):
        from collections import Counter
        p=self.engine.player
        result=Counter()
        for item in list(p.inventory)+list(p.equipment.values()):
            if item: result[repr(item)]+=1
        for stack in rules._consumable_stacks(p): result[repr(stack['item'])]+=stack['qty']
        return result

    def _sync_terminal_scene(self):
        """Keep every gameplay screen in sync with the engine's final state."""
        if not self.engine:
            return False
        player = self.engine.player
        if player is not None and not player.is_alive() and not self.engine.done:
            self.engine.finish('dead')
        if not self.engine.done:
            return False

        target = 'death' if self.engine.result == 'dead' else 'title'
        # Once the player deliberately leaves a terminal screen, do not pull
        # them back there because the completed engine still exists.
        if self.scene in ('title', 'class_select', 'confirm_new', 'credits'):
            return False
        if self.scene == 'options' and self.options_return == 'title':
            return False
        if self.scene != target:
            self.cancel_walk()
            self.favorites.close()
            self.management.pending = None
            self.magic.pending = None
            self.ui.buttons = []
            self.scene = target
            self.begin_transition(.25, previous_frame=False)
        return True

    def advance(self, value):
        if self.casino.blocking(self.engine.request):
            return
        if self.upgrade.blocking(self.engine.request,self.elapsed*self.settings['animation_speed']):
            return
        request=self.engine.request
        if (isinstance(value,tuple) and value and value[0]=='quick_spell'
                and (request is None or request.kind!='explore')):
            self.notify('Les raccourcis de sorts sont suspendus pendant ce choix.')
            return
        self.ui.buttons=[]
        self.ui.clear_pagination()
        log_count = self.engine.presentation.log_revision
        previous=self.engine.presentation.combat
        old_pos=(self.engine.presentation.world or {}).get('player_pos')
        old_floor=self.engine.presentation.world['floor'] if self.engine.presentation.world else None
        p=self.engine.player
        before=(p.hp,p.gold,p.xp,p.level)
        before_items=self.possessions()
        enemy_hp=previous['monster'].hp if previous else None
        if request and request.kind=='open_recycling_workshop' and request.site==1703 and value in ('o','y'):
            self.management.recycle.clear()
        if (request and request.kind=='open_shop' and isinstance(value,str)
                and (value=='va' or value.startswith('vs:')
                     or (value.startswith('v') and value[1:].isdigit()))):
            self.management.sale.clear()
        self.engine.presentation.spell_events.clear()
        if previous:
            self.battle.last_action=self.elapsed
        self.engine.advance(value)
        from .ui.notifications import is_notification
        while is_notification(self.engine.request):
            panels=self.engine.presentation.panels
            if panels:
                for line in panels[-1].lines:
                    self.engine.presentation.log(line)
            self.engine.advance('')
        self._save_dirty=True
        on_stage=bool(self.engine.presentation.combat)
        upcoming=self.engine.request
        warning_before=request and request.context.get('guardian_charge')
        if (upcoming and upcoming.kind=='fight' and upcoming.context.get('guardian_charge')
                and (not warning_before or not previous)):
            self.audio.play('guardian_warn')
        if not previous and on_stage:
            self.begin_transition()
        if bool(previous)!=on_stage:
            self.effects.clear()
        added_logs=self.engine.presentation.log_revision-log_count
        new_logs=self.engine.presentation.logs[-added_logs:] if added_logs else []
        critical=any('critique' in line.lower() for line in new_logs)
        if previous and enemy_hp!=previous['monster'].hp:
            amount=enemy_hp-previous['monster'].hp
            self.effects.emit('crit' if critical else 'damage',(463,151),text=str(amount))
            self.audio.play('crit' if critical else 'attack')
            if previous['monster'].hp<=0:
                self.effects.emit('death',(463,186))
        if p.hp!=before[0]:
            self.effects.emit('heal' if p.hp>before[0] else 'damage',(160,155) if on_stage else (0,0),text=f'{p.hp-before[0]:+g}',anchor=None if on_stage else 'player')
            self.audio.play('potion' if p.hp>before[0] else 'damage')
        for sid in self.engine.presentation.spell_events:
            self.show_spell(sid, on_stage)
        self.engine.presentation.spell_events.clear()
        if p.level>before[3]:
            self.effects.emit('level',(160,160) if on_stage else (0,0),text=f'NIVEAU {p.level} !',anchor=None if on_stage else 'player')
            self.audio.play('level')
        if p.gold>before[1]:
            self.effects.emit('treasure',(160,155) if on_stage else (0,0),text=f'+{p.gold-before[1]} OR',anchor=None if on_stage else 'player')
        new_world=self.engine.presentation.world or {}
        if (isinstance(value,tuple) and value[0]=='move'
                and new_world.get('floor') is old_floor
                and new_world.get('player_pos') != old_pos):
            self.audio.play('move')
        if any('esquiv' in line.lower() for line in new_logs):
            self.effects.emit('dodge',(160,174),text='ESQUIVE')
        if new_logs:
            self.notify(new_logs[-1])
        gained=self.possessions()-before_items
        if request and request.kind=='open_shop' and p.gold<before[1]:
            self.audio.play('purchase')
        if (self.engine.request and self.engine.request.kind=='open_treasure_choice'
                and (not request or request.kind!='open_treasure_choice')):
            self.audio.play('chest')
        if self.casino.accepts(self.engine.request) and self.engine.request.context.get('item') is not None:
            gained.clear()  # The wheel reveals the prize only after it stops.
        for item in list(p.inventory)+[s['item'] for s in rules._consumable_stacks(p)]:
            if gained[repr(item)]:
                message=f'+{gained[repr(item)]} · {item.name}'
                color=RARITY.get(item.rarity,TEXT)
                self.notify(message,color)
                self.loot_notices.append((message,color,self.elapsed+4))
                self.loot_notices=self.loot_notices[-3:]
                gained[repr(item)]=0
        if self._sync_terminal_scene():
            pass
        elif self.engine.request.kind=='explore':
            if self.engine.presentation.world['floor'] is not old_floor:
                self.begin_transition()
                self.audio.play('stairs')
            if self.autosave_enabled and (request.kind!='explore' or self.engine.presentation.world['floor'] is not old_floor): self.save(False)

    def mouse(self):
        x, y = pygame.mouse.get_pos()
        scale = max(1, self.destination.width // 640)
        return ((x-self.destination.x)//scale, (y-self.destination.y)//scale)

    def fullscreen_toggle(self):
        self.fullscreen = not self.fullscreen
        scale=self.settings['scale']
        self.window = pygame.display.set_mode((0, 0) if self.fullscreen else (640*scale,360*scale), pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE)
        self.settings['fullscreen']=self.fullscreen
        self.store_settings()

    def store_settings(self):
        try: save_settings(self.settings_path,self.settings,self.defaults)
        except OSError as exc: self.notify(f'Options non enregistrées : {exc}')

    def save(self,feedback=True,force=False):
        if not self.engine or self.engine.done or self.engine.request.kind!='explore':
            if feedback: self.notify('Sauvegarde au retour à l’exploration.')
            return False
        if not feedback:
            if not self._save_dirty:
                return True
            if not force and self.elapsed < self._save_retry_after:
                return False
        self._last_save_attempt=self.elapsed
        try:
            if self._backup_on_next_save and self.save_path.exists():
                backup_game(self.save_path,self.backup_path)
            save_game(self.save_path,self.engine.state())
            self._backup_on_next_save=False
            self.last_save=self.elapsed
            self._save_dirty=False
            self._save_retry_after=0
            if feedback: self.notify('Partie sauvegardée.')
            return True
        except (OSError,ValueError) as exc:
            self._save_dirty=True
            self._save_retry_after=self.elapsed+5
            self.notify(f'Sauvegarde impossible : {exc}')
            return False

    def maybe_autosave(self):
        # Failed writes must not retry at 60 Hz. An unchanged or abandoned game
        # also needs no periodic disk write; F5 always remains an explicit retry.
        if (self.autosave_enabled and self._save_dirty
                and self.scene not in ('title','class_select','confirm_new','death','credits')
                and self.engine and not self.engine.done
                and self.engine.request.kind=='explore'
                and self.elapsed-self._last_save_attempt>=5):
            self.save(False)

    def zoom(self,direction):
        self.world.zoom_by(direction,self.ui.mouse if self.viewport.collidepoint(self.ui.mouse) else None)
        self.settings['map_zoom']=float(self.world.zoom_target)
        self.store_settings()

    def close_management(self):
        kind=self.engine.request.kind
        self.management.pending=None
        self.magic.pending=None
        while self.engine.request and self.engine.request.kind==kind and self.engine.request.mode=='ack':
            self.advance('')
        if self.engine.request and self.engine.request.kind==kind:
            self.advance('q')

    def _scroll_menu(self, delta):
        """Give the visible menu exclusive ownership of a wheel gesture."""
        if not self.engine or delta == 0:
            return False
        delta = 1 if delta > 0 else -1
        menu=(self.scene in ('workshop','craft','fragments','enchantments')
              or (self.scene=='game' and (self.favorites.visible
                  or (self.engine.request and self.engine.request.kind!='explore'))))
        if not menu:
            return False
        if self.management.pending or self.magic.pending:
            return True
        if self.ui.scroll_pages(delta):
            self.ui.buttons=[]
        return True

    def event(self, event):
        # pygame 2 emits these compatibility events alongside MOUSEWHEEL for
        # the same physical tick. Only the dedicated wheel event owns scrolling.
        if event.type in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP) and event.button in (4,5):
            return
        if event.type in (pygame.MOUSEMOTION,pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP):
            scale=max(1,self.destination.width//640)
            self.ui.mouse=((event.pos[0]-self.destination.x)//scale,(event.pos[1]-self.destination.y)//scale)
        request=self.engine.request if self.engine else None
        exploring=self.scene=='game' and request and request.kind=='explore' and not self.favorites.visible
        zoom_input=exploring and (
            event.type==pygame.MOUSEWHEEL
            or (event.type==pygame.KEYDOWN and event.key in (pygame.K_PLUS,pygame.K_EQUALS,pygame.K_KP_PLUS,pygame.K_MINUS,pygame.K_KP_MINUS))
            or (event.type==pygame.MOUSEBUTTONDOWN and (event.button in (4,5)
                or (event.button==1 and any(button.value in ('@zoom_in','@zoom_out') and button.rect.collidepoint(self.ui.mouse)
                                           for button in self.ui.buttons)))))
        combat_input=(self.scene=='game' and request and request.kind!='explore'
                      and (self.engine.presentation.combat or self._walk_combat))
        if (event.type==pygame.WINDOWFOCUSLOST or
                (event.type in (pygame.KEYDOWN,pygame.MOUSEBUTTONDOWN,pygame.MOUSEWHEEL)
                 and not zoom_input and not combat_input)):
            self.cancel_walk()
        if (event.type in (pygame.KEYDOWN,pygame.MOUSEWHEEL,pygame.WINDOWFOCUSLOST)
                or (event.type==pygame.MOUSEBUTTONDOWN and event.button!=1)):
            self._map_click=None
            self.favorites._last_click=None
            self.battle._last_click=None
        menu_keys=(pygame.K_ESCAPE,pygame.K_TAB,pygame.K_i,pygame.K_j,pygame.K_c,pygame.K_g,pygame.K_m,pygame.K_f,pygame.K_e,pygame.K_F5,pygame.K_F11)
        if event.type==pygame.KEYUP:
            self._held_menu_keys.discard(event.key)
        if event.type==pygame.WINDOWFOCUSLOST:
            self._held_menu_keys.clear()
            self.world.end_pan()
        # A release may arrive after opening a menu; never leave dragging stuck.
        if event.type==pygame.MOUSEBUTTONUP and event.button==3:
            self.world.end_pan()
        if event.type==pygame.KEYDOWN and event.key in menu_keys:
            if event.key in self._held_menu_keys: return
            self._held_menu_keys.add(event.key)
        if event.type == pygame.QUIT:
            if self.autosave_enabled and self.scene not in ('confirm_new','class_select'): self.save(False,force=True)
            self.running = False
            return
        if event.type == pygame.VIDEORESIZE and not self.fullscreen:
            self.window = pygame.display.set_mode((max(640, event.w), max(360, event.h)), pygame.RESIZABLE)
        if self.engine and self.favorites.capture_event(event,self.engine.player):
            if event.type==pygame.KEYDOWN:
                self._save_dirty=True
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self.fullscreen_toggle()
            return
        if event.type==pygame.KEYDOWN and event.key==pygame.K_F5:
            self.save(); return
        if event.type==pygame.MOUSEWHEEL:
            if event.y==0 or self._scroll_menu(event.y):
                return
        if self.scene=='game' and self.engine.request:
            req=self.engine.request
            can_favorite=req.kind=='explore' or (req.kind=='fight' and req.mode=='choice')
            if event.type==pygame.KEYDOWN and event.key==pygame.K_f and can_favorite:
                self.favorites.toggle(); self.ui.buttons=[]; return
            if self.favorites.visible:
                if event.type==pygame.KEYDOWN and event.key in (pygame.K_ESCAPE,pygame.K_TAB):
                    self.favorites.close(); self.ui.buttons=[]; return
                value=self.ui.event(event)
                if event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                    token=self.favorites.double_click(value,pygame.time.get_ticks())
                    if token is not None:
                        self.activate_favorite(token)
                        self.ui.buttons=[]
                        return
                if value is not None: self.dispatch(value)
                return
            if can_favorite and event.type==pygame.KEYDOWN:
                digit=number_key(event)
                reserved=(req.kind=='fight' and
                          (digit in (1,2,3,4) or (digit==5 and req.context.get('guardian_charge'))))
                token=None if reserved else favorites.token_for_key(self.engine.player,str(digit) if digit is not None else pygame.key.name(event.key))
                if token:
                    self.activate_favorite(token); return
        if self.scene=='game' and self.engine.request and self.engine.request.kind!='explore':
            req=self.engine.request
            close_keys={'open_inventory':(pygame.K_i,pygame.K_TAB),'journal':(pygame.K_j,pygame.K_TAB),'open_stats_interface':(pygame.K_c,pygame.K_TAB),'open_spellbook':(pygame.K_g,pygame.K_m,pygame.K_TAB),'open_spell_favorites':(pygame.K_f,pygame.K_TAB)}
            if event.type==pygame.KEYDOWN and event.key in close_keys.get(req.kind,()):
                self.close_management(); return
        if self.scene == 'game' and self.engine.request and self.engine.request.kind == 'explore':
            if event.type==pygame.KEYDOWN and event.key in (pygame.K_RETURN,pygame.K_SPACE,pygame.K_KP_ENTER):
                return
            if event.type==pygame.MOUSEBUTTONDOWN and event.button==3 and self.viewport.collidepoint(self.ui.mouse):
                self.world.begin_pan(self.ui.mouse); return
            if event.type==pygame.MOUSEMOTION:
                self.world.pan_to(self.ui.mouse)
            if event.type==pygame.MOUSEBUTTONUP and event.button==3:
                self.world.end_pan(); return
            if event.type==pygame.MOUSEWHEEL:
                self.zoom(event.y); return
            if event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                over_ui=any(button.rect.collidepoint(self.ui.mouse) for button in self.ui.buttons)
                # Vitals and notifications also cover otherwise clickable map cells.
                over_ui=over_ui or pygame.Rect(10,32,136,42).collidepoint(self.ui.mouse)
                over_ui=over_ui or any(rect.collidepoint(self.ui.mouse) for rect in self.ui.hud_regions)
                cell=None if over_ui else self.world.cell_at(self.ui.mouse)
                ticks=pygame.time.get_ticks()
                floor=self.engine.presentation.world['floor']
                identity=(id(floor),cell) if cell is not None else None
                repeated=identity is not None and identity==self._map_click and 0<=ticks-self._map_click_at<=350
                self._map_click,self._map_click_at=identity,ticks
                if repeated:
                    self._map_click=None
                    self.walk_to(cell)
                    return
                hit=None if over_ui else self.world.hit(self.ui.mouse)
                if hit and hit['kind'] in ('npcs','shops','sages','class_trainers','tutorials','icon_guides','casinos','enchanters'):
                    pos=self.engine.presentation.world['player_pos']
                    if abs(pos[0]-hit['pos'][0])+abs(pos[1]-hit['pos'][1])<=1:
                        self.engine.player.interaction_target=hit['pos']
                        self._save_dirty=True
                        self.notify('Appuyez sur E pour parler.')
                    else: self.notify('Approchez-vous pour parler.')
                    return
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_PLUS,pygame.K_EQUALS,pygame.K_KP_PLUS): self.zoom(1); return
                if event.key in (pygame.K_MINUS,pygame.K_KP_MINUS): self.zoom(-1); return
                directions = {pygame.K_z:(0,-1), pygame.K_w:(0,-1), pygame.K_UP:(0,-1), pygame.K_s:(0,1), pygame.K_DOWN:(0,1), pygame.K_q:(-1,0), pygame.K_a:(-1,0), pygame.K_LEFT:(-1,0), pygame.K_d:(1,0), pygame.K_RIGHT:(1,0)}
                if event.key in directions:
                    world=self.engine.presentation.world
                    dx,dy=directions[event.key]
                    target=(world['player_pos'][0]+dx,world['player_pos'][1]+dy)
                    self.world.resume_follow()
                    self.advance(('move', (1, directions[event.key])))
                    self.last_move = self.elapsed
                    return
                actions = {pygame.K_e:'e', pygame.K_i:'i', pygame.K_j:'j', pygame.K_c:'c', pygame.K_g:'m', pygame.K_m:'m', pygame.K_f:'f', pygame.K_TAB:'i'}
                if event.key in actions:
                    if event.key==pygame.K_e and self.at_workshop():
                        self.scene='workshop'; self.ui.focus=0; return
                    self.advance(('action', actions[event.key]))
                    return
                if event.key == pygame.K_ESCAPE:
                    self.scene = 'pause'
                    self.ui.focus = 0
                    return
                if number_key(event) is not None:
                    self.advance(('quick_spell', 10 if number_key(event)==0 else number_key(event)))
                    return
        value = self.ui.event(event)
        if event.type==pygame.MOUSEBUTTONDOWN and event.button==1 and self.scene=='game' and self.engine.request:
            command=self.battle.double_click(value,self.engine.request,pygame.time.get_ticks())
            if command:
                self.advance(command); return
            command=self.management.double_click(value,self.engine.request,pygame.time.get_ticks())
            if command:
                self.advance(command); return
        if event.type==pygame.KEYDOWN and self.scene=='game' and self.engine.request:
            req=self.engine.request
            if number_key(event) in range(1,10) and req.mode=='choice' and req.kind in ('fight','open_treasure_choice','mage_starter','open_sage_spell_offer','_cast_combat_spell','_use_combat_consumable','open_class_trainer','choose_stair_destination','choose_village_destination'):
                value=str(number_key(event))
        if value is not None:
            self.dispatch(value)
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.management.pending:
                self.management.pending=None
                return
            if self.magic.pending:
                self.magic.pending=None
                return
            if self.scene=='options':
                self.scene=self.options_return
            elif self.scene=='confirm_new':
                self.scene=self._new_game_origin
                self.ui.buttons=[]
            elif self.scene=='class_select':
                self._replace_confirmed=False
                self.scene='title'
            elif self.scene in ('enchantments','fragments','craft'):
                self.scene='workshop'
            elif self.scene in ('pause', 'credits','workshop','craft'):
                self.scene = 'game' if self.engine and not self.engine.done else 'title'
            elif self.scene == 'game' and self.engine.request:
                if self.engine.request.kind in ('open_inventory','journal','open_stats_interface','open_spellbook','open_spell_favorites'):
                    self.close_management()
                else: self.advance('' if self.engine.request.mode == 'ack' else 'q')

    def cancel_walk(self):
        self._walk_route.clear()
        self._walk_floor=None
        self._walk_target=None
        self._walk_combat=False

    def walk_to(self, target):
        from .core.navigation import route
        view=self.engine.presentation.world
        steps=route(view['floor'],view['player_pos'],target)
        if not steps:
            self.notify('Choisissez une case déjà découverte et accessible.')
            return
        self._walk_route=deque(steps)
        self._walk_floor=view['floor']
        self._walk_target=target
        self._walk_combat=False
        self._next_walk_at=self.elapsed
        self.world.resume_follow()
        self.step_walk()

    def step_walk(self):
        if self._walk_target is None:
            return
        request=self.engine.request if self.engine else None
        if self.scene!='game' or request is None or self.engine.done:
            self.cancel_walk(); return
        if self.engine.presentation.combat:
            self._walk_combat=True
            return
        if self._walk_combat and request.kind!='explore':
            return  # Finish any post-combat rewards before walking again.
        if self.favorites.visible or request.kind!='explore':
            self.cancel_walk(); return
        view=self.engine.presentation.world
        if view['floor'] is not self._walk_floor:
            self.cancel_walk(); return
        if self._walk_combat:
            from .core.navigation import route
            self._walk_route=deque(route(view['floor'],view['player_pos'],self._walk_target))
            self._walk_combat=False
            self._next_walk_at=self.elapsed+.13
        if not self._walk_route:
            self.cancel_walk(); return
        if self.elapsed<self._next_walk_at:
            return
        from .core.navigation import can_walk
        view=self.engine.presentation.world
        pos=view['player_pos']; target=self._walk_route[0]
        delta=(target[0]-pos[0],target[1]-pos[1])
        if view['floor'] is not self._walk_floor or sum(map(abs,delta))!=1 or not can_walk(view['floor'],target):
            self.cancel_walk(); return
        self._walk_route.popleft()
        hp=self.engine.player.hp
        self.advance(('move',(1,delta)))
        self._next_walk_at=self.elapsed+.13
        if self.engine.presentation.combat and not self.engine.done:
            self._walk_combat=True
            return
        if (self.engine.request is None or self.engine.request.kind!='explore'
                or self.engine.presentation.world['player_pos']!=target or self.engine.player.hp<hp
                or not self._walk_route):
            self.cancel_walk()

    def dispatch(self, value):
        if self.ui.change_page(value):
            self.ui.buttons=[]
            return
        if value=='@fragments':
            self.scene='fragments'; self.magic.page=0; return
        if isinstance(value,tuple) and value[0]=='@fragment_convert' and self.scene=='fragments':
            from .core.services import convert_fragments
            okay,message=convert_fragments(self.engine.player,value[1],value[2])
            self.notify(message)
            self.ui.buttons=[]
            if okay: self._save_dirty=True
            if okay and self.autosave_enabled: self.save(False)
            return
        if self.scene=='enchantments' and self.enchantments.handle(value,self.engine.player):
            self.ui.buttons=[]
            if value[0] in ('@rune_extract','@rune_apply'): self._save_dirty=True
            if value[0] in ('@rune_extract','@rune_apply') and self.autosave_enabled: self.save(False)
            return
        if value=='@enchantments':
            self.enchantments=EnchantmentsUI()
            self.scene='enchantments'; return
        if self.engine and self.favorites.handle(value,self.engine.player):
            if value[0] in ('@favorite_remove','@favorite_unbind'): self._save_dirty=True
            self.ui.buttons=[]; return
        if isinstance(value,tuple) and value[0]=='@favorite_use':
            self.activate_favorite(value[1]); return
        if isinstance(value,tuple) and value[0]=='@favorite_consumable':
            favorites.toggle_consumable(self.engine.player,value[1])
            self._save_dirty=True
            return
        if value=='f' and self.scene=='game' and self.engine.request.kind=='fight':
            self.favorites.toggle(); return
        if isinstance(value,tuple) and value[0]=='@window':
            request=self.engine.request
            if request.kind in ('open_inventory','journal','open_stats_interface','open_spellbook','open_spell_favorites'):
                self.advance('' if request.mode=='ack' else 'q')
                if self.engine.request and self.engine.request.kind=='explore':
                    self.advance(('action',value[1]))
                    self.ui.focus=0
            return
        if value=='@pause':
            self.scene='pause'; self.ui.buttons=[]; return
        if value=='@save': self.save(); return
        if value=='@continue':
            try:
                state=load_game(self.save_path)
                if not state['player'].class_chosen:
                    self.pending_state=state
                    self.scene='class_select'
                    self.ui.buttons=[]
                else: self.start(state)
            except (OSError,ValueError) as exc: self.notify(f'Lecture impossible : {exc}')
            return
        if value=='@options':
            self.options_return=self.scene; self.scene='options'; self.ui.buttons=[]; return
        if value=='@options_back': self.scene=self.options_return; return
        if isinstance(value,tuple) and value[0]=='@setting':
            key,delta=value[1:]
            if key=='scale':
                self.settings[key]=1+(self.settings[key]%3)
                if not self.fullscreen:
                    s=self.settings[key]; self.window=pygame.display.set_mode((640*s,360*s),pygame.RESIZABLE)
            elif key=='animation_speed': self.settings[key]=max(.5,min(2,self.settings[key]+delta))
            else: self.settings[key]=max(0,min(1,round(self.settings[key]+delta,2)))
            self.effects.speed=self.settings['animation_speed']
            self.audio.set_volumes(self.settings['music_volume'],self.settings['sfx_volume'])
            self.store_settings(); return
        if value in ('@zoom_in','@zoom_out'):
            self.zoom(1 if value=='@zoom_in' else -1); return
        if self.magic.handle(value):
            self.ui.buttons=[]
            return
        if isinstance(value,tuple) and value[0]=='@spell_delete':
            self.magic.pending=(value[1],value[2])
            self.ui.buttons=[]
            self.ui.clear_pagination()
            return
        if isinstance(value,tuple) and value[0]=='@spell_confirm':
            self.magic.pending=None; self.advance(value[1]); return
        if isinstance(value,tuple) and value[0]=='@spell_cancel':
            self.magic.pending=None; return
        if value=='@workshop':
            self.scene='workshop'; return
        if value=='@recycle':
            self.scene='game'; self.advance(('action','e')); return
        if value=='@upgrade':
            self.scene='game'
            self.engine.player.enchanter_action='upgrade'
            self.advance(('action','e')); return
        if value=='@enchant':
            self.scene='craft'; return
        if value=='@craft':
            from .core import magic
            ok,message=magic.craft(self.engine.player,self.magic.form,self.magic.essence)
            self.magic.message=message
            if ok:
                self._save_dirty=True
                self.effects.emit('spell',(320,180),form=self.magic.form,essence=self.magic.essence)
                self.audio.play('spell')
            return
        if self.battle.handle(value):
            self.ui.buttons=[]
            return
        if isinstance(value,tuple) and value[0]=='@execute_confirm':
            self.management.pending=None
            if isinstance(value[1],str) and value[1].startswith('vs:'):
                self.management.sale.clear()
            self.advance(value[1])
            return
        if self.management.handle(value):
            self.ui.buttons=[]
            return
        if self.dialogs.handle(value):
            self.ui.buttons=[]
            return
        if value == '@new':
            self.pending_state=None
            self._replace_confirmed=False
            self._new_game_origin=self.scene
            self.scene='confirm_new' if self.save_path.is_file() else 'class_select'
            self.ui.focus=0
            self.ui.buttons=[]
        elif value == '@cancel_new':
            self.scene=self._new_game_origin
            self.ui.buttons=[]
        elif value == '@confirm_new' and self.scene=='confirm_new':
            self._replace_confirmed=True
            self.scene='class_select'
            self.ui.focus=0
            self.ui.buttons=[]
        elif isinstance(value,tuple) and value[0]=='@class':
            state=self.pending_state
            self.pending_state=None
            self.start(state,klass=value[1])
            self._backup_on_next_save=(state is None and self._replace_confirmed)
            self._replace_confirmed=False
        elif value == '@quit':
            if self.autosave_enabled: self.save(False,force=True)
            self.running = False
        elif value == '@resume':
            self.scene = 'game'
        elif value == '@title':
            if self.autosave_enabled: self.save(False,force=True)
            self.scene = 'title'
        elif value == '@credits':
            self.scene = 'credits'
        elif value == '@fullscreen':
            self.fullscreen_toggle()
        elif isinstance(value, tuple) and value[0] == '@action':
            self.advance(('action', value[1]))
        elif self.scene == 'game':
            self.advance(value)

    def at_workshop(self):
        world=self.engine.presentation.world if self.engine else None
        if not world or self.engine.request.kind!='explore' or not world['player'].class_chosen:
            return False
        from .core.interactions import nearest_interaction
        target=nearest_interaction(world['floor'],world['player_pos'],world['player'])
        return target in getattr(world['floor'],'enchanters',set())

    def activate_favorite(self,token):
        ok,message=favorites.activate(self.engine,token,advance=self.advance)
        if ok:
            self.favorites.close()
        self.ui.buttons=[]
        if message: self.notify(message)
        self._sync_terminal_scene()

    def draw_title(self, dt):
        self.world.draw(self.canvas, self.title_floor, self.title_floor.start, self.title_player, pygame.Rect(0,0,640,360), dt)
        self.canvas.blit(self._title_veil, (0,0))
        self.canvas.blit(self._title_logo,((640-self._title_logo.get_width())//2,51))
        self.ui.text('LES PROFONDEURS DU SEUIL',231,106,MUTED,12)
        self.ui.panel((211,133,218,182))
        for i,(label,cmd) in enumerate([('Nouvelle partie','@new'),('Continuer','@continue'),('Options','@options'),('Crédits','@credits'),('Quitter','@quit')]):
            self.ui.button((227,146+i*32,186,27),label,cmd,enabled=cmd!='@continue' or self.save_path.is_file())
        self.ui.text('UN PAS. UN CHOIX. UN PEU PLUS BAS.', 210, 327, MUTED, 10)

    def show_spell(self, sid, in_combat):
        spell=rules._spell_by_id(sid)
        if not spell: return
        support=spell.kind!='combat' or sid.startswith('summon_') or sid in ('mending','greater_mending','call_of_dead')
        form='nova' if support or 'nova' in sid else 'orbe' if any(k in sid for k in ('orbe','comet','rift')) else 'trait'
        essence='givre' if any(k in sid for k in ('givre','frost','mending')) else 'vide' if any(k in sid for k in ('vide','siphon','rift','summon','dead')) else 'stellaire' if any(k in sid for k in ('stellaire','comet','arcbolt')) else 'braise'
        source=(160,167) if in_combat else (0,0)
        target=(160,167) if in_combat and support else (463,167) if in_combat else source
        self.effects.emit('spell',target,form=form,essence=essence,source=source,anchor=None if in_combat else 'player')
        self.effects.label(spell.name,(320,112) if in_combat else (0,-20),essence,anchor=None if in_combat else 'player')
        self.audio.play('spell')

    def draw_hud(self, player, floor):
        u = self.ui
        u.panel((0,0,640,26))
        u.text('ROGMINAL',8,6,GOLD,13)
        u.text('LE SEUIL' if floor.depth<0 else f'ÉTAGE {floor.depth:02}',92,7,MUTED,11)
        u.text(f'NIV {player.level}',202,6,GOLD,12)
        u.text(f'XP {player.xp}/{rules.level_xp_threshold(player)}',270,7,MUTED,11)
        u.text(f'{player.gold} OR',372,6,GOLD,12)
        for icon,count,x,color in [('key',player.normal_keys,516,TEXT),('boss_key',player.boss_keys,580,GOLD)]:
            sprite=self.assets.sprite(icon,2)
            bounds=sprite.get_bounding_rect()
            u.surface.blit(sprite,(x-bounds.x,13-bounds.centery))
            text=self.assets.font(11).render(str(count),False,color)
            u.surface.blit(text,(x+bounds.width+3,13-text.get_height()//2))
        u.panel((0,336,640,24))
        player_pos=self.engine.presentation.world['player_pos']
        hint = rules.interaction_hint(floor, player_pos)
        if not hint:
            from .core.interactions import nearest_interaction
            target=nearest_interaction(floor,player_pos,player)
            if target is not None: hint='[E] Parler / interagir'
        if self.at_workshop(): hint='[E] Enchanteur : sorts et équipement'
        u.text(hint or '[E] Interagir · [F5] Sauver',8,343,GOLD,10,220)
        u.button((250,339,130,18),'Tab  Sac & héros',('@action','i'))
        u.text('Molette : zoom',395,344,MUTED,10)
        u.button((538,339,24,18),'-','@zoom_out')
        u.button((566,339,24,18),'+','@zoom_in')
        u.button((594,339,40,18),'Esc','@pause')
        for rect,tip in [((195,0,165,26),f'ATK {player.atk:g} · DEF {player.defense:g} · CRIT {player.crit:.0%} · POUV {rules._spell_pouv(player)}. [C] Détails.')]:
            if pygame.Rect(rect).collidepoint(u.mouse): u.hover_tip=tip
        label=self.world.label(u.mouse)
        if label:
            hit=self.world.hit(u.mouse)
            u.hover_tip=label
            u.hover_owner=(hit['kind'],hit['pos'])
        u.vitals(player,translucent=True)
        if self.engine.request and self.engine.request.kind=='explore' and not self.favorites.visible:
            from .ui.status_effects import draw_effect_hud
            draw_effect_hud(u,player,floor,player_pos)

    def draw_game(self, dt):
        view = self.engine.presentation.world
        if view:
            self.world.hover_point=self.ui.mouse
            self.world.draw(self.canvas, view['floor'],view['player_pos'],view['player'],self.viewport,dt)
            self.draw_hud(view['player'],view['floor'])
        request = self.engine.request
        if self.engine.presentation.combat and request:
            self.ui.hover_tip=''
            self.ui.hover_owner=None
            handled=self.battle.draw(self.ui,request,self.engine.presentation,self.elapsed)
            if handled:
                self.effects.draw(self.canvas,self.assets)
                return
        if request and request.kind != 'explore':
            self.ui.buttons=[]
            self.ui.hover_tip=''
            self.ui.hover_owner=None
            if request.mode!='ack' or self.management.accepts(request):
                self.canvas.blit(self._modal_shade,(0,0))
            if self.casino.accepts(request):
                self.casino.draw(self.ui,request,dt,self.settings['animation_speed'])
                return
            if request.kind=='open_icon_legend':
                self.ui.panel((48,51,544,262),border=GOLD)
                self.ui.text('LES SIGNES DU DONJON',66,68,GOLD,18)
                for i,(icon,label) in enumerate([('knight','Votre personnage'),('merchant','Marchand'),('sage','Sorcier'),('trainer','Maître des arts'),('stairs','Escalier / puits'),('chest','Trésor'),('elite','Gardien'),('altar','Sanctuaire'),('casino','Casino'),('door','Porte à clé'),('healer','Villageois'),('weapon','Objet au sol')]):
                    x=66+(i%3)*174; y=108+(i//3)*37
                    self.ui.surface.blit(self.assets.sprite(icon,2),(x,y))
                    self.ui.text(label,x+23,y+4,TEXT,11,146)
                self.ui.button((432,274,142,26),'Fermer','')
                return
            if request.kind in ('open_spellbook','open_spell_favorites') and request.mode=='choice':
                self.magic.draw(self.ui,request)
                return
            if request.kind in ('open_treasure_choice','mage_starter','open_sage_spell_offer') and request.mode=='choice':
                self.battle.treasure(self.ui,request)
                return
            if request.kind=='enchant_equipment':
                self.upgrade.draw(self.ui,request,self.engine.presentation)
                return
            if self.management.accepts(request):
                self.management.draw(self.ui,request,self.engine.presentation)
            else:
                self.dialogs.draw(self.ui,request,self.engine.presentation)

    def _sync_music(self):
        cue = 'theme'
        in_menu = (self.scene in ('title','class_select','confirm_new','death','credits')
                   or (self.scene == 'options' and self.options_return == 'title'))
        if not in_menu and self.engine and not self.engine.done:
            stage = self.engine.presentation
            enemy = (stage.combat or {}).get('monster')
            if enemy is not None and enemy.name.startswith('Boss '):
                cue = 'boss'
            else:
                floor = (stage.world or {}).get('floor')
                if floor is not None and floor.depth >= 0:
                    cue = 'dungeon'
        if cue != self._music_cue:
            self._music_cue = cue
            self.audio.play_music(cue, fade_ms=440)

    def draw(self, dt):
        self._sync_terminal_scene()
        self._sync_music()
        self.canvas.fill(BG)
        self.ui.begin(self.canvas,self.mouse())
        self.ui.elapsed=self.elapsed*self.settings['animation_speed']
        self.world.animation_speed=self.settings['animation_speed']
        self.world.ambience_intensity=self.settings['ambience_intensity']
        if self.scene == 'title':
            self.draw_title(dt)
        elif self.scene=='confirm_new':
            self.ui.panel((102,90,436,178),border=GOLD)
            self.ui.text('COMMENCER UNE NOUVELLE PARTIE ?',124,112,GOLD,14)
            self.ui.wrap('Une partie existe déjà. Au premier enregistrement, une copie de cette partie sera gardée dans save.previous.json.',124,150,392,size=12)
            self.ui.button((124,224,184,26),'Annuler','@cancel_new')
            self.ui.button((322,224,194,26),'Nouvelle partie','@confirm_new')
        elif self.scene=='class_select':
            self.ui.text('CHOISISSEZ VOTRE CLASSE',156,45,GOLD,23)
            self.ui.text('Votre aventure commence au village du Seuil.',166,80,MUTED,12)
            for i,(name,sprite,klass,description) in enumerate([('Guerrier','knight','guerrier','36 PV · 10 ATK · 5 DEF\nRobuste et prêt au corps à corps.'),('Mage','mage','mage','24 PV · 6 ATK · 2 DEF\nUn grimoire et un sort de départ.')]):
                x=75+i*250
                self.ui.panel((x,109,240,194),border=RED if i==0 else BLUE)
                self.ui.actor(sprite,(x+120,152),7,phase=i)
                self.ui.text(name,x+75,194,RED if i==0 else BLUE,18)
                self.ui.wrap(description,x+16,222,210,size=11,max_lines=2)
                self.ui.button((x+15,264,210,27),'Choisir '+name,('@class',klass))
            self.ui.button((250,321,140,25),'Retour','@title')
        elif self.scene == 'credits':
            self.ui.panel((18,18,604,324))
            self.ui.text('ROGMINAL',32,32,GOLD,28)
            self.ui.wrap('Un roguelike au tour par tour.\n\nPixel art : packs TOI et Chare, egordorichev (attribution du brief).\nAucune licence fournie avec les packs.\n\nPython et pygame-ce.\n\nZQSD / WASD / flèches : déplacement.\nEntrée : choisir. Échap : retour. F11 : plein écran.',32,90,550)
            self.ui.button((32,300,130,28),'Retour','@title')
        elif self.scene == 'death':
            self.ui.panel((113,68,414,222),border=RED)
            self.ui.text('VOUS ÊTES TOMBÉ.',136,92,RED,30)
            self.ui.text('Le donjon garde votre nom.',220,143,MUTED)
            self.ui.button((220,199,200,30),'Recommencer','@new')
            self.ui.button((220,240,200,30),'Écran titre','@title')
        elif self.scene == 'pause':
            self.ui.panel((144,40,352,264))
            self.ui.text('UNE HALTE DANS LA NUIT',183,57,GOLD,24)
            for i,(label,cmd) in enumerate([('Reprendre','@resume'),('Sauvegarder [F5]','@save'),('Options','@options'),('Écran titre','@title'),('Quitter','@quit')]):
                self.ui.button((220,110+i*37,200,29),label,cmd)
        elif self.scene=='options':
            self.ui.panel((95,40,450,278),border=GOLD)
            self.ui.text('OPTIONS',117,56,GOLD,22)
            for i,(label,key) in enumerate([('Musique','music_volume'),('Effets sonores','sfx_volume'),('Vitesse animations','animation_speed'),('Ambiance visuelle','ambience_intensity')]):
                y=98+i*34
                self.ui.text(label,117,y+7,TEXT,12)
                value=f'{self.settings[key]*100:.0f}%' if key=='ambience_intensity' else f'{self.settings[key]:.1f}'
                self.ui.text(value,369,y+7,GOLD,12)
                step=.5 if key in ('animation_speed','ambience_intensity') else .1
                self.ui.button((413,y,43,28),'-',('@setting',key,-step))
                self.ui.button((468,y,43,28),'+',('@setting',key,step))
            self.ui.button((116,234,191,28),f'Fenêtre x{self.settings["scale"]}',('@setting','scale',1))
            self.ui.button((318,234,194,28),'Plein écran [F11]','@fullscreen')
            self.ui.button((363,276,149,27),'Retour','@options_back')
        elif self.scene=='workshop':
            self.ui.panel((166,40,308,304),border=BLUE)
            self.ui.text('L’ENCHANTEUR',211,51,BLUE,25)
            self.ui.actor('enchanter',(320,122),8)
            self.ui.button((185,181,270,26),'Créer un sort · fragments','@enchant',accent=BLUE)
            self.ui.button((185,212,270,26),'Fragments → bonus permanent','@fragments',accent=GOLD)
            self.ui.button((185,243,270,26),'Renforcer un objet (+n)','@upgrade',accent=GOLD)
            self.ui.button((185,274,270,26),'Enchanter / désenchanter','@enchantments',accent=BLUE)
            self.ui.button((185,305,270,26),'Retour au village','@resume')
        elif self.scene=='fragments':
            self.magic.permanents(self.ui,self.engine.player)
        elif self.scene=='enchantments':
            self.enchantments.draw(self.ui,self.engine.player)
        elif self.scene=='craft':
            self.magic.workshop(self.ui,self.engine.player)
            self.effects.draw(self.canvas,self.assets)
        else:
            self.draw_game(dt)
            if (not self.engine.presentation.combat
                    and self.engine.request.kind!='enchant_equipment'):
                self.effects.draw(self.canvas,self.assets,{'player':getattr(self.world,'player_screen',(320,180))})
            if self.favorites.visible:
                self.favorites.draw(self.ui,self.engine.player,'combat' if self.engine.presentation.combat else 'explore')
        self.loot_notices=[entry for entry in self.loot_notices if entry[2]>self.elapsed]
        if self.loot_notices and self.scene=='game':
            for i,(message,color,_) in enumerate(self.loot_notices):
                width=min(360,self.assets.font(11).size(message)[0]+20)
                # Keep loot banners clear of the right-hand effect column.
                active_hud=self.engine.request.kind=='explore' and bool(self.ui.hud_regions)
                x,y=(10,80+i*25) if active_hud else (630-width,33+i*25)
                self.ui.translucent_panel((x,y,width,23))
                self.ui.text(message,x+10,y+6,color,11,width-20)
        elif self.notice and self.elapsed < self.notice_until:
            if not self.favorites.visible and (self.scene!='game' or self.engine.request.kind=='explore'):
                width=min(472,self.assets.font(11).size(self.notice)[0]+20)
                y=308 if self.scene=='game' else 5
                self.ui.translucent_panel(((640-width)//2,y,width,23))
                self.ui.text(self.notice,(640-width)//2+10,y+6,self.notice_color,11,width-20)
        self.ui.tooltip()
        self.draw_transition(dt)
        w,h=self.window.get_size()
        scale=max(1,min(w//640,h//360))
        self.destination=pygame.Rect((w-640*scale)//2,(h-360*scale)//2,640*scale,360*scale)
        self.window.fill((0,0,0))
        if self.destination.size == self.canvas.get_size():
            output = self.canvas
        else:
            if self._display_surface is None or self._display_surface.get_size() != self.destination.size:
                self._display_surface = pygame.Surface(self.destination.size)
            pygame.transform.scale(self.canvas, self.destination.size, self._display_surface)
            output = self._display_surface
        self.window.blit(output,self.destination)
        pygame.display.flip()

    def run(self, frames=None, screenshot=None):
        count=0
        self.autosave_enabled=frames is None
        while self.running and (frames is None or count<frames):
            dt=min(self.clock.tick(60)/1000,0.1)
            self.elapsed += dt
            self.effects.update(dt)
            for event in pygame.event.get():
                self.event(event)
            self.step_walk()
            self.draw(dt)
            self.maybe_autosave()
            count+=1
        if screenshot:
            Path(screenshot).parent.mkdir(parents=True,exist_ok=True)
            pygame.image.save(self.canvas,screenshot)
        pygame.quit()


def main():
    parser=argparse.ArgumentParser(description='ROGMINAL graphique')
    parser.add_argument('--seed',type=int)
    parser.add_argument('--headless',action='store_true')
    parser.add_argument('--frames',type=int)
    parser.add_argument('--screenshot')
    parser.add_argument('--play',action='store_true',help='Passer le titre pour les vérifications')
    parser.add_argument('--debug-all',action='store_true',
                        help='Nouvelle partie Mage : tous les sorts et une unité par apparence d’objet (sauvegarde séparée)')
    args=parser.parse_args()
    if args.headless:
        os.environ['SDL_VIDEODRIVER']='dummy'
        os.environ['SDL_AUDIODRIVER']='dummy'
    app=App(args.seed,debug_all=args.debug_all)
    if args.debug_all:
        from .debug import grant_catalogue
        app.start(klass='mage',choose_starter=False)
        count=grant_catalogue(app.engine.player,app.assets)
        app.notify(f'Mode test : {len(rules.available_spells()) + len(rules.magic.recipes())} sorts et {count} variantes d’objets')
    elif args.play:
        app.start(klass='guerrier')
    app.run(args.frames,args.screenshot)
