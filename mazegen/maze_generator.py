"""
mazegen.maze_generator
======================
Core maze generation engine using the Recursive Backtracker (DFS) algorithm.

Wall bitmask encoding per cell (4-bit integer, stored as one hex digit):
    Bit 0 (LSB) = North wall closed (1) / open (0)
    Bit 1       = East  wall closed
    Bit 2       = South wall closed
    Bit 3       = West  wall closed

Example:
    0xF = 1111 => all four walls closed
    0x3 = 0011 => North + East walls closed

Usage::

    from mazegen import MazeGenerator

    gen = MazeGenerator(width=20, height=15, seed=42, perfect=True)
    gen.generate(entry=(0, 0), exit=(19, 14))

    grid     = gen.grid       # list[list[int]]
    solution = gen.solution   # list[str] e.g. ['S','E','E',...]
    gen.save("maze.txt")
"""


import random
import logging
from collections import deque
from typing import Optional

logger = logging.getLogger(__name__)

NORTH: int = 0b0001
EAST:  int = 0b0010
SOUTH: int = 0b0100
WEST:  int = 0b1000

OPPOSITE: dict[int, int] = {
    NORTH: SOUTH, SOUTH: NORTH, EAST: WEST, WEST: EAST,
}

DIR_DELTA: dict[int, tuple[int, int]] = {
    NORTH: (0, -1), EAST: (1, 0), SOUTH: (0, 1), WEST: (-1, 0),
}

DIR_CHAR: dict[int, str] = {
    NORTH: 'N', EAST: 'E', SOUTH: 'S', WEST: 'W',
}

ALL_WALLS: int = NORTH | EAST | SOUTH | WEST  # 0xF

_DIGIT_4: list[tuple[int, int]] = [
    (0, 0),         (0, 2),
    (1, 0),         (1, 2),
    (2, 0), (2, 1), (2, 2),
            (3, 2),
            (4, 2),
]
_DIGIT_2: list[tuple[int, int]] = [
    (0, 0), (0, 1), (0, 2),
                    (1, 2),
    (2, 0), (2, 1), (2, 2),
    (3, 0),
    (4, 0), (4, 1), (4, 2),
]
_GLYPH_ROWS = 5
_GLYPH_COLS = 8  # 3 + gap(2) + 3


class MazeGenerationError(Exception):
    """Raised for invalid maze parameters or generation failures."""


class MazeGenerator:
    """
    Generates mazes using the Recursive Backtracker (iterative DFS) algorithm.

    Features:
    - Perfect maze mode (unique path between entry/exit)
    - Imperfect mode (extra passages / loops)
    - Reproducible via seed
    - Embedded "42" pixel-art pattern (fully-walled obstacle cells)
    - Full connectivity guaranteed (no isolated cells)
    - Wall coherence (mirrored shared walls)
    - BFS shortest-path solver

    Args:
        width:   Number of columns (>= 2).
        height:  Number of rows (>= 2).
        seed:    RNG seed. If None, randomly chosen.
        perfect: Generate a perfect maze (spanning tree) when True.

    Raises:
        MazeGenerationError: If dimensions < 2.
    """

    def __init__(
        self,
        width: int,
        height: int,
        seed: Optional[int] = None,
        perfect: bool = True,
    ) -> None:
        if width < 2 or height < 2:
            raise MazeGenerationError(
                f"Maze must be at least 2x2, got {width}x{height}."
            )
        self.width = width
        self.height = height
        self.seed: int = seed if seed is not None else random.randint(0, 2**32 - 1)
        self.perfect = perfect

        self.grid: list[list[int]] = []
        self.entry: tuple[int, int] = (0, 0)
        self.exit: tuple[int, int] = (width - 1, height - 1)
        self.solution: list[str] = []
        self._rng = random.Random(self.seed)
        self._forty_two_cells: set[tuple[int, int]] = set()
        self._generated = False

    def generate(
        self,
        entry: tuple[int, int] = (0, 0),
        exit: Optional[tuple[int, int]] = None,
    ) -> None:
        """
        Generate the maze in-place.

        Args:
            entry: (col, row) entry cell (must be within bounds).
            exit:  (col, row) exit cell. Defaults to (width-1, height-1).

        Raises:
            MazeGenerationError: On invalid or identical coordinates.
        """
        if exit is None:
            exit = (self.width - 1, self.height - 1)
        self._validate_coords(entry, "ENTRY")
        self._validate_coords(exit, "EXIT")
        if entry == exit:
            raise MazeGenerationError("ENTRY and EXIT must be different.")

        self.entry = entry
        self.exit = exit
        self.grid = [[ALL_WALLS] * self.width for _ in range(self.height)]
        self._forty_two_cells = set()
        self.solution = []

        logger.info(
            "Generating %dx%d (seed=%d, perfect=%s)",
            self.width, self.height, self.seed, self.perfect,
        )

        if not self._embed_forty_two():
            print(
                f"Warning: maze too small ({self.width}x{self.height}) "
                f"for the '42' pattern (need {_GLYPH_COLS}x{_GLYPH_ROWS})."
            )
        self._carve_passages()
        if not self.perfect:
            self._add_extra_passages()
        self._apply_border_walls()
        self._open_entry_exit()
        self.solution = self._bfs_solve()
        self._generated = True
        logger.info("Done. Solution: %d steps.", len(self.solution))

    def save(self, filepath: str) -> None:
        """
        Write the maze to a hex-format file.

        File format::

            <hex-row-0>
            <hex-row-1>
            ...

            <entry_x>,<entry_y>
            <exit_x>,<exit_y>
            <NSEW... solution>

        Args:
            filepath: Destination path.

        Raises:
            MazeGenerationError: If generate() was not called first.
            OSError: On write failure.
        """
        if not self._generated:
            raise MazeGenerationError("Call generate() before save().")
        try:
            with open(filepath, "w", encoding="utf-8") as fh:
                for row in self.grid:
                    fh.write("".join(format(c, "X") for c in row) + "\n")
                fh.write("\n")
                ex, ey = self.entry
                xx, xy = self.exit
                fh.write(f"{ex},{ey}\n")
                fh.write(f"{xx},{xy}\n")
                fh.write("".join(self.solution) + "\n")
        except OSError as exc:
            raise OSError(f"Cannot write '{filepath}': {exc}") from exc
        logger.info("Saved to '%s'.", filepath)

    def cell_walls(self, x: int, y: int) -> dict[str, bool]:
        """
        Return wall status for cell (x, y) as a human-readable dict.

        Returns:
            {'N': bool, 'E': bool, 'S': bool, 'W': bool}
        """
        if not self._generated:
            raise MazeGenerationError("Call generate() first.")
        v = self.grid[y][x]
        return {
            'N': bool(v & NORTH), 'E': bool(v & EAST),
            'S': bool(v & SOUTH), 'W': bool(v & WEST),
        }

    @property
    def forty_two_cells(self) -> frozenset[tuple[int, int]]:
        """Immutable set of (x, y) obstacle cells forming the '42' pattern."""
        return frozenset(self._forty_two_cells)

    def _validate_coords(self, c: tuple[int, int], name: str) -> None:
        x, y = c
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise MazeGenerationError(
                f"{name} ({x},{y}) out of bounds "
                f"(0..{self.width-1} x 0..{self.height-1})."
            )

    def _embed_forty_two(self) -> bool:
        if self.width < _GLYPH_COLS + 2 or self.height < _GLYPH_ROWS + 2:
            return False

        ox = (self.width - _GLYPH_COLS) // 2
        oy = (self.height - _GLYPH_ROWS) // 2

        def build(bx: int, by: int) -> set[tuple[int, int]]:
            cells: set[tuple[int, int]] = set()
            for dr, dc in _DIGIT_4:
                cells.add((bx + dc, by + dr))
            for dr, dc in _DIGIT_2:
                cells.add((bx + dc + 4, by + dr))
            return cells

        cells = build(ox, oy)
        for dy, dx in [(0, 0), (1, 0), (0, 1), (1, 1), (2, 0)]:
            cand = build(ox + dx, oy + dy)
            if self.entry not in cand and self.exit not in cand:
                cells = cand
                break
        else:
            return False

        for cx, cy in cells:
            if not (0 <= cx < self.width and 0 <= cy < self.height):
                return False

        self._forty_two_cells = cells
        for cx, cy in cells:
            self.grid[cy][cx] = ALL_WALLS
        return True

    def _carve_passages(self) -> None:
        obstacles = set(self._forty_two_cells)
        visited: set[tuple[int, int]] = set(obstacles)
        sx, sy = self.entry
        stack = [(sx, sy)]
        visited.add((sx, sy))
        while stack:
            cx, cy = stack[-1]
            dirs = list(DIR_DELTA.keys())
            self._rng.shuffle(dirs)
            moved = False
            for d in dirs:
                ddx, ddy = DIR_DELTA[d]
                nx, ny = cx + ddx, cy + ddy
                if (
                    0 <= nx < self.width
                    and 0 <= ny < self.height
                    and (nx, ny) not in visited
                ):
                    self.grid[cy][cx] &= ~d
                    self.grid[ny][nx] &= ~OPPOSITE[d]
                    visited.add((nx, ny))
                    stack.append((nx, ny))
                    moved = True
                    break
            if not moved:
                stack.pop()
        self._reconnect_islands(visited, obstacles)

    def _reconnect_islands(
        self,
        visited: set[tuple[int, int]],
        obstacles: set[tuple[int, int]],
    ) -> None:
        for y in range(self.height):
            for x in range(self.width):
                if (x, y) in visited or (x, y) in obstacles:
                    continue
                q: deque[tuple[int, int, list[tuple[int, int, int]]]] = deque()
                q.append((x, y, []))
                seen: set[tuple[int, int]] = {(x, y)}
                found = False
                while q and not found:
                    cx, cy, path = q.popleft()
                    for d, (ddx, ddy) in DIR_DELTA.items():
                        nx, ny = cx + ddx, cy + ddy
                        if not (0 <= nx < self.width
                                and 0 <= ny < self.height):
                            continue
                        if (nx, ny) in seen:
                            continue
                        seen.add((nx, ny))
                        npath = path + [(cx, cy, d)]
                        if (nx, ny) in visited:
                            for px, py, pd in npath:
                                pddx, pddy = DIR_DELTA[pd]
                                self.grid[py][px] &= ~pd
                                self.grid[py + pddy][px + pddx] &= ~OPPOSITE[pd]
                                visited.add((px, py))
                            visited.add((nx, ny))
                            found = True
                            break
                        if (nx, ny) not in obstacles:
                            q.append((nx, ny, npath))

    def _add_extra_passages(self) -> None:
        target = max(1, (self.width * self.height) // 7)
        added = 0
        attempts = 0
        while added < target and attempts < target * 15:
            attempts += 1
            x = self._rng.randint(0, self.width - 2)
            y = self._rng.randint(0, self.height - 1)
            if (x, y) in self._forty_two_cells:
                continue
            if (x + 1, y) in self._forty_two_cells:
                continue
            if not (self.grid[y][x] & EAST):
                continue
            if not self._open_area_ok(x, y):
                continue
            self.grid[y][x] &= ~EAST
            self.grid[y][x + 1] &= ~WEST
            added += 1

    def _open_area_ok(self, x: int, y: int) -> bool:
        """Return True if removing East wall of (x,y) won't create 3x3 open area."""
        open_count = 0
        for ry in range(max(0, y - 1), min(self.height, y + 2)):
            for rx in range(max(0, x), min(self.width, x + 3)):
                if (rx, ry) in self._forty_two_cells:
                    return True
                if bin(self.grid[ry][rx]).count("1") <= 1:
                    open_count += 1
        return open_count < 6

    def _apply_border_walls(self) -> None:
        for x in range(self.width):
            self.grid[0][x] |= NORTH
            self.grid[self.height - 1][x] |= SOUTH
        for y in range(self.height):
            self.grid[y][0] |= WEST
            self.grid[y][self.width - 1] |= EAST

    def _open_entry_exit(self) -> None:
        ex, ey = self.entry
        self.grid[ey][ex] &= ~self._outward_wall(ex, ey)
        xx, xy = self.exit
        self.grid[xy][xx] &= ~self._outward_wall(xx, xy)

    def _outward_wall(self, x: int, y: int) -> int:
        if y == 0:
            return NORTH
        if y == self.height - 1:
            return SOUTH
        if x == 0:
            return WEST
        return EAST

    def _bfs_solve(self) -> list[str]:
        ex, ey = self.entry
        xx, xy = self.exit
        parent: dict[tuple[int, int], tuple[tuple[int, int], int]] = {}
        queue: deque[tuple[int, int]] = deque([(ex, ey)])
        seen: set[tuple[int, int]] = {(ex, ey)}
        while queue:
            cx, cy = queue.popleft()
            if (cx, cy) == (xx, xy):
                break
            for d, (ddx, ddy) in DIR_DELTA.items():
                if self.grid[cy][cx] & d:
                    continue
                nx, ny = cx + ddx, cy + ddy
                if (
                    0 <= nx < self.width
                    and 0 <= ny < self.height
                    and (nx, ny) not in seen
                ):
                    seen.add((nx, ny))
                    parent[(nx, ny)] = ((cx, cy), d)
                    queue.append((nx, ny))
        path: list[str] = []
        cur: tuple[int, int] = (xx, xy)
        while cur in parent:
            prev, d = parent[cur]
            path.append(DIR_CHAR[d])
            cur = prev
        path.reverse()
        return path
