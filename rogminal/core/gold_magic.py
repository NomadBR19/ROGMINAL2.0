"""Bounded gold transmutation with a shared exploration cooldown."""
SPELL_IDS = frozenset(('gild_touch', 'prospection'))
COOLDOWN_FLOORS = 3


def applies(player, sid):
    return getattr(player, 'streamlined', False) and sid in SPELL_IDS


def remaining(player):
    return max(0, int(getattr(player, 'gold_spell_cd', 0)))


def block_reason(player, sid):
    if applies(player, sid) and remaining(player):
        left = remaining(player)
        unit = 'étage inédit' if left == 1 else 'étages inédits'
        return f'Transmutation en recharge : {left} {unit} à découvrir.'
    return ''


def gain(player, spell):
    from . import rules
    multiplier = rules._spell_power_mult(player)
    if applies(player, spell.sid):
        return max(1, int(spell.power * .5 * min(2.0, multiplier)))
    return int(spell.power * multiplier)


def start(player, sid):
    if applies(player, sid):
        player.gold_spell_cd = COOLDOWN_FLOORS


def enter_new_floor(player):
    if remaining(player):
        player.gold_spell_cd = remaining(player) - 1


def details(player, spell):
    status = f'{remaining(player)}/{COOLDOWN_FLOORS}' if remaining(player) else str(COOLDOWN_FLOORS)
    return (f'Exploration • +{gain(player, spell)} or • recharge commune aux deux sorts : '
            f'{status} nouveaux étages • bonus de puissance plafonné à ×2')
