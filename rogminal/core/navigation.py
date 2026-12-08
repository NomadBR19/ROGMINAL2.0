"""Mouse routes use discovered, walkable cells, including those out of sight."""
from collections import deque
from .interactions import actor_at


def can_walk(floor, cell):
    x, y = cell
    return (0 <= y < len(floor.grid) and 0 <= x < len(floor.grid[y])
            and floor.grid[y][x] != '#'
            and (getattr(floor, 'is_village', False) or cell in getattr(floor, 'discovered', ()))
            and not actor_at(floor, cell))


def route(floor, start, target):
    if target == start or not can_walk(floor, target):
        return []
    queue = deque([start])
    parents = {start: None}
    while queue:
        cell = queue.popleft()
        if cell == target:
            steps = []
            while cell != start:
                steps.append(cell)
                cell = parents[cell]
            return steps[::-1]
        x, y = cell
        for other in ((x, y-1), (x+1, y), (x, y+1), (x-1, y)):
            if other not in parents and can_walk(floor, other):
                parents[other] = cell
                queue.append(other)
    return []
