import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

REQUIRED_KEYS: frozenset[str] = frozenset(
    {"WIDTH", "HEIGHT", "ENTRY", "EXIT", "OUTPUT_FILE", "PERFECT", "ALGORITHM"}
)


class ConfigError(Exception):
    """Raised on invalid configuration."""


class MazeConfig:
    """Validated maze configuration.

    Attributes:
        width, height: Maze dimensions.
        entry, exit:   (x, y) tuples for entry and exit cells.
        output_file:   Path for the output hex file.
        perfect:       Whether to use perfect-maze mode.
        seed:          Optional RNG seed.
        algorithm:     Generation algorithm name.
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
        algorithm: str = "backtracker",
    ) -> None:
        self.width = width
        self.height = height
        self.entry = entry
        self.exit = exit_
        self.output_file = output_file
        self.perfect = perfect
        self.seed = seed
        self.algorithm = algorithm

    def __repr__(self) -> str:
        return (
            f"MazeConfig(width={self.width}, height={self.height}, "
            f"entry={self.entry}, exit={self.exit}, "
            f"perfect={self.perfect}, seed={self.seed})"
        )


def parse_config(filepath: str) -> MazeConfig:
    """
    Parse a KEY=VALUE config file.

    Args:
        filepath: Path to the configuration file.

    Returns:
        Validated MazeConfig.

    Raises:
        ConfigError: On missing file, bad syntax, missing keys, invalid values.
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
    except OSError as exc:
        raise ConfigError(f"Cannot read '{filepath}': {exc}") from exc

    missing = REQUIRED_KEYS - raw.keys()
    if missing:
        raise ConfigError(
            f"Missing required keys: {', '.join(sorted(missing))}"
        )

    return _build_config(raw)


def _build_config(raw: dict[str, str]) -> MazeConfig:
    width  = _int(raw, "WIDTH",  minimum=2)
    height = _int(raw, "HEIGHT", minimum=2)
    entry  = _coord(raw, "ENTRY",  width, height)
    exit_  = _coord(raw, "EXIT",   width, height)

    if entry == exit_:
        raise ConfigError("ENTRY and EXIT must be different cells.")

    output_file = raw["OUTPUT_FILE"].strip()
    if not output_file:
        raise ConfigError("OUTPUT_FILE must not be empty.")

    perfect = _bool(raw, "PERFECT")

    seed: Optional[int] = None
    if "SEED" in raw:
        seed = _int(raw, "SEED", minimum=0)

    algorithm = raw.get("ALGORITHM", "backtracker").lower().strip()
    if algorithm not in {"backtracker", "prim", "kruskal"}:
        raise ConfigError(
            f"Unknown ALGORITHM '{algorithm}'. Supported: backtracker"
        )

    return MazeConfig(
        width=width, height=height, entry=entry, exit_=exit_,
        output_file=output_file, perfect=perfect,
        seed=seed, algorithm=algorithm,
    )


def _int(raw: dict[str, str], key: str, minimum: int = 1) -> int:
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
    v = raw[key].strip().lower()
    if v in {"true", "1", "yes"}:
        return True
    if v in {"false", "0", "no"}:
        return False
    raise ConfigError(f"{key}: expected True/False, got {raw[key]!r}")


def generate_default_config(filepath: str = "config.txt") -> None:
    """Write a default config file."""
    content = (
        "# A-Maze-ing configuration\\n"
        "WIDTH=20\n"
        "HEIGHT=15\n"
        "ENTRY=0,0\n"
        "EXIT=19,14\n"
        "OUTPUT_FILE=maze.txt\n"
        "PERFECT=True\n"
        "# SEED=42\n"
        "# ALGORITHM=backtracker\n"
    )
    with open(filepath, "w", encoding="utf-8") as fh:
        fh.write(content)
    print(f"Default config written to '{filepath}'.")
