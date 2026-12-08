"""Presentation data exchanged by the rules and the graphical client.

There is no terminal, event loop, or pygame dependency in this module.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any
import re


_ESCAPE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def plain(value: Any) -> str:
    return _ESCAPE.sub("", str(value))


@dataclass
class Request:
    kind: str
    context: dict[str, Any] = field(default_factory=dict)
    prompt: str = ""
    mode: str = "choice"
    site: int = 0


class Panel(dict):
    """Dictionary panel with attribute aliases for simple client adapters."""

    def __init__(self, title, lines):
        super().__init__(title=title, lines=lines)

    @property
    def title(self):
        return self["title"]

    @property
    def lines(self):
        return self["lines"]

    @property
    def rows(self):
        return self.lines


@dataclass
class Presentation:
    panels: list[Panel] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)
    world: dict[str, Any] | None = None
    combat: dict[str, Any] | None = None
    revision: int = 0
    log_revision: int = 0
    spell_events: list[str] = field(default_factory=list)
    combat_logs: list[str] = field(default_factory=list)
    combat_turn_start: int = 0

    def spell_cast(self, sid):
        self.spell_events.append(str(sid))
        del self.spell_events[:-32]

    def clear(self):
        self.panels.clear()
        self.revision += 1

    def panel(self, title, lines, **kwargs):
        if isinstance(lines, str):
            lines = lines.splitlines()
        self.panels.append(Panel(plain(title), [plain(line) for line in lines]))
        self.revision += 1

    def log(self, *values, sep=" ", end="\n", **kwargs):
        value = plain(sep.join(str(v) for v in values)).strip()
        if value:
            lines=value.splitlines()
            self.logs.extend(lines)
            if self.combat is not None:
                self.combat_logs.extend(lines)
                del self.combat_logs[:-200]
            self.log_revision+=len(lines)
            del self.logs[:-200]
            self.revision += 1

    def start_combat_turn(self):
        """Mark the first feedback line belonging to the submitted turn."""
        self.combat_turn_start = len(self.combat_logs)

    def current_combat_logs(self):
        start=max(0,min(int(self.combat_turn_start),len(self.combat_logs)))
        return self.combat_logs[start:]

    def show_world(self, floor, player_pos, player):
        self.clear()
        self.combat = None
        self.combat_logs.clear()
        self.combat_turn_start = 0
        self.world = {"floor": floor, "player_pos": player_pos, "pos": player_pos, "player": player}

    def show_combat(self, player, monster, mname, depth, summon=None):
        # show_combat runs every turn, but only a new encounter resets its feed.
        if self.combat is None or self.combat['monster'] is not monster:
            self.combat_logs.clear()
            self.combat_turn_start = 0
        self.clear()
        self.combat = {
            "player": player, "monster": monster, "mname": mname, "name": mname,
            "depth": depth, "summon": summon,
        }


_CURRENT: ContextVar[Presentation | None] = ContextVar("rogminal_presentation", default=None)
_FALLBACK = Presentation()


class PresentationProxy:
    """Route synchronous rule notifications to the currently advanced engine."""

    def __getattr__(self, key):
        target = _CURRENT.get()
        return getattr(target if target is not None else _FALLBACK, key)


presentation = PresentationProxy()
