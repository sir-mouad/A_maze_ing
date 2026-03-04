"""
draw.py

All rendering functions for the maze visualizer.
Handles background loading and drawing, pixel primitives, maze cell rendering,
animated path drawing, and the control panel label.
All functions are intended for use by main.py.
"""

from PIL import Image
import os
import parse
from static import (
    CELL_SIZE, WALL_THICKNESS,
    BG_STYLE, BG_IMAGE_PATH,
    COLOR_BACKGROUND, COLOR_BLOCK_42, COLOR_ENTRY, COLOR_EXIT,
    COLOR_PANEL_BG, COLOR_TEXT, COLOR_PATH
)


def load_background_image(maze_w, maze_h):
    """
    Open the background image from BG_IMAGE_PATH, crop its top-left region
    to exactly maze_w x maze_h pixels, and return the pixel data as a flat list
    of (R, G, B) tuples along with the cropped dimensions.
    Returns (None, 0, 0) if the style is not 'image', the file is missing,
    or the image is smaller than the maze area.
    """

    if not os.path.isfile(BG_IMAGE_PATH):
        print(f"[BG] not found: {BG_IMAGE_PATH}")
        return None, 0, 0

    try:
        img = Image.open(BG_IMAGE_PATH).convert("RGB")
        iw, ih = img.size

        if iw < maze_w or ih < maze_h:
            print("[BG] image too small — no background")
            return None, 0, 0

        img = img.crop((0, 0, maze_w, maze_h))
        pixels = list(img.getdata())
        return pixels, maze_w, maze_h

    except Exception as e:
        print(f"[BG] failed to load: {e}")
        return None, 0, 0


def put_pixel(img_data, x, y, color, bpp, sl):
    """
    Write a single pixel at (x, y) using a 0xRRGGBB color value.
    Writes directly into the MLX image buffer in BGRA byte order.
    """
    off = y * sl + x * 4
    img_data[off] = color & 0xFF
    img_data[off + 1] = (color >> 8) & 0xFF
    img_data[off + 2] = (color >> 16) & 0xFF
    img_data[off + 3] = 0xFF


def fill_rect(img_data, x, y, w, h, color, bpp, sl, iw, ih):
    """
    Fill a rectangle of size w x h starting at (x, y) with the given color.
    Automatically clamps to the image bounds so no out-of-range writes occur.
    """
    for dy in range(max(0, -y), min(h, ih - y)):
        for dx in range(max(0, -x), min(w, iw - x)):
            put_pixel(img_data, x + dx, y + dy, color, bpp, sl)


def draw_background(img_data, w, h, bpp, sl, bg_pixels, bg_w, bg_h):
    """
    Paint the background of the maze area according to BG_STYLE in config.
    The bg_pixels, bg_w, and bg_h parameters come directly from load_background
    _image and are passed in explicitly so no module-level state is needed.
    Supports image crop, gradient, starfield, grid, and solid color modes.
    """
    if BG_STYLE == "image" and bg_pixels:
        for y in range(h):
            for x in range(w):
                r, g, b = bg_pixels[min(y, bg_h - 1) * bg_w + min(x, bg_w - 1)]
                put_pixel(img_data, x, y, (r << 16) | (g << 8) | b, bpp, sl)

    else:
        for y in range(h):
            for x in range(w):
                put_pixel(img_data, x, y, COLOR_BACKGROUND, bpp, sl)


def clear_screen(img_data, w, h, bpp, sl):
    """
    Fill the entire image buffer with black (0x000000).
    Used before the first draw and after a regen to wipe the old maze.
    """
    for y in range(h):
        for x in range(w):
            put_pixel(img_data, x, y, 0x000000, bpp, sl)


def draw_cell(img_data, x, y, maze_hex, wall_color, bpp, sl, iw, ih):
    """
    Draw a single maze cell at grid position (x, y).
    Reads the wall bits from maze_hex and draws each present wall as a
    filled rectangle.
    If all four walls are set the cell is drawn as a solid block using
    COLOR_BLOCK_42.
    """
    v = int(maze_hex[y][x], 16)
    bits = [(v >> i) & 1 for i in range(4)]
    cx, cy = x * CELL_SIZE, y * CELL_SIZE
    if bits == [1, 1, 1, 1]:
        fill_rect(img_data, cx, cy, CELL_SIZE, CELL_SIZE,
                  COLOR_BLOCK_42, bpp, sl, iw, ih)
    if bits[0]:
        fill_rect(img_data, cx, cy, CELL_SIZE,
                  WALL_THICKNESS, wall_color, bpp, sl, iw, ih)
    if bits[1]:
        fill_rect(img_data, cx+CELL_SIZE-WALL_THICKNESS, cy,
                  WALL_THICKNESS, CELL_SIZE, wall_color, bpp, sl, iw, ih)
    if bits[2]:
        fill_rect(img_data, cx, cy+CELL_SIZE-WALL_THICKNESS,
                  CELL_SIZE, WALL_THICKNESS, wall_color, bpp, sl, iw, ih)
    if bits[3]:
        fill_rect(img_data, cx, cy, WALL_THICKNESS,
                  CELL_SIZE, wall_color, bpp, sl, iw, ih)


def draw_maze(mlx, mlx_ptr, img_ptr, w, h, maze_h, wall_color,
              reveal_order, maze_hex, entry, exit,
              bg_pixels, bg_w, bg_h,
              max_cells=None):
    """
    Draw the full maze into the MLX image buffer.
    Renders the background, control panel area separator, all cells up to
    max_cells from reveal_order, and the entry and exit squares.
    Entry and exit are drawn last so the path never covers them.
    If max_cells is None all cells are drawn.
    """
    img_data, bpp, sl, _ = mlx.mlx_get_data_addr(img_ptr)

    draw_background(img_data, w, maze_h, bpp, sl, bg_pixels, bg_w, bg_h)

    for y in range(maze_h, h):
        for x in range(w):
            put_pixel(img_data, x, y, COLOR_PANEL_BG, bpp, sl)
    for x in range(w):
        put_pixel(img_data, x, maze_h, COLOR_TEXT, bpp, sl)

    limit = max_cells if max_cells is not None else len(reveal_order)
    for i in range(min(limit, len(reveal_order))):
        rx, ry = reveal_order[i]
        if 0 <= ry < len(maze_hex) and 0 <= rx < len(maze_hex[ry]):
            draw_cell(img_data, rx, ry, maze_hex, wall_color, bpp, sl, w, h)

    pad = WALL_THICKNESS
    inner = CELL_SIZE - pad * 2
    ex, ey = entry[0] * CELL_SIZE + pad, entry[1] * CELL_SIZE + pad
    ox, oy = exit[0] * CELL_SIZE + pad, exit[1] * CELL_SIZE + pad
    fill_rect(img_data, ex, ey, inner, inner, COLOR_ENTRY, bpp, sl, w, h)
    fill_rect(img_data, ox, oy, inner, inner, COLOR_EXIT,  bpp, sl, w, h)


def draw_path_animated(img_data, bpp, sl, w, h, progress, path, entry):
    """
    Draw the solution path step by step, filling each corridor cell fully.
    Each visited cell is painted as a filled rectangle whose inner size matches
    the corridor width (CELL_SIZE minus wall thickness on each side).
    The connector strip between adjacent cells is also filled so the path
    looks continuous with no gaps at cell borders.
    Progress is a float where the integer part is the number of fully
    painted cells.
    """
    path_coords = parse.parse_path(path, entry)
    total_cells = len(path_coords)
    if total_cells <= 1:
        return

    full_cells = min(int(progress), total_cells - 1)
    inner = CELL_SIZE - WALL_THICKNESS * 2
    pad = WALL_THICKNESS

    for i in range(full_cells + 1):
        if i >= total_cells:
            break
        x, y = path_coords[i]
        cx = x * CELL_SIZE + pad
        cy = y * CELL_SIZE + pad
        fill_rect(img_data, cx, cy, inner, inner, COLOR_PATH, bpp, sl, w, h)

        if i + 1 < total_cells:
            nx, ny = path_coords[i + 1]
            if nx == x + 1:
                fill_rect(img_data, cx + inner, cy, pad * 2,
                          inner, COLOR_PATH, bpp, sl, w, h)
            elif nx == x - 1:
                fill_rect(img_data, cx - pad * 2, cy, pad *
                          2, inner, COLOR_PATH, bpp, sl, w, h)
            elif ny == y + 1:
                fill_rect(img_data, cx, cy + inner, inner,
                          pad * 2, COLOR_PATH, bpp, sl, w, h)
            elif ny == y - 1:
                fill_rect(img_data, cx, cy - pad * 2, inner,
                          pad * 2, COLOR_PATH, bpp, sl, w, h)


def draw_control_panel(mlx, mlx_ptr, win_ptr, maze_h, anim_mode=0):
    """
    Render the keyboard shortcut hint text in
    the control panel area below the maze.
    """
    mlx.mlx_string_put(mlx_ptr, win_ptr, 10, maze_h + 15, COLOR_TEXT,
                       "1:Regen, 2:Path, 3:Color, 4:Quit, 5:Anim")
