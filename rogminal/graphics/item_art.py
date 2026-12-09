"""Native artwork matched to the existing catalogue (normalised names).

Wizard: 4 x 8 cells of 16 px. Warrior: four columns, but irregular row
origins; weapons start at y=3, coins at y=20, gems at y=37. Never crop on
an assumed 16-pixel row grid, which would cut off the weapon handles.
"""

ITEM_ART = {}


def _assign(atlas, column, row, *names):
    y = row * 16 if atlas in ('wizard','items') else (3, 20, 37)[row]
    for name in names:
        ITEM_ART[name] = (atlas, (column * 16, y, 16, 16))


_assign('warrior', 0, 0, 'couteau emousse', 'epee rouillee', 'lame courte')
_assign('warrior', 1, 0, 'epee equilibree', 'epee large')
_assign('warrior', 2, 0, 'hache equilibree')
_assign('warrior', 3, 0, 'massette legere', 'marteau tellurique', 'marteau des rois')
_assign('warrior', 0, 2, 'fragment de grenat', 'fragment de rubis')
_assign('warrior', 2, 2, 'fragment de quartz', 'fragment de saphir', 'fragment de perle', 'fragment de diamant')
_assign('warrior', 3, 2, "fragment d'opale", "fragment d'amethyste", 'opale du ritualiste')

_assign('wizard', 0, 0, 'baton fendu')
_assign('wizard', 1, 0, 'baton de veille')
_assign('wizard', 0, 1, 'baton runique')
_assign('wizard', 1, 1, 'baton de flux', 'sceptre astral')
_assign('wizard', 2, 1, 'baton archonte')
_assign('wizard', 3, 1, 'relique de l’oubli')
_assign('wizard', 0, 3, 'codex fragmente')
_assign('wizard', 1, 3, 'grimoire ferre')
_assign('wizard', 0, 4, 'anneau terne', 'anneau d’onguent')
_assign('wizard', 1, 4, 'anneau d’eclair', 'anneau de concentration')
_assign('wizard', 2, 4, 'anneau des etincelles', 'anneau du phenix', 'bague du pyromant')
_assign('wizard', 3, 4, 'anneau de force')
_assign('wizard', 0, 5, 'amulette de vigueur', 'pendentif vital')
_assign('wizard', 1, 5, 'amulette d’adresse', 'talisman prismatique')
_assign('wizard', 2, 5, 'medaillon poli', 'sceau royal')
_assign('wizard', 3, 5, 'amulette du destin')
_assign('wizard', 1, 6, 'sceau d’apprenti', 'sigil du thaumaturge')
_assign('wizard', 2, 6, 'broche terne')
_assign('wizard', 3, 6, 'cape a capuche', 'voile d’enchanteur', 'manteau de cendre froide')
_assign('wizard', 0, 7, 'fiole de mana pale')
_assign('wizard', 1, 7, 'ether de luciole')
_assign('wizard', 2, 7, 'rosee lunaire')
_assign('wizard', 3, 7, 'essence d’etoile captive')

# Base armours and accessories that previously relied on name-family guesses.
_assign('items', 2, 4, 'plastron de tissu')
_assign('items', 0, 5, 'armature de cuir')
_assign('items', 5, 1, 'pavois court')
_assign('items', 7, 4, 'cuirasse cloutee', 'cotte rivetee')
_assign('items', 7, 4, "cotte d'acier")
_assign('items', 4, 5, 'armure runique')
_assign('items', 7, 4, 'armure ecailleuse')
_assign('items', 4, 5, 'haubert beni')
_assign('items', 6, 4, 'cuissots de granite')
_assign('items', 2, 4, 'cuirasse de verre')
_assign('items', 8, 1, 'bouclier a pointes')
_assign('items', 8, 4, "heaume de l'aube")
_assign('items', 4, 5, 'cuirasse sanctifiee')
_assign('items', 5, 1, 'egide ecarlate')
_assign('items', 7, 4, 'plastron du colosse')
_assign('items', 9, 1, 'bouclier des epines')
_assign('items', 6, 1, 'egide des runes vives')

_assign('items', 0, 4, 'bottes usees')
_assign('items', 5, 4, 'bottes renforcees')
_assign('items', 2, 5, 'bottes du vent')
_assign('items', 9, 4, 'bottes de plomb')
_assign('items', 9, 4, 'bottes astrales')
_assign('wizard', 0, 6, 'orbe des veilleurs')
_assign('items', 4, 4, 'couronne ancienne')

# New small pixel glyphs only where the supplied sheets do not provide the
# right silhouette. A dot is transparent; 1..4 go from shadow to highlight.
_DETAIL_GLYPHS = {
    'glove': (
        '..111...', '.12221..', '.123321.', '1123231.',
        '1232331.', '.12331..', '..1221..', '..1111..',
    ),
    'bracelet': (
        '..1111..', '.123421.', '123..321', '12....21',
        '13....31', '123..321', '.122221.', '..1111..',
    ),
    'belt': (
        '........', '...111..', '11124211', '23341432',
        '12244421', '..1111..', '........', '........',
    ),
    'claw': (
        '......14', '.....142', '...14321', '.143211.',
        '143231..', '12131...', '.121....', '..1.....',
    ),
    'hat': (
        '...1....', '..121...', '..1231..', '.12231..',
        '11244111', '23333321', '.111111.', '........',
    ),
    'cloak': (
        '..1111..', '.124421.', '.123321.', '.123321.',
        '12322321', '12322321', '12211221', '111..111',
    ),
    'crown': (
        '........', '1..11..1', '12.42.21', '14344431',
        '.234432.', '.121121.', '.111111.', '........',
    ),
    'bracer': (
        '...111..', '..12421.', '..12321.', '.12421..',
        '.12321..', '12421...', '1221....', '.111....',
    ),
}
DETAIL_ICONS = {}


def _detail(name, glyph, colors):
    column = len(DETAIL_ICONS)
    DETAIL_ICONS[art_key(name)] = (_DETAIL_GLYPHS[glyph], colors)
    ITEM_ART[art_key(name)] = ('item_details', (column * 16, 0, 16, 16))


# Shared silhouettes, distinct material palettes. These are native pixel
# definitions rather than dependencies on a new sheet or external download.
from ..core.equipment import WEAPONS, art_key
_detail('Gants rêches', 'glove', (0x342137,0x714b42,0xa57b58,0xd3a878))
_detail('Gants de prédateur', 'glove', (0x281e31,0x734553,0xb96c73,0xebad8c))
_detail('Bracelet de corde', 'bracelet', (0x372733,0x846042,0xb9925f,0xe2be81))
_detail('Ceinture épaisse', 'belt', (0x332333,0x7d5443,0xb08057,0xecd29b))
_detail('Ceinturon solide', 'belt', (0x241d2e,0x594450,0x9e7475,0xd9bd90))
_detail('Griffe du destin', 'claw', (0x302439,0x75518b,0xb883cb,0xeecaff))
_detail('Griffe d’obsidienne', 'claw', (0x261d32,0x533d65,0x846993,0xc0aacb))
_detail('Chapeau feutre', 'hat', (0x29223b,0x5d495f,0x925c77,0xc9977a))
_detail('Cape d’ombre', 'cloak', (0x241d32,0x4c3a63,0x79578a,0xc091d7))
_detail('Cape de traque', 'cloak', (0x212535,0x38524a,0x638060,0xa1ad7a))
_detail('Manteau des comètes', 'cloak', (0x26263d,0x48559b,0x808ae2,0xf2ce90))
_detail('Manteau des runes', 'cloak', (0x22263b,0x3f657e,0x65a7a4,0xc4e4ae))
_detail('Couronne du zénith', 'crown', (0x382735,0xa27348,0xe5b25c,0xffe6a1))
_detail('Couronne de l’érudit noir', 'crown', (0x271c36,0x524263,0x8679a7,0xcdabec))
_detail('Brassards d’acier', 'bracer', (0x282639,0x52667c,0x88a2b0,0xd5e1d7))
_assign('wizard', 2, 6, 'orbe resonante')

# Apostrophe typography must not select a different sprite after save migration.
for name,column,row,*_ in WEAPONS:
    _assign('items',column,row,art_key(name))

ITEM_ART = {name.replace('’', "'"): value for name, value in ITEM_ART.items()}

# The supplied full sheet has five columns and 24 rows, matching 001..120.
from ..core.weapon_pack import ENTRIES, canonical_name
for number,name,_ in ENTRIES:
    index=number-1
    ITEM_ART[art_key(name)] = ('weapons', ((index%5)*16,(index//5)*16,16,16))


def native_item_art(name):
    return ITEM_ART.get(art_key(canonical_name(name)))


from ..core.mage_content import GEAR
MAGIC_PALETTES = {}
for name, _, _, _, _, _, _, atlas, (column, row), color in GEAR:
    ITEM_ART[art_key(name)] = (atlas, (column*16, row*16, 16, 16))
    MAGIC_PALETTES[art_key(name)] = color
