"""
Maze visualizer entry point.

This module loads the maze file, initializes the animation state,
creates the MLX window, and runs the main event loop.

Controls:
    1: Regenerate the maze.
    2: Toggle path visibility.
    3: Cycle wall colors.
    4 or Escape: Quit the application.
"""
from draw import load_background_image, clear_screen, draw_maze, \
    draw_path_animated, draw_control_panel, fill_rect
from collections import deque
import sys
try:
    from mlx import Mlx
except ModuleNotFoundError:
    print("Error: make sure you install mlx 'from Mo3askar Rachid Taoussi'"
          "or from the correction sheet")
    sys.exit(1)

import parse
from static import CELL_SIZE, WALL_THICKNESS, CONTROL_PANEL_HEIGHT, \
    COLOR_WALL, COLOR_ENTRY, COLOR_EXIT, BG_IMAGES, BG_IMAGE_PATH
from a_maze_ing import main as generate_new
from config_parser import parse_config
from typing import TypedDict, List, Any, cast, Tuple


class MazeState(TypedDict):
    maze_hex: List[str]
    entry: Tuple[int, int]
    exit: Tuple[int, int]
    path: str
    order: List[Tuple[int, int]]
    bg_pixels: List[Tuple[int, int, int]] | None
    bg_w: int
    bg_h: int
    maze_animating: bool
    maze_progress: float
    maze_speed: float
    path_animating: bool
    path_progress: float
    path_speed: float
    show_path: bool
    wall_color: int
    anim_mode: int
    tc: int
    bg_index: int


config = parse_config("config.txt")


def read_maze_file(
        filepath: str
) -> tuple[list[str],
           tuple[int, int],
           tuple[int, int],
           str]:
    """
    Read and parse a maze file from disk.

    The file must contain the maze encoded as hexadecimal rows,
    followed by a blank line and metadata containing the entry,
    exit, and solution path.

    Args:
        filepath: Path to the maze file.

    Returns:
        tuple[list[str], tuple[int, int], tuple[int, int], str]:
            A tuple containing:
            - maze_hex: List of hex-encoded maze rows.
            - entry: Entry cell coordinates (x, y).
            - exit: Exit cell coordinates (x, y).
            - path: Encoded solution path string.

    Raises:
        Exception: If the file cannot be read or is malformed.
    """
    with open(filepath, "r") as f:
        content = f.read()
    parts = content.strip().split("\n\n")
    maze_hex = [line.strip() for line in parts[0].splitlines()]
    meta = parts[1].splitlines()
    entry = cast(Tuple[int, int], tuple(
        map(int, meta[0].strip("()").split(","))))
    exit = cast(Tuple[int, int], tuple(
        map(int, meta[1].strip("()").split(","))))
    path = meta[2].strip()
    return maze_hex, entry, exit, path


def compute_reveal_order(
        maze_hex: list[str],
        entry: tuple[int, int]
) -> list[tuple[int, int]]:
    """
    Compute the reveal order of maze cells using BFS.

    Cells are revealed outward from the entry point using a
    breadth-first search. Only passable directions are followed
    according to the wall bits encoded in each maze cell.
    Any unreachable cells are appended at the end.

    Args:
        maze_hex: Hexadecimal representation of the maze grid.
        entry: Entry cell coordinates (x, y).

    Returns:
        list[tuple[int, int]]: Ordered list of cell coordinates
        (x, y) representing the reveal sequence.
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


def compute_row_order(maze_hex: list[str]) -> list[tuple[int, int]]:
    """
    Compute the reveal order row by row.

    Cells are revealed from top to bottom and left to right
    within each row, creating a sweeping animation effect.

    Args:
        maze_hex: Hexadecimal representation of the maze grid.

    Returns:
        list[tuple[int, int]]: Ordered list of cell coordinates
        (x, y) representing the reveal sequence.
    """
    rows = len(maze_hex)
    cols = max(len(line) for line in maze_hex)
    order = []
    for cy in range(rows):
        for cx in range(cols):
            if cx < len(maze_hex[cy]):
                order.append((cx, cy))
    return order


def main() -> None:
    """
    Start the maze visualizer and run the MLX event loop.

    The function loads the maze file, initializes rendering
    state, creates the MLX window and image buffer, and
    registers event hooks for animation updates and keyboard
    interaction.

    The following controls are available:
        1: Regenerate the maze.
        2: Toggle path visibility.
        3: Cycle wall colors.
        4 / Escape / q: Quit the program.
        5: Switch animation mode.
        6: Change background image.
    """
    try:
        maze_hex, entry, exit, path = read_maze_file(config.output_file)
    except Exception as e:
        print(f"ERROR: {e}")
        return

    print(f"OK  entry={entry}  exit={exit}  path={len(path)} steps")

    cols = max(len(line) for line in maze_hex)
    rows = len(maze_hex)
    maze_w = cols * CELL_SIZE
    maze_h = rows * CELL_SIZE

    bg_pixels, bg_w, bg_h = load_background_image(
        maze_w, maze_h, BG_IMAGE_PATH)

    S: MazeState = {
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
        "tc":             0,
        "bg_index":       0
    }
    S["tc"] = len(S["order"])

    mlx = Mlx()
    mlx_ptr = mlx.mlx_init()

    total_w = maze_w
    total_h = maze_h + CONTROL_PANEL_HEIGHT

    if maze_w < 480:
        total_w = 479

    win_ptr = mlx.mlx_new_window(mlx_ptr, total_w, total_h, "A-Maze-ing")
    img_ptr = mlx.mlx_new_image(mlx_ptr, total_w, total_h)

    img_data, bpp, sl, _ = mlx.mlx_get_data_addr(img_ptr)
    clear_screen(img_data, total_w, total_h, bpp, sl)
    mlx.mlx_put_image_to_window(mlx_ptr, win_ptr, img_ptr, 0, 0)

    hook_args = (mlx, mlx_ptr, win_ptr, img_ptr, total_w, total_h, maze_h)

    def on_loop(param: Any) -> int:
        """
        Update animation state each frame.

        This function advances the maze reveal animation or the
        path animation and redraws the scene when necessary.

        Args:
            param: Tuple containing MLX objects and window state.

        Returns:
            int: Always returns 0 as required by the MLX loop hook.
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
        draw_control_panel(mlx_i, mlx_p, win, mh)
        return 0

    def on_key(key: int, param: Any) -> int:
        """
        Handle keyboard input events.

        Supported keys:
            1: Regenerate the maze.
            2: Toggle path visibility.
            3: Cycle wall color.
            4 / Escape / q: Quit the application.
            5: Switch animation mode.
            6: Cycle background images.

        Args:
            key: Key code received from MLX.
            param: Tuple containing MLX objects and window state.

        Returns:
            int: Always returns 0 as required by MLX.
        """
        mlx_i, mlx_p, win, img, w, h, mh = param

        if key == ord("1"):
            generate_new()
            result = read_maze_file(config.output_file)
            new_hex, new_entry, new_exit, new_path = result

            new_cols = max(len(line) for line in new_hex)
            new_rows = len(new_hex)
            new_bg_pixels, new_bg_w, new_bg_h = load_background_image(
                new_cols * CELL_SIZE, new_rows *
                CELL_SIZE, BG_IMAGES[S["bg_index"]]
            )

            S["maze_hex"] = new_hex
            S["entry"] = new_entry
            S["exit"] = new_exit
            S["path"] = new_path
            if S["anim_mode"] == 0:
                S["order"] = compute_reveal_order(
                    new_hex, new_entry)
            else:
                S["order"] = compute_row_order(new_hex)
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
                draw_control_panel(mlx_i, mlx_p, win, mh)

        elif key == ord("3"):
            colors = [0x662E08, 0x08662A, 0x705904, 0x1090C7, 0x067328]
            S["wall_color"] = colors[(colors.index(S["wall_color"]) + 1)
                                     % len(colors)]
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
            draw_control_panel(mlx_i, mlx_p, win, mh)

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

        elif key == ord("6"):
            print(f"Change the image:{BG_IMAGES[S['bg_index']]} ", end="")
            S["bg_index"] = (S["bg_index"] + 1) % len(BG_IMAGES)
            print(f"to image:{BG_IMAGES[S['bg_index']]}")
            S["bg_pixels"], S["bg_w"], S["bg_h"] = load_background_image(
                w, mh, BG_IMAGES[S["bg_index"]])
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
                fill_rect(img_d, ex, ey, inner, inner,
                          COLOR_ENTRY, bpp2, sl2, w, h)
                fill_rect(img_d, ox, oy, inner, inner,
                          COLOR_EXIT, bpp2, sl2, w, h)
            mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)
            draw_control_panel(mlx_i, mlx_p, win, mh)

        return 0

    def on_close(param: Any) -> None:
        """
        Exit the application when the window is closed.

        Args:
            param: Tuple containing MLX objects and window state.
        """
        mlx_i, mlx_p, *_ = param
        mlx_i.mlx_loop_exit(mlx_p)

    mlx.mlx_key_hook(win_ptr, on_key, hook_args)
    mlx.mlx_loop_hook(mlx_ptr, on_loop, hook_args)
    mlx.mlx_hook(win_ptr, 33, 0, on_close, hook_args)
    mlx.mlx_loop(mlx_ptr)

    mlx.mlx_destroy_image(mlx_ptr, img_ptr)
    mlx.mlx_destroy_window(mlx_ptr, win_ptr)


if __name__ == "__main__":
    main()
