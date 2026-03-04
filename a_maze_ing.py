import sys
import random
from typing import List, Tuple, Optional
from collections import deque
sys.setrecursionlimit(100000)
import visual

def parse_config(config_str: str) -> dict:
    config = {}
    ALLOWED_KEYS = {
        "WIDTH",
        "HEIGHT",
        "ENTRY",
        "EXIT",
        "OUTPUT_FILE",
        "PERFECT",
        }
    for line_no, line in enumerate(config_str.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"Line {line_no}: invalid format, expected KEY=VALUE")

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key not in ALLOWED_KEYS:
            raise ValueError(f"Line {line_no}: unknown key '{key}'")
        if key in config:
            raise ValueError(f"Line {line_no}: duplicate key '{key}'")
        if not value:
            raise ValueError(f"Line {line_no}: value for '{key}' cannot be empty")
        config[key] = value
    missing = ALLOWED_KEYS - config.keys()
    if missing:
        raise ValueError(f"Missing required keys: {', '.join(missing)}")
    try:
        config["WIDTH"] = int(config["WIDTH"])
        config["HEIGHT"] = int(config["HEIGHT"])
    except ValueError:
        raise ValueError("WIDTH and HEIGHT must be integers")
    try:
        config["ENTRY"] = tuple(int(x) for x in config["ENTRY"].split(","))
        config["EXIT"] = tuple(int(x) for x in config["EXIT"].split(","))
        if len(config["ENTRY"]) != 2 or len(config["EXIT"]) != 2:
            raise ValueError
    except ValueError:
        raise ValueError("ENTRY and EXIT must be in format x,y with integers")
    if config["PERFECT"].lower() == "true":
        config["PERFECT"] = True
    elif config["PERFECT"].lower() == "false":
        config["PERFECT"] = False
    else:
        raise ValueError("PERFECT must be True or False")
    return config

class MazeGenerator:
    """
    Generate a maze using recursive backtracking (DFS).
    """

    DIRECTIONS = [
        (0, -1, 0, 2, "N"),  # North
        (1, 0, 1, 3, "E"),   # East
        (0, 1, 2, 0, "S"),   # South
        (-1, 0, 3, 1, "W"),  # West
    ]

    def __init__(
        self,
        width: int,
        height: int,
        entry: Tuple[int, int],
        exit: Tuple[int, int],
        seed: Optional[int] = None,
    ) -> None:
        self.width = width
        self.height = height
        self.entry = entry
        self.exit = exit
        self.seed = seed

        if seed is not None:
            random.seed(seed)

        self.grid: List[List[int]] = [
            [15 for _ in range(width)] for _ in range(height)
        ]

        self.visited: List[List[bool]] = [
            [False for _ in range(width)] for _ in range(height)
        ]

    def generate(self) -> None:
        """Generate maze using recursive DFS."""
        self._dfs(self.entry[0], self.entry[1])

    def _dfs(self, x: int, y: int) -> None:
        """Depth-first search recursive backtracker."""
        self.visited[y][x] = True

        directions = self.DIRECTIONS[:]
        random.shuffle(directions)

        for dx, dy, wall, opposite_wall, _ in directions:
            nx, ny = x + dx, y + dy

            if self._is_valid_cell(nx, ny) and not self.visited[ny][nx]:
                self._remove_wall(x, y, wall)
                self._remove_wall(nx, ny, opposite_wall)

                self._dfs(nx, ny)

    def _is_valid_cell(self, x: int, y: int) -> bool:
        """Check if cell is inside maze."""
        return 0 <= x < self.width and 0 <= y < self.height

    def _remove_wall(self, x: int, y: int, wall_bit: int) -> None:
        """Open a wall (set bit to 0)."""
        self.grid[y][x] &= ~(1 << wall_bit)

    def shortest_path(self) -> str:
        """
        Compute shortest path using BFS.
        Returns string of directions (N,E,S,W).
        """
        queue = deque()
        queue.append((self.entry[0], self.entry[1], ""))
        visited = set()
        visited.add(self.entry)
        while queue:
            x, y, path = queue.popleft()

            if (x, y) == self.exit:
                return path
            for dx, dy, wall_bit, _, letter in self.DIRECTIONS:
                nx, ny = x + dx, y + dy

                if not self._is_valid_cell(nx, ny):
                    continue
                if not (self.grid[y][x] & (1 << wall_bit)):
                    if (nx, ny) not in visited:
                        visited.add((nx, ny))
                        queue.append((nx, ny, path + letter))

        return path

    def write_to_file(self, filename: str) -> None:
        """Write maze to output file in hexadecimal format."""
        path = self.shortest_path()
        with open(filename, "w", encoding="utf-8") as f:
            for row in self.grid:
                hex_row = "".join(format(cell, "X") for cell in row)
                f.write(hex_row + "\n")
            f.write("\n")
            f.write(f"{self.entry[0]},{self.entry[1]}\n")
            f.write(f"{self.exit[0]},{self.exit[1]}\n")
            f.write(path + "\n")

def main() -> None:
    """Main program entry."""
    if len(sys.argv) != 2:
        print("Usage: python3 a_maze_ing.py config.txt")
        sys.exit(1)
    config_file = open(sys.argv[1], "r")
    try:
        config = parse_config(config_file.read())
        maze = MazeGenerator(
            width=config["WIDTH"],
            height=config["HEIGHT"],
            entry=config["ENTRY"],
            exit=config["EXIT"],
            seed=config.get("SEED"),
        )
        maze.generate()
        maze.write_to_file(config["OUTPUT_FILE"])
        print("Maze successfully generated!")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
    visual.main()