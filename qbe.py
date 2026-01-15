from __future__ import annotations

from qbe_ir.cli import main, run_tests


def cli() -> int:
    return main()


if __name__ == "__main__":
    raise SystemExit(main())
