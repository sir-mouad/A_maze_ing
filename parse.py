from collections import deque

from config import CELL_SIZE


# Read maze file
maze_hex = []
ENTRY    = ()
EXIT     = ()
PATH     = ""

try:
    with open("maze.txt", "r") as f:
        content = f.read()

    parts    = content.strip().split("\n\n")
    maze_hex = [line.strip() for line in parts[0].splitlines()]
    meta     = parts[1].splitlines()
    ENTRY    = tuple(map(int, meta[0].strip("()").split(",")))
    EXIT     = tuple(map(int, meta[1].strip("()").split(",")))
    PATH     = meta[2].strip()

except FileNotFoundError as e:
    print(e)


def hex_to_bits(h):
    return [(int(h, 16) >> i) & 1 for i in range(4)]  # N E S W


def is_blocked_cell(x, y):
    if y < 0 or y >= len(maze_hex):
        return False
    if x < 0 or x >= len(maze_hex[y]):
        return False
    return hex_to_bits(maze_hex[y][x]) == [1, 1, 1, 1]


def can_move(from_x, from_y, to_x, to_y):
    if any(c < 0 for c in [from_x, from_y, to_x, to_y]):
        return False
    if from_y >= len(maze_hex) or to_y >= len(maze_hex):
        return False
    if from_x >= len(maze_hex[from_y]) or to_x >= len(maze_hex[to_y]):
        return False
    bits = hex_to_bits(maze_hex[from_y][from_x])
    if   to_y == from_y - 1 and to_x == from_x: return bits[0] == 0
    elif to_x == from_x + 1 and to_y == from_y: return bits[1] == 0
    elif to_y == from_y + 1 and to_x == from_x: return bits[2] == 0
    elif to_x == from_x - 1 and to_y == from_y: return bits[3] == 0
    return False


def validate_coordinates():
    rows   = len(maze_hex)
    cols   = max(len(line) for line in maze_hex)
    errors = []
    if ENTRY[0] < 0 or ENTRY[0] >= cols:
        errors.append(f"ENTRY X ({ENTRY[0]}) out of bounds (0-{cols-1})")
    if ENTRY[1] < 0 or ENTRY[1] >= rows:
        errors.append(f"ENTRY Y ({ENTRY[1]}) out of bounds (0-{rows-1})")
    if EXIT[0] < 0 or EXIT[0] >= cols:
        errors.append(f"EXIT X ({EXIT[0]}) out of bounds (0-{cols-1})")
    if EXIT[1] < 0 or EXIT[1] >= rows:
        errors.append(f"EXIT Y ({EXIT[1]}) out of bounds (0-{rows-1})")
    if errors:
        raise ValueError("Coordinate validation failed:\n" + "\n".join(errors))


def validate_path():
    x, y = ENTRY
    step = 1
    for direction in PATH:
        old_x, old_y = x, y
        if   direction == "N": y -= 1
        elif direction == "S": y += 1
        elif direction == "E": x += 1
        elif direction == "W": x -= 1
        if not can_move(old_x, old_y, x, y):
            raise ValueError(
                f"PATH ERROR at step {step} ('{direction}'):\n"
                f"  Cannot move ({old_x},{old_y})→({x},{y}) — wall blocking!"
            )
        step += 1
    if (x, y) != EXIT:
        raise ValueError(f"PATH ERROR: ends at ({x},{y}), EXIT is {EXIT}")


def parse_path(path_str, entry):
    coords = [entry]
    x, y   = entry
    for d in path_str:
        if   d == "N": y -= 1
        elif d == "S": y += 1
        elif d == "E": x += 1
        elif d == "W": x -= 1
        coords.append((x, y))
    return coords


def reload_maze():
    """
    Re-read maze.txt from disk and update all globals in-place.
    Call this after running the external maze generator.
    """
    global maze_hex, ENTRY, EXIT, PATH
    try:
        with open("maze.txt", "r") as f:
            content = f.read()
        parts    = content.strip().split("\n\n")
        maze_hex = [line.strip() for line in parts[0].splitlines()]
        meta     = parts[1].splitlines()
        ENTRY    = tuple(map(int, meta[0].strip("()").split(",")))
        EXIT     = tuple(map(int, meta[1].strip("()").split(",")))
        PATH     = meta[2].strip()
        print(f"[RELOAD] New maze: {max(len(l) for l in maze_hex)} cols x {len(maze_hex)} rows")
    except Exception as e:
        print(f"[RELOAD] Failed to reload maze.txt: {e}")


def compute_reveal_order():
    """
    BFS from ENTRY — maze cells are revealed as a ripple wave
    spreading outward from the entry point.
    Isolated / blocked cells are appended at the end.
    """
    visited = set()
    order   = []
    q       = deque([ENTRY])
    visited.add(ENTRY)

    while q:
        x, y = q.popleft()
        order.append((x, y))
        for nx, ny in [(x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)]:
            if (nx, ny) not in visited and can_move(x, y, nx, ny):
                visited.add((nx, ny))
                q.append((nx, ny))

    # append isolated / blocked cells not reached by BFS
    for row_y, line in enumerate(maze_hex):
        for row_x in range(len(line)):
            if (row_x, row_y) not in visited:
                order.append((row_x, row_y))

    return order