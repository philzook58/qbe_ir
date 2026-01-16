from __future__ import annotations

from qbe_ir.cli import main


def cli() -> int:
    return main()


if __name__ == "__main__":
    raise SystemExit(main())
