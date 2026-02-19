import subprocess
import sys

from mlx import Mlx

from config import CELL_SIZE, CONTROL_PANEL_HEIGHT, COLOR_WALL
import parse as _parse
from parse  import (validate_coordinates, validate_path,
                    parse_path, compute_reveal_order, reload_maze)
from draw   import (load_background_image, clear_screen,
                    draw_maze, draw_path_animated, draw_control_panel)

# config file passed to the maze generator
# usage:  python3 visual.py config.txt
#         python3 visual.py             (defaults to config.txt)
MAZE_CONFIG = sys.argv[1] if len(sys.argv) > 1 else "config.txt"


#
# Animation state
#
class AnimationState:
    def __init__(self):
        self.maze_animating = True
        self.maze_progress  = 0.0   # float — cells revealed so far
        self.maze_speed     = 5.0   # cells per frame

        self.path_animating = False
        self.path_progress  = 0.0   # float — segments drawn (sub-1 = smooth)
        self.path_speed     = 2   # segments per frame


anim_state   = AnimationState()
show_path    = True
wall_color   = COLOR_WALL
reveal_order = []


def _regen_maze():
    """
    Run  python3 a_mazie_ing <config>  to produce a new maze.txt,
    then reload the data and recompute the BFS reveal order.
    Returns (reveal_order, total_cells) or (None, 0) on failure.
    """
    global reveal_order

    print(f"[REGEN] Running: python3 a_maze_ing.py {MAZE_CONFIG}")
    try:
        result = subprocess.run(
            ["python3", "a_maze_ing.py", MAZE_CONFIG],
            timeout=30,
        )
        if result.returncode != 0:
            print(f"[REGEN] Generator exited with code {result.returncode}")
            return None, 0
    except FileNotFoundError:
        print("[REGEN] 'a_mazie_ing' not found — is it in the same directory?")
        return None, 0
    except subprocess.TimeoutExpired:
        print("[REGEN] Generator timed out after 30 s")
        return None, 0

    # reload maze data from the new maze.txt
    reload_maze()

    try:
        validate_coordinates()
        validate_path()
    except ValueError as e:
        print(f"[REGEN] Validation error after regen: {e}")
        return None, 0

    reveal_order = compute_reveal_order()
    print(f"[REGEN] Done — {len(reveal_order)} cells, {len(_parse.PATH)} steps")
    return reveal_order, len(reveal_order)


def main():
    global reveal_order

    try:
        validate_coordinates()
    except ValueError as e:
        print(f"ERROR: {e}")
        print(f"Maze: {max(len(l) for l in _parse.maze_hex)} cols x {len(_parse.maze_hex)} rows")
        return

    try:
        validate_path()
    except ValueError as e:
        print(f"ERROR: {e}")
        return

    print("Validation successful!")
    print(f"Entry: {_parse.ENTRY}  Exit: {_parse.EXIT}  Path: {len(_parse.PATH)} steps")

    reveal_order = compute_reveal_order()
    total_cells  = len(reveal_order)

    mlx     = Mlx()
    mlx_ptr = mlx.mlx_init()

    rows        = len(_parse.maze_hex)
    cols        = max(len(line) for line in _parse.maze_hex)
    maze_width  = cols * CELL_SIZE
    maze_height = rows * CELL_SIZE
    total_w     = maze_width
    total_h     = maze_height + CONTROL_PANEL_HEIGHT

    load_background_image(maze_width, maze_height)

    win_ptr = mlx.mlx_new_window(mlx_ptr, total_w, total_h, "A-Maze-ing")
    img_ptr = mlx.mlx_new_image(mlx_ptr, total_w, total_h)

    global show_path, wall_color, anim_state

    img_data, bpp, sl, _ = mlx.mlx_get_data_addr(img_ptr)
    clear_screen(img_data, total_w, total_h, bpp, sl)
    mlx.mlx_put_image_to_window(mlx_ptr, win_ptr, img_ptr, 0, 0)

    # -----------------------------------------------------------------------
    # Loop hook
    # -----------------------------------------------------------------------
    def on_loop(param):
        global anim_state, show_path, wall_color, reveal_order
        mlx_i, mlx_p, win, img, w, h, mh, tc_ref = param
        tc           = tc_ref[0]   # mutable cell count (can change after regen)
        needs_redraw = False

        if anim_state.maze_animating:
            anim_state.maze_progress += anim_state.maze_speed
            if anim_state.maze_progress >= tc:
                anim_state.maze_progress  = tc
                anim_state.maze_animating = False
                if show_path:
                    anim_state.path_animating = True
                    anim_state.path_progress  = 0.0

            draw_maze(mlx_i, mlx_p, img, w, h, mh, wall_color,
                      reveal_order, int(anim_state.maze_progress))
            needs_redraw = True

        elif anim_state.path_animating and show_path:
            anim_state.path_progress += anim_state.path_speed
            max_seg = len(parse_path(_parse.PATH, _parse.ENTRY)) - 1

            if anim_state.path_progress >= max_seg:
                anim_state.path_progress  = max_seg
                anim_state.path_animating = False

            draw_maze(mlx_i, mlx_p, img, w, h, mh, wall_color, reveal_order)
            img_d, bpp2, sl2, _ = mlx_i.mlx_get_data_addr(img)
            draw_path_animated(img_d, bpp2, sl2, w, h, anim_state.path_progress)
            needs_redraw = True

        if needs_redraw:
            mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)
            draw_control_panel(mlx_i, mlx_p, win, mh)
        return 0

    # -----------------------------------------------------------------------
    # Key hook
    # -----------------------------------------------------------------------
    def on_key(key, param):
        global show_path, wall_color, anim_state, reveal_order
        mlx_i, mlx_p, win, img, w, h, mh, tc_ref = param

        if key == ord("1"):
            # --- generate a brand-new maze then restart animation ---
            new_order, new_tc = _regen_maze()
            if new_order is None:
                return 0            # generator failed — keep current maze

            tc_ref[0] = new_tc      # update shared cell count

            img_d, bpp2, sl2, _ = mlx_i.mlx_get_data_addr(img)
            clear_screen(img_d, w, h, bpp2, sl2)
            mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)

            anim_state.maze_animating = True
            anim_state.maze_progress  = 0.0
            anim_state.path_animating = False
            anim_state.path_progress  = 0.0

        elif key == ord("2"):
            show_path = not show_path
            if show_path and not anim_state.maze_animating:
                anim_state.path_animating = True
                anim_state.path_progress  = 0.0
            elif not show_path:
                anim_state.path_animating = False
                draw_maze(mlx_i, mlx_p, img, w, h, mh, wall_color, reveal_order)
                mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)
                draw_control_panel(mlx_i, mlx_p, win, mh)

        elif key == ord("3"):
            colors     = [0x00FF00, 0xFFFF00, 0xFF00FF, 0x00FFFF, 0xFFFFFF]
            idx        = colors.index(wall_color) if wall_color in colors else 0
            wall_color = colors[(idx + 1) % len(colors)]
            draw_maze(mlx_i, mlx_p, img, w, h, mh, wall_color, reveal_order)
            if show_path and not anim_state.path_animating:
                img_d, bpp2, sl2, _ = mlx_i.mlx_get_data_addr(img)
                max_seg = len(parse_path(_parse.PATH, _parse.ENTRY)) - 1
                draw_path_animated(img_d, bpp2, sl2, w, h, max_seg)
            mlx_i.mlx_put_image_to_window(mlx_p, win, img, 0, 0)
            draw_control_panel(mlx_i, mlx_p, win, mh)

        elif key == ord("4") or key == 65307 or key == ord("q"):
            mlx_i.mlx_loop_exit(mlx_p)
        return 0

    # use a list so on_key can mutate total_cells after regen
    tc_ref    = [total_cells]
    hook_args = (mlx, mlx_ptr, win_ptr, img_ptr,
                 total_w, total_h, maze_height, tc_ref)

    mlx.mlx_key_hook(win_ptr, on_key, hook_args)
    mlx.mlx_loop_hook(mlx_ptr, on_loop, hook_args)
    mlx.mlx_loop(mlx_ptr)

    mlx.mlx_destroy_image(mlx_ptr, img_ptr)
    mlx.mlx_destroy_window(mlx_ptr, win_ptr)


if __name__ == "__main__":
    main()