"""Maze generation utilities.

This module implements the core logic used to generate, manipulate,
and solve grid-based mazes. The main class provided is `MazeGenerator`,
which supports multiple maze generation algorithms including DFS,
Prim's algorithm, and Kruskal's algorithm.

The generator also supports embedding a hidden "42" glyph pattern
inside the maze as an obstacle layout.

Typical usage example::

    generator = MazeGenerator(width=20, height=20)
    generator.generate()
    generator.save("maze.txt")

Constants are used to represent wall directions using bitmasks,
allowing compact storage of maze cell walls.
"""

import random
from collections import deque
from typing import Optional

NORTH: int = 0b0001
EAST: int = 0b0010
SOUTH: int = 0b0100
WEST: int = 0b1000

OPPOSITE: dict[int, int] = {
    NORTH: SOUTH,
    SOUTH: NORTH,
    EAST: WEST,
    WEST: EAST,
}

DIR_DELTA: dict[int, tuple[int, int]] = {
    NORTH: (0, -1),
    EAST: (1, 0),
    SOUTH: (0, 1),
    WEST: (-1, 0),
}

DIR_CHAR: dict[int, str] = {
    NORTH: "N",
    EAST: "E",
    SOUTH: "S",
    WEST: "W",
}

ALL_WALLS: int = NORTH | EAST | SOUTH | WEST  # 0xF

_DIGIT_4: list[tuple[int, int]] = [
    (0, 0),
    (0, 2),
    (1, 0),
    (1, 2),
    (2, 0),
    (2, 1),
    (2, 2),
    (3, 2),
    (4, 2),
]
_DIGIT_2: list[tuple[int, int]] = [
    (0, 0),
    (0, 1),
    (0, 2),
    (1, 2),
    (2, 0),
    (2, 1),
    (2, 2),
    (3, 0),
    (4, 0),
    (4, 1),
    (4, 2),
]
_GLYPH_ROWS = 5
_GLYPH_COLS = 8  # 3 + gap(2) + 3


class MazeGenerationError(Exception):
    """Exception raised for invalid maze parameters or generation errors."""


class MazeGenerator:
    """A grid-based maze generator supporting multiple carving algorithms.

    Supports DFS, Prim's, and Kruskal's algorithms for maze generation.
    Optionally embeds a "42" glyph pattern as an obstacle layout inside
    the maze. Entry and exit points are configurable, and the solution
    path is computed automatically via BFS after generation.

    Attributes:
        width (int): Width of the maze in cells.
        height (int): Height of the maze in cells.
        seed (int): Seed used for the random number generator.
        perfect (bool): Whether the maze is perfect (no loops).
        algorithm (str): The generation algorithm in use.
        grid (list[list[int]]): 2D grid of wall bitmasks per cell.
        entry (tuple[int, int]): Entry cell coordinates as (x, y).
        exit (tuple[int, int]): Exit cell coordinates as (x, y).
        solution (list[str]): Directions from entry to exit.
    """

    def __init__(
        self,
        width: int,
        height: int,
        seed: Optional[int] = None,
        perfect: bool = True,
        algorithm: str = "dfs",
    ) -> None:
        """Initializes MazeGenerator with size, seed, and algorithm settings.

        Args:
            width: Width of the maze. Must be at least 2.
            height: Height of the maze. Must be at least 2.
            seed: Seed for the random number generator. If None, a random
                seed is generated automatically.
            perfect: If True, generates a perfect maze with no loops.
                If False, extra passages may be added.
            algorithm: Maze generation algorithm to use. Supported values
                are ``'dfs'``, ``'prim'``, and ``'kruskal'``.

        Raises:
            MazeGenerationError: If ``width`` or ``height`` is less than 2.
        """
        if width < 2 or height < 2:
            raise MazeGenerationError(
                f"Maze must be at least 2x2, got {width}x{height}."
            )
        self.width = width
        self.height = height
        self.seed: int = seed if seed is not None else random.randint(0, 2**32 - 1)                                                                                         # noqa
        self.perfect = perfect

        self.grid: list[list[int]] = []
        self.entry: tuple[int, int] = (0, 0)
        self.exit: tuple[int, int] = (width - 1, height - 1)
        self.solution: list[str] = []
        self._rng = random.Random(self.seed)
        self._forty_two_cells: set[tuple[int, int]] = set()
        self._generated = False
        self.algorithm = algorithm

    def generate(
        self,
        entry: tuple[int, int] = (0, 0),
        exit: Optional[tuple[int, int]] = None,
    ) -> None:
        """Generates a new maze from scratch.

        Initializes the grid, optionally embeds the "42" obstacle pattern,
        runs the selected carving algorithm, adds extra passages if the maze
        is imperfect, enforces border walls, opens entry/exit, and computes
        the BFS solution path.

        Args:
            entry: Entry cell coordinates as (x, y). Defaults to ``(0, 0)``.
            exit: Exit cell coordinates as (x, y). Defaults to the
                bottom-right corner if not specified.

        Raises:
            MazeGenerationError: If ``entry`` or ``exit`` are out of bounds,
                or if they refer to the same cell.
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

        if not self._embed_forty_two():
            print(
                f"Warning: maze too small ({self.width}x{self.height}) "
                f"for the '42' pattern (need 10x9)."
            )
        self._carve_passages()
        if not self.perfect:
            self._add_extra_passages()
        self._apply_border_walls()
        self._open_entry_exit()
        self.solution = self._bfs_solve()
        self._generated = True

    def save(self, filepath: str) -> None:
        """Saves the generated maze to a text file.

        The maze grid is written as hexadecimal wall bitmasks, followed
        by the entry and exit coordinates and the solution path.

        File format::

            <hex-row-0>
            <hex-row-1>
            ...

            <entry_x>,<entry_y>
            <exit_x>,<exit_y>
            <solution_directions>

        Args:
            filepath: Destination file path to write the maze to.

        Raises:
            MazeGenerationError: If :meth:`generate` has not been called yet.
            OSError: If the file cannot be written.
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

    def cell_walls(self, x: int, y: int) -> dict[str, bool]:
        """Returns the wall configuration for a given cell.

        Args:
            x: Column index of the cell.
            y: Row index of the cell.

        Returns:
            A dictionary with keys ``'N'``, ``'E'``, ``'S'``, ``'W'``
            mapping to ``True`` if the corresponding wall exists.

        Raises:
            MazeGenerationError: If :meth:`generate` has not been called yet.
        """
        if not self._generated:
            raise MazeGenerationError("Call generate() first.")
        v = self.grid[y][x]
        return {
            "N": bool(v & NORTH),
            "E": bool(v & EAST),
            "S": bool(v & SOUTH),
            "W": bool(v & WEST),
        }

    @property
    def forty_two_cells(self) -> frozenset[tuple[int, int]]:
        """Immutable set of (x, y) obstacle cells forming the '42' pattern."""
        return frozenset(self._forty_two_cells)

    def _validate_coords(self, c: tuple[int, int], name: str) -> None:
        """Validates that coordinates are within maze bounds.

        Args:
            c: Coordinate to validate as ``(x, y)``.
            name: Label used in the error message (e.g. ``'ENTRY'``).

        Raises:
            MazeGenerationError: If the coordinate is outside the maze grid.
        """
        x, y = c
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise MazeGenerationError(
                f"{name} ({x},{y}) out of bounds "
                f"(0..{self.width-1} x 0..{self.height-1})."
            )

    def _embed_forty_two(self) -> bool:
        """Embeds the "42" glyph as obstacle cells near the maze center.

        The pattern requires a minimum maze size of 10 columns by 9 rows.
        If the entry or exit fall inside the initial candidate placement,
        up to five small offsets are tried before giving up.

        Returns:
            ``True`` if the pattern was successfully placed, ``False`` if
            the maze is too small or no valid placement exists.
        """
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
        """Runs the selected algorithm to carve passages through the maze.

        Delegates to :meth:`_carve_passages_dfs`, :meth:`_carve_passages_prim`,
        or :meth:`_carve_passages_kruskal` based on :attr:`algorithm`, then
        calls :meth:`_reconnect_islands` to ensure full connectivity.
        """
        obstacles = set(self._forty_two_cells)
        if self.algorithm == "dfs":
            visited = self._carve_passages_dfs(obstacles)
        elif self.algorithm == "prim":
            visited = self._carve_passages_prim(obstacles)
        else:
            self._carve_passages_kruskal(obstacles)
            visited = self._reachable_from_entry()
        visited.add(self.entry)
        visited -= obstacles
        self._reconnect_islands(visited, obstacles)

    def _carve_passages_dfs(
        self,
        obstacles: set[tuple[int, int]],
    ) -> set[tuple[int, int]]:
        """Carves maze passages using iterative depth-first search.

        Starts from the entry cell and uses a stack to explore unvisited
        neighbours in a random order, removing shared walls as it goes.

        Args:
            obstacles: Set of cells that must not be carved into.

        Returns:
            Set of all cells visited during the traversal.
        """
        visited: set[tuple[int, int]] = set()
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
                    and (nx, ny) not in obstacles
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
        return visited

    def _carve_passages_prim(
        self,
        obstacles: set[tuple[int, int]],
    ) -> set[tuple[int, int]]:
        """Carves maze passages using a randomised Prim's algorithm.

        Maintains a frontier list of candidate edges. At each step a random
        edge is selected; if the target cell is unvisited, the wall is removed
        and the cell's edges are added to the frontier.

        Args:
            obstacles: Set of cells that must not be carved into.

        Returns:
            Set of all cells visited during the traversal.
        """
        sx, sy = self.entry
        visited: set[tuple[int, int]] = {(sx, sy)}
        frontier: list[tuple[int, int, int, int, int]] = []
        self._add_frontier_edges(sx, sy, visited, obstacles, frontier)

        while frontier:
            idx = self._rng.randrange(len(frontier))
            cx, cy, d, nx, ny = frontier[idx]
            frontier[idx] = frontier[-1]
            frontier.pop()
            if (nx, ny) in visited:
                continue
            self.grid[cy][cx] &= ~d
            self.grid[ny][nx] &= ~OPPOSITE[d]
            visited.add((nx, ny))
            self._add_frontier_edges(nx, ny, visited, obstacles, frontier)
        return visited

    def _add_frontier_edges(
        self,
        x: int,
        y: int,
        visited: set[tuple[int, int]],
        obstacles: set[tuple[int, int]],
        frontier: list[tuple[int, int, int, int, int]],
    ) -> None:
        """Appends valid neighbouring edges to the Prim frontier list.

        For each of the four cardinal directions from ``(x, y)``, adds a
        tuple ``(x, y, direction, nx, ny)`` to ``frontier`` if the neighbour
        is in-bounds, not yet visited, and not an obstacle.

        Args:
            x: Column of the source cell.
            y: Row of the source cell.
            visited: Set of already-visited cells.
            obstacles: Set of cells that must not be carved into.
            frontier: List to append new edge tuples to (mutated in place).
        """
        for d, (ddx, ddy) in DIR_DELTA.items():
            nx, ny = x + ddx, y + ddy
            if not (0 <= nx < self.width and 0 <= ny < self.height):
                continue
            if (nx, ny) in visited or (nx, ny) in obstacles:
                continue
            frontier.append((x, y, d, nx, ny))

    def _carve_passages_kruskal(self, obstacles: set[tuple[int, int]]) -> None:
        """Carves maze passages using a randomised Kruskal's algorithm.

        Builds a list of all internal edges between non-obstacle cells,
        shuffles them, and uses a union-find structure to remove walls
        only when the two cells belong to different components.

        Args:
            obstacles: Set of cells that must not be used when creating edges.
        """
        cells = [
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if (x, y) not in obstacles
        ]
        parent: dict[tuple[int, int], tuple[int, int]] = {c: c for c in cells}
        rank: dict[tuple[int, int], int] = {c: 0 for c in cells}

        def find(c: tuple[int, int]) -> tuple[int, int]:
            while parent[c] != c:
                parent[c] = parent[parent[c]]
                c = parent[c]
            return c

        def union(a: tuple[int, int], b: tuple[int, int]) -> bool:
            ra, rb = find(a), find(b)
            if ra == rb:
                return False
            if rank[ra] < rank[rb]:
                parent[ra] = rb
            elif rank[ra] > rank[rb]:
                parent[rb] = ra
            else:
                parent[rb] = ra
                rank[ra] += 1
            return True

        edges: list[tuple[int, int, int, int, int]] = []
        for y in range(self.height):
            for x in range(self.width):
                if (x, y) in obstacles:
                    continue
                for d in (EAST, SOUTH):
                    ddx, ddy = DIR_DELTA[d]
                    nx, ny = x + ddx, y + ddy
                    if not (0 <= nx < self.width and 0 <= ny < self.height):
                        continue
                    if (nx, ny) in obstacles:
                        continue
                    edges.append((x, y, d, nx, ny))
        self._rng.shuffle(edges)

        for x, y, d, nx, ny in edges:
            if union((x, y), (nx, ny)):
                self.grid[y][x] &= ~d
                self.grid[ny][nx] &= ~OPPOSITE[d]

    def _reachable_from_entry(self) -> set[tuple[int, int]]:
        """Finds all cells reachable from the entry via open passages.

        Performs a BFS over the current grid state, following only directions
        where the wall bitmask indicates the wall has been removed.

        Returns:
            Set of ``(x, y)`` coordinates reachable from :attr:`entry`.
        """
        ex, ey = self.entry
        seen: set[tuple[int, int]] = {(ex, ey)}
        queue: deque[tuple[int, int]] = deque([(ex, ey)])
        while queue:
            cx, cy = queue.popleft()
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
                    queue.append((nx, ny))
        return seen

    def _reconnect_islands(
        self,
        visited: set[tuple[int, int]],
        obstacles: set[tuple[int, int]],
    ) -> None:
        """Connects isolated maze regions back to the main connected component.

        For every cell not yet reachable from the entry, performs a BFS to
        find the shortest wall-ignoring path to a visited cell and removes
        the walls along that path.

        Args:
            visited: Cells already reachable from the entry (mutated in place
                as newly connected cells are added).
            obstacles: Cells that must not be carved into.
        """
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
                        if not (0 <= nx < self.width and 0 <= ny < self.height):                                                                                                                # noqa
                            continue
                        if (nx, ny) in seen:
                            continue
                        seen.add((nx, ny))
                        npath = path + [(cx, cy, d)]
                        if (nx, ny) in visited:
                            for px, py, pd in npath:
                                pddx, pddy = DIR_DELTA[pd]
                                self.grid[py][px] &= ~pd
                                self.grid[py + pddy][px + pddx] &= ~OPPOSITE[pd]                                                                                                               # noqa
                                visited.add((px, py))
                            visited.add((nx, ny))
                            found = True
                            break
                        if (nx, ny) not in obstacles:
                            q.append((nx, ny, npath))

    def _add_extra_passages(self) -> None:
        """Adds extra openings to create loops in an imperfect maze.

        Targets roughly one extra passage per seven cells. Each candidate
        wall is accepted only if opening it would not create an excessively
        large open area (checked via :meth:`_open_area_ok`).
        """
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
        """Checks whether removing the east wall of ``(x, y)`` is safe.

        Counts how many cells in the immediate 2×3 neighbourhood are already
        mostly open (one or fewer remaining walls). Returns ``False`` if
        removing the wall would create a large open area.

        Args:
            x: Column of the cell whose east wall is being considered.
            y: Row of the cell whose east wall is being considered.

        Returns:
            ``True`` if removing the wall keeps the maze structure valid,
            ``False`` otherwise.
        """
        open_count = 0
        for ry in range(max(0, y - 1), min(self.height, y + 2)):
            for rx in range(max(0, x), min(self.width, x + 3)):
                if (rx, ry) in self._forty_two_cells:
                    return True
                if bin(self.grid[ry][rx]).count("1") <= 1:
                    open_count += 1
        return open_count < 6

    def _apply_border_walls(self) -> None:
        """Ensures all cells on the outer border have their
        perimeter walls set.

        Reinstates NORTH walls on the top row, SOUTH walls on the bottom row,
        WEST walls on the left column, and EAST walls on the right column.
        """
        for x in range(self.width):
            self.grid[0][x] |= NORTH
            self.grid[self.height - 1][x] |= SOUTH
        for y in range(self.height):
            self.grid[y][0] |= WEST
            self.grid[y][self.width - 1] |= EAST

    def _open_entry_exit(self) -> None:
        """Removes the outward-facing wall from the entry and exit cells.

        Delegates to :meth:`_outward_wall` to determine which wall faces
        outside the maze for each border cell.
        """
        ex, ey = self.entry
        self.grid[ey][ex] &= ~self._outward_wall(ex, ey)
        xx, xy = self.exit
        self.grid[xy][xx] &= ~self._outward_wall(xx, xy)

    def _outward_wall(self, x: int, y: int) -> int:
        """Returns the bitmask of the wall facing outside the maze.

        Assumes the cell is on the border. Checks edges in the order
        north → south → west, defaulting to east.

        Args:
            x: Column of the border cell.
            y: Row of the border cell.

        Returns:
            Bitmask (``NORTH``, ``SOUTH``, ``EAST``, or ``WEST``) for
            the outward-facing wall.
        """
        if y == 0:
            return NORTH
        if y == self.height - 1:
            return SOUTH
        if x == 0:
            return WEST
        return EAST

    def _bfs_solve(self) -> list[str]:
        """Computes the shortest solution path using breadth-first search.

        Traces backwards from the exit to the entry using a parent map,
        then reverses to produce the forward direction sequence.

        Returns:
            List of direction characters (``'N'``, ``'E'``, ``'S'``, ``'W'``)
            representing the shortest path from :attr:`entry` to :attr:`exit`.
            Returns an empty list if no path exists.
        """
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
