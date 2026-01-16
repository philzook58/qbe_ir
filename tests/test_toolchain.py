import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest

from qbe_ir import parse_text, render_module_c


class ToolchainTests(unittest.TestCase):
    def setUp(self) -> None:
        qbe = shutil.which("qbe")
        if qbe is None:
            self.skipTest("qbe executable not found in PATH")
        self.qbe_bin = str(qbe)

    def build_with_cgen(self, qbe_source: str, main_source: str, tmp: Path) -> Path:
        c_path = tmp / "gen.c"
        obj_path = tmp / "gen.o"
        main_path = tmp / "main.c"
        exe_path = tmp / "a_cgen.out"

        module = parse_text(qbe_source)
        c_path.write_text(render_module_c(module), encoding="utf-8")
        main_path.write_text(main_source, encoding="utf-8")

        subprocess.run(
            ["gcc", "-Wall", "-Wextra", "-std=c11", "-c", str(c_path), "-o", str(obj_path)],
            check=True,
            text=True,
        )
        subprocess.run(
            ["gcc", "-Wall", "-Wextra", "-std=c11", str(main_path), str(obj_path), "-o", str(exe_path)],
            check=True,
            text=True,
        )
        return exe_path

    def build_with_qbe(self, qbe_source: str, main_source: str, tmp: Path) -> Path:
        qbe_path = tmp / "prog.qbe"
        asm_path = tmp / "prog.s"
        obj_path = tmp / "prog.o"
        main_path = tmp / "main.c"
        exe_path = tmp / "a_qbe.out"

        qbe_path.write_text(qbe_source, encoding="utf-8")
        main_path.write_text(main_source, encoding="utf-8")

        subprocess.run([self.qbe_bin, "-o", str(asm_path), str(qbe_path)], check=True, text=True)
        subprocess.run(
            ["gcc", "-Wall", "-Wextra", "-std=c11", "-c", str(asm_path), "-o", str(obj_path)],
            check=True,
            text=True,
        )
        subprocess.run(
            ["gcc", "-Wall", "-Wextra", "-std=c11", str(main_path), str(obj_path), "-o", str(exe_path)],
            check=True,
            text=True,
        )
        return exe_path

    def run_and_compare(self, qbe_source: str, main_source: str) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            exe_cgen = self.build_with_cgen(qbe_source, main_source, tmp)
            exe_qbe = self.build_with_qbe(qbe_source, main_source, tmp)

            result_cgen = subprocess.run([str(exe_cgen)], check=False, text=True, capture_output=True)
            result_qbe = subprocess.run([str(exe_qbe)], check=False, text=True, capture_output=True)

            self.assertEqual(result_cgen.returncode, result_qbe.returncode)
            self.assertEqual(result_cgen.stdout, result_qbe.stdout)
            self.assertEqual(result_cgen.stderr, result_qbe.stderr)
            self.assertEqual(result_cgen.returncode, 0)

    def test_qbe_add(self) -> None:
        qbe_source = """
export function w $add(w %a, w %b) {
@start
    %c =w add %a, %b
    ret %c
}
"""
        c_main = """
#include <assert.h>
#include <stdint.h>

extern uint32_t add(uint32_t a, uint32_t b);

int main(void) {
    assert(add(1, 2) == 3);
    assert(add(10, 32) == 42);
    return 0;
}
"""
        self.run_and_compare(qbe_source, c_main)

    def test_qbe_loop_sum(self) -> None:
        qbe_source = """
export function w $sum_to(w %n) {
@start
    jmp @loop
@loop
    %i =w phi @start %n, @loop %i1
    %acc =w phi @start 0, @loop %acc1
    %acc1 =w add %acc, %i
    %i1 =w sub %i, 1
    jnz %i, @loop, @done
@done
    ret %acc
}
"""
        c_main = """
#include <assert.h>
#include <stdint.h>

extern uint32_t sum_to(uint32_t n);

int main(void) {
    assert(sum_to(0) == 0);
    assert(sum_to(5) == 15);
    assert(sum_to(10) == 55);
    return 0;
}
"""
        self.run_and_compare(qbe_source, c_main)

    def test_qbe_memory(self) -> None:
        qbe_source = """
export function w $write_read(l %p) {
@start
    storew 7, %p
    %q =l add %p, 4
    storew 9, %q
    %a =w loadw %p
    %b =w loadw %q
    %c =w add %a, %b
    ret %c
}
"""
        c_main = """
#include <assert.h>
#include <stdint.h>

extern uint32_t write_read(uint64_t p);

int main(void) {
    uint32_t buf[2] = {0, 0};
    uint32_t sum = write_read((uint64_t)(uintptr_t)buf);
    assert(sum == 16);
    assert(buf[0] == 7);
    assert(buf[1] == 9);
    return 0;
}
"""
        self.run_and_compare(qbe_source, c_main)

    def test_qbe_call_chain(self) -> None:
        qbe_source = """
function w $add(w %a, w %b) {
@start
    %c =w add %a, %b
    ret %c
}

export function w $twice(w %x) {
@start
    %r =w call $add(w %x, w %x)
    ret %r
}
"""
        c_main = """
#include <assert.h>
#include <stdint.h>

extern uint32_t twice(uint32_t x);

int main(void) {
    assert(twice(3) == 6);
    assert(twice(21) == 42);
    return 0;
}
"""
        self.run_and_compare(qbe_source, c_main)

    def test_qbe_double(self) -> None:
        qbe_source = """
export function d $mul_add(d %a, d %b) {
@start
    %c =d mul %a, %b
    %d1 =d add %c, d_0.5
    ret %d1
}
"""
        c_main = """
#include <assert.h>

extern double mul_add(double a, double b);

int main(void) {
    double v = mul_add(4.0, 2.0);
    assert(v == 8.5);
    return 0;
}
"""
        self.run_and_compare(qbe_source, c_main)


if __name__ == "__main__":
    unittest.main()
