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

# Apostrophe typography must not select a different sprite after save migration.
from ..core.equipment import WEAPONS, art_key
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


# Exact picks from the authentic Newc42 sheet. Preserve distinct variants
# where the pack provides them; don't substitute a weapon for jewelry.
_assign('items', 2, 4, 'armature de cuir')
_assign('items', 4, 5, 'plastron de tissu')
_assign('items', 7, 4, 'cuirasse cloutee', 'cotte rivetee')
_assign('items', 0, 5, 'armure ecailleuse', 'haubert beni')
_assign('items', 4, 5, 'armure runique', 'plastron du colosse')
_assign('items', 7, 4, 'cuirasse de verre')
_assign('items', 8, 4, "heaume de l'aube")
_assign('items', 5, 5, 'chapeau feutre')
_assign('items', 0, 5, 'cuirasse sanctifiee')
_assign('items', 6, 4, 'cuissots de granite')
_assign('items', 0, 4, 'bottes usees')
_assign('items', 5, 4, 'bottes renforcees')
_assign('items', 2, 5, 'bottes du vent')
_assign('items', 9, 4, 'bottes de plomb', 'bottes astrales')
_assign('items', 4, 4, 'couronne ancienne', 'couronne du zenith', "couronne de l'erudit noir")
_assign('items', 5, 1, 'pavois court')
_assign('items', 8, 1, 'bouclier a pointes', 'bouclier des epines')
_assign('items', 9, 1, 'egide des runes vives')
_assign('items', 8, 1, 'egide ecarlate')
_assign('items', 9, 3, 'elixir majeur')
_assign('items', 10, 3, 'panacee souveraine')
_assign('items', 10, 5, 'poudre philosophale')

# The packs don't contain everything. Reuse an existing canonical sprite
# for a cloak, sigil or orb rather than drawing a substitute.
_assign('wizard', 3, 6, "cape d'ombre", 'cape de traque', 'manteau des cometes', 'manteau des runes')
_assign('wizard', 0, 6, 'orbe des veilleurs')
_assign('wizard', 2, 6, 'orbe resonante')
