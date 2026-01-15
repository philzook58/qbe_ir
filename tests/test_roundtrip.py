import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qbe_ir import BaseType, ExtType, SubwordType, parse_text, render_module  # noqa: E402


class RoundtripTests(unittest.TestCase):
    def test_examples_roundtrip(self) -> None:
        examples_dir = ROOT / "examples"
        for path in sorted(examples_dir.glob("*.qbe")):
            with self.subTest(example=path.name):
                text = path.read_text(encoding="utf-8")
                module = parse_text(text)
                rendered = render_module(module)
                reparsed = parse_text(rendered)
                self.assertEqual(reparsed, module)


class TypeHelpersTests(unittest.TestCase):
    def test_base_type_bitwidth(self) -> None:
        self.assertEqual(BaseType.W.bitwidth, 32)
        self.assertEqual(BaseType.L.bitwidth, 64)
        self.assertEqual(BaseType.S.bitwidth, 32)
        self.assertEqual(BaseType.D.bitwidth, 64)

    def test_base_type_from_bitwidth(self) -> None:
        self.assertEqual(BaseType.from_bitwidth(32), BaseType.W)
        self.assertEqual(BaseType.from_bitwidth(64), BaseType.L)
        self.assertEqual(BaseType.from_bitwidth(32, float=True), BaseType.S)
        self.assertEqual(BaseType.from_bitwidth(64, float=True), BaseType.D)
        with self.assertRaises(ValueError):
            BaseType.from_bitwidth(16)

    def test_ext_type_bitwidth(self) -> None:
        self.assertEqual(ExtType.B.bitwidth, 8)
        self.assertEqual(ExtType.H.bitwidth, 16)
        self.assertEqual(ExtType.W.bitwidth, 32)
        self.assertEqual(ExtType.L.bitwidth, 64)
        self.assertEqual(ExtType.S.bitwidth, 32)
        self.assertEqual(ExtType.D.bitwidth, 64)

    def test_ext_type_from_bitwidth(self) -> None:
        self.assertEqual(ExtType.from_bitwidth(8), ExtType.B)
        self.assertEqual(ExtType.from_bitwidth(16), ExtType.H)
        self.assertEqual(ExtType.from_bitwidth(32), ExtType.W)
        self.assertEqual(ExtType.from_bitwidth(64), ExtType.L)
        self.assertEqual(ExtType.from_bitwidth(32, float=True), ExtType.S)
        self.assertEqual(ExtType.from_bitwidth(64, float=True), ExtType.D)
        with self.assertRaises(ValueError):
            ExtType.from_bitwidth(24)

    def test_subword_type_bitwidth(self) -> None:
        self.assertEqual(SubwordType.SB.bitwidth, 8)
        self.assertEqual(SubwordType.UB.bitwidth, 8)
        self.assertEqual(SubwordType.SH.bitwidth, 16)
        self.assertEqual(SubwordType.UH.bitwidth, 16)

    def test_subword_type_from_bitwidth(self) -> None:
        self.assertEqual(SubwordType.from_bitwidth(8), SubwordType.SB)
        self.assertEqual(SubwordType.from_bitwidth(8, signed=False), SubwordType.UB)
        self.assertEqual(SubwordType.from_bitwidth(16), SubwordType.SH)
        self.assertEqual(SubwordType.from_bitwidth(16, signed=False), SubwordType.UH)
        with self.assertRaises(ValueError):
            SubwordType.from_bitwidth(32)


if __name__ == "__main__":
    unittest.main()
