"""Innate magical gear and shared scroll rewards for the graphical campaign."""
import random

# name, slot, rarity, HP, ATK, DEF, innate effects, atlas, cell, palette
GEAR = (
    ('Robe de novice', 'armor', 'Commun', 3, 0, 1, {'pouv': 1}, 'wizard', (3, 6), (92, 177, 219)),
    ('Anneau de braisette', 'accessory', 'Commun', 0, 0, 0, {'spell_damage': 1}, 'wizard', (2, 4), (222, 142, 75)),
    ('Sceau de réserve', 'accessory', 'Commun', 2, 0, 0, {'spell_slots': 1}, 'wizard', (1, 6), (104, 199, 166)),
    ('Bâton des deux voies', 'weapon', 'Commun', 0, 3, 0, {'pouv': 1}, 'items', (2, 3), (196, 144, 221)),
    ('Robe de veille astrale', 'armor', 'Rare', 6, 0, 2, {'pouv': 2, 'spell_slots': 1}, 'wizard', (3, 6), (97, 117, 231)),
    ('Médaillon du duelliste', 'accessory', 'Rare', 2, 2, 0, {'pouv': 2}, 'wizard', (2, 5), (221, 158, 115)),
    ('Manteau du rempart bleu', 'armor', 'Épique', 10, 0, 3, {'pouv': 2, 'spell_defense': 3}, 'wizard', (3, 6), (53, 174, 235)),
    ('Tunique des braises vives', 'armor', 'Épique', 6, 1, 2, {'pouv': 3, 'spell_damage': 2}, 'wizard', (3, 6), (238, 109, 76)),
    ('Grimoire des longues veilles', 'accessory', 'Épique', 4, 0, 1, {'pouv': 2, 'spell_slots': 2}, 'wizard', (0, 3), (112, 204, 170)),
    ('Anneau du prisme brisé', 'accessory', 'Épique', 0, 0, 0, {'pouv': 3, 'spell_crit': .04}, 'wizard', (1, 4), (213, 113, 230)),
    ('Sceptre du crépuscule double', 'weapon', 'Épique', 0, 6, 0, {'pouv': 3, 'spell_damage': 1}, 'weapons', (0, 8), (192, 125, 243)),
    ('Robe de la constellation', 'armor', 'Légendaire', 12, 0, 4, {'pouv': 4, 'spell_slots': 2}, 'wizard', (3, 6), (220, 182, 88)),
    ('Manteau du dernier souffle', 'armor', 'Légendaire', 16, 0, 3, {'spell_defense': 4, 'regen': 2}, 'wizard', (3, 6), (101, 215, 165)),
    ('Talisman du soleil intérieur', 'accessory', 'Légendaire', 4, 0, 0, {'pouv': 5, 'spell_power': .15}, 'wizard', (1, 5), (244, 166, 73)),
    ('Sceau des deux couronnes', 'accessory', 'Légendaire', 5, 3, 1, {'pouv': 4, 'spell_crit': .03}, 'wizard', (1, 6), (182, 133, 247)),
    ('Codex de la source profonde', 'accessory', 'Légendaire', 6, 0, 1, {'pouv': 3, 'spell_slots': 3}, 'wizard', (1, 3), (87, 180, 240)),
)


def additions():
    from . import rules as r
    return [r.Item(name, slot, hp, atk, defense, 0, rarity,
                   'Magie innée conservée lors du désenchantement.',
                   {**effects, '_innate': dict(effects)})
            for name, slot, rarity, hp, atk, defense, effects, *_ in GEAR]


def scroll(player, depth, rarity=None):
    from . import rules as r
    if rarity:
        pool = [s for s in r.available_spells() if s.rarity == rarity]
        fresh = [s for s in pool if s.sid not in player.spell_scrolls]
        return random.choice(fresh or pool)
    return r._spell_by_id(r._pick_spell_ids(depth, player.spell_scrolls, source='loot')[0])


def grant_scroll(player, spell):
    player.spellbook_unlocked = True
    # Once the complete tier is known, a duplicate never duplicates a hotkey.
    if spell.sid not in player.spell_scrolls:
        player.spell_scrolls.append(spell.sid)
    else:
        player.spells_cast_this_floor = max(0, player.spells_cast_this_floor - 1)


def starter_offer(player):
    from . import rules as r
    from .protocol import Request
    picks = r._pick_spell_ids(0, set(), count=3, source='starter')
    offensive = {'pulse', 'spark', 'frostbind', 'withering_hex', 'sunder_ward',
                 'arcbolt', 'siphon', 'rift', 'nova', 'comet'}
    if not offensive.intersection(picks):
        picks[-1] = 'pulse'
    while True:
        answer = yield Request('mage_starter', {'player': player, 'picks': picks}, mode='choice')
        if str(answer) in ('1', '2', '3'):
            player.spell_scrolls = [picks[int(answer)-1]]
            player.mage_starter_chosen = True
            return
