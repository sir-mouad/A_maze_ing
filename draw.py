import os
import random
from PIL import Image

from config import (
    CELL_SIZE, WALL_THICKNESS,
    BG_STYLE, BG_IMAGE_PATH,
    COLOR_BACKGROUND, COLOR_BLOCK_42, COLOR_ENTRY, COLOR_EXIT,
    COLOR_PANEL_BG, COLOR_TEXT, COLOR_PATH,
    GRAD_TOP, GRAD_BOTTOM,
    GRID_BG_COLOR, GRID_LINE_COLOR,
    STAR_DENSITY, STAR_SEED,
)
from parse import maze_hex, ENTRY, EXIT, PATH, hex_to_bits, is_blocked_cell, parse_path

#
# Background image cache
#
_bg_pixels = None
_bg_img_w  = 0
_bg_img_h  = 0


def load_background_image(maze_w, maze_h):
    global _bg_pixels, _bg_img_w, _bg_img_h

    if BG_STYLE != "image":
        return

    if not os.path.isfile(BG_IMAGE_PATH):
        print(f"[BG] '{BG_IMAGE_PATH}' not found — falling back to solid colour.")
        return

    try:
        img        = Image.open(BG_IMAGE_PATH).convert("RGB")
        img        = img.resize((maze_w, maze_h), Image.LANCZOS)
        _bg_img_w  = maze_w
        _bg_img_h  = maze_h
        _bg_pixels = list(img.getdata())
        print(f"[BG] Loaded '{BG_IMAGE_PATH}' → scaled to {maze_w}x{maze_h}")
    except Exception as e:
        print(f"[BG] Failed to load image: {e}")


# ---------------------------------------------------------------------------
# Low-level pixel helpers
# ---------------------------------------------------------------------------

def put_pixel(img_data, x, y, color, bpp, size_line):
    offset = y * size_line + x * 4
    img_data[offset]     = color & 0xFF
    img_data[offset + 1] = (color >> 8)  & 0xFF
    img_data[offset + 2] = (color >> 16) & 0xFF
    img_data[offset + 3] = 0xFF


def fill_rect(img_data, x, y, w, h, color, bpp, sl, iw, ih):
    for dy in range(max(0, -y), min(h, ih - y)):
        for dx in range(max(0, -x), min(w, iw - x)):
            put_pixel(img_data, x + dx, y + dy, color, bpp, sl)


def fill_circle(img_data, cx, cy, r, color, bpp, sl, iw, ih):
    for y in range(cy - r, cy + r + 1):
        for x in range(cx - r, cx + r + 1):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r ** 2:
                if 0 <= x < iw and 0 <= y < ih:
                    put_pixel(img_data, x, y, color, bpp, sl)


def draw_line(img_data, x1, y1, x2, y2, thick, color, bpp, sl, iw, ih):
    dx, dy = abs(x2 - x1), abs(y2 - y1)
    sx = 1 if x1 < x2 else -1
    sy = 1 if y1 < y2 else -1
    err = dx - dy
    while True:
        for ty in range(-thick // 2, thick // 2 + 1):
            for tx in range(-thick // 2, thick // 2 + 1):
                px, py = x1 + tx, y1 + ty
                if 0 <= px < iw and 0 <= py < ih:
                    put_pixel(img_data, px, py, color, bpp, sl)
        if x1 == x2 and y1 == y2:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x1  += sx
        if e2 < dx:
            err += dx
            y1  += sy


# ---------------------------------------------------------------------------
# Background renderer
# ---------------------------------------------------------------------------

def draw_background(img_data, width, height, bpp, size_line):
    if BG_STYLE == "image" and _bg_pixels:
        for y in range(height):
            for x in range(width):
                px = min(x, _bg_img_w - 1)
                py = min(y, _bg_img_h - 1)
                r, g, b = _bg_pixels[py * _bg_img_w + px]
                put_pixel(img_data, x, y, (r << 16) | (g << 8) | b, bpp, size_line)

    elif BG_STYLE == "gradient":
        tr, tg, tb  = GRAD_TOP
        br, bg_, bb = GRAD_BOTTOM
        for y in range(height):
            t = y / max(height - 1, 1)
            color = (
                int(tr + (br - tr) * t) << 16
                | int(tg + (bg_ - tg) * t) << 8
                | int(tb + (bb - tb) * t)
            )
            for x in range(width):
                put_pixel(img_data, x, y, color, bpp, size_line)

    elif BG_STYLE == "starfield":
        for y in range(height):
            for x in range(width):
                put_pixel(img_data, x, y, COLOR_BACKGROUND, bpp, size_line)
        rng = random.Random(STAR_SEED)
        for _ in range((width * height) // STAR_DENSITY):
            sx   = rng.randint(0, width - 1)
            sy   = rng.randint(0, height - 1)
            lum  = rng.randint(120, 255)
            tint = rng.choice(["white", "blue", "yellow"])
            if   tint == "blue":   c = (lum // 2 << 16) | (lum // 2 << 8) | lum
            elif tint == "yellow": c = (lum << 16) | (lum << 8) | (lum // 3)
            else:                  c = (lum << 16) | (lum << 8) | lum
            put_pixel(img_data, sx, sy, c, bpp, size_line)
            if rng.random() < 0.12:
                for dy in range(2):
                    for dx in range(2):
                        nx, ny = sx + dx, sy + dy
                        if 0 <= nx < width and 0 <= ny < height:
                            put_pixel(img_data, nx, ny, c, bpp, size_line)

    elif BG_STYLE == "grid":
        for y in range(height):
            for x in range(width):
                on_grid = (x % CELL_SIZE == 0) or (y % CELL_SIZE == 0)
                put_pixel(img_data, x, y, GRID_LINE_COLOR if on_grid else GRID_BG_COLOR, bpp, size_line)

    else:
        for y in range(height):
            for x in range(width):
                put_pixel(img_data, x, y, COLOR_BACKGROUND, bpp, size_line)


def clear_screen(img_data, width, height, bpp, size_line):
    for y in range(height):
        for x in range(width):
            put_pixel(img_data, x, y, 0x000000, bpp, size_line)


# ---------------------------------------------------------------------------
# Maze drawing  (BFS reveal order)
# ---------------------------------------------------------------------------

def _draw_cell(img_data, x, y, current_wall_color, bpp, sl, iw, ih):
    bits = hex_to_bits(maze_hex[y][x])
    cx, cy = x * CELL_SIZE, y * CELL_SIZE

    if bits == [1, 1, 1, 1]:
        fill_rect(img_data, cx, cy, CELL_SIZE, CELL_SIZE,
                  COLOR_BLOCK_42, bpp, sl, iw, ih)

    if bits[0]:  # North
        fill_rect(img_data, cx, cy, CELL_SIZE, WALL_THICKNESS,
                  current_wall_color, bpp, sl, iw, ih)
    if bits[1]:  # East
        fill_rect(img_data, cx + CELL_SIZE - WALL_THICKNESS, cy,
                  WALL_THICKNESS, CELL_SIZE, current_wall_color, bpp, sl, iw, ih)
    if bits[2]:  # South
        fill_rect(img_data, cx, cy + CELL_SIZE - WALL_THICKNESS,
                  CELL_SIZE, WALL_THICKNESS, current_wall_color, bpp, sl, iw, ih)
    if bits[3]:  # West
        fill_rect(img_data, cx, cy, WALL_THICKNESS, CELL_SIZE,
                  current_wall_color, bpp, sl, iw, ih)


def draw_maze(mlx, mlx_ptr, img_ptr, width, height, maze_height,
              current_wall_color, reveal_order=None, max_cells=None):
    """
    Draw the maze.
    - reveal_order : pre-computed BFS list of (x,y) tuples (from parse.compute_reveal_order)
    - max_cells    : how many cells from reveal_order to draw (for animation)
    If reveal_order is None, falls back to row-scan order.
    """
    img_data, bpp, sl, _ = mlx.mlx_get_data_addr(img_ptr)

    draw_background(img_data, width, maze_height, bpp, sl)

    # control panel background + separator
    for y in range(maze_height, height):
        for x in range(width):
            put_pixel(img_data, x, y, COLOR_PANEL_BG, bpp, sl)
    for x in range(width):
        put_pixel(img_data, x, maze_height, COLOR_TEXT, bpp, sl)

    # draw cells
    if reveal_order is not None:
        limit = max_cells if max_cells is not None else len(reveal_order)
        for i in range(min(limit, len(reveal_order))):
            x, y = reveal_order[i]
            if 0 <= y < len(maze_hex) and 0 <= x < len(maze_hex[y]):
                _draw_cell(img_data, x, y, current_wall_color, bpp, sl, width, height)
    else:
        count = 0
        for y, line in enumerate(maze_hex):
            for x in range(len(line)):
                if max_cells is not None and count >= max_cells:
                    break
                _draw_cell(img_data, x, y, current_wall_color, bpp, sl, width, height)
                count += 1
            if max_cells is not None and count >= max_cells:
                break

    # entry / exit markers
    ex = ENTRY[0] * CELL_SIZE + CELL_SIZE // 2
    ey = ENTRY[1] * CELL_SIZE + CELL_SIZE // 2
    fill_circle(img_data, ex, ey, CELL_SIZE // 3, COLOR_ENTRY, bpp, sl, width, height)

    ox = EXIT[0] * CELL_SIZE + CELL_SIZE // 2
    oy = EXIT[1] * CELL_SIZE + CELL_SIZE // 2
    fill_circle(img_data, ox, oy, CELL_SIZE // 3, COLOR_EXIT, bpp, sl, width, height)


# ---------------------------------------------------------------------------
# Animated path drawing  (glow + moving head)
# ---------------------------------------------------------------------------

def draw_path_animated(img_data, bpp, sl, width, height, progress):
    path_coords = parse_path(PATH, ENTRY)
    total_segs  = len(path_coords) - 1
    if total_segs <= 0:
        return

    progress  = min(progress, total_segs)
    full_segs = int(progress)
    frac      = progress - full_segs

    for i in range(full_segs + 1):
        if i >= total_segs:
            break
        x1, y1 = path_coords[i]
        x2, y2 = path_coords[i + 1]
        if is_blocked_cell(x1, y1) or is_blocked_cell(x2, y2):
            continue

        px1 = x1 * CELL_SIZE + CELL_SIZE // 2
        py1 = y1 * CELL_SIZE + CELL_SIZE // 2
        px2 = x2 * CELL_SIZE + CELL_SIZE // 2
        py2 = y2 * CELL_SIZE + CELL_SIZE // 2

        if i < full_segs:
            draw_line(img_data, px1, py1, px2, py2, 2, COLOR_PATH, bpp, sl, width, height)
        else:
            tip_px = int(px1 + (px2 - px1) * frac)
            tip_py = int(py1 + (py2 - py1) * frac)
            draw_line(img_data, px1, py1, tip_px, tip_py, 2, COLOR_PATH, bpp, sl, width, height)


def draw_control_panel(mlx, mlx_ptr, win_ptr, maze_height):
    mlx.mlx_string_put(mlx_ptr, win_ptr, 10, maze_height + 15, COLOR_TEXT,
                       "1: Regen,  2: Path,  3: Color,  4: Quit")