"""Capture the actual mana-spring and combat-spell screens with temporary data."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
from pathlib import Path
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pygame
from rogminal.app import App
from rogminal.core import rules


def main():
    output = Path(__file__).resolve().parents[1] / 'artifacts'
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='rogminal-todolist-') as directory:
        os.environ['ROGMINAL_DATA_DIR'] = directory
        app = App(seed=112)
        def capture(name):
            app.transition = 0
            app.draw(0)
            pygame.image.save(pygame.transform.scale(app.canvas, (1280, 720)), output / name)
        try:
            app.start(klass='mage', choose_starter=False)
            state = app.engine.state()
            floor = state['floors'][0]
            marker = next(pos for pos, event in floor.room_events.items()
                          if event['kind'] == 'mana_spring')
            nearby = next((marker[0]+dx, marker[1]+dy) for dx,dy in ((-1,0),(1,0),(0,1),(0,-1))
                          if floor.grid[marker[1]+dy][marker[0]+dx] != '#')
            state.update(cur=0, pos=nearby)
            app.start(state)
            app.engine.player.spells_cast_this_floor = 2
            capture('todolist-mana-active.png')
            from rogminal.core import room_events
            room_events.step(floor, marker, app.engine.player)
            capture('todolist-mana-empty.png')
            player = app.engine.player
            player.inventory = list(rules.COMMON_ITEMS)*2
            player.spell_scrolls = [spell.sid for spell in rules.SPELLS]
            app.advance(('action','i'))
            capture('pagination-inventory.png')
            app.dispatch(('@page',1))
            capture('pagination-inventory-page2.png')
            app.advance('q')
            app.advance(('action','m'))
            capture('pagination-spellbook.png')
            app.dispatch(('@magic_page',1))
            capture('pagination-spellbook-page2.png')
            app.advance('q')
            player.spell_scrolls = ['pulse','frostbind','mending','summon_slime',
                                    'call_of_dead','rift','comet','greater_mending']
            engine = app.engine
            engine._runner.close()
            engine._runner = rules.fight(player, 0, monster_id='slime')
            engine.request = None
            engine.done = False
            engine.advance()
            app.advance('3')
            app.draw(0)
            app.battle.selected_spell = 1
            capture('todolist-combat-spells.png')
            app.battle.selected_spell = 4
            capture('todolist-combat-unavailable.png')
        finally:
            if app.engine._runner:
                app.engine._runner.close()
            pygame.quit()
    print('Todolist previews saved in artifacts/')


if __name__ == '__main__':
    main()
