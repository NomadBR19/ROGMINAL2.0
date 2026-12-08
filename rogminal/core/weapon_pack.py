"""Reviewed catalogue for the supplied 16 px weapon sprites.

An existing name only changes its art. New names receive modest, rarity-sized
stats; the pool's rarity selection remains upstream of item selection.
"""
from functools import lru_cache

# ID (one-based filename), name, rarity. Rows follow the supplied sheet.
ENTRIES = (
    (1, 'Épée rouillée', 'Commun'), (2, 'Épée équilibrée', 'Rare'),
    (3, 'Épée large', 'Rare'), (4, 'Tranche-soleil', 'Légendaire'),
    (5, 'Épée de chaos', 'Légendaire'), (6, 'Lame courte', 'Commun'),
    (7, 'Épée de garnison', 'Rare'), (8, 'Épée maîtresse', 'Légendaire'),
    (9, 'Épée des millénaires', 'Légendaire'), (10, 'Lame vampirique', 'Épique'),
    (11, 'Sabre de cuivre', 'Commun'), (12, 'Sabre de duel', 'Rare'),
    (13, 'Sabre des brumes', 'Rare'), (14, 'Lame des sables', 'Épique'),
    (15, 'Lame hurlante', 'Légendaire'), (16, 'Couteau émoussé', 'Commun'),
    (17, 'Dague de rôdeur', 'Rare'), (18, 'Dague d’argent', 'Rare'),
    (19, 'Dague du couchant', 'Épique'), (20, 'Dague de braise', 'Épique'),
    (21, 'Rapière fine', 'Rare'), (22, 'Estoc de cuivre', 'Commun'),
    (23, 'Estoc d’acier', 'Rare'), (24, 'Estoc de l’aube', 'Épique'),
    (25, 'Estoc royal', 'Légendaire'),
    (31, 'Hachette de cuivre', 'Commun'), (32, 'Hache des brumes', 'Rare'),
    (33, 'Hachette de mercenaire', 'Rare'), (34, 'Hache de sentinelle', 'Épique'),
    (35, 'Hache du roi de cendre', 'Légendaire'), (36, 'Bouclier bois', 'Commun'),
    (37, 'Bouclier rond', 'Rare'), (38, 'Bouclier cabossé', 'Commun'),
    (39, 'Targe nervurée', 'Rare'), (40, 'Bouclier solaire', 'Épique'),
    (42, 'Épieu paysan', 'Commun'),
    (43, 'Lance de patrouille', 'Rare'), (44, 'Lance du veilleur', 'Épique'),
    (45, 'Lance du brasier', 'Légendaire'),
    (47, 'Pique d’acier', 'Rare'), (48, 'Fourche de fer', 'Commun'),
    (49, 'Trident des marées', 'Épique'), (50, 'Trident solaire', 'Légendaire'),
    (51, 'Marteau de mineur', 'Commun'), (52, 'Marteau d’acier', 'Rare'),
    (53, 'Marteau de la carrière', 'Rare'), (54, 'Marteau des profondeurs', 'Épique'),
    (55, 'Marteau du cœur ardent', 'Légendaire'), (56, 'Masse de bronze', 'Commun'),
    (57, 'Massue cloutée', 'Rare'), (58, 'Masse de sentinelle', 'Rare'),
    (59, 'Masse du crépuscule', 'Épique'), (60, 'Masse du brasier royal', 'Légendaire'),
    (61, 'Massette légère', 'Commun'), (62, 'Marteau de forge', 'Rare'),
    (63, 'Marteau tellurique', 'Épique'), (64, 'Marteau des rois', 'Légendaire'),
    (65, 'Marteau incandescent', 'Légendaire'), (66, 'Hallebarde de milice', 'Commun'),
    (67, 'Hallebarde de garde', 'Rare'), (68, 'Hallebarde du rempart', 'Rare'),
    (69, 'Hallebarde de l’aube', 'Épique'), (70, 'Hallebarde impériale', 'Légendaire'),
    (71, 'Morgenstern de cuivre', 'Commun'), (72, 'Morgenstern de fer', 'Rare'),
    (73, 'Morgenstern d’acier', 'Rare'), (74, 'Morgenstern solaire', 'Épique'),
    (75, 'Morgenstern du jugement', 'Légendaire'), (76, 'Dague de cuivre', 'Commun'),
    (77, 'Épée du vent', 'Épique'), (78, 'Épée polaire', 'Épique'),
    (79, 'Lame du soleil couchant', 'Épique'), (80, 'Épée tempête', 'Épique'),
    (81, 'Couperet de cuisine', 'Commun'), (82, 'Trident du pisteur', 'Rare'),
    (83, 'Gourdin de chêne', 'Commun'), (84, 'Sabre de corsaire', 'Rare'),
    (85, 'Lame ébréchée', 'Commun'), (86, 'Kriss doré', 'Épique'),
    (87, 'Kriss de rubis', 'Légendaire'), (88, 'Katana de chasse', 'Commun'),
    (89, 'Katana de fer', 'Rare'), (90, 'Katana doré', 'Épique'),
    (91, 'Katana de corail', 'Épique'), (92, 'Katana du moissonneur', 'Commun'),
    (94, 'Katana de l’aube', 'Épique'),
    (95, 'Katana du dernier soleil', 'Légendaire'), (96, 'Javelot d’acier', 'Rare'),
    (97, 'Javelot de chasse', 'Commun'), (98, 'Javelot de cuivre', 'Commun'),
    (99, 'Tonfa de chêne', 'Commun'), (100, 'Tonfa de fer', 'Rare'),
    (101, 'Tonfa d’os', 'Rare'), (102, 'Tonfa solaire', 'Épique'),
    (103, 'Tonfa du phénix', 'Légendaire'), (104, 'Arc de chasse', 'Commun'),
    (106, 'Arc renforcé', 'Rare'), (110, 'Arc de guerre', 'Rare'),
    (114, 'Arc du soleil', 'Épique'), (118, 'Arc du phénix', 'Légendaire'),
)

# Save compatibility. Name changes retain all saved stats, runes and +n.
RENAMED = {
    'Pioche de mineur':'Marteau de mineur', 'Pioche d’acier':'Marteau d’acier',
    'Pioche de la carrière':'Marteau de la carrière',
    'Pioche des profondeurs':'Marteau des profondeurs',
    'Pioche du cœur ardent':'Marteau du cœur ardent',
    'Hachette du pisteur':'Trident du pisteur',
    'Lance de chasse':'Katana de chasse', 'Lance de fer':'Katana de fer',
    'Lance dorée':'Katana doré', 'Lance de corail':'Katana de corail',
    'Faux de moissonneur':'Katana du moissonneur', 'Faux dorée':'Katana de l’aube',
    'Faux du dernier soleil':'Katana du dernier soleil',
    'Boomerang de chêne':'Tonfa de chêne', 'Boomerang de fer':'Tonfa de fer',
    'Boomerang d’os':'Tonfa d’os', 'Boomerang solaire':'Tonfa solaire',
    'Boomerang du phénix':'Tonfa du phénix',
}
RETIRED = {
    'Carquois de silex':'Anneau terne', 'Carquois d’acier':'Anneau de force',
    'Carquois solaire':'Anneau d’éclair', 'Carquois du phénix':'Anneau du phénix',
    'Arbalète de guet':'Arc renforcé', 'Arbalète de garnison':'Arc de guerre',
    'Arbalète de siège':'Arc du soleil', 'Arbalète du rempart':'Arc du soleil',
    'Arbalète dorée':'Arc du soleil', 'Arbalète du souverain':'Arc du phénix',
    'Arbalète de braise':'Arc du phénix', 'Arbalète du dernier feu':'Arc du phénix',
}


@lru_cache(maxsize=1024)
def canonical_name(name):
    from .equipment import art_key
    key=art_key(name)
    return next((new for old,new in {**RENAMED,**RETIRED}.items() if art_key(old)==key),name)


def additions(existing):
    """Sidegrades use the campaign's post-rebalance stat ranges."""
    from . import rules
    from .equipment import art_key
    known = {art_key(item.name) for item in existing}
    for number, name, rarity in ENTRIES:
        if art_key(name) in known:
            continue
        tier = ('Commun', 'Rare', 'Épique', 'Légendaire').index(rarity)
        precise = name.startswith(('Dague', 'Sabre', 'Estoc', 'Kriss', 'Javelot', 'Tonfa', 'Arc'))
        attack = (2,4,6,8)[tier] if precise else (3,5,7,9)[tier]
        crit = (.02,.04,.05,.06)[tier] if precise else (0,.01,.02,.02)[tier]
        description = ('Précision et maniabilité pour les combats du donjon.' if precise
                       else 'Une arme robuste, forgée pour les longues expéditions.')
        yield rules.Item(name,'weapon',0,attack,0,crit,rarity,description,None)
