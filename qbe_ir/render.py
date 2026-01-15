from __future__ import annotations

from typing import List, Union

from .types import (
    AbiType,
    AggregateRef,
    AssignOp,
    BlitInstr,
    Block,
    CallInstr,
    Const,
    ConstKind,
    DataDef,
    DataField,
    DataItem,
    DataString,
    Definition,
    ExtType,
    FuncDef,
    Jmp,
    Jnz,
    Jump,
    Label,
    Linkage,
    Module,
    Param,
    ParamKind,
    Ret,
    Hlt,
    StoreInstr,
    SymbolOffset,
    Temp,
    TypeDef,
    TypeDefKind,
    TypeField,
    Value,
)


def render_module(module: Module) -> str:
    parts: List[str] = []
    for definition in module.definitions:
        parts.append(render_definition(definition))
    return "\n\n".join(parts) + "\n"


def render_definition(definition: Definition) -> str:
    if isinstance(definition, TypeDef):
        return render_typedef(definition)
    if isinstance(definition, DataDef):
        return render_datadef(definition)
    if isinstance(definition, FuncDef):
        return render_funcdef(definition)
    raise TypeError(f"Unknown definition: {definition}")


def render_linkage(linkage: Linkage) -> str:
    lines: List[str] = []
    if linkage.export:
        lines.append("export")
    if linkage.thread:
        lines.append("thread")
    if linkage.section is not None:
        section = linkage.section
        if section.flags is None:
            lines.append(f"section {quote_string(section.name)}")
        else:
            lines.append(f"section {quote_string(section.name)} {quote_string(section.flags)}")
    return "\n".join(lines)


def render_typedef(defn: TypeDef) -> str:
    header = f"type :{defn.name} ="
    align = f" align {defn.align}" if defn.align is not None else ""
    if defn.kind == TypeDefKind.OPAQUE:
        if defn.opaque_size is None:
            raise ValueError("Opaque type missing size")
        body = f"{{ {defn.opaque_size} }}"
    elif defn.kind == TypeDefKind.UNION:
        variants = " ".join(f"{{ {render_type_fields(v)} }}" for v in defn.union_variants)
        body = f"{{ {variants} }}"
    else:
        body = f"{{ {render_type_fields(defn.fields)} }}"
    linkage = render_linkage(defn.linkage)
    if linkage:
        return f"{linkage}\n{header}{align} {body}"
    return f"{header}{align} {body}"


def render_type_fields(fields: List[TypeField]) -> str:
    rendered: List[str] = []
    for field in fields:
        typ = render_subty(field.typ)
        if field.count is not None:
            rendered.append(f"{typ} {field.count}")
        else:
            rendered.append(typ)
    return ", ".join(rendered)


def render_datadef(defn: DataDef) -> str:
    header = f"data ${defn.name} ="
    align = f" align {defn.align}" if defn.align is not None else ""
    fields = ", ".join(render_data_field(field) for field in defn.fields)
    linkage = render_linkage(defn.linkage)
    if linkage:
        return f"{linkage}\n{header}{align} {{ {fields} }}"
    return f"{header}{align} {{ {fields} }}"


def render_data_field(field: DataField) -> str:
    if field.zero_size is not None:
        return f"z {field.zero_size}"
    if field.typ is None:
        return ""
    items = " ".join(render_data_item(item) for item in field.items)
    return f"{field.typ.value} {items}".rstrip()


def render_data_item(item: DataItem) -> str:
    if isinstance(item, SymbolOffset):
        if item.offset is None:
            return f"${item.name}"
        return f"${item.name}+{item.offset}"
    if isinstance(item, DataString):
        return quote_string(item.value)
    if isinstance(item, Const):
        return render_const(item)
    raise TypeError(f"Unknown data item: {item}")


def render_funcdef(defn: FuncDef) -> str:
    linkage = render_linkage(defn.linkage)
    ret = f"{render_abity(defn.ret_type)} " if defn.ret_type is not None else ""
    params = ", ".join(render_param(param) for param in defn.params)
    header = f"function {ret}${defn.name}({params}) {{"
    blocks = "\n".join(render_block(block) for block in defn.blocks)
    if linkage:
        return f"{linkage}\n{header}\n{blocks}\n}}"
    return f"{header}\n{blocks}\n}}"


def render_param(param: Param) -> str:
    if param.kind == ParamKind.VARARG:
        return "..."
    if param.kind == ParamKind.ENV:
        return f"env %{param.name}"
    return f"{render_abity(param.typ)} %{param.name}"


def render_block(block: Block) -> str:
    lines = [f"@{block.label.name}"]
    for phi in block.phis:
        lines.append(render_phi(phi))
    for instr in block.instrs:
        lines.append(render_instruction(instr))
    lines.append(render_jump(block.jump))
    return "\n".join(lines)


def render_phi(phi) -> str:
    args = ", ".join(f"@{arg.label.name} {render_value(arg.value)}" for arg in phi.args)
    return f"%{phi.dest.name} ={phi.typ.value} phi {args}"


def render_instruction(instr) -> str:
    if isinstance(instr, AssignOp):
        args = ", ".join(render_operand(arg) for arg in instr.args)
        return f"%{instr.dest.name} ={instr.typ.value} {instr.op} {args}"
    if isinstance(instr, CallInstr):
        args = ", ".join(f"{render_abity(arg.typ)} {render_value(arg.value)}" for arg in instr.args)
        call = f"call ${instr.callee.name}({args})"
        if instr.dest is None or instr.typ is None:
            return call
        return f"%{instr.dest.name} ={instr.typ.value} {call}"
    if isinstance(instr, StoreInstr):
        return f"{instr.op.value} {render_value(instr.value)}, {render_value(instr.addr)}"
    if isinstance(instr, BlitInstr):
        return f"blit {render_value(instr.src)}, {render_value(instr.dst)}, {instr.size}"
    raise TypeError(f"Unknown instruction: {instr}")


def render_jump(jump: Jump) -> str:
    if isinstance(jump, Jmp):
        return f"jmp @{jump.label.name}"
    if isinstance(jump, Jnz):
        return f"jnz {render_value(jump.cond)}, @{jump.if_true.name}, @{jump.if_false.name}"
    if isinstance(jump, Ret):
        if jump.value is None:
            return "ret"
        return f"ret {render_value(jump.value)}"
    if isinstance(jump, Hlt):
        return "hlt"
    raise TypeError(f"Unknown jump: {jump}")


def render_operand(value: Union[Value, Label]) -> str:
    if isinstance(value, Label):
        return f"@{value.name}"
    return render_value(value)


def render_value(value: Value) -> str:
    if isinstance(value, Temp):
        return f"%{value.name}"
    if isinstance(value, Const):
        return render_const(value)
    raise TypeError(f"Unknown value: {value}")


def render_const(const: Const) -> str:
    if const.kind == ConstKind.INT:
        return const.value
    if const.kind == ConstKind.SINGLE:
        return f"s_{const.value}"
    if const.kind == ConstKind.DOUBLE:
        return f"d_{const.value}"
    if const.kind == ConstKind.GLOBAL:
        return f"${const.value}"
    if const.kind == ConstKind.THREAD_GLOBAL:
        return f"thread ${const.value}"
    raise TypeError(f"Unknown const: {const}")


def render_abity(value: AbiType) -> str:
    if isinstance(value, AggregateRef):
        return f":{value.name}"
    return value.value


def render_subty(value: Union[ExtType, AggregateRef]) -> str:
    if isinstance(value, AggregateRef):
        return f":{value.name}"
    return value.value


def quote_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("\"", "\\\"")
    return f"\"{escaped}\""
