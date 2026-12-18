"""Versioned JSON persistence for domain data, with atomic replacement.

The decoder accepts a closed registry of domain classes and plain data only. It
never imports a name from a save file, calls a constructor, or evaluates code.
Tuples, sets and dictionary keys have explicit tags so floor coordinates and
integer access counters survive a round trip. Save only at an exploration
decision: suspended combat/service generators are deliberately not persisted.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import random
import tempfile
from typing import Any, Mapping

FORMAT = "rogminal-save"
VERSION = 1
SETTINGS_FORMAT = "rogminal-settings"
MAX_SAVE_BYTES = 64 * 1024 * 1024
DEFAULT_SETTINGS = {
    "fullscreen": False,
    "scale": 2,
    "sound": True,
    "music": True,
    "volume": 0.65,
    "music_volume": 0.5,
    "sfx_volume": 0.7,
    "animation_speed": 1.0,
    "ambience_intensity": 1.0,
}


class SaveError(ValueError):
    """The file or state is not a supported, complete ROGMINAL save."""


def _registry():
    # Import locally to keep settings usable before the game is initialized.
    from . import rules

    return {name: getattr(rules, name) for name in (
        "Player", "Character", "Floor", "VillageFloor",
        "Item", "Consumable", "Quest", "Spell",
    )}


def _valid_attributes(cls, attributes):
    if not isinstance(attributes, dict):
        raise SaveError("Les attributs d'un objet doivent être un dictionnaire.")
    for name in attributes:
        if (not isinstance(name, str) or not name.isidentifier()
                or (name.startswith("_") and name != "_first_room_center")
                or hasattr(cls, name)):
            raise SaveError(f"Attribut d'objet non autorisé : {name!r}.")


def _encode(value: Any, registry=None, active=None, depth=0):
    if depth > 100:
        raise SaveError("La sauvegarde contient trop de niveaux imbriqués.")
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            raise SaveError("Les nombres non finis ne sont pas autorisés.")
        return value
    registry = _registry() if registry is None else registry
    active = set() if active is None else active
    if id(value) in active:
        raise SaveError("Une référence circulaire ne peut pas être sauvegardée.")
    active.add(id(value))
    try:
        def encode(child):
            return _encode(child, registry, active, depth + 1)

        cls = type(value)
        name = next((name for name, known in registry.items() if cls is known), None)
        if name:
            if hasattr(cls, "_fields"):
                return {"type": name, "fields": {key: encode(getattr(value, key))
                                                  for key in cls._fields}}
            attributes = vars(value)
            _valid_attributes(cls, attributes)
            return {"type": name, "fields": {key: encode(child)
                                              for key, child in attributes.items()}}
        if cls is dict:
            return {"type": "dict", "items": [[encode(key), encode(child)]
                                               for key, child in value.items()]}
        if cls in (list, tuple, set):
            children = value
            sort_encoded = False
            if cls is set:
                try:
                    # Game sets are overwhelmingly homogeneous coordinates or
                    # identifiers: sorting them before encoding is far cheaper.
                    children = sorted(value)
                except TypeError:
                    sort_encoded = True
            items = [encode(child) for child in children]
            if sort_encoded:
                items.sort(key=lambda child: json.dumps(child, sort_keys=True))
            return {"type": cls.__name__, "items": items}
        raise SaveError(f"Type non pris en charge : {cls.__name__}.")
    finally:
        active.remove(id(value))


def _decode(value, registry=None, depth=0):
    if depth > 100:
        raise SaveError("La sauvegarde contient trop de niveaux imbriqués.")
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if not isinstance(value, dict):
        raise SaveError("Donnée JSON typée invalide.")
    registry = _registry() if registry is None else registry

    def decode(child):
        return _decode(child, registry, depth + 1)

    tag = value.get("type")
    if tag in ("list", "tuple", "set", "dict"):
        if set(value) != {"type", "items"} or not isinstance(value["items"], list):
            raise SaveError("Conteneur de sauvegarde invalide.")
        if tag == "dict":
            result = {}
            for pair in value["items"]:
                if not isinstance(pair, list) or len(pair) != 2:
                    raise SaveError("Entrée de dictionnaire invalide.")
                key, child = decode(pair[0]), decode(pair[1])
                try:
                    if key in result:
                        raise SaveError("Clé de dictionnaire dupliquée.")
                    result[key] = child
                except TypeError as exc:
                    raise SaveError("Clé de dictionnaire non hachable.") from exc
            return result
        items = [decode(child) for child in value["items"]]
        try:
            return {"list": list, "tuple": tuple, "set": set}[tag](items)
        except TypeError as exc:
            raise SaveError("Élément d'ensemble non hachable.") from exc
    if not isinstance(tag, str) or tag not in registry:
        raise SaveError(f"Type de sauvegarde inconnu : {tag!r}.")
    if set(value) != {"type", "fields"} or not isinstance(value["fields"], dict):
        raise SaveError("Champs d'objet invalides.")
    cls = registry[tag]
    fields = value["fields"]
    if hasattr(cls, "_fields"):
        if set(fields) != set(cls._fields):
            raise SaveError(f"Champs de {tag} incomplets ou inconnus.")
        return cls(**{name: decode(child) for name, child in fields.items()})
    _valid_attributes(cls, fields)
    instance = object.__new__(cls)
    instance.__dict__.update({name: decode(child) for name, child in fields.items()})
    return instance


def _validate_state(state):
    registry = _registry()
    if not isinstance(state, dict) or not {"player", "village", "floors", "cur", "pos"} <= state.keys():
        raise SaveError("État incomplet : joueur, village, étages et position requis.")
    if type(state["player"]) is not registry["Player"]:
        raise SaveError("Joueur invalide.")
    required_player = {
        "name", "hp", "max_hp", "atk", "defense", "crit", "level", "xp", "gold",
        "inventory", "consumables", "equipment", "quests_active", "quests_done",
        "spell_scrolls", "spell_favorites", "passive_specials", "floor_specials",
    }
    if not required_player <= vars(state["player"]).keys():
        raise SaveError("Les données du joueur sont incomplètes.")
    if type(state["village"]) is not registry["VillageFloor"]:
        raise SaveError("Village invalide.")
    floors = state["floors"]
    if not isinstance(floors, (list, dict)):
        raise SaveError("Liste d'étages invalide.")
    if isinstance(floors, dict) and any(type(key) is not int or key < 0 for key in floors):
        raise SaveError("Les profondeurs doivent être des entiers positifs ou nuls.")
    indexed = floors.items() if isinstance(floors, dict) else enumerate(floors)
    for index, floor in indexed:
        if type(floor) is not registry["Floor"] or getattr(floor, "depth", None) != index:
            raise SaveError("Profondeur d'étage incohérente.")
    cur = state["cur"]
    if type(cur) is not int or cur < -1:
        raise SaveError("Profondeur courante invalide.")
    try:
        floor = state["village"] if cur == -1 else floors[cur]
    except (KeyError, IndexError) as exc:
        raise SaveError("L'étage courant n'existe pas.") from exc
    pos = state["pos"]
    grid = getattr(floor, "grid", None)
    if not isinstance(grid, list) or not grid or not all(isinstance(row, list) and row for row in grid):
        raise SaveError("Carte courante invalide.")
    if (not isinstance(pos, tuple) or len(pos) != 2
            or any(type(coordinate) is not int for coordinate in pos)
            or not 0 <= pos[1] < len(grid)
            or not 0 <= pos[0] < len(grid[pos[1]])):
        raise SaveError("Position du joueur hors de la carte.")


def _atomic_write(path, document):
    destination = Path(path)
    # Compact JSON uses the C encoder and avoids megabytes of indentation for
    # grids. The tagged format and atomic replacement remain unchanged.
    encoded = (json.dumps(document, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    if len(encoded) > MAX_SAVE_BYTES:
        raise SaveError("La sauvegarde dépasse la taille maximale de 64 Mio.")
    _atomic_write_bytes(destination, encoded)


def _atomic_write_bytes(destination, encoded):
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", prefix=f".{destination.name}.", suffix=".tmp",
                                         dir=destination.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def backup_game(path, destination):
    """Keep the original bytes intact before the first save of a new run."""
    with Path(path).open('rb') as stream:
        raw = stream.read(MAX_SAVE_BYTES + 1)
    if len(raw) > MAX_SAVE_BYTES:
        raise SaveError("La sauvegarde précédente est trop volumineuse pour être copiée.")
    _atomic_write_bytes(Path(destination), raw)


def _read_document(path, expected_format):
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(MAX_SAVE_BYTES + 1)
        if len(raw) > MAX_SAVE_BYTES:
            raise SaveError("La sauvegarde dépasse la taille maximale de 64 Mio.")
        document = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError) as exc:
        raise SaveError("Fichier JSON illisible ou tronqué.") from exc
    if not isinstance(document, dict) or document.get("format") != expected_format:
        raise SaveError("Ce fichier n'est pas une sauvegarde ROGMINAL reconnue.")
    if type(document.get("version")) is not int or document["version"] != VERSION:
        raise SaveError(f"Version de sauvegarde non prise en charge : {document.get('version')!r}.")
    return document


def save_game(path, state: Mapping[str, Any], seed=None):
    """Write a complete exploration state; failed writes preserve the old save."""
    snapshot = dict(state)
    if seed is not None:
        snapshot["seed"] = seed
    snapshot.setdefault("rng_state", random.getstate())
    _validate_state(snapshot)
    _atomic_write(path, {
        "format": FORMAT, "version": VERSION,
        "seed": _encode(snapshot.get("seed")),
        "state": _encode(snapshot), "random_state": _encode(snapshot["rng_state"]),
    })


def load_game(path):
    """Load domain data and resume the random stream only after full validation."""
    document = _read_document(path, FORMAT)
    if "state" not in document or "random_state" not in document:
        raise SaveError("État de partie ou état aléatoire manquant.")
    state = _decode(document["state"])
    _validate_state(state)
    rng_state = _decode(document["random_state"])
    try:
        probe = random.Random()
        probe.setstate(rng_state)
    except (ValueError, TypeError, IndexError, OverflowError) as exc:
        raise SaveError("État du générateur aléatoire invalide.") from exc
    if "rng_state" in state and state["rng_state"] != rng_state:
        raise SaveError("Les états aléatoires de la sauvegarde sont incohérents.")
    state["rng_state"] = rng_state
    random.setstate(rng_state)
    return state


def _settings_with_defaults(settings, defaults=None):
    result = dict(DEFAULT_SETTINGS if defaults is None else defaults)
    for name, default in result.items():
        value = settings.get(name, default)
        if type(default) is bool:
            valid = type(value) is bool
        elif type(default) is int:
            valid = type(value) is int
        elif type(default) is float:
            valid = type(value) in (float, int) and math.isfinite(value)
        else:
            valid = type(value) is type(default)
        if valid:
            result[name] = value
    if "scale" in result:
        result["scale"] = max(1, min(6, result["scale"]))
    for key in ("volume", "music_volume", "sfx_volume", "ambience_intensity"):
        if key in result:
            result[key] = max(0.0, min(1.0, float(result[key])))
    if "animation_speed" in result:
        result["animation_speed"] = max(0.25, min(3.0, float(result["animation_speed"])))
    return result


def save_settings(path, settings, defaults=None):
    """Persist supported preferences without permitting invalid option types."""
    clean = _settings_with_defaults(settings, defaults)
    _atomic_write(path, {"format": SETTINGS_FORMAT, "version": VERSION, "settings": clean})
    return clean


def load_settings(path, defaults=None):
    """Missing/corrupt preferences use defaults and do not block launching."""
    try:
        document = _read_document(path, SETTINGS_FORMAT)
        settings = document.get("settings", {})
        if not isinstance(settings, dict):
            settings = {}
    except (OSError, SaveError):
        settings = {}
    return _settings_with_defaults(settings, defaults)
