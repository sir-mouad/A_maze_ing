def hex_to_bits(h):
    """
    Convert a single hex character to a list of 4 wall bits.
    Returns [N, E, S, W] where 1 means wall present and 0 means open.
    """
    return [(int(h, 16) >> i) & 1 for i in range(4)]


def parse_path(path_str, entry):
    """
    Convert a path string of directions (N, S, E, W)
    into a list of (x, y) coordinates.
    The first coordinate is the entry point and each
    step appends the next cell.
    """
    coords = [entry]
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
