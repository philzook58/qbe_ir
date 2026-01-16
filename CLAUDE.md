I want to have a simple textual version of QBE in python

I have thr qbe binary installed, so you can experiment with what works and doesn't

use lark to make a parser

I want a simple dataclass and enum based IR in python that replicates qbe structure closely

Make many QBE example files, run the qbe cli on them to make sure they are well formed. Then also run the python file on them to make sure they parse correctly

Edit this file with information you may want to remember

Notes:
- Parser/IR lives in `qbe.py` and uses Lark to produce dataclass/enum-based ASTs.
- Example QBE files live in `examples/`.
- Sanity checks:
  - `qbe -o /tmp/<name>.s examples/<name>.qbe`
  - `python qbe.py examples/*.qbe`
- Always run tests after changes: `python -m unittest discover -v -s tests`
- Always run `ruff check .`
- Always run `uvx ty check .`
