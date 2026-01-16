from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .cgen import render_module_c
from .parse import parse_file
from .render import render_module


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="qbe-parse")
    parser.add_argument("files", nargs="+", help="QBE input files")
    parser.add_argument(
        "-c",
        "--c",
        action="store_true",
        help="render as C code instead of QBE",
    )
    args = parser.parse_args(list(argv) if argv is not None else sys.argv[1:])
    for idx, name in enumerate(args.files):
        module = parse_file(Path(name))
        if idx:
            print()
        print(f"# {name}")
        if args.c:
            print(render_module_c(module), end="")
        else:
            print(render_module(module), end="")
    return 0


def run_tests() -> int:
    import unittest

    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
