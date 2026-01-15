from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

from .parse import parse_file
from .render import render_module


def main(argv: Sequence[str] | None = None) -> int:
    args = list(argv) if argv is not None else sys.argv[1:]
    if not args:
        raise SystemExit("usage: qbe-parse <file.qbe> [more.qbe]")
    for idx, name in enumerate(args):
        module = parse_file(Path(name))
        if idx:
            print()
        print(f"# {name}")
        print(render_module(module), end="")
    return 0


def run_tests() -> int:
    import unittest

    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
