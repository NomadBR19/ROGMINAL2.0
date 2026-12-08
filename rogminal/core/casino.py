"""Casino-only progression: modest equipment, rare early jackpots, no +n."""
import random

RARITIES = ('Commun', 'Rare', 'Épique', 'Légendaire')
SCROLL_CHANCE = .03
PROGRESSION = (
    (0, (93.8, 6, .2, 0)),
    (5, (90.6, 9, .4, 0)),
    (10, (78.5, 20, 1.5, 0)),
    (20, (58, 35, 6.7, .3)),
    (30, (40, 45, 13.5, 1.5)),
    (50, (15, 55, 26, 4)),
    (100, (2, 43, 43, 12)),
)


def weights(depth):
    depth = max(0, depth)
    for (start, low), (end, high) in zip(PROGRESSION, PROGRESSION[1:]):
        if depth <= end:
            t = (depth-start)/(end-start)
            return tuple(a+(b-a)*t for a, b in zip(low, high))
    return PROGRESSION[-1][1]


def roll(player, depth):
    from . import equipment, enchantments
    rarity = random.choices(RARITIES, weights=weights(depth), k=1)[0]
    if player.klass == 'Mage' and random.random() < SCROLL_CHANCE:
        from .mage_content import scroll
        return scroll(player, depth, rarity)
    item = equipment.choose([item for item in equipment.pool(player) if item.rarity == rarity],player)
    return enchantments.roll(item, player)
