"""Optional crafted spells built from the existing consumable fragments.

Native spell pools are unchanged. Permanent bonuses use a rising fragment cost,
only on demand. Crafting consumes 1/2/3 fragments and adds a Spell identifier
to the existing spellbook. Combat pays spell slots in the native cast service;
``cast`` only applies the effect and never charges a second time.
"""

from copy import deepcopy
from types import SimpleNamespace

from .protocol import presentation


FORMS = {
    "trait": {"label": "Trait", "rarity": "Rare", "cost": 1, "power": 4,
              "coefficient": 0.80, "variance": 2},
    "orbe": {"label": "Orbe", "rarity": "Épique", "cost": 2, "power": 6,
             "coefficient": 1.00, "variance": 4},
    "nova": {"label": "Nova", "rarity": "Légendaire", "cost": 3, "power": 8,
             "coefficient": 1.20, "variance": 6},
}
ESSENCES = {
    "braise": {"label": "Braise", "suffix": "de braise", "fragment_effect": "frag_atk_pct",
               "fragment_label": "grenat / rubis", "coefficient": 1.12,
               "description": "Impact de braise : dégâts magiques renforcés."},
    "givre": {"label": "Givre", "suffix": "de givre", "fragment_effect": "frag_def_pct",
              "fragment_label": "quartz / saphir", "coefficient": 0.90,
              "description": "Dégâts magiques et ATK ennemie affaiblie pendant 2 tours."},
    "vide": {"label": "Vide", "suffix": "du vide", "fragment_effect": "frag_spell_pct",
             "fragment_label": "opale / améthyste", "coefficient": 0.90,
             "description": "Dégâts magiques et DEF ennemie réduite pendant 2 tours."},
    "stellaire": {"label": "Stellaire", "suffix": "stellaire", "fragment_effect": "frag_crit_flat",
                  "fragment_label": "perle / diamant", "coefficient": 0.85,
                  "description": "Dégâts magiques accompagnés d'un petit soin."},
}


def _recipe(form, essence):
    if form not in FORMS or essence not in ESSENCES:
        raise ValueError("Forme ou essence inconnue.")
    shape, element = FORMS[form], ESSENCES[essence]
    return {
        "sid": f"crafted_{form}_{essence}", "form": form, "essence": essence,
        "name": f"{shape['label']} {element['suffix']}", "rarity": shape["rarity"],
        "power": shape["power"], "cost": shape["cost"], "slot_cost": shape["cost"],
        "fragment_effect": element["fragment_effect"], "fragment_label": element["fragment_label"],
        "description": element["description"],
        "coefficient": shape["coefficient"] * element["coefficient"],
        "variance": shape["variance"], "crafted": True,
    }


def recipes():
    """Return the twelve deterministic recipes as independent dictionaries."""
    return [_recipe(form, essence) for form in FORMS for essence in ESSENCES]


def _recipe_for_sid(sid):
    if not isinstance(sid, str) or not sid.startswith("crafted_"):
        return None
    parts = sid.split("_")
    if len(parts) != 3 or parts[1] not in FORMS or parts[2] not in ESSENCES:
        return None
    return _recipe(parts[1], parts[2])


def spell_by_id(sid):
    """Resolve a crafted identifier without adding it to native loot pools."""
    from . import rules

    recipe = _recipe_for_sid(sid)
    if recipe is None:
        return None
    return rules.Spell(sid, recipe["name"], recipe["rarity"], "combat",
                       recipe["description"], recipe["power"])


def _bag_snapshot(player):
    from . import rules

    # Native normalization replaces the bag; doing it on a copy keeps previews
    # and failed purchases strictly free of side effects.
    holder = SimpleNamespace(consumables=deepcopy(getattr(player, "consumables", [])),
                             streamlined=getattr(player, "streamlined", False))
    return rules._consumable_stacks(holder)


def _damage_range(player, recipe):
    from . import rules

    base = rules._spell_damage_base(player, recipe["power"])
    scaled = int(base * recipe["coefficient"] * rules._spell_damage_mult(player))
    specials = player.all_specials()
    bonus = int(round(float(specials.get("spell_damage", 0))))
    combat_buffs = rules._active_next_combat_buffs(player)
    multiplier = 1.0 + combat_buffs.get("spell_pct", 0.0) + max(0.0, specials.get("perm_frag_spell_pct", 0.0))
    return tuple(max(1, int((max(1, scaled + variance) + bonus) * multiplier))
                 for variance in (0, recipe["variance"]))


def preview(player, form, essence):
    """Describe a recipe and noncritical damage range without mutations/RNG."""
    recipe = _recipe(form, essence)
    available = sum(stack["qty"] for stack in _bag_snapshot(player)
                    if stack["item"].effect == recipe["fragment_effect"])
    known = recipe["sid"] in player.spell_scrolls
    low, high = _damage_range(player, recipe)
    return recipe | {
        "available": available, "known": known,
        "can_craft": available >= recipe["cost"] and not known,
        "damage_min": low, "damage_max": high, "damages": (low, high),
        "effect": effect_details(spell_by_id(recipe["sid"]), player),
    }


def craft(player, form, essence):
    """Pay native fragments atomically, then learn a persistent crafted spell."""
    try:
        recipe = _recipe(form, essence)
    except (ValueError, TypeError):
        return False, "Forme ou essence inconnue."
    if recipe["sid"] in player.spell_scrolls:
        return False, "Ce sort façonné est déjà connu."
    metadata = getattr(player, "custom_spells", {})
    if not isinstance(metadata, dict):
        return False, "Les données des sorts façonnés sont invalides."
    stacks = _bag_snapshot(player)
    matching = [index for index, stack in enumerate(stacks)
                if stack["item"].effect == recipe["fragment_effect"]]
    if sum(stacks[index]["qty"] for index in matching) < recipe["cost"]:
        return False, f"Il faut {recipe['cost']} fragment(s) {recipe['fragment_label']}."
    # Preserve more powerful consumables when common fragments can pay first.
    ranking = {"Commun": 0, "Rare": 1, "Épique": 2, "Légendaire": 3}
    matching.sort(key=lambda index: ranking.get(stacks[index]["item"].rarity, 4))
    remaining = recipe["cost"]
    for index in matching:
        taken = min(remaining, stacks[index]["qty"])
        stacks[index]["qty"] -= taken
        remaining -= taken
        if not remaining:
            break
    # All validation/calculation precedes this commit. No native fragment's
    # permanent bonus or temporary combat buff is granted by spending it.
    player.consumables = [stack for stack in stacks if stack["qty"] > 0]
    player.spell_scrolls = [*player.spell_scrolls, recipe["sid"]]
    player.custom_spells = metadata | {recipe["sid"]: recipe}
    player.spellbook_unlocked = True
    return True, f"{recipe['name']} rejoint votre grimoire."


def effect_details(spell, player):
    """Use the same formula inputs as casting, with no critical multiplier."""
    from . import rules

    recipe = _recipe_for_sid(getattr(spell, "sid", None))
    if recipe is None:
        return "Sort façonné inconnu."
    low, high = _damage_range(player, recipe)
    extra = ""
    if recipe["essence"] == "givre":
        extra = f" · -{max(1, int(1 + rules._spell_pouv(player) * 0.16))} ATK (2 tours)"
    elif recipe["essence"] == "vide":
        extra = f" · -{max(1, int(1 + rules._spell_pouv(player) * 0.20))} DEF (2 tours)"
    elif recipe["essence"] == "stellaire":
        heal = rules._spell_heal_amount(player, recipe["power"], ratio=0.22)
        extra = f" · soin {heal} PV"
    return f"FAÇONNÉ · {FORMS[recipe['form']]['label']} + {ESSENCES[recipe['essence']]['label']} · dégâts {low}-{high}{extra}"


def cast(player, monster, spell, p_specs, combat_state, spell_crit=False):
    """Apply one crafted effect; the native caller validates/pays spell slots."""
    from . import rules

    recipe = _recipe_for_sid(getattr(spell, "sid", None))
    if recipe is None or not player.is_alive() or not monster.is_alive():
        return False
    bonus = int(round(float(p_specs.get("spell_damage", 0.0))))
    multiplier = max(0.3, float(p_specs.get("frag_spell_mult", 1.0)))
    damage = rules._spell_damage_roll(player, recipe["power"], 0, recipe["variance"], recipe["coefficient"])
    damage = max(1, int((damage + bonus) * multiplier))
    if spell_crit:
        damage = max(1, int(damage * 1.65))
    monster.take_damage(damage)
    detail = ""
    if recipe["essence"] == "givre":
        amount = max(1, int(1 + rules._spell_pouv(player) * 0.16))
        combat_state["enemy_weaken_turns"] = max(combat_state.get("enemy_weaken_turns", 0), 2)
        combat_state["enemy_weaken_amount"] = max(combat_state.get("enemy_weaken_amount", 0), amount)
        detail = f", -{amount} ATK ennemi (2 tours)"
    elif recipe["essence"] == "vide":
        amount = max(1, int(1 + rules._spell_pouv(player) * 0.20))
        combat_state["enemy_def_shred_turns"] = max(combat_state.get("enemy_def_shred_turns", 0), 2)
        combat_state["enemy_def_shred_amount"] = max(combat_state.get("enemy_def_shred_amount", 0), amount)
        detail = f", -{amount} DEF ennemi (2 tours)"
    elif recipe["essence"] == "stellaire":
        before = player.hp
        player.heal(rules._spell_heal_amount(player, recipe["power"], ratio=0.22))
        detail = f", +{player.hp - before} PV"
    presentation.log(f"{recipe['name']} : {damage} dégâts{detail}.")
    return True
