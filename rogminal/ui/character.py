"""Structured hero sheet: overview, temporary effects, altars, magic, permanents."""
import re
import pygame
from ..core import rules as r
from .widgets import TEXT, MUTED, GOLD, GREEN, RED, BLUE, PURPLE, RARITY, clean
from .status_effects import temporary_effects, effect_icon, spell_icon


TABS=['Vue d’ensemble','Effets actifs','Autels','Magie','Permanents']
PERMANENT_LABELS={
    'perm_frag_atk_pct':'Dégâts physiques', 'perm_frag_def_pct':'Réduction des dégâts',
    'perm_frag_spell_pct':'Dégâts des sorts', 'perm_frag_crit_flat':'Chance critique',
    'frag_duration_bonus':'Durée des fragments', 'pouv':'Puissance',
    'regen':'Régénération', 'thorns':'Épines', 'lifesteal':'Vol de vie',
    'dodge':'Esquive', 'poison_on_hit':'Poison à l’impact',
    'spell_crit':'Critique magique', 'spell_damage':'Dégâts magiques',
    'spell_defense':'Défense magique', 'spell_power':'Puissance des sorts',
    'spell_slots':'Réserve de mana', 'berserk':'Furie à faibles PV',
    'greed':'Or de combat', 'fov_bonus':'Vision', 'cursed':'Malédiction',
    'glass':'Fragilité', 'heavy':'Poids', 'chaos':'Chaos', 'unlucky':'Malchance'}
PERCENTAGES={'perm_frag_atk_pct','perm_frag_def_pct','perm_frag_spell_pct',
             'perm_frag_crit_flat','lifesteal','dodge','spell_crit','spell_power',
             'berserk','greed','unlucky'}

# Semantics, not source: the same effect keeps its art on a passive or an item.
# Explicit crops avoid the procedural armour/book fallbacks and random families.
EFFECT_ART={
    'perm_frag_atk_pct':('item','Fragment de rubis'),
    'perm_frag_def_pct':('item','Fragment de saphir'),
    'perm_frag_spell_pct':('item','Fragment d’améthyste'),
    'perm_frag_crit_flat':('item','Fragment de diamant'),
    'frag_duration_bonus':('atlas',('warrior',(16,37,16,16))),
    'pouv':('item','Bâton archonte'),
    'regen':('item','Pendentif vital'),
    'thorns':('atlas',('items',(128,16,16,16))),
    'lifesteal':('item','Anneau du phénix'),
    'dodge':('atlas',('items',(80,64,16,16))),
    'poison_on_hit':'poison',
    'spell_crit':('item','Anneau de concentration'),
    'spell_damage':('item','Bâton de flux'),
    'spell_defense':('item','Voile d’enchanteur'),
    'spell_power':('item','Grimoire ferré'),
    'spell_slots':('item','Fiole de mana pâle'),
    'berserk':('item','Anneau de force'),
    'greed':'gold_medium',
    'fov_bonus':spell_icon('clairvoyance'),
    'cursed':spell_icon('darkness'),
    'glass':'ice_fragment',
    'heavy':('atlas',('items',(144,64,16,16))),
    'chaos':('item','Relique de l’oubli'),
    'unlucky':'trap',
    'max_hp':'potion',
    'atk':('item','Épée équilibrée'),
    'defense':('atlas',('items',(80,16,16,16))),
    'crit':('item','Amulette d’adresse'),
}
DEFAULT_EFFECT_ART=('item','Codex fragmenté')


def stat_effect_icon(key):
    return EFFECT_ART.get(key,DEFAULT_EFFECT_ART)


def summon_icon(summon,player):
    identity=summon.get('id') or str(summon.get('source_sid','')).removeprefix('summon_')
    return {'slime':'slime','skeleton':'skeleton','dragon':'dragonnet',
            'horde':'skeleton','afterimage':'mage' if player.mage_core else 'knight'}.get(identity,('scroll','Épique'))


def altar_rows(p):
    """Retained saves store prose: recognise the effect without rewriting history."""
    associations=(
        (("pacte d'ombre",'pacte d’ombre'),'cursed'),
        (("pacte d'avidité",'pacte d’avidité',"pacte d'avidite"),'greed'),
        (('pacte de sang',),'lifesteal'),
        (('pacte de rage',),'berserk'),
        (('gemmologie','fragments'),'frag_duration_bonus'),
        (('canalisation','arcanique','magique'),'pouv'),
        (('clairvoyance','vision'),'fov_bonus'),
        (('régénération','regeneration'),'regen'),
        (('vitalité','vitalite','vigueur','pv max'),'max_hp'),
        (('rempart','défense','defense'),'defense'),
        (('précision','precision','duelliste','critique'),'crit'),
        (('prospérité','prosperite','avidité','avidite'),'greed'),
        (('puissance martiale','attaque','physiques','rage'),'atk'),
        (('vol de vie',),'lifesteal'))
    rows=[]
    for index,entry in enumerate(p.altar_history):
        detail=clean(entry); text=detail.casefold()
        key=next((key for terms,key in associations if any(term in text for term in terms)),None)
        if key is None:
            # Native saves also have entries such as "Bénédiction: +2 ATK".
            token=re.search(r'\b(pv max|pouv|atk|def|crit|or)\b',text)
            if token:
                key={'pv max':'max_hp','pouv':'pouv','atk':'atk','def':'defense','crit':'crit','or':'greed'}[token.group()]
        icon=stat_effect_icon(key) if key else 'altar'
        rows.append((f'Offrande {index+1}','Autel',detail,icon,GOLD))
    return rows


def hover(ui,rect,detail,owner):
    if pygame.Rect(rect).collidepoint(ui.mouse):
        ui.hover_tip=detail; ui.hover_owner=owner


def overview(ui,p):
    """Numbers are live core stats, not damage estimates or permanent-buff lists."""
    ui.panel((22,116,137,179),border=GOLD)
    ui.text(p.name,33,126,TEXT,12,116)
    ui.hero(p,(91,177),7)
    ui.text(p.klass.upper(),33,214,GOLD,12,116)
    ui.text(f'Niveau {p.level}',33,233,TEXT,11,116)
    threshold=r.level_xp_threshold(p)
    ui.text(f'XP {p.xp}/{threshold}',33,251,MUTED,10,116)
    ui.bar((33,267,115,4),p.xp,threshold,GREEN)
    ui.text(f'Record : étage {p.max_depth_reached}',33,279,MUTED,9,118)
    for x,label,value,current,maximum,color in (
            (168,'VITALITÉ',f'{p.hp:g} / {p.max_hp:g}',p.hp,p.max_hp,RED),
            (394,'MANA',f'{r._spell_casts_left(p)} / {r._spell_cast_limit(p)}',r._spell_casts_left(p),r._spell_cast_limit(p),BLUE)):
        ui.panel((x,116,220,44),border=color)
        ui.text(label,x+9,122,color,10)
        ui.text(value,x+93,122,TEXT,15,118)
        ui.segmented_bar((x+9,146,202,5),current,maximum,color)
    equipped=[item for item in p.equipment.values() if item]
    temp=(getattr(p,'temp_buffs',{}) or {}).get('atk',0)
    if (getattr(p,'temp_buffs',{}) or {}).get('turns',0)<=0:
        temp=0
    power=r._spell_pouv_breakdown(p)
    cards=(
        ('ATTAQUE',f'{p.atk+temp:g}',RED,
         f'Attaque hors potion : {p.atk:g}.\nÉquipement : {sum(it.atk_bonus for it in equipped):+g}.\nPotion temporaire : {temp:+g}.\nLes fragments modifient les dégâts infligés, pas cette statistique.'),
        ('DÉFENSE',f'{p.defense:g}',BLUE,
         f'Défense physique : {p.defense:g}.\nÉquipement : {sum(it.def_bonus for it in equipped):+g}.\nLes boucliers magiques et la réduction des fragments sont détaillés dans les onglets Effets actifs / Magie.'),
        ('CRITIQUE',f'{p.crit:.1%}',GOLD,
         f'Critique de base : {p.crit:.1%}.\nÉquipement : {sum(it.crit_bonus for it in equipped):+.1%}.\nLes bonus de magie, de fragments et de fragilité s’ajoutent en combat.'),
        ('PUISSANCE',str(power['total']),PURPLE,
         f"Puissance totale : {power['total']}.\nClasse : {power['class_bonus']:.1f}.\nÉquipement et runes de salle : {power['equipment']:.1f}.\nPassifs / sorts d’étage : {power['passive_floor']:.1f}."))
    for index,(label,value,color,detail) in enumerate(cards):
        rect=pygame.Rect(168+index*113,168,107,45)
        ui.panel(rect,border=color)
        ui.text(label,rect.x+8,rect.y+5,MUTED,10,91)
        ui.text(value,rect.x+8,rect.y+20,color,18,91)
        hover(ui,rect,detail,('character_stat',label))
    for index,(slot,label) in enumerate((('weapon','ARME'),('armor','ARMURE'),('accessory','BIJOU'))):
        rect=pygame.Rect(168,220+index*25,446,23)
        ui.panel(rect,border=(58,61,77))
        item=p.equipment.get(slot)
        empty_art={'weapon':stat_effect_icon('atk'),'armor':stat_effect_icon('defense'),'accessory':('item','Médaillon poli')}
        ui.surface.blit(ui.assets.item(item,2,phase=ui.elapsed) if item else effect_icon(ui.assets,empty_art[slot],2),(rect.x+4,rect.y+3))
        ui.text(label,rect.x+27,rect.y+7,MUTED,9,68)
        ui.text(item.name if item else 'Aucun objet équipé',rect.x+103,rect.y+6,RARITY.get(item.rarity,TEXT) if item else MUTED,11,332)
        if item:
            from .management import item_description
            hover(ui,rect,item_description(item,p,compare=False),('character_equipment',slot))
    ui.text('Survolez une statistique ou un objet pour ses détails.',22,312,MUTED,10,472)


def permanent_rows(p):
    """Keep temporary floor specials out; distinguish intrinsic/passive sources."""
    rows=[]
    sources=[('Bonus permanent',getattr(p,'passive_specials',{}) or {})]
    sources.extend((item.name,item.special or {}) for item in p.equipment.values() if item)
    for source,effects in sources:
        for key,value in sorted(effects.items()):
            if key.startswith('_') or not value or not isinstance(value,(bool,int,float)):
                continue
            label=PERMANENT_LABELS.get(key,key.replace('_',' ').capitalize())
            amount='Actif' if isinstance(value,bool) else f'{value:+.1%}' if key in PERCENTAGES else f'{value:+g}'
            detail=f'Source : {source}.'
            if source!='Bonus permanent':
                detail+=' Actif tant que cet objet est équipé.'
            if key=='frag_duration_bonus':
                amount=f'{value:+g} combat(s)'
            rows.append((label,amount,detail,stat_effect_icon(key),GREEN))
    return rows


def magic_rows(p,floor):
    specs=p.all_specials()
    anchor=bool(floor is not None and getattr(floor,'recall_rune',getattr(floor,'teleport_rune',None)))
    rows=[
        ('Réserve de mana',f'{r._spell_casts_left(p)} / {r._spell_cast_limit(p)}','Recharge à la première visite d’un étage inconnu ou avec un consommable.',stat_effect_icon('spell_slots'),BLUE),
        ('Puissance des sorts',f'×{r._spell_damage_mult(p):.2f}',f"Amplification des dégâts ; bonus fixe {specs.get('spell_damage',0):+g}. Critique magique supplémentaire {specs.get('spell_crit',0):+.1%}.",stat_effect_icon('spell_power'),PURPLE),
        ('Protection magique',f"{specs.get('spell_defense',0):+g}",'Défense magique issue des objets, passifs et sorts temporaires.',stat_effect_icon('spell_defense'),BLUE),
        ('Rune de rappel','Posée' if anchor else 'Non posée','Rappel revient à la rune de cet étage. Translocation mène au prochain escalier.',('item','Sceau d’apprenti'),GOLD),
        ('Translocation',f'{p.teleport_spell_cd} étage(s)' if p.teleport_spell_cd else 'Disponible','Recharge restante avant de rejoindre le prochain escalier.','stairs_down',BLUE)]
    summon=getattr(p,'summon',None)
    if summon and summon.get('hp',0)>0:
        rows.append(('Invocation',summon.get('name','Allié'),f"{summon.get('hp',0)} / {summon.get('max_hp',0)} PV. Persiste jusqu’à sa mort.",summon_icon(summon,p),GREEN))
    for sid,remaining in sorted((getattr(p,'summon_spell_cds',{}) or {}).items()):
        if int(remaining)>0:
            spell=r._spell_by_id(sid)
            rows.append((spell.name if spell else sid,f'{remaining} étage(s)','Recharge d’invocation : ce n’est pas un effet temporaire actif.',spell_icon(sid),MUTED))
    return rows


def rows_view(ui,owner,rows,heading,empty):
    ui.panel((22,116,592,180),border=(58,61,77))
    ui.text(heading,33,123,MUTED,10,570)
    size=5
    owner.detail_page=min(owner.detail_page,max(0,(len(rows)-1)//size))
    for index,(name,value,detail,icon,color) in enumerate(rows[owner.detail_page*size:(owner.detail_page+1)*size]):
        rect=pygame.Rect(30,141+index*29,576,28)
        pygame.draw.rect(ui.surface,(21,23,33) if index%2==0 else (28,29,39),rect)
        ui.surface.blit(effect_icon(ui.assets,icon,3),(rect.x+4,rect.y+2))
        ui.text(name,rect.x+35,rect.y+3,color,11,225)
        ui.text(value,rect.x+35,rect.y+17,MUTED,9,225)
        ui.wrap(clean(detail),rect.x+276,rect.y+3,290,TEXT,10,max_lines=2)
        hover(ui,rect,f'{name}\n{value}\n{clean(detail)}',('character_row',owner.tab,owner.detail_page,index))
    if not rows:
        ui.text(empty,45,180,MUTED,12,536)
    ui.pagination((22,303,388,25),owner,len(rows),size,'@detail',
                  lambda delta:owner.handle(('@detail',delta)),attribute='detail_page',wheel_rect=(22,116,592,180))


def draw_character(ui,p,presentation,owner):
    owner.tabbar(ui,TABS)
    world=presentation.world or {}
    floor=world.get('floor')
    if owner.tab==0:
        overview(ui,p)
    elif owner.tab==1:
        effects=temporary_effects(p,floor,world.get('player_pos'))
        rows=[(effect.name,effect.duration,effect.detail,effect.icon,effect.color) for effect in effects]
        rows_view(ui,owner,rows,'TEMPORAIRES UNIQUEMENT · durée en tours, combats, étages ou salle','Aucun effet temporaire actif.')
    elif owner.tab==2:
        rows=altar_rows(p)
        rows_view(ui,owner,rows,f'AUTELS · {p.blessings_count} bénédiction(s) / {p.curses_count} malédiction(s)','Aucune offrande effectuée.')
    elif owner.tab==3:
        rows_view(ui,owner,magic_rows(p,floor),'MAGIE · ressources, alliés et recharges','Votre grimoire est vide.')
    else:
        rows_view(ui,owner,permanent_rows(p),'PERMANENTS ET ÉQUIPEMENT · les temporaires sont dans Effets actifs','Aucun bonus permanent ni effet d’équipement.')
    ui.button((503,303,112,25),'Fermer','')
