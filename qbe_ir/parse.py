from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Sequence

from lark import Lark, Transformer, v_args

from .types import (
    AbiType,
    AggregateRef,
    BaseType,
    BlitInstr,
    Block,
    CallArg,
    CallInstr,
    Const,
    ConstKind,
    DataDef,
    DataField,
    DataString,
    ExtType,
    FuncDef,
    Global,
    Hlt,
    Jmp,
    Jnz,
    Label,
    Linkage,
    LinkageKind,
    Module,
    Param,
    ParamKind,
    Phi,
    PhiArg,
    Ret,
    Section,
    StoreInstr,
    SymbolOffset,
    Temp,
    TypeDef,
    TypeDefKind,
    TypeField,
    SubwordType,
    AssignOp,
    Opcode,
)


GRAMMAR = r"""
%import common.WS_INLINE
%import common.NEWLINE
%import common.ESCAPED_STRING

%ignore WS_INLINE
%ignore /#[^\n]*/

NL: NEWLINE+

SIGNED_INT: /-?[0-9]+/
SIGNED_FP: /-?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?/

module: NL* (definition NL*)*

definition: typedef
          | datadef
          | funcdef

linkage: export_link NL?
       | thread_link NL?
       | section_link NL?

export_link: "export"
thread_link: "thread"
section_link: "section" SECNAME [SECFLAGS]

SECNAME: ESCAPED_STRING
SECFLAGS: ESCAPED_STRING

BASETY: "w" | "l" | "s" | "d"
EXTTY: BASETY | "b" | "h"
SUBWTY: "sb" | "ub" | "sh" | "uh"

AGGNAME: /:[A-Za-z_.][A-Za-z0-9_.]*/
GLOBAL: /\$[A-Za-z_.][A-Za-z0-9_.]*/
TEMP: /%[A-Za-z_.][A-Za-z0-9_.]*/
LABEL: /@[A-Za-z_.][A-Za-z0-9_.]*/

abity: BASETY | SUBWTY | AGGNAME
subty: EXTTY | AGGNAME

const: SIGNED_INT           -> int_const
     | "s_" SIGNED_FP       -> s_const
     | "d_" SIGNED_FP       -> d_const

dynconst: const
        | GLOBAL            -> global_const
        | "thread" GLOBAL   -> thread_const

val: dynconst
   | TEMP

// Types

typedef: linkage* "type" AGGNAME "=" type_def

type_def: type_align? type_body

type_align: "align" SIGNED_INT

type_body: opaque_body
         | union_type
         | regular_type

opaque_body: "{" SIGNED_INT "}"
regular_type: "{" type_fields? "}"
union_type: "{" union_body+ "}"
union_body: "{" type_fields? "}"

type_fields: type_field ("," type_field)* [","]

type_field: subty [SIGNED_INT]

// Data

data_align: "align" SIGNED_INT

datadef: linkage* "data" GLOBAL "=" data_align? "{" data_fields? "}"

data_fields: data_field ("," data_field)* [","]

data_field: EXTTY data_item+
          | "z" SIGNED_INT

data_item: GLOBAL ["+" SIGNED_INT]
         | ESCAPED_STRING
         | const

// Functions

funcdef: linkage* "function" [abity] GLOBAL "(" [param_list] ")" NL? "{" NL block+ "}"

param_list: param ("," param)*

param: typed_param
     | env_param
     | vararg_param

typed_param: abity TEMP
env_param: "env" TEMP
vararg_param: "..."

block: LABEL NL phi* instr* jump NL

phi: TEMP "=" BASETY "phi" phi_arg ("," phi_arg)* NL
phi_arg: LABEL val

instr: assign_instr NL
     | call_void NL
     | store NL
     | blit NL

assign_instr: TEMP "=" BASETY instr_rhs

instr_rhs: call
         | op_instr

call: "call" GLOBAL "(" [call_args] ")"
call_void: "call" GLOBAL "(" [call_args] ")"
call_args: call_arg ("," call_arg)*
call_arg: abity val

store: STOREOP val "," val
STOREOP: "stored"|"stores"|"storel"|"storew"|"storeh"|"storeb"

blit: "blit" val "," val "," SIGNED_INT

op_instr: OP operand ("," operand)*
operand: val | LABEL
OP: /[A-Za-z][A-Za-z0-9]+/

jump: jmp
    | jnz
    | ret
    | hlt

jmp: "jmp" LABEL
jnz: "jnz" val "," LABEL "," LABEL
ret: "ret" [val]
hlt: "hlt"
"""


@v_args(inline=True)
class QbeTransformer(Transformer):
    def module(self, *definitions):
        items = [definition for definition in definitions if definition is not None]
        return Module(items)

    def definition(self, definition):
        return definition

    def export_link(self):
        return (LinkageKind.EXPORT, None)

    def thread_link(self):
        return (LinkageKind.THREAD, None)

    def section_link(self, name, flags=None):
        return (LinkageKind.SECTION, Section(name=name, flags=flags))

    def linkage(self, *items):
        for item in items:
            if isinstance(item, tuple):
                return item
        return None

    def BASETY(self, token):
        return BaseType(str(token))

    def EXTTY(self, token):
        return ExtType(str(token))

    def SUBWTY(self, token):
        return SubwordType(str(token))

    def AGGNAME(self, token):
        return AggregateRef(str(token)[1:])

    def GLOBAL(self, token):
        return Global(str(token)[1:])

    def TEMP(self, token):
        return Temp(str(token)[1:])

    def LABEL(self, token):
        return Label(str(token)[1:])

    def SIGNED_INT(self, token):
        return int(token)

    def SIGNED_FP(self, token):
        return str(token)

    def ESCAPED_STRING(self, token):
        return str(token)[1:-1]

    def SECNAME(self, token):
        return str(token)[1:-1]

    def SECFLAGS(self, token):
        return str(token)[1:-1]

    def NL(self, token):
        return None

    def int_const(self, value):
        return Const(kind=ConstKind.INT, value=str(value))

    def s_const(self, value):
        return Const(kind=ConstKind.SINGLE, value=str(value))

    def d_const(self, value):
        return Const(kind=ConstKind.DOUBLE, value=str(value))

    def global_const(self, value):
        return Const(kind=ConstKind.GLOBAL, value=value.name)

    def thread_const(self, value):
        return Const(kind=ConstKind.THREAD_GLOBAL, value=value.name)

    def dynconst(self, value):
        return value

    def val(self, value):
        return value

    def abity(self, value):
        return value

    def subty(self, value):
        return value

    def typedef(self, *items):
        linkages = [item for item in items if isinstance(item, tuple)]
        name = next(item for item in items if isinstance(item, AggregateRef))
        type_def = items[-1]
        type_def.name = name.name
        type_def.linkage = merge_linkage(linkages)
        return type_def

    def type_def(self, *items):
        align = None
        body = None
        for item in items:
            if isinstance(item, int):
                align = item
            elif isinstance(item, TypeDef):
                body = item
        if body is None:
            raise ValueError("Missing type body")
        body.align = align
        if body.kind == TypeDefKind.OPAQUE and align is None:
            raise ValueError("Opaque types require explicit alignment")
        return body

    def type_body(self, value):
        return value

    def regular_type(self, *items):
        fields = items[0] if items else []
        return TypeDef(name="", kind=TypeDefKind.REGULAR, fields=fields)

    def union_type(self, *items):
        variants = list(items)
        return TypeDef(name="", kind=TypeDefKind.UNION, union_variants=variants)

    def union_body(self, *items):
        if items and isinstance(items[0], list):
            return items[0]
        return []

    def opaque_body(self, size):
        return TypeDef(name="", kind=TypeDefKind.OPAQUE, opaque_size=size)

    def type_align(self, value):
        return value

    def type_fields(self, *fields):
        return list(fields)

    def type_field(self, typ, count=None):
        return TypeField(typ=typ, count=count)

    def datadef(self, *items):
        linkages = [item for item in items if isinstance(item, tuple)]
        name = next(item for item in items if isinstance(item, Global))
        align = None
        fields = []
        for item in items:
            if isinstance(item, int):
                align = item
            if isinstance(item, list):
                fields = item
        return DataDef(name=name.name, align=align, fields=fields, linkage=merge_linkage(linkages))

    def data_align(self, value):
        return value

    def data_fields(self, *fields):
        return list(fields)

    def data_field(self, *items):
        if len(items) == 1 and isinstance(items[0], int):
            return DataField(zero_size=items[0])
        if items and isinstance(items[0], ExtType):
            typ = items[0]
            return DataField(typ=typ, items=list(items[1:]))
        return DataField()

    def data_item(self, *items):
        if len(items) == 2 and isinstance(items[0], Global):
            return SymbolOffset(name=items[0].name, offset=items[1])
        if len(items) == 1 and isinstance(items[0], Global):
            return SymbolOffset(name=items[0].name)
        if len(items) == 1 and isinstance(items[0], str):
            return DataString(items[0])
        return items[0]

    def funcdef(self, *items):
        linkages = [item for item in items if isinstance(item, tuple)]
        name = next(item for item in items if isinstance(item, Global))
        blocks = [item for item in items if isinstance(item, Block)]
        params = []
        ret_type: Optional[AbiType] = None
        for item in items:
            if isinstance(item, list):
                params = item
            if isinstance(item, (BaseType, SubwordType, AggregateRef)):
                ret_type = item
        return FuncDef(
            name=name.name,
            ret_type=ret_type,
            params=params,
            blocks=blocks,
            linkage=merge_linkage(linkages),
        )

    def param_list(self, *params):
        return list(params)

    def param(self, value):
        return value

    def typed_param(self, typ, temp):
        return Param(kind=ParamKind.REGULAR, typ=typ, name=temp.name)

    def env_param(self, temp):
        return Param(kind=ParamKind.ENV, typ=BaseType.L, name=temp.name)

    def vararg_param(self):
        return Param(kind=ParamKind.VARARG)

    def block(self, label, *items):
        phis: List[Phi] = []
        instrs: List = []
        jump: Optional = None
        for item in items:
            if isinstance(item, Phi):
                phis.append(item)
            elif isinstance(item, (AssignOp, CallInstr, StoreInstr, BlitInstr)):
                instrs.append(item)
            elif item is None:
                continue
            else:
                jump = item
        if jump is None:
            raise ValueError("Block missing jump")
        return Block(label=label, phis=phis, instrs=instrs, jump=jump)

    def phi(self, dest, typ, *args):
        phi_args = [arg for arg in args if isinstance(arg, PhiArg)]
        return Phi(dest=dest, typ=typ, args=phi_args)

    def phi_arg(self, label, value):
        return PhiArg(label=label, value=value)

    def instr(self, *items):
        for item in items:
            if isinstance(item, (AssignOp, CallInstr, StoreInstr, BlitInstr)):
                return item
        return None

    def assign_instr(self, dest, typ, rhs):
        if isinstance(rhs, CallInstr):
            return CallInstr(dest=dest, typ=typ, callee=rhs.callee, args=rhs.args)
        return AssignOp(dest=dest, typ=typ, op=rhs[0], args=rhs[1])

    def instr_rhs(self, value):
        return value

    def call(self, *items):
        callee = items[0]
        args = list(items[1]) if len(items) > 1 else []
        return CallInstr(dest=None, typ=None, callee=callee, args=args)

    def call_void(self, *items):
        return self.call(*items)

    def call_args(self, *args):
        return list(args)

    def call_arg(self, typ, value):
        return CallArg(typ=typ, value=value)

    def store(self, op_token, value, addr):
        op = Opcode(str(op_token))
        return StoreInstr(op=op, value=value, addr=addr)

    def blit(self, src, dst, size):
        return BlitInstr(src=src, dst=dst, size=size)

    def op_instr(self, op_token, *operands):
        return (str(op_token), list(operands))

    def operand(self, operand):
        return operand

    def jmp(self, label):
        return Jmp(label=label)

    def jnz(self, cond, if_true, if_false):
        return Jnz(cond=cond, if_true=if_true, if_false=if_false)

    def jump(self, value):
        return value

    def ret(self, *items):
        value = items[0] if items else None
        return Ret(value=value)

    def hlt(self):
        return Hlt()


PARSER = Lark(
    GRAMMAR,
    start="module",
    parser="lalr",
    maybe_placeholders=False,
)


def merge_linkage(linkages: Sequence[tuple[LinkageKind, Optional[Section]]]) -> Linkage:
    result = Linkage()
    for kind, value in linkages:
        if kind == LinkageKind.EXPORT:
            result.export = True
        elif kind == LinkageKind.THREAD:
            result.thread = True
        elif kind == LinkageKind.SECTION:
            result.section = value
    return result


def parse_text(text: str) -> Module:
    tree = PARSER.parse(text)
    return QbeTransformer().transform(tree)


def parse_file(path: Path) -> Module:
    return parse_text(path.read_text(encoding="utf-8"))
