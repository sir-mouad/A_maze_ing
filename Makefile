.PHONY: install run debug clean lint lint-strict build

run:
	python3 a_maze_ing.py config.txt

install:
	pip install pillow



debug:
	python3 -m pdb a_maze_ing.py config.txt

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; true
	find . -name "*.pyc" -delete 2>/dev/null; true
	rm -rf .mypy_cache dist build *.egg-info

lint:
	flake8 . --exclude ./mlx
	mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports \
	       --disallow-untyped-defs --check-untyped-defs --exclude ./mlx

lint-strict:
	flake8 . --exclude ./mlx
	mypy . --strict

build:
	pip install build --break-system-packages
	python3 -m build
