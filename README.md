*This project has been created as part of the 42 curriculum by `<sreja>`,`<mhadir>`.*

# A-Maze-ing

> Generate, solve, and visualise perfect and imperfect mazes in your terminal.

---

## Description

**A-Maze-ing** is a Python maze generator that:

- Generates random mazes from a configuration file
- Supports **perfect mazes** (unique path) and **imperfect** (loops allowed)
- Embeds a visible **"42"** pattern of walled cells in the maze
- Outputs a **hexadecimal wall-encoding** file with the solution path
- Displays an **interactive ANSI-colour ASCII** rendering in the terminal
- Exposes a reusable **`mazegen` Python package** (pip-installable)

---

## Instructions

### Requirements

- Python 3.10 or later
- No external runtime dependencies (only `pytest`, `flake8`, `mypy` for dev)

### Install development tools

```bash
make install
```

### Run

```bash
python3 a_maze_ing.py config.txt
```

### Makefile targets

| Target       | Description                                |
|--------------|--------------------------------------------|
| `install`    | Install dev dependencies                   |
| `run`        | Run with default `config.txt`              |
| `debug`      | Run with Python debugger (pdb)             |
| `clean`      | Remove caches and build artefacts          |
| `lint`       | Run flake8 + mypy (standard flags)         |
| `lint-strict`| Run flake8 + mypy --strict                 |
| `build`      | Build the `mazegen` pip package            |

---

## Configuration File Format

The configuration file uses one `KEY=VALUE` pair per line.
Lines starting with `#` are comments.

| Key           | Type        | Description                          | Example            |
|---------------|-------------|--------------------------------------|--------------------|
| `WIDTH`       | int ≥ 2     | Number of columns                    | `WIDTH=20`         |
| `HEIGHT`      | int ≥ 2     | Number of rows                       | `HEIGHT=15`        |
| `ENTRY`       | `x,y`       | Entry cell coordinates               | `ENTRY=0,0`        |
| `EXIT`        | `x,y`       | Exit cell coordinates                | `EXIT=19,14`       |
| `OUTPUT_FILE` | string      | Output hex-format file path          | `OUTPUT_FILE=maze.txt` |
| `PERFECT`     | True/False  | Perfect maze (single path)?          | `PERFECT=True`     |
| `SEED`        | int ≥ 0     | *(optional)* RNG seed                | `SEED=42`          |
| `ALGORITHM`   | string      | *(optional)* `backtracker`           | `ALGORITHM=backtracker` |

### Output File Format

```
<hex-digit per cell, row by row>
...

<entry_x>,<entry_y>
<exit_x>,<exit_y>
<NSEW solution string>
```

Wall bitmask per cell:

| Bit | Direction |
|-----|-----------|
| 0   | North     |
| 1   | East      |
| 2   | South     |
| 3   | West      |

A set bit means the wall is **closed**.

---

## Maze Generation Algorithm

**Recursive Backtracker (Iterative DFS)**

The algorithm starts from the entry cell and explores neighbours in random order,
carving passages by removing shared walls. When it reaches a dead end, it
backtracks until an unvisited neighbour is found.

### Why this algorithm?

- **Simple to implement correctly** with no external dependencies
- **Generates long, winding corridors** — visually interesting mazes
- **Perfect maze guaranteed** — produces a spanning tree, ensuring exactly
  one path between any two cells
- **Easy to extend** for imperfect mode by randomly removing extra walls

For **imperfect mode**, after DFS completes, ~14% of internal walls are
randomly removed (with an open-area check to prevent 3×3 open blocks).

---

## Reusable `mazegen` Package

The maze generation logic is encapsulated in the `mazegen` package,
which can be installed independently via pip.

### Build

```bash
make build
# produces dist/mazegen-1.0.0-py3-none-any.whl
pip install dist/mazegen-1.0.0-py3-none-any.whl
```

### Usage

```python
from mazegen import MazeGenerator

# Basic usage
gen = MazeGenerator(width=20, height=15, seed=42, perfect=True)
gen.generate(entry=(0, 0), exit=(19, 14))

# Access the grid (list[list[int]])
grid = gen.grid

# Access the solution (list of 'N'/'E'/'S'/'W' chars)
solution = gen.solution
print("".join(solution))

# Check walls for a single cell
walls = gen.cell_walls(x=3, y=2)
# {'N': True, 'E': False, 'S': True, 'W': True}

# Cells forming the "42" pattern
forty_two = gen.forty_two_cells  # frozenset of (x, y)

# Save hex output file
gen.save("maze.txt")
```

### Custom parameters

```python
gen = MazeGenerator(
    width=30,
    height=20,
    seed=1234,     # omit for random
    perfect=False, # allow loops
)
gen.generate(entry=(0, 0), exit=(29, 19))
```

---

## Team & Project Management

| Member   | Role                                                     |
|----------|----------------------------------------------------------|
| `<login>`| Architecture, maze generation engine, renderer, testing  |

### Planning

1. Read spec → define module boundaries
2. Implement `mazegen` core (wall encoding, DFS, "42" embed, BFS solver)
3. Implement `config_parser` with full validation
4. Implement `renderer` with ANSI colour and interactive menu
5. Wire everything in `a_maze_ing.py`
6. Write tests (pytest, >90% coverage)
7. Package as `mazegen` pip wheel

### What worked well

- Separating the maze logic into a standalone package made testing very clean
- Iterative DFS avoided Python recursion limits on large mazes
- ANSI rendering works on macOS, Linux, and Windows (with ANSI enabled)

### What could be improved

- Add Prim's and Kruskal's algorithms as alternatives
- Add generation animation in the terminal
- GUI version using tkinter or pygame

### Tools used

- Python 3.12, pytest, flake8, mypy, setuptools

---

## Resources

- Jamis Buck — *Mazes for Programmers* (reference book)
- https://weblog.jamisbuck.org/2010/12/27/maze-generation-recursive-backtracker
- https://en.wikipedia.org/wiki/Maze_generation_algorithm
- Python `random`, `collections.deque`, `typing` standard library docs

### AI usage

Claude (Anthropic) was used to:
- Review the wall-encoding bitmask logic
- Suggest the iterative DFS approach to avoid Python stack limits
- Generate an initial test skeleton for `pytest`

All generated code was reviewed, tested, and understood before inclusion.
