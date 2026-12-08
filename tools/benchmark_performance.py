"""Repeatable SDL dummy benchmark; never reads or writes the player's data."""
import argparse
import json
import os
from pathlib import Path
import random
import statistics
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
                  PYGAME_HIDE_SUPPORT_PROMPT="1")

import pygame
from rogminal.app import App
from rogminal.core import rules
from rogminal.core.save import save_game


def measure(action, count):
    samples = []
    for _ in range(count):
        start = time.perf_counter()
        action()
        samples.append((time.perf_counter() - start) * 1000)
    samples.sort()
    return {"median_ms": round(statistics.median(samples), 3),
            "p95_ms": round(samples[min(len(samples) - 1, int(len(samples) * .95))], 3)}


def benchmark(frames=300):
    results = {}
    previous_rng = random.getstate()
    previous_data = os.environ.get("ROGMINAL_DATA_DIR")
    with tempfile.TemporaryDirectory(prefix="rogminal-benchmark-") as directory:
        os.environ["ROGMINAL_DATA_DIR"] = directory
        random.seed(42)
        app = App(seed=42)
        try:
            app.start(klass="guerrier")
            state = app.engine.state()
            for name, floor in (("village", state["village"]), ("dungeon", state["floors"][0])):
                state.update(cur=-1 if name == "village" else 0, pos=floor.start)
                app.start(state)
                app.transition = 0
                for zoom in (8, 16, 32):
                    app.world.set_zoom(zoom, smooth=False)
                    for _ in range(12):
                        app.draw(1 / 60)
                    results[f"{name}_zoom_{zoom}"] = measure(lambda: app.draw(1 / 60), frames)
            app.world.set_zoom(16, smooth=False)
            app.engine.player.inventory.extend(rules.COMMON_ITEMS * 100)
            results["inventory_count"] = len(app.engine.player.inventory)
            app.advance(("action", "i"))
            for _ in range(12):
                app.draw(1 / 60)
            results["large_inventory"] = measure(lambda: app.draw(1 / 60), frames)
            app.advance("q")
            # Stress weather with a fully revealed map, at the widest view.
            # These measurements include only the world, unlike the UI scenes above.
            for biome, depth in (("snow", 1), ("overgrown", 2), ("lava", 3), ("emerald", 7)):
                floor = rules.Floor(depth, graphical=True)
                floor.visible = floor.discovered = {(x, y) for y, row in enumerate(floor.grid) for x in range(len(row))}
                app.world.set_zoom(8, smooth=False)
                def draw_ambience():
                    app.world.draw(app.canvas, floor, floor.start, app.engine.player, app.viewport, 1/60)
                for _ in range(12): draw_ambience()
                results[f"ambience_{biome}_zoom_8"] = measure(draw_ambience, frames)
            state = app.engine.state()
            state["player"].inventory.clear()
            for count in (1, 10, 30):
                while len(state["floors"]) < count:
                    state["floors"].append(rules.Floor(len(state["floors"]), graphical=True))
                results[f"save_{count}_floors"] = measure(lambda: save_game(app.save_path, state), 5)
                results[f"save_{count}_floors"]["bytes"] = app.save_path.stat().st_size
        finally:
            if app.engine and app.engine._runner:
                app.engine._runner.close()
            pygame.quit()
            random.setstate(previous_rng)
            if previous_data is None:
                os.environ.pop("ROGMINAL_DATA_DIR", None)
            else:
                os.environ["ROGMINAL_DATA_DIR"] = previous_data
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.frames < 1:
        parser.error("--frames must be positive")
    report = json.dumps(benchmark(args.frames), indent=2)
    print(report)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report + "\n", encoding="utf-8")
