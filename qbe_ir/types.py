from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Union


class BaseType(Enum):
    W = "w"
    L = "l"
    S = "s"
    D = "d"

    @property
    def bitwidth(self) -> int:
        if self in (BaseType.W, BaseType.S):
            return 32
        if self in (BaseType.L, BaseType.D):
            return 64
        raise ValueError(f"Unknown base type: {self}")

    @classmethod
    def from_bitwidth(cls, bits: int, *, float: bool = False) -> "BaseType":
        if float:
            if bits == 32:
                return cls.S
            if bits == 64:
                return cls.D
        else:
            if bits == 32:
                return cls.W
            if bits == 64:
                return cls.L
        raise ValueError(f"Unsupported base bitwidth: {bits}")


class ExtType(Enum):
    W = "w"
    L = "l"
    S = "s"
    D = "d"
    B = "b"
    H = "h"

    @property
    def bitwidth(self) -> int:
        if self == ExtType.B:
            return 8
        if self == ExtType.H:
            return 16
        if self in (ExtType.W, ExtType.S):
            return 32
        if self in (ExtType.L, ExtType.D):
            return 64
        raise ValueError(f"Unknown extended type: {self}")

    @classmethod
    def from_bitwidth(cls, bits: int, *, float: bool = False) -> "ExtType":
        if float:
            if bits == 32:
                return cls.S
            if bits == 64:
                return cls.D
        else:
            if bits == 8:
                return cls.B
            if bits == 16:
                return cls.H
            if bits == 32:
                return cls.W
            if bits == 64:
                return cls.L
        raise ValueError(f"Unsupported extended bitwidth: {bits}")


class SubwordType(Enum):
    SB = "sb"
    UB = "ub"
    SH = "sh"
    UH = "uh"

    @property
    def bitwidth(self) -> int:
        if self in (SubwordType.SB, SubwordType.UB):
            return 8
        if self in (SubwordType.SH, SubwordType.UH):
            return 16
        raise ValueError(f"Unknown subword type: {self}")

    @classmethod
    def from_bitwidth(cls, bits: int, *, signed: bool = True) -> "SubwordType":
        if bits == 8:
            return cls.SB if signed else cls.UB
        if bits == 16:
            return cls.SH if signed else cls.UH
        raise ValueError(f"Unsupported subword bitwidth: {bits}")


class LinkageKind(Enum):
    EXPORT = "export"
    THREAD = "thread"
    SECTION = "section"


@dataclass(frozen=True)
class Section:
    name: str
    flags: Optional[str] = None


@dataclass
class Linkage:
    export: bool = False
    thread: bool = False
    section: Optional[Section] = None


@dataclass(frozen=True)
class AggregateRef:
    name: str


AbiType = Union[BaseType, SubwordType, AggregateRef]


@dataclass(frozen=True)
class Temp:
    name: str


@dataclass(frozen=True)
class Global:
    name: str


@dataclass(frozen=True)
class Label:
    name: str


class ConstKind(Enum):
    INT = "int"
    SINGLE = "single"
    DOUBLE = "double"
    GLOBAL = "global"
    THREAD_GLOBAL = "thread_global"


@dataclass(frozen=True)
class Const:
    kind: ConstKind
    value: str


Value = Union[Const, Temp]


@dataclass(frozen=True)
class TypeField:
    typ: Union[ExtType, AggregateRef]
    count: Optional[int] = None


class TypeDefKind(Enum):
    REGULAR = "regular"
    UNION = "union"
    OPAQUE = "opaque"


@dataclass
class TypeDef:
    name: str
    kind: TypeDefKind
    align: Optional[int] = None
    fields: List[TypeField] = field(default_factory=list)
    union_variants: List[List[TypeField]] = field(default_factory=list)
    opaque_size: Optional[int] = None
    linkage: Linkage = field(default_factory=Linkage)


@dataclass(frozen=True)
class SymbolOffset:
    name: str
    offset: Optional[int] = None


@dataclass(frozen=True)
class DataString:
    value: str


DataItem = Union[SymbolOffset, DataString, Const]


@dataclass(frozen=True)
class DataField:
    typ: Optional[ExtType] = None
    items: List[DataItem] = field(default_factory=list)
    zero_size: Optional[int] = None


@dataclass
class DataDef:
    name: str
    align: Optional[int]
    fields: List[DataField]
    linkage: Linkage = field(default_factory=Linkage)


class ParamKind(Enum):
    REGULAR = "regular"
    ENV = "env"
    VARARG = "vararg"


@dataclass(frozen=True)
class Param:
    kind: ParamKind
    typ: Optional[AbiType] = None
    name: Optional[str] = None


@dataclass(frozen=True)
class PhiArg:
    label: Label
    value: Value


@dataclass(frozen=True)
class Phi:
    dest: Temp
    typ: BaseType
    args: List[PhiArg]


class Opcode(Enum):
    ADD = "add"
    SUB = "sub"
    MUL = "mul"
    DIV = "div"
    NEG = "neg"
    UDIV = "udiv"
    REM = "rem"
    UREM = "urem"
    OR = "or"
    XOR = "xor"
    AND = "and"
    SAR = "sar"
    SHR = "shr"
    SHL = "shl"
    CMP = "cmp"
    CALL = "call"
    COPY = "copy"
    CAST = "cast"
    JMP = "jmp"
    JNZ = "jnz"
    RET = "ret"
    HLT = "hlt"
    BLIT = "blit"
    STORED = "stored"
    STORES = "stores"
    STOREL = "storel"
    STOREW = "storew"
    STOREH = "storeh"
    STOREB = "storeb"


@dataclass(frozen=True)
class CallArg:
    typ: AbiType
    value: Value


@dataclass(frozen=True)
class AssignOp:
    dest: Temp
    typ: BaseType
    op: str
    args: List[Union[Value, Label]]


@dataclass(frozen=True)
class CallInstr:
    dest: Optional[Temp]
    typ: Optional[BaseType]
    callee: Global
    args: List[CallArg]


@dataclass(frozen=True)
class StoreInstr:
    op: Opcode
    value: Value
    addr: Value


@dataclass(frozen=True)
class BlitInstr:
    src: Value
    dst: Value
    size: int


Instruction = Union[AssignOp, CallInstr, StoreInstr, BlitInstr]


@dataclass(frozen=True)
class Jmp:
    label: Label


@dataclass(frozen=True)
class Jnz:
    cond: Value
    if_true: Label
    if_false: Label


@dataclass(frozen=True)
class Ret:
    value: Optional[Value]


@dataclass(frozen=True)
class Hlt:
    pass


Jump = Union[Jmp, Jnz, Ret, Hlt]


@dataclass
class Block:
    label: Label
    phis: List[Phi]
    instrs: List[Instruction]
    jump: Jump


@dataclass
class FuncDef:
    name: str
    ret_type: Optional[AbiType]
    params: List[Param]
    blocks: List[Block]
    linkage: Linkage = field(default_factory=Linkage)


Definition = Union[TypeDef, DataDef, FuncDef]


@dataclass
class Module:
    definitions: List[Definition]
