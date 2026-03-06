def hex_to_bits(h: str) -> list[int]:
    """
    Convert a hexadecimal character to its wall bit representation.

    Each bit represents whether a wall exists in a specific direction.

    Args:
        h: A single hexadecimal character representing the cell walls.

    Returns:
        list[int]: A list of four integers representing walls in the
        order [N, E, S, W], where 1 means a wall is present and
        0 means the direction is open.
    """
    return [(int(h, 16) >> i) & 1 for i in range(4)]


def parse_path(path_str: str, entry: tuple[int, int]) -> list[tuple[int, int]]:
    """
    Convert a direction string into a list of maze coordinates.

    The path string contains movement directions (N, S, E, W).
    Starting from the entry coordinate, each direction updates
    the position and appends the resulting cell to the list.

    Args:
        path_str: String representing the path using directions
            'N', 'S', 'E', and 'W'.
        entry: Starting coordinate (x, y) of the path.

    Returns:
        list[tuple[int, int]]: List of coordinates visited along
        the path, beginning with the entry cell.
    """
    coords: list[tuple[int, int]] = [entry]
    x, y = entry

    for d in path_str:
        if d == "N":
            y -= 1
        elif d == "S":
            y += 1
        elif d == "E":
            x += 1
        elif d == "W":
            x -= 1
        coords.append((x, y))

    return coords
