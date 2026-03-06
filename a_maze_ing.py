"""
Entry point for the maze generation program.

This module parses a configuration file, generates a maze using the
MazeGenerator class, saves the result to disk, and launches the
visual interface.

The workflow is:

1. Parse the configuration file.
2. Create a MazeGenerator using the parsed configuration.
3. Generate the maze.
4. Save the maze to the configured output file.
5. Launch the visualization interface.
"""

import sys
import visual
from config_parser import parse_config, ConfigError, MazeConfig
from mazegen.maze_generator import MazeGenerator, MazeGenerationError


def build_generator(cfg: MazeConfig) -> MazeGenerator:
    """
    Create and execute a maze generator from a configuration object.

    This function initializes a ``MazeGenerator`` using parameters
    defined in the configuration, generates the maze, saves it to
    disk, and reports the result to the user.

    Args:
        cfg (MazeConfig):
            Parsed configuration containing maze parameters such as
            width, height, seed, algorithm, entry/exit points, and
            output file path.

    Returns:
        MazeGenerator:
            The generated maze generator instance containing the
            resulting maze grid and solution path.

    Raises:
        MazeGenerationError:
            If the maze generation process fails due to invalid
            parameters or generation errors.

        OSError:
            If the maze cannot be written to the output file.
    """
    gen = MazeGenerator(
        width=cfg.width,
        height=cfg.height,
        seed=cfg.seed,
        perfect=cfg.perfect,
        algorithm=cfg.algorithm,
    )

    gen.generate(entry=cfg.entry, exit=cfg.exit)
    gen.save(cfg.output_file)

    print(
        f"Maze saved to '{cfg.output_file}'.\n"
        f"Algo used {cfg.algorithm}"
    )

    return gen


def main() -> None:
    """
    Main program entry point.

    This function performs the following steps:

    1. Validates command-line arguments.
    2. Parses the configuration file.
    3. Builds and runs the maze generator.
    4. Handles configuration, generation, and file errors gracefully.

    The function exits the program with an error code if any step fails.
    """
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
        build_generator(cfg)

    except MazeGenerationError as exc:
        print(f"Maze generation error: {exc}", file=sys.stderr)
        sys.exit(1)

    except OSError as exc:
        print(f"File error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()

    except Exception as e:
        print(e.args)
        sys.exit(1)

    visual.main()
