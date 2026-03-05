import sys
import logging
import visual

from config_parser import parse_config, ConfigError, MazeConfig
from mazegen.maze_generator import MazeGenerator, MazeGenerationError


logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s: %(message)s",
)


def build_generator(cfg: MazeConfig) -> MazeGenerator:
    """Instantiate and run a MazeGenerator from config."""
    gen = MazeGenerator(
        width=cfg.width,
        height=cfg.height,
        seed=cfg.seed,
        perfect=cfg.perfect,
    )
    gen.generate(entry=cfg.entry, exit=cfg.exit)
    gen.save(cfg.output_file)
    print(f"Maze saved to '{cfg.output_file}'.")
    return gen


def main() -> None:
    """Parse arguments, generate maze, launch interactive display."""
    if len(sys.argv) != 2:
        print("Usage: python3 a_maze_ing.py <config_file>", file=sys.stderr)
        sys.exit(1)
    config_path = sys.argv[1]
    try:
        cfg = parse_config(config_path)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)
    try:
        gen = build_generator(cfg)
    except MazeGenerationError as exc:
        print(f"Maze generation error: {exc}", file=sys.stderr)
        sys.exit(1)
    except OSError as exc:
        print(f"File error: {exc}", file=sys.stderr)
        sys.exit(1)

    def regen() -> MazeGenerator:
        """Callback: re-generate with a fresh random seed."""
        new_cfg = cfg
        new_cfg.seed = None   # use random seed each time
        try:
            return build_generator(new_cfg)
        except (MazeGenerationError, OSError) as exc:
            print(f"Error during re-generation: {exc}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
    visual.main()
