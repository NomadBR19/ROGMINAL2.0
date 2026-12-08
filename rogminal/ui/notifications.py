"""Acknowledgements that contain no decision or requested reading.

Sites are the stable source identifiers emitted by tools/extract_core.py.
Keep explicit choices, errors, tutorials, lore and combat results interactive.
"""

_SITES = {
    ('game_loop', 6380),                 # Item already picked up.
    ('game_loop', 6288),                 # Contract already accepted.
    ('maybe_autocomplete_quests', 4724), # Rewards already granted.
    ('open_village_contract_npc', 5869),
    ('open_village_healer', 5846),       # Paid healing completed.
    ('open_village_healer', 5853),       # Free healing completed.
}


def is_notification(request):
    return bool(request and request.mode == 'ack' and (
        (request.kind, request.site) in _SITES or request.kind == 'maybe_trigger_event'))
