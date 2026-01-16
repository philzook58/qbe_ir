# qbe-ir

A small Python library and CLI for parsing and rendering QBE IL.

## CLI

Parse and re-render a QBE file:

```bash
python -m qbe_ir examples/hello.qbe
```

Render as C:

```bash
python -m qbe_ir -c examples/hello.qbe
```

With uv (module entrypoint):

```bash
uv run python -m qbe_ir examples/hello.qbe
```

With uv (C output):

```bash
uv run python -m qbe_ir -c examples/hello.qbe
```

## Python API

Parse a module, tweak it, and render it back to text:

```python
from qbe_ir import parse_text, render_module, Const, ConstKind, FuncDef, Ret

text = """
function w $answer() {
@start
    ret 41
}
"""

module = parse_text(text)
func = next(d for d in module.definitions if isinstance(d, FuncDef))
block = func.blocks[0]
block.jump = Ret(value=Const(kind=ConstKind.INT, value="42"))

print(render_module(module))
```

### Programmatic construction

```python
from qbe_ir import (
    BaseType,
    Block,
    FuncDef,
    Module,
    Ret,
    Const,
    ConstKind,
)

func = FuncDef(
    name="id",
    ret_type=BaseType.W,
    params=[],
    blocks=[
        Block(\n+            label=\"start\",\n+            phis=[],\n+            instrs=[],\n+            jump=Ret(value=Const(kind=ConstKind.INT, value=\"0\")),\n+        ),
    ],
)

module = Module(definitions=[func])
print(render_module(module))
```
