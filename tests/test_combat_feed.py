"""Encounter-local feedback must not leak from the retained global history."""
import unittest

from rogminal.core.protocol import Presentation


class CombatFeedTests(unittest.TestCase):
    def setUp(self):
        self.presentation = Presentation()
        self.player, self.monster = object(), object()

    def start_combat(self, monster=None):
        self.presentation.show_combat(self.player, monster or self.monster, 'Gobelin', 0)

    def test_new_enemy_resets_feedback_without_erasing_history(self):
        view = self.presentation
        view.log('Exploration')
        self.start_combat()
        self.assertEqual(view.combat_logs, [])
        view.log('Premier combat\nButin')
        revision = view.log_revision
        self.start_combat(object())
        self.assertEqual(view.combat_logs, [])
        self.assertEqual(view.logs, ['Exploration', 'Premier combat', 'Butin'])
        self.assertEqual(view.log_revision, revision)
        view.log('Nouveau combat')
        self.assertEqual(view.combat_logs, ['Nouveau combat'])

    def test_turn_refresh_and_modal_panels_preserve_current_feedback(self):
        self.start_combat()
        view = self.presentation
        view.log('Dégâts')
        view.clear()
        view.panel('Sorts', ['Choisir un sort'])
        self.start_combat()
        view.log('Soin')
        self.start_combat()
        self.assertEqual(view.combat_logs, ['Dégâts', 'Soin'])

    def test_world_messages_are_not_imported_into_the_next_combat(self):
        self.start_combat()
        view = self.presentation
        view.log('Victoire')
        view.show_world(object(), (0, 0), self.player)
        view.log('Trouvaille')
        self.assertEqual(view.combat_logs, [])
        self.start_combat()
        self.assertEqual(view.combat_logs, [])
        self.assertEqual(view.logs, ['Victoire', 'Trouvaille'])

    def test_scoping_survives_history_rollover(self):
        view = self.presentation
        for index in range(230):
            view.log(f'Ancien {index}')
        self.start_combat()
        self.assertEqual(view.combat_logs, [])
        for index in range(205):
            view.log(f'Combat {index}')
        self.start_combat()
        self.assertEqual(view.combat_logs, [f'Combat {index}' for index in range(5, 205)])
        self.assertEqual(len(view.logs), 200)
        self.start_combat(object())
        view.log('Nouveau')
        self.assertEqual(view.combat_logs, ['Nouveau'])
        self.assertEqual(view.log_revision, 436)
