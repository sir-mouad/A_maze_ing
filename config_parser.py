"""
Configuration parser for the maze generation program.

This module reads and validates configuration files used to control
maze generation. The configuration file uses a simple KEY=VALUE format.

The parser performs strict validation to ensure that all required
parameters exist and that values fall within valid ranges.

Typical configuration file example:

    WIDTH=20
    HEIGHT=15
    ENTRY=0,0
    EXIT=19,14
    OUTPUT_FILE=maze.txt
    PERFECT=True
    ALGORITHM=dfs
    # SEED=42

The parsed configuration is returned as a MazeConfig object.
"""

from pathlib import Path
from typing import Optional
import sys

REQUIRED_KEYS: frozenset[str] = frozenset(
    {"WIDTH", "HEIGHT", "ENTRY", "EXIT", "OUTPUT_FILE", "PERFECT", "ALGORITHM"}
)


class ConfigError(Exception):
    """
    Exception raised when configuration parsing or validation fails.

    This error indicates problems such as missing keys, malformed
    configuration values, invalid coordinates, or unsupported options.
    """


class MazeConfig:
    """
    Validated maze configuration container.

    This class stores all configuration values required to generate a
    maze. Instances are created only after successful validation of the
    configuration file.

    Attributes:
        width (int):
            Width of the maze grid.

        height (int):
            Height of the maze grid.

        entry (tuple[int, int]):
            Coordinates of the maze entry cell.

        exit (tuple[int, int]):
            Coordinates of the maze exit cell.

        output_file (str):
            Path where the generated maze file will be written.

        perfect (bool):
            Indicates whether the maze should be perfect
            (no loops and a single path between any two cells).

        seed (Optional[int]):
            Random number generator seed used for reproducible mazes.

        algorithm (str):
            Name of the maze generation algorithm to use.
    """

    def __init__(
        self,
        width: int,
        height: int,
        entry: tuple[int, int],
        exit_: tuple[int, int],
        output_file: str,
        perfect: bool,
        seed: Optional[int] = None,
        algorithm: str = "dfs",
    ) -> None:
        """
        Initialize a validated maze configuration.

        Args:
            width (int):
                Width of the maze grid.

            height (int):
                Height of the maze grid.

            entry (tuple[int, int]):
                Entry cell coordinates.

            exit_ (tuple[int, int]):
                Exit cell coordinates.

            output_file (str):
                Path where the maze output will be saved.

            perfect (bool):
                Whether the maze should be perfect.

            seed (Optional[int]):
                Optional random seed for reproducible generation.

            algorithm (str):
                Maze generation algorithm to use.
        """
        self.width = width
        self.height = height
        self.entry = entry
        self.exit = exit_
        self.output_file = output_file
        self.perfect = perfect
        self.seed = seed
        self.algorithm = algorithm

    def __repr__(self) -> str:
        """
        Return a string representation of the configuration.

        Returns:
            str:
                Human-readable representation of the configuration.
        """
        return (
            f"MazeConfig(width={self.width}, height={self.height}, "
            f"entry={self.entry}, exit={self.exit}, "
            f"perfect={self.perfect}, seed={self.seed})"
        )


def parse_config(filepath: str) -> MazeConfig:
    """
    Parse and validate a configuration file.

    The configuration file must follow the KEY=VALUE format.
    Lines starting with ``#`` are treated as comments and ignored.

    Args:
        filepath (str):
            Path to the configuration file.

    Returns:
        MazeConfig:
            A validated configuration object ready for maze generation.

    Raises:
        ConfigError:
            If the file is missing, malformed, or contains invalid values.
    """
    path = Path(filepath)

    if not path.exists():
        raise ConfigError(f"File not found: '{filepath}'")

    if not path.is_file():
        raise ConfigError(f"Not a regular file: '{filepath}'")

    raw: dict[str, str] = {}

    try:
        with open(path, "r", encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                stripped = line.strip()

                if not stripped or stripped.startswith("#"):
                    continue

                if "=" not in stripped:
                    raise ConfigError(
                        f"Line {lineno}: expected KEY=VALUE, got: {line!r}"
                    )

                key, _, value = stripped.partition("=")
                key = key.strip().upper()
                value = value.strip()

                if not key:
                    raise ConfigError(f"Line {lineno}: empty key")

                raw[key] = value

    except (OSError, ConfigError) as exc:
        if exc.__class__.__name__ == "ConfigError":
            print(exc)
            sys.exit(1)
        else:
            print(f"Cannot read '{filepath}': {exc}")
            sys.exit(1)

    missing = REQUIRED_KEYS - raw.keys()

    try:
        if missing:
            raise ConfigError(
                f"Missing required keys: {', '.join(sorted(missing))}"
            )

    except ConfigError as e:
        print(e)
        sys.exit(1)

    try:
        cfg = _build_config(raw)
        return cfg

    except ConfigError as e:
        print(e)
        sys.exit(1)


def _build_config(raw: dict[str, str]) -> MazeConfig:
    """
    Construct a validated MazeConfig object.

    Args:
        raw (dict[str, str]):
            Raw key-value configuration dictionary.

    Returns:
        MazeConfig:
            Fully validated configuration instance.

    Raises:
        ConfigError:
            If any configuration value is invalid.
    """
    width = _int(raw, "WIDTH", minimum=2)
    height = _int(raw, "HEIGHT", minimum=2)
    entry = _coord(raw, "ENTRY", width, height)
    exit_ = _coord(raw, "EXIT", width, height)

    if entry == exit_:
        raise ConfigError("ENTRY and EXIT must be different cells.")

    output_file = raw["OUTPUT_FILE"].strip()
    if not output_file:
        raise ConfigError("OUTPUT_FILE must not be empty.")

    perfect = _bool(raw, "PERFECT")

    seed: Optional[int] = None
    if "SEED" in raw:
        seed = _int(raw, "SEED", minimum=0)

    algorithm = raw.get("ALGORITHM", "dfs").lower().strip()

    if algorithm not in {"dfs", "prim", "kruskal"}:
        raise ConfigError(
            f"Unknown ALGORITHM '{algorithm}'. Supported: dfs / prim / kruskal"
        )

    return MazeConfig(
        width=width,
        height=height,
        entry=entry,
        exit_=exit_,
        output_file=output_file,
        perfect=perfect,
        seed=seed,
        algorithm=algorithm,
    )


def _int(raw: dict[str, str], key: str, minimum: int) -> int:
    """
    Parse an integer configuration value.

    Args:
        raw (dict[str, str]):
            Raw configuration dictionary.

        key (str):
            Configuration key to read.

        minimum (int):
            Minimum allowed value.

    Returns:
        int:
            Parsed integer value.

    Raises:
        ConfigError:
            If the value is not an integer or below the minimum.
    """
    try:
        v = int(raw[key])

    except ValueError:
        raise ConfigError(f"{key}: expected integer, got {raw[key]!r}")

    if v < minimum:
        raise ConfigError(f"{key} must be >= {minimum}, got {v}")

    return v


def _coord(
    raw: dict[str, str], key: str, w: int, h: int
) -> tuple[int, int]:
    """
    Parse and validate coordinate values.

    Coordinates must be provided as ``x,y`` and fall within
    maze boundaries.

    Args:
        raw (dict[str, str]):
            Raw configuration dictionary.

        key (str):
            Configuration key containing the coordinate.

        w (int):
            Maze width.

        h (int):
            Maze height.

    Returns:
        tuple[int, int]:
            Parsed coordinate pair.

    Raises:
        ConfigError:
            If the coordinate format is invalid or out of bounds.
    """
    parts = raw[key].split(",")

    if len(parts) != 2:
        raise ConfigError(f"{key}: expected 'x,y', got {raw[key]!r}")

    try:
        x, y = int(parts[0].strip()), int(parts[1].strip())

    except ValueError:
        raise ConfigError(f"{key}: coordinates must be integers")

    if not (0 <= x < w and 0 <= y < h):
        raise ConfigError(
            f"{key} ({x},{y}) out of bounds (0..{w-1} x 0..{h-1})"
        )

    return (x, y)


def _bool(raw: dict[str, str], key: str) -> bool:
    """
    Parse a boolean configuration value.

    Accepted truthy values:
        True, 1, yes

    Accepted falsy values:
        False, 0, no

    Args:
        raw (dict[str, str]):
            Raw configuration dictionary.

        key (str):
            Configuration key to read.

    Returns:
        bool:
            Parsed boolean value.

    Raises:
        ConfigError:
            If the value cannot be interpreted as a boolean.
    """
    v = raw[key].strip().lower()

    if v in {"true", "1", "yes"}:
        return True

    if v in {"false", "0", "no"}:
        return False

    raise ConfigError(f"{key}: expected True/False, got {raw[key]!r}")


def generate_default_config(filepath: str = "config.txt") -> None:
    """
    Generate a default configuration file.

    This helper function creates a template configuration file
    that users can edit to customize maze generation.

    Args:
        filepath (str):
            Path where the configuration file will be written.
    """
    content = (
        "# A-Maze-ing configuration\n"
        "WIDTH=20\n"
        "HEIGHT=15\n"
        "ENTRY=0,0\n"
        "EXIT=19,14\n"
        "OUTPUT_FILE=maze.txt\n"
        "PERFECT=True\n"
        "# SEED=42\n"
        "# ALGORITHM=dfs\n"
    )

    with open(filepath, "w", encoding="utf-8") as fh:
        fh.write(content)

    print(f"Default config written to '{filepath}'.")
