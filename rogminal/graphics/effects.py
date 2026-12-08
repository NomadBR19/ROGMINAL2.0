"""Short pixel effects independent of combat rules and the gameplay random stream."""
from __future__ import annotations

from dataclasses import dataclass
import math
import random
import unicodedata

import pygame


ESSENCES = {
    "braise": (255, 135, 59), "givre": (124, 220, 255),
    "vide": (156, 96, 218), "stellaire": (224, 226, 255),
}
COLORS = {
    "damage": (227, 111, 106), "crit": (255, 208, 98),
    "heal": (133, 225, 157), "poison": (146, 193, 80),
    "level": (239, 215, 129), "treasure": (234, 184, 87),
    "dodge": (156, 206, 229), "death": (103, 100, 122),
}


def _key(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value)).lower()
                   if not unicodedata.combining(c))


@dataclass
class Particle:
    pos: pygame.Vector2
    velocity: pygame.Vector2
    color: tuple
    life: float
    size: int = 2
    age: float = 0.0
    gravity: float = 30.0
    anchor: str | None = None


@dataclass
class Float:
    text: str
    pos: pygame.Vector2
    color: tuple
    life: float
    size: int
    age: float = 0.0
    image: pygame.Surface | None = None
    anchor: str | None = None


@dataclass
class Cast:
    source: pygame.Vector2
    target: pygame.Vector2
    form: str
    color: tuple
    life: float
    age: float = 0.0
    anchor: str | None = None


class Effects:
    """Reusable impact, reward, floating-label and form/essence effect collection.

    Positions use the client's logical framebuffer, not window coordinates. ``pos``
    is the impact/target position; projectile spells start at (180, 180) by default.
    The caller advances and draws these effects; they never delay a gameplay turn.
    """

    def __init__(self, seed=0):
        self._rng = random.Random(seed)
        self.particles = []
        self.floats = []
        self.casts = []
        self._layer = None
        self.speed = 1.0

    @property
    def active(self):
        return bool(self.particles or self.floats or self.casts)

    def clear(self):
        self.particles.clear()
        self.floats.clear()
        self.casts.clear()

    def emit(self, kind, pos, text="", form="trait", essence="braise", source=(180, 180), anchor=None):
        kind = _key(kind)
        kind = {"critical": "crit", "levelup": "level", "level-up": "level"}.get(kind, kind)
        form = {"bolt": "trait", "orb": "orbe"}.get(_key(form), _key(form))
        form = form if form in ("trait", "orbe", "nova") else "trait"
        color = ESSENCES.get(_key(essence), ESSENCES["braise"]) if kind == "spell" else COLORS.get(kind, COLORS["damage"])
        life = 0.5 if kind in ("crit", "level", "treasure") else 0.3
        delay = 0.0
        if kind == "spell":
            duration = {"trait": 0.30, "orbe": 0.42, "nova": 0.38}[form]
            self.casts.append(Cast(pygame.Vector2(source), pygame.Vector2(pos), form, color, duration,anchor=anchor))
            delay = 0.0 if form == "nova" else duration * 0.7
            life = 0.26
        if kind=='level':
            life=1.3
            self.casts.append(Cast(pygame.Vector2(pos),pygame.Vector2(pos),'level',color,1.6,anchor=anchor))
        count = 70 if kind=='level' else 32 if kind=='crit' else 26 if kind == "spell" else 18
        for _ in range(count):
            angle = self._rng.uniform(0, math.tau)
            velocity = pygame.Vector2(math.cos(angle), math.sin(angle)) * self._rng.uniform(22, 90)
            if kind in ("heal", "poison", "level"):
                velocity.y = -abs(velocity.y) - 12
            jitter = pygame.Vector2(self._rng.randint(-3, 3), self._rng.randint(-3, 3))
            self.particles.append(Particle(pygame.Vector2(pos) + jitter, velocity, color,
                                           life, self._rng.choice((1, 2, 2, 3)), -delay,
                                           -12.0 if kind in ("heal", "poison") else 35.0,anchor))
        if text:
            self.floats.append(Float(str(text), pygame.Vector2(pos), color,
                                     2.0 if kind=='level' else 0.5 if kind == "crit" else 0.42 if kind=='treasure' else .8,
                                     22 if kind=='level' else 20 if kind == "crit" else 13, -delay,anchor=anchor))
        # Protect long sessions with repeated rewards and unusually fast input.
        del self.particles[:-320]
        del self.floats[:-24]
        del self.casts[:-16]

    def update(self, dt):
        dt = max(0.0, float(dt)) * max(0.0, float(self.speed))
        for particle in self.particles:
            old_age = particle.age
            particle.age += dt
            if particle.age > 0:
                active_dt = min(dt, particle.age) if old_age < 0 else dt
                particle.pos += particle.velocity * active_dt
                particle.velocity.y += particle.gravity * active_dt
        for floating in self.floats:
            floating.age += dt
        for cast in self.casts:
            cast.age += dt
        self.particles[:] = [p for p in self.particles if p.age < p.life]
        self.floats[:] = [f for f in self.floats if f.age < f.life]
        self.casts[:] = [c for c in self.casts if c.age < c.life]

    def label(self, text, pos, essence='braise',anchor=None):
        self.floats.append(Float(str(text),pygame.Vector2(pos),ESSENCES[essence],1.5,15,anchor=anchor))
        del self.floats[:-24]

    def draw(self, surface, assets, anchors=None):
        if not self.active:
            return
        if self._layer is None or self._layer.get_size() != surface.get_size():
            self._layer = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        self._layer.fill((0, 0, 0, 0))
        def offset(effect):
            return pygame.Vector2((anchors or {}).get(effect.anchor,(0,0)))
        for cast in self.casts:
            target=cast.target+offset(cast)
            source=cast.source+offset(cast)
            progress = min(1.0, cast.age / cast.life)
            color = (*cast.color, round(255 * min(1, (1 - progress) * 4)))
            if cast.form=='level':
                center=tuple(round(v) for v in target)
                radius=round(12+progress*48)
                pygame.draw.circle(self._layer,(*cast.color,round(65*(1-progress))),center,radius)
                pygame.draw.circle(self._layer,color,center,radius,3)
                pygame.draw.circle(self._layer,color,center,max(3,radius-9),1)
                for i in range(12):
                    angle=i*math.tau/12+progress
                    start=target+pygame.Vector2(math.cos(angle),math.sin(angle))*radius
                    end=target+pygame.Vector2(math.cos(angle),math.sin(angle))*(radius+9)
                    pygame.draw.line(self._layer,color,start,end,2)
            elif cast.form == "nova":
                radius = max(2, round(4 + progress * 35))
                center = tuple(round(v) for v in target)
                pygame.draw.circle(self._layer, color, center, radius, 2)
                for i in range(8):
                    angle = i * math.tau / 8
                    point = target + pygame.Vector2(math.cos(angle), math.sin(angle)) * radius
                    pygame.draw.rect(self._layer, color, (round(point.x) - 1, round(point.y) - 1, 3, 3))
            else:
                center = source.lerp(target, min(1, progress / 0.72))
                if cast.form == "trait":
                    vector = target - source
                    direction = vector.normalize() if vector.length_squared() else pygame.Vector2(1, 0)
                    tail = center - direction * 22
                    pygame.draw.line(self._layer, color, (round(tail.x), round(tail.y)), (round(center.x), round(center.y)), 2)
                    pygame.draw.rect(self._layer, (255, 245, 222, color[3]), (round(center.x) - 1, round(center.y) - 1, 3, 3))
                else:
                    location = (round(center.x), round(center.y))
                    pygame.draw.circle(self._layer, (*cast.color, 70), location, 10)
                    pygame.draw.circle(self._layer, color, location, 6)
                    pygame.draw.rect(self._layer, (245, 245, 255, color[3]), (location[0] - 1, location[1] - 2, 3, 3))
        for particle in self.particles:
            if particle.age < 0:
                continue
            alpha = round(255 * max(0, 1 - particle.age / particle.life))
            point=particle.pos+offset(particle)
            pygame.draw.rect(self._layer, (*particle.color, alpha),
                             (round(point.x), round(point.y), particle.size, particle.size))
        surface.blit(self._layer, (0, 0))
        for floating in self.floats:
            if floating.age < 0:
                continue
            if floating.image is None:
                # Pixel text without antialiasing, rendered once for each label.
                floating.image = assets.font(floating.size).render(floating.text, False, floating.color)
            progress = floating.age / floating.life
            floating.image.set_alpha(round(255 * min(1, (1 - progress) * 3)))
            point=floating.pos+offset(floating)
            rect=floating.image.get_rect(midbottom=(round(point.x),round(point.y-16-progress*17)))
            rect.clamp_ip(surface.get_rect().inflate(-8,-8))
            surface.blit(floating.image,rect)


class CombatVisual:
    """Animation state for two combat actors; no combat calculations or turn clock."""

    def __init__(self, effects=None):
        self.effects = effects or Effects()
        self.positions = {"player": (180, 180), "monster": (440, 180)}
        self._timers = {}
        self._dead = set()
        self._clock = 0.0
        self._shake = 0.0

    def attack(self, attacker="player"):
        self._timers[(attacker, "attack")] = 0.24

    def damage(self, target, amount, crit=False):
        self._timers[(target, "flash")] = 0.18
        self.effects.emit("crit" if crit else "damage", self.positions[target], str(amount))
        if crit:
            self._shake = 0.25

    def heal(self, target, amount):
        self.effects.emit("heal", self.positions[target], f"+{amount}")

    def dodge(self, target):
        self._timers[(target, "dodge")] = 0.22
        self.effects.emit("dodge", self.positions[target], "ESQUIVE")

    def death(self, target):
        self._timers[(target, "death")] = 0.3
        self._dead.add(target)
        self.effects.emit("death", self.positions[target])

    def cast(self, form="trait", essence="braise", target="monster"):
        source = self.positions["player" if target == "monster" else "monster"]
        self.effects.emit("spell", self.positions[target], form=form, essence=essence, source=source)

    def offset(self, actor):
        direction = 1 if actor == "player" else -1
        attack = self._timers.get((actor, "attack"), 0)
        dodge = self._timers.get((actor, "dodge"), 0)
        x = math.sin(attack / 0.24 * math.pi) * 14 if attack else 0
        x -= math.sin(dodge / 0.22 * math.pi) * 13 if dodge else 0
        return (round(x * direction), 0)

    def flash(self, actor):
        return min(1.0, self._timers.get((actor, "flash"), 0) / 0.18)

    def alpha(self, actor):
        if actor not in self._dead:
            return 255
        return round(255 * self._timers.get((actor, "death"), 0) / 0.3)

    @property
    def shake(self):
        amount = self._shake / 0.25 * 3
        return (round(math.sin(self._clock * 89) * amount), round(math.cos(self._clock * 77) * amount))

    def update(self, dt):
        dt = max(0.0, float(dt))
        self._clock += dt
        self._shake = max(0.0, self._shake - dt)
        self._timers = {key: duration - dt for key, duration in self._timers.items() if duration > dt}
        self.effects.update(dt)

    def draw(self, surface, assets):
        self.effects.draw(surface, assets)
