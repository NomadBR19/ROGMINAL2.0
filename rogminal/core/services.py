"""Enchanter services and equipment operations using the existing rules."""

from .protocol import Request, presentation
from math import isqrt


def canonical_fragment(item):
    if getattr(item, 'effect', '').startswith('frag_') and item.name.startswith('Éclat '):
        return item._replace(name=item.name.replace('Éclat ', 'Fragment ', 1))
    return item


def fragment_cost(player):
    """Shared rising cost across all permanent fragment bonuses."""
    return 5 + max(0, int(getattr(player, 'fragment_permanents_bought', 0)))


def fragment_quote(player, available, all_batches=False):
    cost=fragment_cost(player)
    available=max(0,int(available))
    if not all_batches:
        return (1,cost) if available>=cost else (0,0)
    # Sum of n consecutive costs: n * (2*cost+n-1) / 2.
    n=max(0,(isqrt((2*cost-1)**2+8*available)-(2*cost-1))//2)
    return n,n*(2*cost+n-1)//2


def fragment_sell_value(item):
    return {'Commun':3, 'Rare':6, 'Épique':10, 'Légendaire':15}.get(item.rarity,3)


def convert_fragments(player, item, all_batches=False):
    """Pay 5, 6, 7... identical fragments, including each step in bulk buys."""
    from . import rules
    item = canonical_fragment(item)
    stacks = rules._consumable_stacks(player)
    available = sum(s['qty'] for s in stacks if s['item'] == item)
    batches, spent_total = fragment_quote(player,available,all_batches)
    if not getattr(item, 'effect', '').startswith('frag_') or not batches:
        return False, f'Il faut {fragment_cost(player)} fragments identiques.'
    if not rules._grant_fragment_permanent(player, item):
        return False, 'Ce fragment ne peut pas être converti.'
    for _ in range(batches - 1):
        rules._grant_fragment_permanent(player, item)
    player.fragment_permanents_bought=fragment_cost(player)-5+batches
    remaining = spent_total
    for stack in stacks:
        if stack['item'] == item:
            spent = min(remaining, stack['qty'])
            stack['qty'] -= spent
            remaining -= spent
    player.consumables = [s for s in stacks if s['qty'] > 0]
    return True, f'{spent_total} fragments : {batches} bonus permanent(s). Prochain coût : {fragment_cost(player)}.'


def loot_casino(player, depth=0):
    from . import casino, rules
    from .mage_content import grant_scroll
    cost = 20
    depth = max(0, getattr(player, 'max_depth_reached', 0)) if depth < 0 else depth
    odds = casino.weights(depth)
    while True:
        choice = yield _decision('open_casino', player, 'menu', 'Casino — Objets mystères',
            [f'Un lot aléatoire pour {cost} or. Mage : 3 % de parchemins.',
             'Lots du casino : revente limitée à 10 or, non recyclables.',
             '1) Acheter un objet mystère', '10) Acheter dix objets (200 or)', 'q) Retour'], cost=cost, depth=depth, odds=odds)
        if choice in ('q', ''):
            return
        if choice not in ('1', '10'):
            continue
        count = int(choice)
        total = count * cost
        item = None
        items = []
        if player.gold < total:
            message = 'Or insuffisant.'
        elif not getattr(player,'streamlined',False) and len(player.inventory)+count > player.inventory_limit:
            message = 'Inventaire plein.'
        else:
            for _ in range(count):
                prize = casino.roll(player, depth)
                if isinstance(prize, rules.Spell):
                    items.append(prize)
                else:
                    items.append(prize._replace(special={**(prize.special or {}), '_casino': True},
                        description=prize.description+' Lot du casino : revente 10 or maximum, non recyclable.'))
            player.gold -= total
            for prize in items:
                if isinstance(prize, rules.Spell):
                    grant_scroll(player, prize)
                else:
                    player.inventory.append(prize)
            item = max(items, key=lambda prize: casino.RARITIES.index(prize.rarity))
            message = '\n'.join(prize.name for prize in items)
        presentation.clear()
        presentation.panel('Casino', [message])
        yield Request('open_casino', {'player': player, 'item': item, 'stage': 'result',
                                    'depth': depth, 'odds': odds, 'items': items, 'count': count}, mode='ack')


def recyclable(item):
    from . import rules
    return isinstance(item, rules.Item) and not (item.special or {}).get('_casino')


def unequip(player, slot):
    if slot not in ("weapon", "armor", "accessory"):
        return False, "Emplacement inconnu."
    item = player.equipment.get(slot)
    if item is None:
        return False, "Cet emplacement est vide."
    if not getattr(player,'streamlined',False) and len(player.inventory) >= player.inventory_limit:
        return False, "Inventaire plein : aucune place pour cet objet."
    was_alive = player.hp > 0
    player.equipment[slot] = None
    player._apply_modifiers(item, remove=True)
    if not was_alive:
        player.hp = 0
    player.hp = max(0, min(player.hp, player.max_hp))
    player.inventory.append(item)
    return True, f"{item.name} a été déséquipé."


def _decision(kind, player, stage, title, lines, **context):
    presentation.clear()
    presentation.panel(title, lines)
    return Request(kind, {"player": player, "stage": stage, **context}, mode="choice")


def enchant_equipment(player, depth=0):
    """Reinforce equipped gear with the native cost, caps and failure risk."""
    from . import rules

    while True:
        equipped = [(slot, item) for slot, item in player.equipment.items() if item]
        cost = rules.BALANCE["casino_upgrade_cost_base"] + player.level * 5
        risk = max(0.0, min(0.5, float(rules.BALANCE.get("casino_upgrade_break_chance", 0.02))))
        progression_depth = max(int(depth), int(getattr(player, "max_depth_reached", 0)))
        legendary_cap = rules._item_upgrade_limit(
            next((item for _, item in equipped if item.rarity == "Légendaire"), None),
            player, progression_depth) if any(item.rarity == "Légendaire" for _, item in equipped) else 4
        lines = [f"Renforcement : {cost} or. Risque de casse de base : {risk:.1%}.",
                 "Risque par niveau visé : +1 2 %, +2 4 %, +3 8 %, +4 16 %.",
                 f"Rare +1 max ; Épique +2 max ; Légendaire +{legendary_cap} max (puis +1 tous les 5 étages après le 20)."]
        lines += [f"{i}) {item.name} · {rules._item_upgrade_cap_text(item, player, progression_depth)} · Casse : {rules._upgrade_break_chance_for_item(item, risk):.0%}" for i, (_, item) in enumerate(equipped, 1)]
        lines += ["q) Retour"]
        choice = yield _decision("enchant_equipment", player, "item", "Enchanteur — Renforcement", lines,
                                 depth=depth, equipped=equipped, upgrade_cost=cost, break_chance=risk)
        if choice in ("q", ""):
            return
        if not str(choice).isdigit() or not 1 <= int(choice) <= len(equipped):
            continue
        slot, item = equipped[int(choice) - 1]
        if not rules._can_upgrade_item(item, player, progression_depth) or player.gold < cost:
            presentation.panel("Renforcement impossible", ["Cap atteint ou or insuffisant."])
            yield Request("enchant_equipment", {"player": player, "stage": "result"}, mode="ack")
            continue
        actual_risk = rules._upgrade_break_chance_for_item(item, risk)
        choice = yield _decision("enchant_equipment", player, "confirm", "Confirmer le renforcement",
                                 [item.name, f"Coût : {cost} or. Risque de casse : {actual_risk:.1%}.",
                                  "o) Renforcer", "n) Annuler"], slot=slot, item=item, upgrade_cost=cost, break_chance=actual_risk)
        if choice not in ("o", "y"):
            continue
        guard = False
        if (item.special or {}).get("cursed") and rules._has_fragment_guard(player):
            choice = yield _decision("enchant_equipment", player, "guard", "Protection de l'objet maudit",
                                     ["Un fragment évite la casse en cas d'échec.", "o) Utiliser la protection", "n) Sans protection"], slot=slot)
            guard = choice in ("o", "y")
        result = rules._casino_upgrade_equipped_item(
            player, slot, cost, risk, use_fragment_guard=guard, depth=progression_depth)
        labels = {"upgraded": "Objet renforcé.", "broke": "L'objet s'est brisé.",
                  "guarded": "Tentative ratée ; le fragment a protégé l'objet.",
                  "blocked_cap": "Cap atteint.", "blocked_gold": "Or insuffisant.", "blocked_missing": "Objet absent."}
        presentation.clear()
        presentation.panel("Enchanteur", [labels.get(result["status"], "Opération annulée."),
                                          f"Or restant : {player.gold}."])
        yield Request("enchant_equipment", {"player": player, "stage": "result", "result": result}, mode="ack")


def open_enchanter(player, depth=0):
    """Core decisions remain usable without the client's private workshop UI."""
    from . import magic, rules

    action = getattr(player, "enchanter_action", None)
    if hasattr(player, "enchanter_action"):
        del player.enchanter_action
    if action == "upgrade":
        yield from enchant_equipment(player, depth)
        return
    while True:
        choice = yield _decision("open_enchanter", player, "menu", "Enchanteur",
                                 ["1) Concevoir un sort", "2) Renforcer l'équipement", "3) Fragments : bonus permanent", "q) Retour"], depth=depth)
        if choice in ("q", ""):
            return
        if choice == "2":
            yield from enchant_equipment(player, depth)
            continue
        if choice == '3':
            items=list(dict.fromkeys(s['item'] for s in rules._consumable_stacks(player) if s['item'].effect.startswith('frag_')))
            choice=yield _decision('open_enchanter',player,'fragments',f'Bonus permanent : {fragment_cost(player)} fragments identiques',
                [f'{i}) {item.name}' for i,item in enumerate(items,1)]+['q) Retour'])
            if str(choice).isdigit() and 1<=int(choice)<=len(items):
                okay,message=convert_fragments(player,items[int(choice)-1])
                presentation.clear()
                presentation.panel('Enchanteur',[message])
                yield Request('open_enchanter',{'player':player,'converted':okay},mode='ack')
            continue
        if choice != "1":
            continue
        forms = list(magic.FORMS)
        choice = yield _decision("open_enchanter", player, "form", "Choisir la forme",
                                 [f"{i}) {form.title()}" for i, form in enumerate(forms, 1)] + ["q) Annuler"])
        if not str(choice).isdigit() or not 1 <= int(choice) <= len(forms):
            continue
        form = forms[int(choice) - 1]
        essences = list(magic.ESSENCES)
        choice = yield _decision("open_enchanter", player, "essence", "Choisir l'essence",
                                 [f"{i}) {essence.title()}" for i, essence in enumerate(essences, 1)] + ["q) Annuler"], form=form)
        if not str(choice).isdigit() or not 1 <= int(choice) <= len(essences):
            continue
        essence = essences[int(choice) - 1]
        preview = magic.preview(player, form, essence)
        choice = yield _decision("open_enchanter", player, "confirm", preview["name"],
                                 [preview["effect"], f"Coût : {preview['cost']} fragments ; disponibles : {preview['available']}.",
                                  "o) Façonner", "n) Annuler"], preview=preview)
        if choice in ("o", "y"):
            okay, message = magic.craft(player, form, essence)
            presentation.clear()
            presentation.panel("Enchanteur", [message])
            yield Request("open_enchanter", {"player": player, "stage": "result", "crafted": okay}, mode="ack")
