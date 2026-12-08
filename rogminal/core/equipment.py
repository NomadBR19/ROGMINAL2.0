"""Extra native-sheet weapons for the graphical campaign."""
from functools import lru_cache
import unicodedata
import re
import random


# name, column, row, rarity, attack, crit, magical power
WEAPONS = (
    ('Hache de bûcheron',8,0,'Commun',3,0,0),
    ('Hache de garde',9,0,'Rare',6,.01,0),
    ('Hache du volcan',10,0,'Épique',9,0,0),
    ('Hache du conquérant',0,1,'Légendaire',12,.02,0),
    ('Hache des brumes',1,1,'Rare',5,.04,0),
    ('Masse de bronze',2,1,'Commun',3,0,0),
    ('Masse de sentinelle',3,1,'Rare',6,0,0),
    ('Fléau du crépuscule',4,1,'Épique',8,.02,0),
    ('Dague de cuivre',1,2,'Commun',2,.03,0),
    ('Dague de rôdeur',2,2,'Rare',4,.07,0),
    ('Trident des marées',4,2,'Épique',7,.05,0),
    ('Marteau de forge',5,2,'Rare',6,0,0),
    ('Faux des ombres',7,2,'Légendaire',11,.06,0),
    ('Lance de patrouille',1,3,'Rare',5,.03,0),
    ('Bâton de noisetier',2,3,'Commun',2,0,1),
    ('Bâton de pèlerin',3,3,'Rare',3,.01,2),
    ('Sceptre de jade',4,3,'Rare',3,.02,3),
    ('Sceptre de givre',5,3,'Épique',4,.03,4),
    ('Sceptre de braise',6,3,'Épique',5,.01,4),
    ('Sceptre du zénith',7,3,'Légendaire',5,.04,6),
)


def art_key(name):
    return ''.join(c for c in unicodedata.normalize('NFD',name.lower()) if unicodedata.category(c)!='Mn').replace('’',"'")


@lru_cache(maxsize=1)
def graphical_pool():
    from . import rules
    base = [item for item in rules.ALL_ITEMS if not art_key(item.name).startswith("brassards d'acier")]
    for name,_,_,rarity,atk,crit,power in WEAPONS:
        special = {'pouv':power} if power else None
        base.append(rules.Item(name,'weapon',0,atk,0,crit,rarity,
                               'Canalise la magie.' if power else 'Une arme forgée pour les expéditions.',special))
    from .weapon_pack import additions
    base.extend(additions(base))
    from .mage_content import additions as mage_additions
    base.extend(mage_additions())
    return tuple(base)


def pool(player):
    from . import rules
    return graphical_pool() if getattr(player,'streamlined',False) else rules.ALL_ITEMS


def choose(items, player):
    """Reduce innate life-steal selection without changing rarity chances."""
    from .enchantments import LIFESTEAL_WEIGHT
    weights=[LIFESTEAL_WEIGHT if (item.special or {}).get('lifesteal',0)>0 else 1 for item in items]
    if getattr(player,'streamlined',False) and any(weight!=1 for weight in weights):
        return random.choices(items,weights=weights,k=1)[0]
    return random.choice(items)


def migrate(player):
    """Correct saved labels and retired gear without changing equipped bonuses."""
    from . import rules
    from .weapon_pack import canonical_name, RETIRED
    retired={art_key(name) for name in RETIRED}
    templates={art_key(item.name):item for item in graphical_pool()}
    def replace(value):
        if isinstance(value,rules.Item):
            if art_key(value.name).startswith("brassards d'acier"):
                return value._replace(name='Cotte d’acier'+value.name[len('Brassards d’acier'):],
                                      description='Mailles d’acier protectrices.')
            base=re.sub(r' \+\d+$','',value.name)
            name=canonical_name(base)
            if name!=base:
                description=value.description
                if art_key(base) in retired:
                    description=templates[art_key(name)].description
                    if (value.special or {}).get('_casino'):
                        description+=' Lot du casino : revente 10 or maximum, non recyclable.'
                return value._replace(name=name+value.name[len(base):],description=description)
        elif isinstance(value,list):
            return [replace(item) for item in value]
        elif isinstance(value,dict):
            return {key:replace(item) for key,item in value.items()}
        return value
    player.inventory = replace(player.inventory)
    player.equipment = replace(player.equipment)
    if hasattr(player,'shop_stocks'):
        player.shop_stocks = replace(player.shop_stocks)
