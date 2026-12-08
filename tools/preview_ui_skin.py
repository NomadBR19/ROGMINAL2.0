"""Render real UI screens with temporary saves and the native Dungeon UI skin."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pygame
from rogminal.app import App
from rogminal.core import rules as r, services
from rogminal.ui.widgets import GOLD, BLUE, GREEN, RED, TEXT


def main():
    output = Path(__file__).resolve().parents[1] / 'artifacts'
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='rogminal-ui-skin-') as directory:
        os.environ['ROGMINAL_DATA_DIR'] = directory
        app = App(seed=112)

        def capture(name):
            app.transition = 0
            with patch.object(app, 'mouse', return_value=(-1, -1)):
                app.draw(0)
            pygame.image.save(pygame.transform.scale(app.canvas, (1280, 720)), output / name)

        def service(generator):
            engine = app.engine
            engine._runner.close()
            engine._runner = generator
            engine.request = None
            engine.done = False
            engine.presentation.combat = None
            engine.presentation.clear()
            engine.advance()

        try:
            capture('ui-title.png')
            app.scene = 'options'
            capture('ui-options.png')
            app.start(klass='mage', choose_starter=False)
            p = app.engine.player
            p.inventory = list(r.RARE_ITEMS[:7])
            p.equip(r.RARE_ITEMS[0])
            p.gold = 1250
            p.spell_scrolls = ['pulse', 'frostbind', 'mending', 'summon_slime', 'comet']
            p.next_combat_buffs = {'atk_pct': .12, 'def_pct': .15, 'spell_pct': .18, 'fights_left': 2}
            capture('ui-exploration.png')
            for scene in ('pause', 'credits', 'class_select', 'workshop', 'enchantments', 'craft', 'fragments', 'death'):
                app.scene = scene
                capture(f'ui-{scene}.png')
            app.scene = 'game'
            for action, name in (('i', 'inventory'), ('c', 'character'), ('m', 'spellbook'), ('j', 'journal')):
                app.advance(('action', action))
                capture(f'ui-{name}.png')
                app.advance('q')
            service(r.open_shop(p, 4))
            capture('ui-merchant.png')
            service(services.loot_casino(p, 4))
            capture('ui-casino.png')
            service(r.open_altar(p, 4))
            capture('ui-dialogue.png')
            service(r.fight(p, 0, monster_id='goblin'))
            capture('ui-combat.png')
            app.advance('3')
            app.battle.selected_spell = 1
            capture('ui-combat-spells.png')
            app.advance('q')
            app.advance('1')
            capture('ui-combat-after-action.png')
            for _ in range(6):
                if app.engine.request.kind != 'fight' or app.engine.request.mode != 'choice':
                    break
                app.advance('1')
            if app.engine.request.kind == 'fight' and app.engine.request.mode == 'ack':
                capture('ui-combat-victory.png')
            # Isolated frame samples expose the rails/corners and button states.
            board = pygame.Surface((640, 360))
            board.fill((12, 14, 23))
            ui = app.ui
            ui.begin(board)
            for rect, title, color in (((12, 12, 298, 142), 'FENÊTRE', GOLD),
                                       ((326, 12, 298, 142), 'FENÊTRE / MAGIE', BLUE)):
                ui.panel(rect, border=color)
                ui.text(title, rect[0]+14, rect[1]+14, color, 15)
                ui.wrap('Coins, bordures et bijoux natifs. Les détails gardent leur taille.',
                        rect[0]+14, rect[1]+46, rect[2]-28, TEXT, 12)
            ui.panel((12, 170, 298, 48))
            ui.text('PANNEAU COMPACT', 26, 187, TEXT, 12)
            ui.panel((326, 170, 48, 48), style='slot')
            ui.surface.blit(ui.assets.sprite('potion', 3), (338, 182))
            for index, (label, enabled, accent) in enumerate((('Sélectionné', True, GOLD),
                                                           ('Disponible', True, None),
                                                           ('Indisponible', False, None))):
                ui.button((12+index*208, 236, 194, 29), label, index, enabled=enabled, accent=accent)
            for index, color in enumerate((RED, GREEN, BLUE)):
                ui.panel((12+index*208, 284, 194, 58), border=color)
                ui.text('ENCADRÉ', 28+index*208, 309, color, 12)
            pygame.image.save(pygame.transform.scale(board, (1280, 720)), output / 'ui-skin-components.png')
        finally:
            if app.engine and app.engine._runner:
                app.engine._runner.close()
            pygame.quit()


if __name__ == '__main__':
    main()
