"""Opt-in catalogue starter; never used by ordinary new games."""
from copy import deepcopy

import pygame

from .core import magic, rules


def catalogue():
    """All native equipment and consumable templates, in stable order."""
    from .core.equipment import graphical_pool
    return [*graphical_pool(), *rules.CONSUMABLE_POOL,
            *rules.HIGH_TIER_POTIONS, *rules.GEM_FRAGMENT_POOL]


def appearance(item, assets):
    # Compare actual 16-pixel artwork, including tint and transparent colorkeys.
    # This also handles shared fallback icons without duplicating asset mappings.
    icon = pygame.Surface((16, 16), pygame.SRCALPHA)
    icon.blit(assets.item(item, 2), (0, 0))
    return pygame.image.tobytes(icon, 'RGBA')


def grant_catalogue(player, assets):
    """Replace the starter bags with one playable item per rendered variant."""
    seen = set()
    inventory, consumables = [], []
    for template in catalogue():
        key = appearance(template, assets)
        if key in seen:
            continue
        seen.add(key)
        item = deepcopy(template)
        if isinstance(item, rules.Consumable):
            consumables.append({'item': item, 'qty': 1})
        else:
            inventory.append(item)
    player.inventory = inventory
    player.consumables = consumables
    player.spellbook_unlocked = True
    recipes = magic.recipes()
    player.spell_scrolls = [spell.sid for spell in rules.available_spells()] + [r['sid'] for r in recipes]
    player.custom_spells = {recipe['sid']: recipe for recipe in recipes}
    player.spell_favorites = []
    from .core.enchantments import RUNES
    player.enchantments = [{'name': name, 'bonuses': dict(effects)} for name, effects in RUNES]
    return len(seen)
