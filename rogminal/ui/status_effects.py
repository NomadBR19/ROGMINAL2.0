"""Read-only temporary effects shared by the map HUD, combat and hero sheet."""
from dataclasses import dataclass
import pygame
from ..core import rules as r
from .widgets import GOLD, BLUE, GREEN, RED, PURPLE


# Small HUD tiles stay deliberately quieter than full UI panels: enough contrast
# to separate transparent icon pixels from the map without turning the effect
# ribbon into another toolbar.
HUD_TILE = (25, 24, 31)
HUD_TILE_HOVER = (37, 33, 41)
HUD_EDGE = (76, 59, 51)
HUD_EDGE_LIGHT = (151, 130, 104)
HUD_EDGE_SHADOW = (78, 63, 56)
HUD_INNER_EDGE = (57, 48, 47)


def _mix(first, second, amount):
    return tuple(round(a + (b - a) * amount) for a, b in zip(first, second))


def _draw_exploration_effect_frame(surface,rect,color,hovered):
    """Compact pixel-art status tile, inspired by classic survival HUDs."""
    # The one-pixel offset gives the tile some weight over bright map cells.
    pygame.draw.rect(surface,(10, 10, 15),rect.move(1,1))
    pygame.draw.rect(surface,HUD_TILE_HOVER if hovered else HUD_TILE,rect)
    light=_mix(HUD_EDGE_LIGHT,color,.38) if hovered else HUD_EDGE_LIGHT
    pygame.draw.line(surface,light,rect.topleft,(rect.right-2,rect.y))
    pygame.draw.line(surface,light,rect.topleft,(rect.x,rect.bottom-2))
    pygame.draw.line(surface,HUD_EDGE_SHADOW,(rect.x,rect.bottom-1),(rect.right-1,rect.bottom-1))
    pygame.draw.line(surface,HUD_EDGE_SHADOW,(rect.right-1,rect.y),(rect.right-1,rect.bottom-1))
    pygame.draw.rect(surface,HUD_INNER_EDGE,rect.inflate(-2,-2),1)
    accent=color if hovered else _mix(HUD_EDGE,color,.42)
    pygame.draw.line(surface,accent,(rect.x+4,rect.bottom-2),(rect.right-5,rect.bottom-2))


@dataclass(frozen=True)
class TemporaryEffect:
    key: str
    name: str
    icon: tuple
    detail: str
    duration: str
    badge: str
    color: tuple

    @property
    def tooltip(self):
        return f'{self.name}\n{self.detail}\nDurée : {self.duration}'


def timed_effect(key,name,icon,detail,remaining,unit,color):
    plural={'tour':'tours','combat':'combats','étage':'étages'}
    duration=f'{remaining} {unit if remaining==1 else plural[unit]} restant'+('s' if remaining!=1 else '')
    return TemporaryEffect(key,name,icon,detail,duration,f'{remaining}{unit[0].upper()}',color)


def effect_icon(assets,icon,scale=3):
    """Reuse original pixels and existing caches, without recolouring or glints.

    Temporary icons are native scroll/item descriptors. Plain sprite names
    remain supported for the other sections of the character sheet.
    """
    if isinstance(icon,tuple):
        kind,reference=icon
        if kind=='atlas':
            return assets.atlas_icon(*reference,scale=scale)
        return assets.scroll(reference,scale) if kind=='scroll' else assets.base_item(reference,scale)
    return assets.sprite(icon,scale)


def spell_icon(sid):
    spell=r._spell_by_id(sid)
    return ('scroll',spell.rarity if spell else 'Commun')


def temporary_effects(player,floor=None,pos=None):
    """Only explicit expiring/conditional state; never infer buffs from passives.

    Rendering must not call spell-state migration, decrement durations, refresh
    runes or consume fragments. Equipment, altar bonuses, summons and cooldowns
    are intentionally not player temporary effects.
    """
    effects=[]
    temp=getattr(player,'temp_buffs',{}) or {}
    turns=max(0,int(temp.get('turns',0)))
    attack=temp.get('atk',0)
    if turns and attack:
        effects.append(timed_effect('potion_atk','Force de potion',('item','Rosée lunaire'),f'Attaque {attack:+g}.',turns,'tour',RED))
    buffs=r._active_next_combat_buffs(player)
    for key,name,icon,detail,color in (
            ('atk_pct','Fragment de force',('item','Fragment de rubis'),'Dégâts physiques',RED),
            ('def_pct','Fragment de garde',('item','Fragment de saphir'),'Dégâts subis',BLUE),
            ('spell_pct','Fragment arcanique',('item',"Fragment d’améthyste"),'Dégâts des sorts',PURPLE),
            ('crit_flat','Fragment de précision',('item','Fragment de diamant'),'Chance critique',GOLD)):
        value=buffs[key]
        if value>0:
            sign=-1 if key=='def_pct' else 1
            effects.append(timed_effect('fragment_'+key,name,icon,f'{detail} {sign*value:+.0%}.',buffs['fights_left'],'combat',color))
    specials=getattr(player,'floor_specials',{}) or {}
    for sid,remaining in sorted((getattr(player,'active_explore_spells',{}) or {}).items()):
        remaining=int(remaining)
        if remaining<=0:
            continue
        spell=r._spell_by_id(sid)
        if not spell:
            continue
        if sid=='clairvoyance':
            color,detail=GREEN,f"Vision +{specials.get('fov_bonus',0):g} ; meilleur repérage des pièges."
        elif sid in ('arcane_skin','warding_mist'):
            color,detail=BLUE,f"Défense magique +{specials.get('spell_defense',0):g}. Les protections ne s’additionnent pas."
        elif sid=='focus_sigil':
            color,detail=PURPLE,f"Critique magique {specials.get('spell_crit',0):+.0%} ; puissance des sorts {specials.get('spell_power',0):+.0%}."
        else:
            color,detail=BLUE,spell.description
        effects.append(timed_effect(sid,spell.name,spell_icon(sid),detail,remaining,'étage',color))
    if floor is not None:
        for active,key,name,icon,detail,color in (
                (getattr(floor,'reveal_monsters',False),'vision_kings','Vision des rois',spell_icon('vision_kings'),'Révèle les monstres sur les cases découvertes.',GOLD),
                (getattr(floor,'darkness',False),'darkness','Obscurité',spell_icon('darkness'),'Vision réduite ; rencontres aléatoires plus rares.',PURPLE)):
            if active:
                effects.append(TemporaryEffect(key,name,icon,detail,'Cet étage uniquement','Étage',color))
        runes=getattr(floor,'magic_runes',{}) or {}
        for sid,name,icon,detail,color in (
                ('rune_power','Rune de puissance',('item','Sceau d’apprenti'),f"Puissance +{getattr(player,'room_rune_power_bonus',0):g} tant que vous restez dans la salle.",PURPLE),
                ('rune_vitality','Rune de vitalité',('item','Pendentif vital'),'Régénère des PV à chaque pas dans la salle.',GREEN)):
            rune=runes.get(sid)
            if rune and pos is not None and pos in rune.get('cells',()) and (sid!='rune_power' or getattr(player,'room_rune_power_bonus',0)>0):
                effects.append(TemporaryEffect(sid,name,icon,detail,'Tant que vous restez dans cette salle','Salle',color))
    return effects


def draw_effect_hud(ui,player,floor=None,pos=None,compact=False):
    effects=temporary_effects(player,floor,pos)
    if not effects:
        return
    if compact:
        # A text-free ribbon above the combat portraits, away from actions.
        size,scale,pitch,columns,y=20,2,24,25,46
    else:
        # Right-aligned icons occupy only two rows even with all 13 effects.
        size,scale,pitch,columns,y=28,3,32,7,34
    for index,effect in enumerate(effects):
        row,column=divmod(index,columns)
        count=min(columns,len(effects)-row*columns)
        x=14 if compact else 632-(count-1)*pitch-size
        rect=pygame.Rect(x+column*pitch,y+row*pitch,size,size)
        hovered=rect.collidepoint(ui.mouse)
        if compact:
            if hovered:
                pygame.draw.line(ui.surface,effect.color,(rect.x+4,rect.bottom-1),(rect.right-5,rect.bottom-1))
        else:
            _draw_exploration_effect_frame(ui.surface,rect,effect.color,hovered)
        sprite=effect_icon(ui.assets,effect.icon,scale)
        ui.surface.blit(sprite,sprite.get_rect(center=rect.center))
        ui.hud_regions.append(rect)
        if hovered:
            ui.hover_tip=effect.tooltip; ui.hover_owner=('temporary_effect',effect.key)
