"""Advance the game by one explicit decision; no threads or blocking input."""
from __future__ import annotations

import random
from collections.abc import Generator

from .protocol import Presentation, Request, _CURRENT
from . import rules


class Engine:
    def __init__(self, seed=None):
        self.seed = seed
        self.presentation = Presentation()
        self.request: Request | None = None
        self.done = False
        self.result = None
        self._runner: Generator | None = None
        self._rng_state = random.Random(seed).getstate()

    def start(self, state=None):
        if self._runner is not None:
            self._runner.close()
        self.presentation = Presentation()
        self.request = None
        self.done = False
        self.result = None
        if state:
            self.seed = state.get("seed", self.seed)
            if "rng_state" in state:
                self._rng_state = state["rng_state"]
        self._runner = rules.game_loop(state)
        request = self.advance()
        # The graphical campaign uses the requested convenience profile. Plain
        # rules.Player instances remain available for reference-rule tests.
        if self.player is not None:
            self.player.streamlined = True
            from .equipment import migrate
            migrate(self.player)
            if not hasattr(self.player, "shop_stocks"):
                self.player.shop_stocks = {}
        return request

    def offer_mage_starter(self):
        from .mage_content import starter_offer
        runner, exploration, player = self._runner, self.request, self.player
        player.spell_scrolls = []
        def flow():
            try:
                yield from starter_offer(player)
                value = yield exploration
                while True:
                    value = yield runner.send(value)
            except StopIteration:
                return
            finally:
                runner.close()
        self._runner = flow()
        self.request = None
        self.advance()

    def advance(self, value=None):
        if self._runner is None or self.done:
            return None
        token = _CURRENT.set(self.presentation)
        external_rng = random.getstate()
        random.setstate(self._rng_state)
        try:
            # Terminal input returned strings; UI acknowledgements need no value.
            if self.request is not None and self.request.mode != "explore" and value is None:
                value = ""
            request = self._runner.send(value)
            if not isinstance(request, Request):
                raise TypeError(f"Rules yielded an invalid decision: {request!r}")
            self.request = request
            player = self.player
            if player is not None and not player.is_alive():
                # A decision must never be exposed after the hero has died.
                # This also makes old/corrupt saves and future damage sources
                # fail safely even if a rules flow forgets its own death check.
                self.finish("dead")
                return None
            return request
        except StopIteration as finished:
            self.done = True
            self.result = finished.value
            self.request = None
            return None
        finally:
            self._rng_state = random.getstate()
            random.setstate(external_rng)
            _CURRENT.reset(token)

    def finish(self, result):
        """Stop the current rules flow and publish one terminal result."""
        runner, self._runner = self._runner, None
        if runner is not None:
            runner.close()
        self.done = True
        self.result = result
        self.request = None

    def state(self):
        if self.request is None or self.request.kind != "explore":
            raise RuntimeError("La sauvegarde est disponible pendant l'exploration.")
        context = self.request.context
        return {
            key: context[key] for key in ("player", "village", "floors", "cur", "pos")
        } | {"seed": self.seed, "rng_state": self._rng_state}

    @property
    def player(self):
        if self.request and "player" in self.request.context:
            return self.request.context["player"]
        if self.presentation.world:
            return self.presentation.world["player"]
        return None
