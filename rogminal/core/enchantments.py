"""Extract and transfer magical bonuses independently of +n reinforcement."""
from . import rules
import random


BONUSES = {'regen', 'thorns', 'lifesteal', 'dodge', 'poison_on_hit', 'pouv',
           'spell_crit', 'spell_damage', 'spell_defense', 'spell_power', 'spell_slots',
           'berserk', 'greed', 'fov_bonus', 'frag_duration_bonus'}

# Each effect is already supported by the combat/exploration formulas.
RUNES = (
    ('Acuité', {'fov_bonus': 1}), ('Furie', {'berserk': .15}),
    ('Fortune', {'greed': .10}), ('Rémanence', {'frag_duration_bonus': 1}),
    ('Vampire', {'lifesteal': .10}), ('Venin', {'poison_on_hit': 1}),
    ('Épines', {'thorns': 1}), ('Régénération', {'regen': 1}),
    ('Agilité', {'dodge': .03}), ('Concentration', {'spell_crit': .03}),
    ('Arcanes', {'spell_power': .08}), ('Réserve', {'spell_slots': 1}),
    ('Protection', {'spell_defense': 1}), ('Impact', {'spell_damage': 1}),
    ('Puissance', {'pouv': 1}),
)

CHANCES = {'Commun': .14, 'Rare': .44, 'Épique': .69, 'Légendaire': .99}
LIFESTEAL_WEIGHT = .25


def roll(item, player):
    """Grant one modest, transferable rune; never mutate loot templates."""
    if not getattr(player, 'streamlined', False) or bonuses(item):
        return item
    chance = CHANCES.get(item.rarity, 0)
    if random.random() >= chance:
        return item
    available = [effects for _, effects in RUNES if not set(effects) & set(item.special or {})]
    if not available:
        return item
    weights=[LIFESTEAL_WEIGHT if effects.get('lifesteal',0)>0 else 1 for effects in available]
    effects=random.choices(available,weights=weights,k=1)[0]
    return item._replace(special={**(item.special or {}), **effects})


def describe(effects):
    labels={'regen':'Régénération', 'thorns':'Épines', 'lifesteal':'Vol de vie',
            'dodge':'Esquive', 'poison_on_hit':'Poison', 'pouv':'Puissance',
            'spell_crit':'Critique magique', 'spell_damage':'Dégâts magiques',
            'spell_defense':'Défense magique', 'spell_power':'Puissance des sorts',
            'spell_slots':'Emplacements de sorts', 'berserk':'Furie à faibles PV',
            'greed':'Or de combat', 'fov_bonus':'Vision', 'frag_duration_bonus':'Durée des fragments',
            'cursed':'Maudit', 'glass':'Fragile', 'heavy':'Lourd', 'chaos':'Chaos', 'unlucky':'Malchance'}
    percentages={'lifesteal','dodge','spell_crit','spell_power','berserk','greed','unlucky'}
    return ' · '.join(labels.get(key,key) if isinstance(value,bool) else
                      f'{labels.get(key,key)} '+(f'{value:+.0%}' if key in percentages else f'{value:+g}')
                      for key,value in effects.items())


def bonuses(item):
    innate = (getattr(item, 'special', None) or {}).get('_innate', {})
    return {key: value for key, value in (getattr(item, 'special', None) or {}).items()
            if key in BONUSES and type(value) in (int, float) and value > 0 and key not in innate} | {
                key: value-innate[key] for key, value in (getattr(item, 'special', None) or {}).items()
                if key in innate and key in BONUSES and type(value) in (int, float) and value > innate[key]}


def without_bonuses(item):
    special = dict(item.special or {})
    innate = special.get('_innate', {})
    for key in bonuses(item):
        if key in innate:
            special[key] = innate[key]
        else:
            del special[key]
    return special


def equipment(player):
    return [(('equipment', slot), item) for slot, item in player.equipment.items() if item] + [
        (('inventory', index), item) for index, item in enumerate(player.inventory)
        if isinstance(item, rules.Item)]


def _resolve(player, location):
    return next((item for key, item in equipment(player) if key == location), None)


def _replace(player, location, item):
    # Only special effects change. Base stats and current HP must stay exact.
    if location[0] == 'equipment':
        player.equipment[location[1]] = item
    else:
        player.inventory[location[1]] = item


def extract(player, location):
    item = _resolve(player, location)
    effects = bonuses(item) if item else {}
    if not effects:
        return False, 'Aucun enchantement à extraire.'
    special = without_bonuses(item)
    rune = {'name': item.name, 'bonuses': effects}
    runes = list(getattr(player, 'enchantments', []))
    runes.append(rune)
    _replace(player, location, item._replace(special=special or None))
    player.enchantments = runes
    return True, 'Enchantement récupéré. Objet et renforcement conservés.'


def apply(player, location, index):
    item = _resolve(player, location)
    runes = getattr(player, 'enchantments', [])
    if item is None or type(index) is not int or not 0 <= index < len(runes):
        return False, 'Choisissez un objet et un enchantement disponible.'
    if bonuses(item):
        return False, "Désenchantez d'abord cet objet."
    effects = runes[index]['bonuses']
    if not effects:
        return False, 'Enchantement vide.'
    special = dict(item.special or {})
    # Negative intrinsic traits cannot be erased by transferring a bonus.
    innate = special.get('_innate', {})
    if any(key in special and key not in innate for key in effects):
        return False, 'Cet objet possède un effet incompatible.'
    for key, value in effects.items():
        special[key] = special.get(key, 0) + value
    _replace(player, location, item._replace(special=special))
    player.enchantments = runes[:index] + runes[index+1:]
    return True, 'Enchantement appliqué. Rune consommée ; bonus extractible à nouveau.'


def extract_many(player, locations):
    """Validate a whole selection before replacing any equipment or granting runes."""
    locations=list(dict.fromkeys(locations))
    if not locations:
        return False, 'Cochez au moins un objet enchanté.'
    available=dict(equipment(player))
    changes=[]
    for location in locations:
        item=available.get(location)
        effects=bonuses(item)
        if not effects:
            return False, 'La sélection a changé ; vérifiez les objets cochés.'
        special=without_bonuses(item)
        changes.append((location,item._replace(special=special or None),{'name':item.name,'bonuses':effects}))
    runes=list(getattr(player,'enchantments',[]))
    for location,item,rune in changes:
        _replace(player,location,item)
        runes.append(rune)
    player.enchantments=runes
    return True, f'{len(changes)} enchantement(s) récupéré(s). Objets et renforcements conservés.'
