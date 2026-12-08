"""Unified spell/consumable favorites with persistent, stable key assignments.

Activation drives the existing decision services; it never implements a second
combat turn or spell-cost formula. Consumable identities survive bag reordering,
stack depletion, save/load and later acquisition of the same item.
"""
from __future__ import annotations

import hashlib
import json

from . import rules


BINDABLE_KEYS = tuple("1234567890") + ("f1", "f2", "f3", "f4", "f6", "f7", "f8", "f9", "f10")
_AZERTY = dict(zip(('&', 'é', '"', "'", '(', '-', 'è', '_', 'ç', 'à'), "1234567890"))


def normalize_key(key):
    key = str(key or "").strip().lower()
    if key.startswith("[") and key.endswith("]"):
        key = key[1:-1]
    return _AZERTY.get(key, key)


def consumable_token(item):
    if not isinstance(item, rules.Consumable):
        raise TypeError("Un favori consommable doit être un Consumable.")
    # Keep pre-rename saved bindings stable for the four common fragments.
    if item.effect.startswith('frag_') and item.name in ('Fragment de grenat','Fragment de quartz',"Fragment d'opale",'Fragment de perle'):
        item=item._replace(name=item.name.replace('Fragment ', 'Éclat ', 1))
    encoded = json.dumps(item._asdict(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "consumable:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:24]


def spell_token(sid):
    return "spell:" + str(sid)


def ensure_state(player):
    if not isinstance(getattr(player, "consumable_favorites", None), list):
        player.consumable_favorites = []
    if not isinstance(getattr(player, "favorite_consumable_catalog", None), dict):
        player.favorite_consumable_catalog = {}
    if not isinstance(getattr(player, "favorite_bindings", None), dict):
        player.favorite_bindings = {}
    valid_consumables = []
    from .services import canonical_fragment
    player.favorite_consumable_catalog={token:canonical_fragment(item) for token,item in player.favorite_consumable_catalog.items()}
    for token in player.consumable_favorites:
        item = player.favorite_consumable_catalog.get(token)
        if isinstance(item, rules.Consumable) and token == consumable_token(item) and token not in valid_consumables:
            valid_consumables.append(token)
    player.consumable_favorites = valid_consumables
    valid_tokens = {spell_token(sid) for sid in rules._favorite_spell_ids(player)} | set(valid_consumables)
    cleaned = {}
    used_tokens = set()
    for key, token in player.favorite_bindings.items():
        key = normalize_key(key)
        if key in BINDABLE_KEYS and token in valid_tokens and token not in used_tokens:
            cleaned[key] = token
            used_tokens.add(token)
    player.favorite_bindings = cleaned
    return player


def toggle_spell(player, sid):
    ensure_state(player)
    state = rules._toggle_spell_favorite(player, sid)
    ensure_state(player)
    return state


def is_consumable_favorite(player, item):
    ensure_state(player)
    return consumable_token(item) in player.consumable_favorites


def toggle_consumable(player, item):
    ensure_state(player)
    token = consumable_token(item)
    if token in player.consumable_favorites:
        player.consumable_favorites.remove(token)
        player.favorite_consumable_catalog.pop(token, None)
        ensure_state(player)
        return False
    player.consumable_favorites.append(token)
    player.favorite_consumable_catalog[token] = item
    return True


def remove(player, token):
    ensure_state(player)
    if token.startswith("spell:"):
        sid = token.removeprefix("spell:")
        if sid in rules._favorite_spell_ids(player):
            toggle_spell(player, sid)
            return True
    elif token in player.consumable_favorites:
        toggle_consumable(player, player.favorite_consumable_catalog[token])
        return True
    return False


def bind(player, token, key):
    """Assign one key to a favorite; reassigning a used key replaces its owner."""
    ensure_state(player)
    available = {spell_token(sid) for sid in rules._favorite_spell_ids(player)} | set(player.consumable_favorites)
    if token not in available:
        return False, "Ce favori n'est plus disponible."
    key = normalize_key(key)
    if key and key not in BINDABLE_KEYS:
        return False, "Choisissez 1–0 ou F1–F4 / F6–F10. F5 reste réservé à la sauvegarde."
    player.favorite_bindings = {k: value for k, value in player.favorite_bindings.items() if value != token}
    if key:
        player.favorite_bindings[key] = token
        return True, f"Raccourci attribué : {key.upper()}."
    return True, "Raccourci retiré."


def token_for_key(player, key):
    ensure_state(player)
    return player.favorite_bindings.get(normalize_key(key))


def key_for_token(player, token):
    ensure_state(player)
    return next((key for key, value in player.favorite_bindings.items() if value == token), "")


def _spell_block_reason(player, sid, context):
    if not player.spellbook_unlocked:
        return "Grimoire verrouillé."
    if not rules._spell_usable_in_context(sid, context):
        return "Combat uniquement." if context == "explore" else "Exploration uniquement."
    from .gold_magic import block_reason
    gold_block = block_reason(player, sid)
    if gold_block:
        return gold_block
    if not rules._spell_can_pay(player, sid):
        return "Emplacements de magie insuffisants."
    if rules._is_summon_spell_sid(sid):
        if rules._active_summon(player):
            return "Une invocation est déjà active."
        if rules._summon_spell_cd_left(player, sid):
            return "Cette invocation est en recharge."
    if context == "explore" and int(player.active_explore_spells.get(sid, 0)) > 0:
        return "Ce sort est déjà actif."
    if sid in rules.ROOM_RUNE_SIDS and int(getattr(player, 'room_rune_cooldowns', {}).get(sid, 0)) > 0:
        return "Cette rune se recharge encore sur de nouveaux étages."
    return ""


def _consumable_block_reason(player, item, quantity, context):
    if quantity <= 0:
        return "Épuisé : le raccourci sera réutilisé après réapprovisionnement."
    if item.effect == "flee" and context != "combat":
        return "La pierre de rappel s'utilise en combat."
    if item.effect == "restore_spell_slots" and player.spells_cast_this_floor <= 0:
        return "La réserve de magie est déjà pleine."
    if item.effect == "summon_full_heal" and not rules._active_summon(player):
        return "Aucune invocation à soigner."
    return ""


def entries(player, context="explore"):
    """Return display/action models without storing inventory indices in saves."""
    ensure_state(player)
    result = []
    for sid in rules._favorite_spell_ids(player):
        spell = rules._spell_by_id(sid)
        token = spell_token(sid)
        reason = _spell_block_reason(player, sid, context)
        result.append({
            "token": token, "kind": "spell", "name": spell.name, "item": spell,
            "sid": sid, "index": player.spell_scrolls.index(sid), "quantity": None,
            "key": key_for_token(player, token), "usable": not reason, "reason": reason,
            "description": rules._spell_effect_details(spell, player), "rarity": spell.rarity,
        })
    stacks = rules._consumable_stacks(player)
    for token in player.consumable_favorites:
        item = player.favorite_consumable_catalog[token]
        matches = [(index, stack) for index, stack in enumerate(stacks) if consumable_token(stack["item"]) == token]
        quantity = sum(stack["qty"] for _, stack in matches)
        reason = _consumable_block_reason(player, item, quantity, context)
        result.append({
            "token": token, "kind": "consumable", "name": item.name, "item": item,
            "index": matches[0][0] if matches else None, "quantity": quantity,
            "key": key_for_token(player, token), "usable": not reason, "reason": reason,
            "description": item.description, "rarity": item.rarity,
        })
    return result


def activate(engine, token, advance=None):
    """Submit one favorite through native services at exploration/combat roots.

    Return (accepted, message). A rejected favorite consumes no game decision.
    A successful combat action leaves victory/event acknowledgements for the UI.
    """
    step = advance or engine.advance
    request = engine.request
    if request is None or request.kind not in ("explore", "fight") or request.mode == "ack":
        return False, "Terminez d'abord la décision en cours."
    player = engine.player
    context = "combat" if request.kind == "fight" else "explore"
    entry = next((entry for entry in entries(player, context) if entry["token"] == token), None)
    if entry is None:
        return False, "Ce favori n'est plus disponible."
    if not entry["usable"]:
        return False, entry["reason"]
    if context == "explore":
        if entry["kind"] == "spell":
            step(("quick_spell", entry["index"] + 1))
        else:
            step(("action", "i"))
            if engine.request is None or engine.request.kind != "open_inventory":
                return False, "Le sac n'est pas disponible."
            step(f"uc{entry['index'] + 1}")
            if engine.request and engine.request.kind == "open_inventory" and engine.request.mode == "choice":
                step("q")
        return True, ""
    if entry["kind"] == "spell":
        step("3")
        if engine.request is None or engine.request.kind != "_cast_combat_spell":
            return False, "Ce sort n'est pas disponible maintenant."
        choices = engine.request.context.get("choices", [])
        if entry["sid"] not in choices:
            step("q")
            return False, "Ce sort n'est pas disponible maintenant."
        step(str(choices.index(entry["sid"]) + 1))
    else:
        step("4")
        if engine.request is None or engine.request.kind != "_use_combat_consumable":
            return False, "Ce consommable n'est pas disponible maintenant."
        step(str(entry["index"] + 1))
    return True, ""
