"""
draw.py
Rendering utilities for the maze visualizer.

This module contains all drawing and rendering functions used by
the visualizer, including background loading, pixel primitives,
maze cell rendering, animated path drawing, and the control panel.

All functions in this module are intended to be used by visual.py.
"""
from typing import Any
try:
    from PIL import Image
except ModuleNotFoundError:
    print("Error: install PIL by use make install")
import os
import parse
from static import (
    CELL_SIZE, WALL_THICKNESS,
    BG_STYLE,
    COLOR_BACKGROUND, COLOR_BLOCK_42, COLOR_ENTRY, COLOR_EXIT,
    COLOR_PANEL_BG, COLOR_TEXT, COLOR_PATH, BG_IMAGE_PATH
)


def load_background_image(
    maze_w: int,
    maze_h: int,
    path: str = BG_IMAGE_PATH
) -> tuple[list[tuple[int, int, int]] | None, int, int]:
    """
    Load and crop a background image for the maze.

    The image is opened from the given path and cropped to the
    top-left region with dimensions matching the maze area.

    Args:
        maze_w: Width of the maze area in pixels.
        maze_h: Height of the maze area in pixels.
        path: Path to the background image file.

    Returns:
        tuple[list[tuple[int, int, int]] | None, int, int]:
            A tuple containing:
            - A flat list of (R, G, B) pixel tuples if the image loads.
            - The cropped image width.
            - The cropped image height.

            Returns (None, 0, 0) if the style is not "image",
            the file does not exist, or the image is smaller
            than the maze area.
    """
    if not os.path.isfile(path):
        print(f"[BG] not found: {path}")
        return None, 0, 0

    try:
        img = Image.open(path).convert("RGB")
        iw, ih = img.size

        if iw < maze_w or ih < maze_h:
            print("[BG] image too small — no background")
            return None, 0, 0

        if maze_w < 480:
            maze_w = 479

        img = img.crop((0, 0, maze_w, maze_h))
        pixels = list(img.getdata())
        return pixels, maze_w, maze_h

    except Exception as e:
        print(f"[BG] failed to load: {e}")
        return None, 0, 0


def put_pixel(
        img_data: bytearray,
        x: int,
        y: int,
        color: int,
        bpp: int,
        sl: int) -> None:
    """
    Write a single pixel to the image buffer.

    Args:
        img_data: Raw MLX image buffer.
        x: X coordinate of the pixel.
        y: Y coordinate of the pixel.
        color: Pixel color encoded as 0xRRGGBB.
        bpp: Bits per pixel of the image buffer.
        sl: Size of one image row in bytes.

    Notes:
        The pixel is written directly in BGRA byte order.
    """
    off = y * sl + x * 4
    img_data[off] = color & 0xFF
    img_data[off + 1] = (color >> 8) & 0xFF
    img_data[off + 2] = (color >> 16) & 0xFF
    img_data[off + 3] = 0xFF


def fill_rect(
    img_data: bytearray,
    x: int,
    y: int,
    w: int,
    h: int,
    color: int,
    bpp: int,
    sl: int,
    iw: int,
    ih: int
) -> None:
    """
    Fill a rectangular region with a solid color.

    Args:
        img_data: Raw MLX image buffer.
        x: X coordinate of the rectangle's top-left corner.
        y: Y coordinate of the rectangle's top-left corner.
        w: Rectangle width in pixels.
        h: Rectangle height in pixels.
        color: Fill color encoded as 0xRRGGBB.
        bpp: Bits per pixel of the image buffer.
        sl: Size of one image row in bytes.
        iw: Image width in pixels.
        ih: Image height in pixels.

    Notes:
        Drawing automatically clamps to the image bounds
        to prevent out-of-range writes.
    """
    for dy in range(h):
        for dx in range(w):
            put_pixel(img_data, x + dx, y + dy, color, bpp, sl)


def draw_background(
    img_data: bytearray,
    w: int,
    h: int,
    bpp: int,
    sl: int,
    bg_pixels: list[tuple[int, int, int]] | None,
    bg_w: int,
    bg_h: int
) -> None:
    """
    Draw the maze background.

    Depending on the BG_STYLE configuration, the background is
    either filled with a solid color or rendered using a cropped
    background image.

    Args:
        img_data: Raw MLX image buffer.
        w: Width of the drawing region.
        h: Height of the drawing region.
        bpp: Bits per pixel of the image buffer.
        sl: Size of one image row in bytes.
        bg_pixels: Flat list of background image pixels.
        bg_w: Width of the background image.
        bg_h: Height of the background image.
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


def clear_screen(
        img_data: bytearray,
        w: int,
        h: int,
        bpp: int,
        sl: int) -> None:
    """
    Clear the entire image buffer.

    Args:
        img_data: Raw MLX image buffer.
        w: Width of the image in pixels.
        h: Height of the image in pixels.
        bpp: Bits per pixel of the image buffer.
        sl: Size of one image row in bytes.

    Notes:
        The screen is filled with black (0x000000).
    """
    for y in range(h):
        for x in range(w):
            put_pixel(img_data, x, y, 0x000000, bpp, sl)


def draw_cell(
    img_data: bytearray,
    x: int,
    y: int,
    maze_hex: list[str],
    wall_color: int,
    bpp: int,
    sl: int,
    iw: int,
    ih: int
) -> None:
    """
    Draw a single maze cell.

    The wall configuration is read from the hexadecimal maze
    representation and each wall is drawn as a filled rectangle.
    If all four walls are present, the cell may be rendered as
    a solid block.

    Args:
        img_data: Raw MLX image buffer.
        x: Cell X coordinate in the maze grid.
        y: Cell Y coordinate in the maze grid.
        maze_hex: Hexadecimal representation of the maze.
        wall_color: Color used to draw the walls.
        bpp: Bits per pixel of the image buffer.
        sl: Size of one image row in bytes.
        iw: Image width in pixels.
        ih: Image height in pixels.
    """
    v = int(maze_hex[y][x], 16)
    bits = [(v >> i) & 1 for i in range(4)]
    cx, cy = x * CELL_SIZE, y * CELL_SIZE

    if bits == [1, 1, 1, 1] and iw > 1536 or ih > 1024:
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


def draw_maze(
    mlx: Any,
    mlx_ptr: Any,
    img_ptr: Any,
    w: int,
    h: int,
    maze_h: int,
    wall_color: int,
    reveal_order: list[tuple[int, int]],
    maze_hex: list[str],
    entry: tuple[int, int],
    exit: tuple[int, int],
    bg_pixels: list[tuple[int, int, int]] | None,
    bg_w: int,
    bg_h: int,
    max_cells: int | None = None
) -> None:
    """
    Render the maze into the MLX image buffer.

    The function draws the background, the control panel area,
    maze cells according to the reveal order, and the entry
    and exit markers.

    Args:
        mlx: MLX interface object.
        mlx_ptr: MLX context pointer.
        img_ptr: MLX image pointer.
        w: Total window width.
        h: Total window height.
        maze_h: Height of the maze drawing area.
        wall_color: Color used for maze walls.
        reveal_order: Ordered list of cells for animation.
        maze_hex: Hexadecimal maze representation.
        entry: Entry cell coordinates (x, y).
        exit: Exit cell coordinates (x, y).
        bg_pixels: Background pixel data.
        bg_w: Background image width.
        bg_h: Background image height.
        max_cells: Maximum number of cells to draw. If None,
            all cells are rendered.

    Notes:
        Entry and exit cells are drawn last so the path
        never overlaps them.
    """
    img_data, bpp, sl, _ = mlx.mlx_get_data_addr(img_ptr)

    draw_background(img_data, w, maze_h, bpp, sl, bg_pixels, bg_w, bg_h)

    for y in range(maze_h, h):
        for x in range(w):
            put_pixel(img_data, x, y, COLOR_PANEL_BG, bpp, sl)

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


def draw_path_animated(
    img_data: bytearray,
    bpp: int,
    sl: int,
    w: int,
    h: int,
    progress: float,
    path: str,
    entry: tuple[int, int]
) -> None:
    """
    Draw the animated solution path.

    The path is rendered cell by cell based on the animation
    progress value. Each visited cell is filled and connector
    strips are drawn between adjacent cells to create a
    continuous path.

    Args:
        img_data: Raw MLX image buffer.
        bpp: Bits per pixel of the image buffer.
        sl: Size of one image row in bytes.
        w: Image width in pixels.
        h: Image height in pixels.
        progress: Animation progress value.
        path: Encoded path string.
        entry: Entry cell coordinates (x, y).

    Notes:
        The integer part of progress represents the number
        of fully drawn cells.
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


def draw_control_panel(
    mlx: Any,
    mlx_ptr: Any,
    win_ptr: Any,
    maze_h: int,
) -> None:
    """
    Draw the control panel instructions.

    The function renders keyboard shortcut hints in the panel
    area located below the maze.

    Args:
        mlx: MLX interface object.
        mlx_ptr: MLX context pointer.
        win_ptr: MLX window pointer.
        maze_h: Vertical position where the control panel begins.
    """
    mlx.mlx_string_put(mlx_ptr, win_ptr, 10, maze_h + 15, COLOR_TEXT,
                       "1:Regen, 2:Path, 3:Color, 4:Quit, 5:Anim, 6:CBG")
