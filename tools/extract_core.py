"""Reproducibly extract ROGMINAL's original rules as decision generators.

The presentation boundary and four documented defects are rewritten. Original line numbers are retained
in Request.site so a decision can be traced to its terminal implementation.
Run from any directory: python tools/extract_core.py
"""
from __future__ import annotations

import ast
import copy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "rpg_roguelike_terminal.py"
TARGET = ROOT / "rogminal" / "core" / "rules.py"

REMOVE = {
    "_getch_timeout", "_getch_blocking", "read_command", "enable_windows_ansi",
    "clear_screen", "pause", "begin_frame_redraw", "draw_box", "title_menu",
    "rgb", "c", "_combat_panel",
}

SUPPORT = '''
from .protocol import Request, presentation
from . import magic, services, room_events, exploration, enchantments, hazards, equipment, gold_magic, treasures
from .interactions import nearest_interaction, actor_at, prepare_floor_actors, tick_safe_npcs, retire_asset_guide

def c(text, *styles):
    return str(text)

def rgb(r, g, b):
    return ''

def draw_box(title, lines, width=None, border_style=None, title_style=None):
    presentation.panel(title, lines)

def clear_screen():
    presentation.clear()

def _combat_panel(player, monster, mname, sprite_m, depth, summon=None):
    presentation.show_combat(player, monster, mname, depth, summon)

def _no_wait(*args, **kwargs):
    return None

def level_xp_threshold(player):
    """Increasing campaign costs; retain the terminal reference profile."""
    base = int(BALANCE['level_xp_threshold'])
    if not getattr(player, 'streamlined', False):
        return base
    previous_levels = max(0, int(player.level) - 1)
    return base + 20 + 15 * previous_levels + previous_levels * previous_levels
'''

INITIAL_STATE = '''
if state is None:
    player = Player('Héros', klass='Guerrier')
    village = VillageFloor()
    floors = [Floor(0)]
    cur = -1
    pos = village.start
else:
    player = state['player']
    village = state['village']
    floors = state['floors']
    cur = state['cur']
    pos = tuple(state['pos'])
exploration.prepare(player, floors, cur)
'''


def call_name(node):
    return node.func.id if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) else None


class OwnCalls(ast.NodeVisitor):
    def __init__(self, node):
        self.calls = set()
        for statement in node.body:
            self.visit(statement)

    def visit_FunctionDef(self, node):
        pass

    def visit_ClassDef(self, node):
        pass

    def visit_Call(self, node):
        name = call_name(node)
        if name:
            self.calls.add(name)
        self.generic_visit(node)


class BoundaryTransformer(ast.NodeTransformer):
    def __init__(self, suspended):
        self.suspended = suspended
        self.current = "module"

    def visit_FunctionDef(self, node):
        previous = self.current
        self.current = node.name
        node = self.generic_visit(node)
        self.current = previous
        return node

    def request(self, node, kind, mode):
        prompt = node.args[0] if node.args and call_name(node) != "read_command" else ast.Constant("")
        context = ast.Call(ast.Attribute(ast.Call(ast.Name("locals", ast.Load()), [], []), "copy", ast.Load()), [], [])
        request = ast.Call(ast.Name("Request", ast.Load()), [], [
            ast.keyword("kind", ast.Constant(kind)),
            ast.keyword("context", context),
            ast.keyword("prompt", prompt),
            ast.keyword("mode", ast.Constant(mode)),
            ast.keyword("site", ast.Constant(getattr(node, "lineno", 0))),
        ])
        return ast.copy_location(ast.Yield(request), node)

    def visit_Call(self, node):
        name = call_name(node)
        if name == "input":
            return self.request(node, self.current, "choice")
        if name == "pause":
            return self.request(node, self.current, "ack")
        if name == "read_command":
            return self.request(node, "explore", "explore")
        node = self.generic_visit(node)
        if name in self.suspended:
            return ast.copy_location(ast.YieldFrom(node), node)
        if name == "print":
            node.func = ast.Attribute(ast.Name("presentation", ast.Load()), "log", ast.Load())
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if (node.func.value.id, node.func.attr) == ("time", "sleep"):
                node.func = ast.Name("_no_wait", ast.Load())
        return node


class RuleCorrections(ast.NodeTransformer):
    """Four minimal bug fixes, kept explicit and separate from UI extraction.

    See docs/REGRESSION_FIXES.md for the behavior and regression coverage.
    The preserved terminal source remains unchanged for comparisons.
    """

    def visit_FunctionDef(self, node):
        if node.name == "_add_consumable":
            loop = next(statement for statement in node.body if isinstance(statement, ast.For))
            # Fragment conversion normalizes and replaces player.consumables.
            # Reacquire the live bag before inserting the next unit in a batch.
            loop.body.insert(0, ast.parse("stacks = _consumable_stacks(player)").body[0])
        elif node.name == "upgrade_item":
            for conditional in ast.walk(node):
                if isinstance(conditional, ast.If) and ast.unparse(conditional.test) == "isinstance(v, int)":
                    conditional.test = ast.parse("isinstance(v, int) and not isinstance(v, bool)", mode="eval").body
        elif node.name == "fight":
            victory = next(statement for statement in ast.walk(node)
                           if isinstance(statement, ast.If) and ast.unparse(statement.test) == "monster.hp <= 0")
            credit = next(statement for statement in victory.body
                          if isinstance(statement, ast.AugAssign)
                          and ast.unparse(statement.target) == "player.gold")
            victory.body.remove(credit)
            final_gold = next(i for i, statement in enumerate(victory.body)
                              if isinstance(statement, ast.Assign)
                              and ast.unparse(statement) == "gold_gain = int(gold_gain * (1.0 + greed))")
            victory.body.insert(final_gold + 1, credit)
        elif node.name == "game_loop":
            for statement in ast.walk(node):
                for field, value in ast.iter_fields(statement):
                    if not isinstance(value, list):
                        continue
                    for index, child in enumerate(list(value)):
                        if (isinstance(child, ast.Assign)
                            and isinstance(child.value, ast.Call)
                            and call_name(child.value) == "maybe_trigger_event"):
                            guard = ast.parse("if not player.is_alive():\n    return 'dead'").body[0]
                            value.insert(index + 1, guard)
        return node


class CraftedMagicExtension(ast.NodeTransformer):
    """Add an explicit extension without changing the twenty-four native spells."""

    def visit_FunctionDef(self, node):
        if node.name == "_spell_by_id":
            node.body = ast.parse("return SPELLS_BY_ID.get(sid) or magic.spell_by_id(sid)").body
        elif node.name == "_spell_effect_details":
            node.body[:0] = ast.parse(
                "if sp.sid.startswith('crafted_'):\n    return magic.effect_details(sp, player)"
            ).body
        elif node.name == "_cast_combat_spell":
            index = next(index for index, statement in enumerate(node.body)
                         if isinstance(statement, ast.If) and ast.unparse(statement.test) == "sid == 'pulse'")
            crafted = ast.parse(
                "if sid.startswith('crafted_'):\n"
                "    if not magic.cast(player, monster, sp, p_specs, combat_state, spell_crit):\n"
                "        return (False, None, None)"
            ).body[0]
            crafted.orelse = [node.body[index]]
            node.body[index] = crafted
        return node


class StreamlinedGameplay(ast.NodeTransformer):
    """Opt-in convenience profile; plain Player retains the reference rules."""

    def visit_Compare(self, node):
        node=self.generic_visit(node)
        expression=ast.unparse(node)
        if expression in ('len(player.inventory) >= player.inventory_limit', 'len(stacks) >= limit'):
            return ast.BoolOp(ast.And(),[ast.parse("not getattr(player, 'streamlined', False)",mode='eval').body,node])
        if expression=='len(player.inventory) < player.inventory_limit':
            return ast.BoolOp(ast.Or(),[ast.parse("getattr(player, 'streamlined', False)",mode='eval').body,node])
        return node

    def visit_Constant(self, node):
        if isinstance(node.value, str):
            for gem in ('grenat', 'quartz', 'perle'):
                node.value = node.value.replace('Éclat de ' + gem, 'Fragment de ' + gem)
            node.value = node.value.replace("Éclat d'opale", "Fragment d'opale")
            node.value = node.value.replace('prochain éclat commun', 'prochain fragment commun')
        return node

    def visit_Call(self, node):
        if call_name(node) == "_stack_max_for_consumable" and len(node.args) == 1:
            node.args.append(ast.Name("player", ast.Load()))
        return self.generic_visit(node)

    def visit_FunctionDef(self, node):
        if node.name == "_stack_max_for_consumable":
            node.args.args.append(ast.arg(arg="player"))
            node.args.defaults.append(ast.Constant(None))
            node.body[-1:] = ast.parse(
                "return 99 if getattr(player, 'streamlined', False) else CONSUMABLE_STACK_MAX"
            ).body
            node.body[:0] = ast.parse("if getattr(player, 'streamlined', False): return 99").body
        elif node.name == "_try_convert_full_fragment_stack_to_permanent":
            node.body[:0] = ast.parse("if getattr(player, 'streamlined', False): return False").body
        elif node.name == "_normalize_consumables":
            push = next(n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == '_push_one')
            push.body[:0] = ast.parse("cns = services.canonical_fragment(cns)").body
        elif node.name == "_add_consumable":
            node.body[:0] = ast.parse("cns = services.canonical_fragment(cns)").body
        elif node.name == "open_casino":
            node.body[:0] = ast.parse("if getattr(player, 'streamlined', False):\n    yield from services.loot_casino(player, depth)\n    return").body
        elif node.name == "_can_store_recycle_fragments":
            node.body[1:1] = ast.parse("probe.streamlined = getattr(player, 'streamlined', False)").body
        elif node.name == "open_treasure_choice":
            # Successful picks return immediately. Capacity/error messages keep
            # their acknowledgement, since no item was awarded in those cases.
            for branch in ast.walk(node):
                for field in ('body', 'orelse'):
                    block=getattr(branch,field,None)
                    if isinstance(block,list) and any(isinstance(s,ast.Return) and isinstance(s.value,ast.Constant) and s.value.value is True for s in block):
                        block[:]=[s for s in block if not (isinstance(s,ast.Expr) and call_name(s.value)=='pause')]
        elif node.name == "open_village_shop":
            node.body[:0] = ast.parse(
                "if getattr(player, 'streamlined', False):\n"
                "    checkpoint = int(getattr(player, 'max_depth_reached', 0))\n"
                "    depth = max(5, checkpoint + 4)\n"
                "    price_mult = 1.65 + min(0.55, checkpoint * 0.02)\n"
                "    open_shop(player, depth, price_mult=price_mult, shop_label='Comptoir du village')\n"
                "    return"
            ).body
        elif node.name == "open_shop":
            loop_index = next(i for i, statement in enumerate(node.body) if isinstance(statement, ast.While))
            original_init = node.body[:loop_index]
            loop = node.body[loop_index]
            prelude = ast.parse(
                "streamlined = getattr(player, 'streamlined', False)\n"
                "shop_key = (shop_label, int(depth), int(getattr(player, 'max_depth_reached', 0)) "
                "if shop_label == 'Comptoir du village' else None)\n"
                "shop_record = None\n"
                "if streamlined:\n"
                "    if not hasattr(player, 'shop_stocks'):\n"
                "        player.shop_stocks = {}\n"
                "    shop_record = player.shop_stocks.get(shop_key)"
            ).body
            initialize = ast.parse("if shop_record is None:\n    pass\nelse:\n    pass").body[0]
            initialize.body = original_init[1:] + ast.parse(
                "if streamlined:\n"
                "    shop_record = {'stock': stock, 'normal_key_stock': normal_key_stock, 'spell_sid': shop_spell_sid}\n"
                "    player.shop_stocks[shop_key] = shop_record"
            ).body
            initialize.orelse = ast.parse(
                "stock = shop_record['stock']\n"
                "normal_key_stock = shop_record['normal_key_stock']\n"
                "shop_spell_sid = shop_record['spell_sid']"
            ).body
            # Deterministic prices retain their original expression on revisits.
            initialize.orelse.extend(copy.deepcopy(statement) for statement in original_init
                                     if isinstance(statement, ast.Assign)
                                     and any(isinstance(target, ast.Name) and target.id in {'price_mult', 'normal_key_price'}
                                             for target in statement.targets))
            node.body = [original_init[0], *prelude, initialize, *node.body[loop_index:]]
            # Synchronize scalar stocks before every request; the item stock is
            # already a shared list and purchases remove from it directly.
            loop.body[:0] = ast.parse(
                "if streamlined:\n"
                "    shop_record['normal_key_stock'] = normal_key_stock\n"
                "    shop_record['spell_sid'] = shop_spell_sid"
            ).body
            choice_index = next(i for i, statement in enumerate(loop.body)
                                if isinstance(statement, ast.Assign)
                                and any(isinstance(target, ast.Name) and target.id == 'cmd' for target in statement.targets))
            loop.body[choice_index + 1:choice_index + 1] = ast.parse(
                "if cmd == 'b' and streamlined and shop_label == 'Comptoir du village':\n"
                "    open_village_casino_broker(player)\n"
                "    continue"
            ).body
        elif node.name == "game_loop":
            for conditional in ast.walk(node):
                if not isinstance(conditional, ast.If) or ast.unparse(conditional.test) != 'pos in f.shops':
                    continue
                if not any(isinstance(statement, ast.Assign)
                           and any(isinstance(target, ast.Name) and target.id == 'uses' for target in statement.targets)
                           for statement in conditional.body):
                    continue
                convenient = ast.parse(
                    "if getattr(player, 'streamlined', False):\n"
                    "    open_shop(player, f.depth)"
                ).body[0]
                convenient.orelse = conditional.body
                conditional.body = [convenient]
        return self.generic_visit(node)


class AdjacentInteractions(ast.NodeTransformer):
    """Address nearby actors without stepping onto them or altering stairs."""

    def visit_FunctionDef(self, node):
        if node.name != 'game_loop':
            return node
        loop = next(statement for statement in node.body if isinstance(statement, ast.While))
        interaction = next(statement for statement in loop.body
                           if isinstance(statement, ast.If) and ast.unparse(statement.test) == "act == 'e'")

        class TargetPositions(ast.NodeTransformer):
            def visit_Name(self, value):
                if value.id == 'pos' and isinstance(value.ctx, ast.Load):
                    return ast.copy_location(ast.Name('interaction_pos', ast.Load()), value)
                return value

        interaction = TargetPositions().visit(interaction)
        interaction.body[:0] = ast.parse(
            "interaction_pos = nearest_interaction(f, pos, player) or pos\n"
            "if hasattr(player, 'interaction_target'):\n"
            "    del player.interaction_target"
        ).body
        movement = next(statement for statement in loop.body
                        if isinstance(statement, ast.If) and ast.unparse(statement.test) == "kind == 'move'")
        steps = next(statement for statement in movement.body if isinstance(statement, ast.For))
        position_index = next(i for i, statement in enumerate(steps.body)
                              if isinstance(statement, ast.Assign)
                              and any(isinstance(target, ast.Tuple)
                                      and [part.id for part in target.elts if isinstance(part, ast.Name)] == ['nx', 'ny']
                                      for target in statement.targets))
        steps.body[position_index + 1:position_index + 1] = ast.parse(
            "if actor_at(f, (nx, ny)):\n"
            "    player.last_move = (dx, dy)\n"
            "    break"
        ).body
        return node


class VillageServices(ast.NodeTransformer):
    """Safe NPC occupancy, dedicated enchanter and recycling-only trainer."""

    def visit_ClassDef(self, node):
        if node.name == 'VillageFloor':
            constructor = next(method for method in node.body if isinstance(method, ast.FunctionDef) and method.name == '__init__')
            constructor.body += ast.parse("self.enchanters = {(16, 15)}\nretire_asset_guide(self)").body
        return self.generic_visit(node)

    def visit_FunctionDef(self, node):
        if node.name == 'run_tests':
            for statement in ast.walk(node):
                if isinstance(statement,ast.Assert) and isinstance(statement.msg,ast.Constant) and statement.msg.value=='Village incomplet':
                    statement.test=ast.parse("village.class_trainers and village.enchanters and not any(n.get('role') == 'icons' for n in village.npcs.values())",mode='eval').body
        elif node.name == 'tick_npcs':
            node.body = ast.parse("return tick_safe_npcs(self, player_pos)").body
        elif node.name == 'open_class_trainer':
            node.body = ast.parse("open_recycling_workshop(player)").body
        elif node.name == 'open_village_tutorial':
            for value in ast.walk(node):
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    value.value = value.value.replace("Choisissez d'abord votre classe auprès du maître d'armes.",
                        "Votre classe est choisie au départ. Le maître d'armes recycle vos objets ; l'enchanteur façonne vos sorts et renforce l'équipement.")
                    value.value = value.value.replace("Le marchand du village propose un stock fort, mais son accès dépend de vos paliers.",
                        "Le marchand vous accueille librement. Son stock se renouvelle lorsque vous atteignez un nouveau palier.")
        elif node.name == 'open_inventory':
            loop = next(statement for statement in node.body if isinstance(statement, ast.While))
            index = next(i for i, statement in enumerate(loop.body)
                         if isinstance(statement, ast.Assign)
                         and any(isinstance(target, ast.Name) and target.id == 'cmd' for target in statement.targets))
            loop.body[index + 1:index + 1] = ast.parse(
                "if cmd in ('uweapon', 'uarmor', 'uaccessory'):\n"
                "    okay, message = services.unequip(player, cmd[1:])\n"
                "    print(message)\n"
                "    continue"
            ).body
        elif node.name == 'game_loop':
            loop = next(statement for statement in node.body if isinstance(statement, ast.While))
            index = next(i for i, statement in enumerate(loop.body)
                         if isinstance(statement, ast.Expr) and call_name(statement.value) == 'render_map')
            loop.body[index:index] = ast.parse(
                "if getattr(f, 'is_village', False) and not hasattr(f, 'enchanters'):\n"
                "    f.enchanters = {(16, 15)}\n"
            ).body
            for conditional in ast.walk(node):
                if isinstance(conditional, ast.If) and ast.unparse(conditional.test) == "pos in getattr(f, 'class_trainers', set())":
                    enchanter = ast.parse(
                        "if pos in getattr(f, 'enchanters', set()):\n"
                        "    yield from services.open_enchanter(player, f.depth)"
                    ).body[0]
                    enchanter.orelse = conditional.orelse
                    conditional.orelse = [enchanter]
        return self.generic_visit(node)


class GraphicalLayouts(ast.NodeTransformer):
    """Keep reference Floor(depth) while the campaign uses the new room plan."""

    def visit_ClassDef(self, node):
        if node.name == 'Floor':
            constructor = next(method for method in node.body if isinstance(method, ast.FunctionDef) and method.name == '__init__')
            constructor.args.args.append(ast.arg(arg='graphical'))
            constructor.args.defaults.append(ast.Constant(False))
            constructor.body[:0] = ast.parse("self.graphical = bool(graphical)").body
            constructor.body[:0] = ast.parse("MAP_W, MAP_H = (72, 36) if graphical else (48, 20)").body
            for statement in constructor.body:
                if isinstance(statement, ast.Assign) and len(statement.targets)==1:
                    target=ast.unparse(statement.targets[0])
                    if target in ('self.up','self.down'):
                        value='self.start if depth > 0 else None' if target=='self.up' else 'layout.stair_position(self, self.up or self.start, occ)'
                        statement.value=ast.IfExp(test=ast.Name(id='graphical',ctx=ast.Load()),body=ast.parse(value,mode='eval').body,orelse=statement.value)
            constructor.body[:0]=ast.parse('from . import layout').body
            for method in node.body:
                if isinstance(method, ast.FunctionDef) and method is not constructor:
                    method.body[:0] = ast.parse("MAP_W, MAP_H = len(self.grid[0]), len(self.grid)").body
            carve = next(method for method in node.body if isinstance(method, ast.FunctionDef) and method.name == '_carve_rooms_and_corridors')
            carve.body[:0] = ast.parse(
                "if getattr(self, 'graphical', False):\n"
                "    from . import layout\n"
                "    layout.carve(self)\n"
                "    return"
            ).body
        return self.generic_visit(node)

    def visit_FunctionDef(self, node):
        if node.name in ('_visible_cells', 'render_map', '_pick_teleport_destination'):
            index = 1 if node.name == '_pick_teleport_destination' else 0
            node.body[index:index] = ast.parse("MAP_W, MAP_H = len(floor.grid[0]), len(floor.grid)").body
        if node.name == 'game_loop':
            for statement in ast.walk(node):
                if isinstance(statement, ast.Call) and call_name(statement) == 'Floor':
                    statement.keywords.append(ast.keyword(arg='graphical', value=ast.Constant(True)))
            class Bounds(ast.NodeTransformer):
                def visit_Name(self, value):
                    if value.id in ('MAP_W', 'MAP_H') and isinstance(value.ctx, ast.Load):
                        return ast.parse('len(f.grid[0])' if value.id == 'MAP_W' else 'len(f.grid)', mode='eval').body
                    return value
            node = Bounds().visit(node)
        if node.name == '_spend_spell_slots':
            node.body[-1:-1] = ast.parse("presentation.spell_cast(getattr(spell_or_sid, 'sid', spell_or_sid))").body
        if node.name == 'upgrade_item':
            # Reinforcement changes base stats; enchantment bonuses stay transferable.
            node.body = [statement for statement in node.body if not isinstance(statement, ast.If) or ast.unparse(statement.test) != 'it.special']
            node.body.insert(-1, ast.parse('special = dict(it.special) if it.special else None').body[0])
        return self.generic_visit(node)


class RoomEvents(ast.NodeTransformer):
    """Materialise discoveries on room tiles; keep random combat encounters."""

    def visit_ClassDef(self, node):
        if node.name == 'Floor':
            constructor = next(method for method in node.body if isinstance(method, ast.FunctionDef) and method.name == '__init__')
            constructor.body += ast.parse("if graphical:\n    room_events.populate(self, rng=random)\n    treasures.prepare_floor(self)\n    hazards.prepare(self)\n    prepare_floor_actors(self, self.start)").body
        return self.generic_visit(node)

    def visit_FunctionDef(self, node):
        if node.name == 'maybe_trigger_event':
            # Preserve the original probability of the combat branch. The
            # other three branches now belong exclusively to placed objects.
            node.body = ast.parse(
                "if random.random() < 0.05 + depth * 0.005 and random.random() >= 0.5:\n"
                "    draw_box('Événement', ['Vous avez un mauvais pressentiment...'], width=60)\n"
                "    pause()\n"
                "    return 'fight'\n"
                "return None"
            ).body
        elif node.name == 'game_loop':
            loop = next(s for s in node.body if isinstance(s, ast.While))
            index = next(i for i, s in enumerate(loop.body) if isinstance(s, ast.Expr) and call_name(s.value) == 'render_map')
            loop.body[index:index] = ast.parse("room_events.populate(f, pos)\ntreasures.prepare_floor(f)\nhazards.prepare(f)\nprepare_floor_actors(f, pos, player)").body
            for block in ast.walk(node):
                for _, values in ast.iter_fields(block):
                    if not isinstance(values, list):
                        continue
                    for i, statement in enumerate(list(values)):
                        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call) and ast.unparse(statement.value) == 'f.tick_npcs(pos)':
                            values[i:i] = ast.parse('hazards.step(f, pos, player)').body
                        # Resolve before elites, random fights and loot, so a
                        # lethal trap can never award loot or continue a step.
                        if isinstance(statement, ast.If) and ast.unparse(statement.test) == 'pos in f.elites':
                            values[i:i] = ast.parse(
                                "room_events.step(f, pos, player)\n"
                                "hazards.step(f, pos, player)\n"
                                "if not player.is_alive():\n    return 'dead'"
                            ).body
        elif node.name == 'render_map':
            node.body[-1:-1] = ast.parse("room_events.reveal(floor, player)").body
        elif node.name == '_spell_effect_details':
            for conditional in ast.walk(node):
                if isinstance(conditional, ast.If) and ast.unparse(conditional.test) == "sp.sid == 'clairvoyance'":
                    result = next(s for s in conditional.body if isinstance(s, ast.Return))
                    result.value = ast.BinOp(result.value, ast.Add(), ast.Constant(' • repérage des pièges : 60 % (20 % sans le sort)'))
        elif node.name == '_cast_explore_spell':
            for conditional in ast.walk(node):
                if isinstance(conditional, ast.If) and ast.unparse(conditional.test) == "sid == 'clairvoyance'":
                    conditional.body.insert(-1, ast.parse("presentation.log('Clairvoyance : chance de repérer les pièges portée à 60 %.')").body[0])
        return self.generic_visit(node)


class CampaignPolish(ast.NodeTransformer):
    def visit_FunctionDef(self, node):
        if node.name in ('game_loop', 'random_item', 'random_boss_item', 'open_treasure_choice'):
            class EquipmentPool(ast.NodeTransformer):
                def visit_Name(self, value):
                    if value.id == 'ALL_ITEMS' and isinstance(value.ctx, ast.Load):
                        return ast.copy_location(ast.parse('equipment.pool(player)', mode='eval').body, value)
                    return value
            node = EquipmentPool().visit(node)
        if node.name == 'shop_stock_for_depth':
            node.args.args.append(ast.arg(arg='player'))
            node.args.defaults.append(ast.Constant(None))
            class ShopPlayer(ast.NodeTransformer):
                def visit_Call(self, value):
                    if call_name(value) == 'DummyPlayer':
                        return ast.BoolOp(op=ast.Or(),values=[ast.Name(id='player',ctx=ast.Load()),value])
                    return self.generic_visit(value)
            node = ShopPlayer().visit(node)
        if node.name == 'open_shop':
            class ShopStock(ast.NodeTransformer):
                def visit_Call(self, value):
                    if call_name(value) == 'shop_stock_for_depth':
                        value.args.append(ast.parse("player if getattr(player, 'streamlined', False) else None",mode='eval').body)
                    return self.generic_visit(value)
            node = ShopStock().visit(node)
        if node.name == 'game_loop':
            class Visits(ast.NodeTransformer):
                def visit_Call(self, value):
                    if ast.unparse(value) == 'player.reset_floor_magic()':
                        return ast.copy_location(ast.parse('exploration.enter(player, cur)', mode='eval').body, value)
                    return self.generic_visit(value)
            node = Visits().visit(node)
        if node.name in ('random_item', 'random_boss_item'):
            class Loot(ast.NodeTransformer):
                def visit_Call(self, value):
                    if ast.unparse(value.func)=='random.choice':
                        return ast.copy_location(ast.Call(
                            func=ast.Attribute(value=ast.Name(id='equipment',ctx=ast.Load()),attr='choose',ctx=ast.Load()),
                            args=value.args+[ast.Name(id='player',ctx=ast.Load())],keywords=[]),value)
                    return self.generic_visit(value)
                def visit_Return(self, value):
                    if value.value is not None:
                        value.value = ast.Call(func=ast.Attribute(value=ast.Name(id='enchantments',ctx=ast.Load()),attr='roll',ctx=ast.Load()),
                                               args=[value.value,ast.Name(id='player',ctx=ast.Load())],keywords=[])
                    return self.generic_visit(value)
            node = Loot().visit(node)
        if node.name == '_sell_value':
            node.body[:0] = ast.parse("if isinstance(it, Consumable) and it.effect.startswith('frag_'):\n    return services.fragment_sell_value(it)\nif isinstance(it, Item) and (it.special or {}).get('_casino'):\n    return min(10, max(5, price_of(it) // 2))").body
        if node.name == 'effect_str':
            node.body[:0] = ast.parse("special = {k: v for k, v in (special or {}).items() if k != '_casino'}").body
        if node.name in ('_parse_recycle_selection', '_recycle_yield_counts', '_apply_recycling'):
            class Recycle(ast.NodeTransformer):
                def visit_Call(self, value):
                    if call_name(value) == 'isinstance' and len(value.args)==2 and ast.unparse(value.args[1])=='Item':
                        return ast.Call(func=ast.Attribute(value=ast.Name(id='services',ctx=ast.Load()),attr='recyclable',ctx=ast.Load()),args=[value.args[0]],keywords=[])
                    return self.generic_visit(value)
            node = Recycle().visit(node)
        return self.generic_visit(node)


class RewardPolish(ast.NodeTransformer):
    def visit_ClassDef(self,node):
        if node.name=='Floor':
            constructor=next(n for n in node.body if isinstance(n,ast.FunctionDef) and n.name=='__init__')
            index=next(i for i,n in enumerate(constructor.body) if isinstance(n,ast.Expr) and ast.unparse(n.value)=='occ.add(self.down)')
            constructor.body[index+1:index+1]=ast.parse('treasures.reserve_exit(self, occ)').body
        return self.generic_visit(node)

    def visit_FunctionDef(self,node):
        if node.name=='open_altar':
            options=next(n for n in node.body if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='altar_options')
            options.value=ast.parse('treasures.altar_options(player, depth, _roll_altar_option)',mode='eval').body
            begin=next(i for i,n in enumerate(node.body) if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='rows')
            end=next(i for i,n in enumerate(node.body) if isinstance(n,ast.FunctionDef) and n.name=='_gain_int_pct')
            class Retry(ast.NodeTransformer):
                def visit_Return(self,value):
                    if isinstance(value.value,ast.Constant) and value.value.value is False:
                        return ast.Continue()
                    return value
            block=[Retry().visit(n) for n in node.body[begin:end]]
            node.body[begin:end]=[ast.While(test=ast.Constant(True),body=block+[ast.Break()],orelse=[])]
        elif node.name=='_add_locked_room':
            door_loop=next(n for n in ast.walk(node) if isinstance(n,ast.For) and ast.unparse(n.iter)=='border_candidates')
            door_loop.body[:0]=ast.parse("if getattr(self, 'graphical', False) and not treasures.door_position_available(self, (bx, by)):\n    continue").body
            branch=next(n for n in node.body if isinstance(n,ast.For))
            index=next(i for i,n in enumerate(branch.body) if isinstance(n,ast.If) and ast.unparse(n.test)=="chest_type == 'boss'")
            branch.body[index:index]=ast.parse('treasures.register_room(self, (x,y,w,h), door, prize, chest_type)').body
        elif node.name=='open_treasure_choice':
            block=next(n for n in node.body if isinstance(n,ast.Try)).body
            begin=next(i for i,n in enumerate(block) if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='choices')
            end=next(i for i,n in enumerate(block) if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='rarity_xp')
            fallback=block[begin:end]
            block[begin:end]=[ast.If(test=ast.parse("getattr(player,'streamlined',False)",mode='eval').body,
                body=ast.parse('choices = treasures.chest_choices(player, depth, chest_type)').body,orelse=fallback)]
        elif node.name=='fight':
            class NoDismiss(ast.NodeTransformer):
                def visit_If(self,value):
                    if ast.unparse(value.test)=="cmd == 'r'":
                        return self.visit(value.orelse[0]) if len(value.orelse)==1 else value.orelse
                    return self.generic_visit(value)
            node=NoDismiss().visit(node)
        return self.generic_visit(node)


class GoldMagicBalance(ast.NodeTransformer):
    """Keep all cast entry points and their descriptions on the same gold rules."""

    def visit_FunctionDef(self, node):
        if node.name == '_spell_effect_details':
            node.body[:0] = ast.parse(
                'if gold_magic.applies(player, sp.sid):\n'
                '    return gold_magic.details(player, sp)'
            ).body
        elif node.name == '_cast_explore_spell':
            node.body[:0] = ast.parse(
                'gold_block = gold_magic.block_reason(player, sid)\n'
                'if gold_block:\n'
                '    presentation.log(gold_block)\n'
                '    return (player_pos, False)'
            ).body
            branch = next(s for s in node.body if isinstance(s, ast.If)
                          and ast.unparse(s.test) == "sid in ('prospection', 'gild_touch')")
            assignment = next(s for s in branch.body if isinstance(s, ast.Assign)
                              and ast.unparse(s.targets[0]) == 'gain')
            assignment.value = ast.parse('gold_magic.gain(player, sp)', mode='eval').body
            spend = next(i for i,s in enumerate(branch.body) if isinstance(s,ast.Expr)
                         and call_name(s.value) == '_spend_spell_slots')
            branch.body[spend+1:spend+1] = ast.parse('gold_magic.start(player, sid)').body
        return self.generic_visit(node)


class ProgressiveExperience(ast.NodeTransformer):
    """Use the current level's cost for every level earned and every XP label."""

    def visit_FunctionDef(self, node):
        if node.name in ('gain_xp', 'stats_summary'):
            class Threshold(ast.NodeTransformer):
                def visit_Subscript(self, value):
                    if ast.unparse(value) == "BALANCE['level_xp_threshold']":
                        return ast.copy_location(ast.parse('level_xp_threshold(self)', mode='eval').body, value)
                    return self.generic_visit(value)
            node = Threshold().visit(node)
        return self.generic_visit(node)


def extract():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    body = []
    for node in tree.body:
        if isinstance(node, ast.If):
            # Both top-level conditionals are platform import / terminal entry.
            continue
        if isinstance(node, ast.FunctionDef) and node.name in REMOVE:
            continue
        if isinstance(node, ast.Import):
            node.names = [alias for alias in node.names if alias.name not in {"os", "time", "ctypes"}]
        if isinstance(node, ast.ClassDef) and node.name == "Ansi":
            for value in ast.walk(node):
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    value.value = ""
        if isinstance(node, ast.FunctionDef) and node.name == "render_map":
            # Preserve exactly the visibility and remembered POI update, then
            # hand actual world objects to the graphical renderer.
            cutoff = next(i for i, statement in enumerate(node.body)
                          if isinstance(statement, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == "T" for t in statement.targets))
            node.body = [s for s in node.body[:cutoff] if not isinstance(s, ast.Global)]
            node.body.extend(ast.parse("presentation.show_world(floor, player_pos, player)").body)
        if isinstance(node, ast.FunctionDef) and node.name == "game_loop":
            loop = next(s for s in node.body if isinstance(s, ast.While))
            node.args.args.append(ast.arg(arg="state"))
            node.args.defaults.append(ast.Constant(None))
            node.body = ast.parse(INITIAL_STATE).body + [loop, ast.Return(ast.Constant("quit"))]
        if isinstance(node, ast.FunctionDef) and node.name == "open_sage_spell_offer":
            dialog = next(s for s in node.body if isinstance(s, ast.FunctionDef))
            dialog.body = ast.parse("clear_screen()\ndraw_box(title, rows, width=width)").body
        body.append(node)
    tree.body = body
    tree = RuleCorrections().visit(tree)
    tree = CraftedMagicExtension().visit(tree)
    tree = StreamlinedGameplay().visit(tree)
    tree = VillageServices().visit(tree)
    tree = AdjacentInteractions().visit(tree)
    tree = GraphicalLayouts().visit(tree)
    tree = RoomEvents().visit(tree)
    tree = ProgressiveExperience().visit(tree)
    tree = CampaignPolish().visit(tree)
    tree = GoldMagicBalance().visit(tree)
    tree = RewardPolish().visit(tree)
    functions = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    calls = {name: OwnCalls(node).calls for name, node in functions.items()}
    suspended = {name for name, names in calls.items() if names & {"input", "pause", "read_command"}}
    while True:
        extended = suspended | {name for name, names in calls.items() if names & suspended}
        if suspended == extended:
            break
        suspended = extended
    tree = BoundaryTransformer(suspended).visit(tree)
    # Helpers must precede module-level constants calling rgb/c.
    support = ast.parse(SUPPORT).body
    tree.body = support + tree.body
    ast.fix_missing_locations(tree)
    output = (
        '# Generated by tools/extract_core.py from the preserved terminal reference.\n'
        '# Decision boundaries are generators; formulas and content retain their provenance.\n'
        + ast.unparse(tree) + '\n'
    )
    compile(output, str(TARGET), "exec")
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(output, encoding="utf-8")
    print(f"Extracted {len(functions)} functions; {len(suspended)} decision generators -> {TARGET}")


if __name__ == "__main__":
    extract()
