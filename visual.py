"""
main.py

Entry point for the maze visualizer.
Reads maze.txt, builds animation state, opens the MLX window, and runs
the event loop. Key 1 regenerates the maze, 2 toggles the path,
3 cycles wall colors, and 4 or Escape quits.
"""

from draw import load_background_image, clear_screen, draw_maze, \
    draw_path_animated, draw_control_panel, fill_rect
import sys
from collections import deque

from mlx import Mlx

import parse
from static import CELL_SIZE, WALL_THICKNESS, CONTROL_PANEL_HEIGHT, \
    COLOR_WALL, COLOR_ENTRY, COLOR_EXIT


def read_maze_file(filepath):
    """
    Read and parse a maze file from disk.
    Returns a tuple of (maze_hex, entry, exit, path).
    Raises an exception if the file is missing or malformed.
    """
    with open(filepath, "r") as f:
        content = f.read()
    parts = content.strip().split("\n\n")
    maze_hex = [line.strip() for line in parts[0].splitlines()]
    meta = parts[1].splitlines()
    entry = tuple(map(int, meta[0].strip("()").split(",")))
    exit = tuple(map(int, meta[1].strip("()").split(",")))
    path = meta[2].strip()
    return maze_hex, entry, exit, path


def compute_reveal_order(maze_hex, entry):
    """
    Compute the order in which maze cells should be revealed during animation.
    Uses BFS from the entry point so cells ripple outward through corridors.
    Wall passability is checked inline from maze_hex bits.
    Any isolated or blocked cells not reachable by BFS are appended at the end.
    Returns a list of (x, y) tuples in draw order.
    """
    rows = len(maze_hex)
    cols = max(len(line) for line in maze_hex)
    visited = set()
    order = []
    q = deque([entry])
    visited.add(entry)

    while q:
        x, y = q.popleft()
        order.append((x, y))
        bits = [(int(maze_hex[y][x], 16) >> i) & 1 for i in range(4)]
        for nx, ny, wall_bit in [(x, y-1, 0), (x+1, y, 1),
                                 (x, y+1, 2), (x-1, y, 3)]:
            if (nx, ny) in visited:
                continue
            if ny < 0 or ny >= rows or nx < 0 or nx >= cols:
                continue
            if bits[wall_bit] == 0:
                visited.add((nx, ny))
                q.append((nx, ny))

    for ry, line in enumerate(maze_hex):
        for rx in range(len(line)):
            if (rx, ry) not in visited:
                order.append((rx, ry))
    return order


def compute_row_order(maze_hex):
    """
    Compute the reveal order row by row, top to bottom,
    left to right within each row.
    Returns a list of (x, y) tuples so the maze sweeps in from the top.
    """
    rows = len(maze_hex)
    cols = max(len(line) for line in maze_hex)
    order = []
    for cy in range(rows):
        for cx in range(cols):
            if cx < len(maze_hex[cy]):
                order.append((cx, cy))
    return order


def regen():
    """
    Generate a new maze by calling the a_maze_ing generator with MAZE_CONFIG.
    Reads the resulting maze file and returns (maze_hex, entry, exit, path).
    Returns None if the generator fails for any reason.
    """
    MAZE_CONFIG = sys.argv[1] if len(sys.argv) > 1 else "config.txt"
    print(f"[REGEN] generating from {MAZE_CONFIG}")
    try:
        import a_maze_ing as gen
        with open(MAZE_CONFIG, "r") as f:
            config = gen.parse_config(f.read())
        maze = gen.MazeGenerator(
            width=config["WIDTH"],
            height=config["HEIGHT"],
            entry=config["ENTRY"],
            exit=config["EXIT"],
        )
        maze.generate()
        maze.write_to_file(config["OUTPUT_FILE"])
        maze_hex, entry, exit, path = read_maze_file(config["OUTPUT_FILE"])
        print(f"[REGEN] done — {len(maze_hex)} rows, {len(path)} steps")
        return maze_hex, entry, exit, path
    except Exception as e:
        print(f"[REGEN] failed: {e}")
        return None


def main():
    """
    Initialize the visualizer, open the MLX window, and start the event loop.
    Loads maze.txt on startup and handles all key events through MLX hooks.
    All mutable state is stored in the S dict which both hooks share via
    closure.
    """
    try:
        maze_hex, entry, exit, path = read_maze_file("maze.txt")
    except Exception as e:
        print(f"ERROR: {e}")
        return

    print(f"OK  entry={entry}  exit={exit}  path={len(path)} steps")

    cols = max(len(line) for line in maze_hex)
    rows = len(maze_hex)
    maze_w = cols * CELL_SIZE
    maze_h = rows * CELL_SIZE

    bg_pixels, bg_w, bg_h = load_background_image(maze_w, maze_h)

    S = {
        "maze_hex":       maze_hex,
        "entry":          entry,
        "exit":          exit,
        "path":           path,
        "order":          compute_reveal_order(maze_hex, entry),
        "bg_pixels":      bg_pixels,
        "bg_w":           bg_w,
        "bg_h":           bg_h,
        "maze_animating": True,
        "maze_progress":  0.0,
        "maze_speed":     5.0,
        "path_animating": False,
        "path_progress":  0.0,
        "path_speed":     1.5,
        "show_path":      True,
        "wall_color":     COLOR_WALL,
        "anim_mode":      0,
    }
    S["tc"] = len(S["order"])

    mlx = Mlx()
    mlx_ptr = mlx.mlx_init()

    total_w = maze_w
    total_h = maze_h + CONTROL_PANEL_HEIGHT

    win_ptr = mlx.mlx_new_window(mlx_ptr, total_w, total_h, "A-Maze-ing")
    img_ptr = mlx.mlx_new_image(mlx_ptr, total_w, total_h)

    img_data, bpp, sl, _ = mlx.mlx_get_data_addr(img_ptr)
    clear_screen(img_data, total_w, total_h, bpp, sl)
    mlx.mlx_put_image_to_window(mlx_ptr, win_ptr, img_ptr, 0, 0)

    hook_args = (mlx, mlx_ptr, win_ptr, img_ptr, total_w, total_h, maze_h)

    def on_loop(param):
        """
        Called every frame by MLX. Advances maze reveal or path animation
        and redraws the image. Returns 0 immediately if nothing needs updating.
        """
        mlx_i, mlx_p, win, img, w, h, mh = param

        if S["maze_animating"]:
            S["maze_progress"] = min(
                S["maze_progress"] + S["maze_speed"], S["tc"])
            if S["maze_progress"] >= S["tc"]:
                S["maze_animating"] = False
                if S["show_path"]:
                    S["path_animating"] = True
                    S["path_progress"] = 0.0
            draw_maze(mlx_i, mlx_p, img, w, h, mh, S["wall_color"],
                      S["order"], S["maze_hex"], S["entry"], S["exit"],
                      S["bg_pixels"], S["bg_w"], S["bg_h"],
                      int(S["maze_progress"]))

        elif S["path_animating"] and S["show_path"]:
            max_prog = len(parse.parse_path(S["path"], S["entry"])) - 1
            S["path_progress"] = min(
                S["path_progress"] + S["path_speed"], max_prog)
            if S["path_progress"] >= max_prog:
                S["path_animating"] = False
            draw_maze(mlx_i, mlx_p, img, w, h, mh, S["wall_color"],
                      S["order"], S["maze_hex"], S["entry"], S["exit"],
                      S["bg_pixels"], S["bg_w"], S["bg_h"])
            img_d, bpp2, sl2, _ = mlx_i.mlx_get_data_addr(img)
            draw_path_animated(img_d, bpp2, sl2, w, h, S["path_progress"],
                               S["path"], S["entry"])
            inner = CELL_SIZE - WALL_THICKNESS * 2
            ex = S["entry"][0] * CELL_SIZE + WALL_THICKNESS
            ey = S["entry"][1] * CELL_SIZE + WALL_THICKNESS
            ox = S["exit"][0] * CELL_SIZE + WALL_THICKNESS
            oy = S["exit"][1] * CELL_SIZE + WALL_THICKNESS
            fill_rect(img_d, ex, ey, inner, inner,
                      COLOR_ENTRY, bpp2, sl2, w, h)
            fill_rect(img_d, ox, oy, inner, inner,
                      COLOR_EXIT,  bpp2, sl2, w, h)

        else:
            return 0

        mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)
        draw_control_panel(mlx_i, mlx_p, win, mh, S["anim_mode"])
        return 0

    def on_key(key, param):
        """
        Handle key press events from MLX.
        1 regenerates the maze, 2 toggles path visibility,
        3 cycles wall color, 4 / Escape / q quits.
        All changes are written into S so on_loop picks them up immediately.
        """
        mlx_i, mlx_p, win, img, w, h, mh = param

        if key == ord("1"):
            result = regen()
            if result is None:
                return 0
            new_hex, new_entry, new_exit, new_path = result

            new_cols = max(len(line) for line in new_hex)
            new_rows = len(new_hex)
            new_bg_pixels, new_bg_w, new_bg_h = load_background_image(
                new_cols * CELL_SIZE, new_rows * CELL_SIZE
            )

            S["maze_hex"] = new_hex
            S["entry"] = new_entry
            S["exit"] = new_exit
            S["path"] = new_path
            if S["anim_mode"] == 0:
                S["order"] = compute_reveal_order(
                    new_hex, new_entry)
            else:
                compute_row_order(new_hex)
            S["tc"] = len(S["order"])
            S["bg_pixels"] = new_bg_pixels
            S["bg_w"] = new_bg_w
            S["bg_h"] = new_bg_h
            S["maze_animating"] = True
            S["maze_progress"] = 0.0
            S["path_animating"] = False
            S["path_progress"] = 0.0

            img_d, bpp2, sl2, _ = mlx_i.mlx_get_data_addr(img)
            clear_screen(img_d, w, h, bpp2, sl2)
            mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)

        elif key == ord("2"):
            S["show_path"] = not S["show_path"]
            if S["show_path"] and not S["maze_animating"]:
                S["path_animating"] = True
                S["path_progress"] = 0.0
            elif not S["show_path"]:
                S["path_animating"] = False
                draw_maze(mlx_i, mlx_p, img, w, h, mh, S["wall_color"],
                          S["order"], S["maze_hex"], S["entry"], S["exit"],
                          S["bg_pixels"], S["bg_w"], S["bg_h"])
                mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)
                draw_control_panel(mlx_i, mlx_p, win, mh, S["anim_mode"])

        elif key == ord("3"):
            colors = [0x00FF00, 0xFFFF00, 0xFF00FF, 0x00FFFF, 0xFFFFFF]
            idx = colors.index(
                S["wall_color"]) if S["wall_color"] in colors else 0
            S["wall_color"] = colors[(idx + 1) % len(colors)]
            draw_maze(mlx_i, mlx_p, img, w, h, mh, S["wall_color"],
                      S["order"], S["maze_hex"], S["entry"], S["exit"],
                      S["bg_pixels"], S["bg_w"], S["bg_h"])
            if S["show_path"] and not S["path_animating"]:
                img_d, bpp2, sl2, _ = mlx_i.mlx_get_data_addr(img)
                max_prog = len(parse.parse_path(S["path"], S["entry"])) - 1
                draw_path_animated(img_d, bpp2, sl2, w, h, max_prog,
                                   S["path"], S["entry"])
                inner = CELL_SIZE - WALL_THICKNESS * 2
                ex = S["entry"][0] * CELL_SIZE + WALL_THICKNESS
                ey = S["entry"][1] * CELL_SIZE + WALL_THICKNESS
                ox = S["exit"][0] * CELL_SIZE + WALL_THICKNESS
                oy = S["exit"][1] * CELL_SIZE + WALL_THICKNESS
                fill_rect(img_d, ex, ey, inner, inner, COLOR_ENTRY,
                          bpp2, sl2, w, h)
                fill_rect(img_d, ox, oy, inner, inner, COLOR_EXIT,
                          bpp2, sl2, w, h)
            mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)
            draw_control_panel(mlx_i, mlx_p, win, mh, S["anim_mode"])

        elif key == ord("4") or key == 65307 or key == ord("q"):
            mlx_i.mlx_loop_exit(mlx_p)

        elif key == ord("5"):
            S["anim_mode"] = 1 - S["anim_mode"]
            if S["anim_mode"] == 0:
                S["order"] = compute_reveal_order(S["maze_hex"], S["entry"])
            else:
                S["order"] = compute_row_order(S["maze_hex"])
            S["tc"] = len(S["order"])
            S["maze_animating"] = True
            S["maze_progress"] = 0.0
            S["path_animating"] = False
            S["path_progress"] = 0.0
            img_d, bpp2, sl2, _ = mlx_i.mlx_get_data_addr(img)
            clear_screen(img_d, w, h, bpp2, sl2)
            mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)
        return 0

    mlx.mlx_key_hook(win_ptr, on_key, hook_args)
    mlx.mlx_loop_hook(mlx_ptr, on_loop, hook_args)
    mlx.mlx_loop(mlx_ptr)

    mlx.mlx_destroy_image(mlx_ptr, img_ptr)
    mlx.mlx_destroy_window(mlx_ptr, win_ptr)


if __name__ == "__main__":
    main()
