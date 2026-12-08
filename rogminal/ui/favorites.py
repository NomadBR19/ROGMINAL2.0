"""Compact floating favorite menu; the world remains visible behind it."""
import pygame

from ..core import favorites
from .widgets import BLUE, GOLD, GREEN, MUTED, RARITY, RED, TEXT


class FavoritesUI:
    def __init__(self):
        self.visible = False
        self.selected = None
        self.page = 0
        self.binding_token = None
        self.message = ""
        self._last_click = None
        self._last_click_at = -1000

    def double_click(self, value, ticks):
        identity = value[1] if isinstance(value, tuple) and value[0] == '@favorite_select' else None
        repeated = identity is not None and identity == self._last_click and 0 <= ticks-self._last_click_at <= 350
        self._last_click, self._last_click_at = identity, ticks
        if repeated:
            self._last_click = None
            return identity
        return None

    def toggle(self):
        self._last_click = None
        self.visible = not self.visible
        self.binding_token = None
        self.message = ""
        return self.visible

    def close(self):
        self._last_click = None
        self.visible = False
        self.binding_token = None

    def handle(self, value, player):
        if not isinstance(value, tuple):
            return False
        action = value[0]
        if action == "@favorite_select":
            self.selected = value[1]
            self.message = ""
        elif action == "@favorite_page":
            self.page = max(0, self.page + value[1])
            self.selected = None
        elif action == "@favorite_bind":
            self.binding_token = value[1]
            self.message = ""
        elif action == "@favorite_unbind":
            _, self.message = favorites.bind(player, value[1], "")
        elif action == "@favorite_remove":
            favorites.remove(player, value[1])
            self.selected = None
            self.message = "Favori retiré."
        elif action == "@favorite_close":
            self.close()
        else:
            # @favorite_use is deliberately returned to the application, which
            # calls favorites.activate(engine, token) and publishes its feedback.
            return False
        return True

    def capture_event(self, event, player):
        """Call before global shortcuts while a key assignment is pending."""
        if not self.visible or self.binding_token is None:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.binding_token = None
                self.message = "Attribution annulée."
            elif event.key in (pygame.K_DELETE, pygame.K_BACKSPACE):
                _, self.message = favorites.bind(player, self.binding_token, "")
                self.binding_token = None
            else:
                key = pygame.key.name(event.key)
                accepted, self.message = favorites.bind(player, self.binding_token, key)
                if accepted:
                    self.binding_token = None
        return True

    def draw(self, ui, player, context="explore"):
        if not self.visible:
            return
        ui.buttons = []
        ui.clear_pagination()
        ui.hover_tip = ''
        ui.hover_owner = None
        data = favorites.entries(player, context)
        self.page = min(self.page, max(0, (len(data) - 1) // 5))
        tokens = [entry["token"] for entry in data]
        if self.selected not in tokens:
            self.selected = tokens[self.page * 5] if tokens else None
        selected = next((entry for entry in data if entry["token"] == self.selected), None)
        ui.panel((12, 48, 290, 278), (19, 23, 32), GOLD)
        ui.text("FAVORIS", 25, 61, GOLD, 17)
        ui.button((211, 56, 79, 23), "F Fermer", ("@favorite_close",), skin=False)
        ui.text("Double-clic : utiliser le favori", 25, 84, MUTED, 10)
        for row, entry in enumerate(data[self.page * 5:(self.page + 1) * 5]):
            label = entry["name"]
            if entry["quantity"] is not None:
                label += f" ×{entry['quantity']}"
            key = entry["key"].upper() or "—"
            color = RARITY.get(entry["rarity"], TEXT) if entry["usable"] else MUTED
            ui.button((23, 103 + row * 26, 226, 23), label,
                      ("@favorite_select", entry["token"]),
                      tip=entry["reason"] or entry["description"],
                      accent=GOLD if entry["token"] == self.selected else None,
                      color=color, skin=False)
            ui.text(key, 258, 109 + row * 26, BLUE, 10, 34)
        if not data:
            ui.wrap("Marquez un sort ou un consommable FAV dans le sac. Ils apparaîtront ici.",
                    26, 119, 248, MUTED, 12, max_lines=5)
        ui.pagination((23,236,262,21),self,len(data),5,'@favorite_page',
                      lambda delta:self.handle(('@favorite_page',delta),player))
        if selected:
            token = selected["token"]
            ui.button((23, 263, 84, 25), "Utiliser", ("@favorite_use", token), enabled=selected["usable"], accent=GREEN)
            ui.button((112, 263, 84, 25), "Touche", ("@favorite_bind", token), accent=BLUE)
            ui.button((201, 263, 84, 25), "Retirer", ("@favorite_remove", token), color=RED)
            ui.text(self.message or selected["reason"] or "Touche : choisir un raccourci", 24, 300, MUTED, 10, 264)
        if self.binding_token is not None:
            ui.buttons = []
            ui.clear_pagination()
            ui.panel((20, 113, 274, 139), (23, 27, 40), BLUE)
            ui.text("ATTRIBUER UNE TOUCHE", 33, 126, BLUE, 13)
            ui.wrap("Appuyez sur 1–0 ou F1–F4 / F6–F10. Une touche déjà utilisée sera réaffectée.",
                    33, 150, 249, TEXT, 11, max_lines=4)
            ui.text("Échap : annuler · Suppr : retirer", 33, 218, MUTED, 10, 249)
            if self.message:
                ui.text(self.message, 33, 235, RED, 9, 249)
