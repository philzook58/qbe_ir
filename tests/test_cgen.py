import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qbe_ir import parse_text, render_module_c  # noqa: E402


class CGenTests(unittest.TestCase):
    def test_examples_compile(self) -> None:
        examples_dir = ROOT / "examples"
        for path in sorted(examples_dir.glob("*.qbe")):
            with self.subTest(example=path.name):
                text = path.read_text(encoding="utf-8")
                module = parse_text(text)
                c_code = render_module_c(module)
                with tempfile.TemporaryDirectory() as tmpdir:
                    c_path = Path(tmpdir) / "out.c"
                    o_path = Path(tmpdir) / "out.o"
                    c_path.write_text(c_code, encoding="utf-8")
                    result = subprocess.run(
                        [
                            "gcc",
                            "-Wall",
                            "-Wextra",
                            "-std=c11",
                            "-c",
                            str(c_path),
                            "-o",
                            str(o_path),
                        ],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                    if result.returncode != 0:
                        msg = (
                            f"gcc failed for {path.name}\n"
                            f"stdout:\n{result.stdout}\n"
                            f"stderr:\n{result.stderr}\n"
                        )
                        self.fail(msg)


if __name__ == "__main__":
    unittest.main()
