from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

from .types import (
    AbiType,
    AssignOp,
    BaseType,
    BlitInstr,
    Block,
    CallArg,
    CallInstr,
    Const,
    ConstKind,
    DataDef,
    DataField,
    DataItem,
    DataString,
    ExtType,
    FuncDef,
    Jmp,
    Jnz,
    Jump,
    Label,
    Module,
    Param,
    ParamKind,
    Ret,
    StoreInstr,
    SymbolOffset,
    Temp,
    TypeDef,
    TypeDefKind,
    TypeField,
    Value,
)


@dataclass
class CRenderContext:
    type_defs: Dict[str, TypeDef]
    data_defs: Dict[str, DataDef]
    func_names: Dict[str, str]
    data_names: Dict[str, str]


def render_module_c(module: Module) -> str:
    func_defs = [d for d in module.definitions if isinstance(d, FuncDef)]
    data_defs = [d for d in module.definitions if isinstance(d, DataDef)]
    ctx = CRenderContext(
        type_defs={d.name: d for d in module.definitions if isinstance(d, TypeDef)},
        data_defs={d.name: d for d in data_defs},
        func_names={d.name: sanitize_ident(d.name) for d in func_defs},
        data_names={d.name: sanitize_ident(d.name) for d in data_defs},
    )
    parts = [
        "#include <stdint.h>",
        "#include <string.h>",
        "",
    ]
    parts.extend(render_externs(module, ctx))
    for definition in module.definitions:
        if isinstance(definition, TypeDef):
            parts.append(render_typedef_c(definition))
        elif isinstance(definition, DataDef):
            parts.append(render_datadef_c(definition, ctx))
    for definition in module.definitions:
        if isinstance(definition, FuncDef):
            parts.append(render_funcdef_c(definition, ctx))
    return "\n".join(part for part in parts if part) + "\n"


def render_typedef_c(defn: TypeDef) -> str:
    name = sanitize_ident(defn.name)
    if defn.kind == TypeDefKind.OPAQUE:
        size = defn.opaque_size if defn.opaque_size is not None else 0
        return f"typedef struct {name} {{ uint8_t data[{size}]; }} {name};"
    if defn.kind == TypeDefKind.UNION:
        variants = []
        for idx, fields in enumerate(defn.union_variants):
            members = " ".join(
                render_type_field_c(field, f"f{fidx}") + ";" for fidx, field in enumerate(fields)
            )
            variants.append(f"struct {{ {members} }} v{idx};")
        body = " ".join(variants)
        return f"typedef struct {name} {{ union {{ {body} }} u; }} {name};"
    fields = " ".join(
        render_type_field_c(field, f"f{idx}") + ";" for idx, field in enumerate(defn.fields)
    )
    return f"typedef struct {name} {{ {fields} }} {name};"


def render_type_field_c(field: TypeField, name: str) -> str:
    typ = render_subty_c(field.typ)
    if field.count is not None:
        return f"{typ} {name}[{field.count}]"
    return f"{typ} {name}"


def render_datadef_c(defn: DataDef, ctx: CRenderContext) -> str:
    fields = []
    for field in defn.fields:
        fields.extend(render_data_field_items(field, ctx))
    data_type = "uint8_t"
    name = ctx.data_names.get(defn.name, defn.name)
    return f"static {data_type} {name}[] __attribute__((unused)) = {{ {', '.join(fields)} }};"


def render_data_field_items(field: DataField, ctx: CRenderContext) -> List[str]:
    if field.zero_size is not None:
        return ["0"] * field.zero_size
    if field.typ is None:
        return []
    items: List[str] = []
    if field.typ == ExtType.B:
        for item in field.items:
            if isinstance(item, DataString):
                items.extend(str(b) for b in item.value.encode("ascii"))
            else:
                items.append(render_data_item_c(item, ctx))
        return items
    for item in field.items:
        items.append(render_data_item_c(item, ctx))
    return items


def render_data_item_c(item: DataItem, ctx: CRenderContext) -> str:
    if isinstance(item, DataString):
        return f"{int.from_bytes(item.value.encode('ascii'), 'little')}"
    if isinstance(item, Const):
        return render_const_c(item, ctx)
    if isinstance(item, SymbolOffset):
        return "0"
    raise TypeError(f"Unknown data item: {item}")


def render_funcdef_c(defn: FuncDef, ctx: CRenderContext) -> str:
    ret = "void" if defn.ret_type is None else render_abity_c(defn.ret_type, ctx)
    params = ", ".join(render_param_c(param, ctx) for param in defn.params)
    name = ctx.func_names.get(defn.name, defn.name)
    header = f"{ret} {name}({params})"
    label_ids = {block.label: idx for idx, block in enumerate(defn.blocks)}
    preds = find_predecessors(defn.blocks)
    has_phi = any(block.phis for block in defn.blocks)
    locals_decl = render_locals_c(defn, ctx, has_phi=has_phi)
    blocks: List[str] = []
    for idx, block in enumerate(defn.blocks):
        blocks.append(
            render_block_c(
                block,
                ctx,
                emit_label=idx != 0,
                label_ids=label_ids,
                preds=preds,
                has_phi=has_phi,
            )
        )
    body = "\n".join(blocks)
    return f"{header}\n{{\n{locals_decl}{body}\n}}"


def render_param_c(param: Param, ctx: CRenderContext) -> str:
    if param.kind == ParamKind.VARARG:
        return "..."
    if param.kind == ParamKind.ENV:
        name = sanitize_ident(param.name or "env")
        return f"uint64_t {name}"
    name = sanitize_ident(param.name or "arg")
    typ = render_abity_c(param.typ or BaseType.L, ctx)
    return f"{typ} {name}"


def render_locals_c(func: FuncDef, ctx: CRenderContext, *, has_phi: bool) -> str:
    temps: Dict[str, BaseType] = {}
    used: Dict[str, bool] = {}
    for block in func.blocks:
        for phi in block.phis:
            temps[phi.dest.name] = phi.typ
            for arg in phi.args:
                if isinstance(arg.value, Temp):
                    used[arg.value.name] = True
        for instr in block.instrs:
            if isinstance(instr, AssignOp):
                temps[instr.dest.name] = instr.typ
                for arg in instr.args:
                    if isinstance(arg, Temp):
                        used[arg.name] = True
            elif isinstance(instr, CallInstr) and instr.dest is not None and instr.typ is not None:
                temps[instr.dest.name] = instr.typ
                for arg in instr.args:
                    if isinstance(arg.value, Temp):
                        used[arg.value.name] = True
            elif isinstance(instr, StoreInstr):
                if isinstance(instr.value, Temp):
                    used[instr.value.name] = True
                if isinstance(instr.addr, Temp):
                    used[instr.addr.name] = True
            elif isinstance(instr, BlitInstr):
                if isinstance(instr.src, Temp):
                    used[instr.src.name] = True
                if isinstance(instr.dst, Temp):
                    used[instr.dst.name] = True
        if isinstance(block.jump, Jnz) and isinstance(block.jump.cond, Temp):
            used[block.jump.cond.name] = True
        if isinstance(block.jump, Ret) and isinstance(block.jump.value, Temp):
            used[block.jump.value.name] = True
    lines: List[str] = []
    for param in func.params:
        if param.kind in (ParamKind.REGULAR, ParamKind.ENV) and param.name:
            lines.append(f"    (void){sanitize_ident(param.name)};")
    for name, typ in sorted(temps.items()):
        lines.append(f"    {render_base_type_c(typ)} {sanitize_ident(name)} = 0;")
        if name not in used:
            lines.append(f"    (void){sanitize_ident(name)};")
    if has_phi:
        lines.append("    int __prev = -1;")
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def render_block_c(
    block: Block,
    ctx: CRenderContext,
    *,
    emit_label: bool,
    label_ids: Dict[Label, int],
    preds: Dict[Label, List[Label]],
    has_phi: bool,
) -> str:
    lines: List[str] = []
    if emit_label:
        lines.append(f"{sanitize_ident(block.label)}:")
    if has_phi:
        lines.extend(render_phi_c(block, ctx, label_ids, preds))
    for instr in block.instrs:
        lines.append("    " + render_instruction_c(instr, ctx))
    lines.append(
        "    "
        + render_jump_c(
            block.jump,
            ctx,
            current_label=block.label,
            label_ids=label_ids,
            has_phi=has_phi,
        )
    )
    return "\n".join(lines)


def render_instruction_c(instr, ctx: CRenderContext) -> str:
    if isinstance(instr, AssignOp):
        expr = render_op_expr(instr.op, instr.args, instr.typ, ctx)
        return f"{sanitize_ident(instr.dest.name)} = {expr};"
    if isinstance(instr, CallInstr):
        args = ", ".join(render_call_arg_c(arg, ctx) for arg in instr.args)
        call = f"{ctx.func_names.get(instr.callee, instr.callee)}({args})"
        if instr.dest is None or instr.typ is None:
            return f"{call};"
        return f"{sanitize_ident(instr.dest.name)} = {call};"
    if isinstance(instr, StoreInstr):
        return render_store_c(instr, ctx)
    if isinstance(instr, BlitInstr):
        return (
            f"memmove((void*){render_value_c(instr.dst, ctx)}, "
            f"(const void*){render_value_c(instr.src, ctx)}, {instr.size});"
        )
    raise TypeError(f"Unknown instruction: {instr}")


def render_op_expr(op: str, args: Sequence[Value | Label], typ: BaseType, ctx: CRenderContext) -> str:
    rendered = [render_operand_c(arg, ctx) for arg in args]
    if op == "add":
        return f"({rendered[0]} + {rendered[1]})"
    if op == "sub":
        return f"({rendered[0]} - {rendered[1]})"
    if op == "mul":
        return f"({rendered[0]} * {rendered[1]})"
    if op == "div":
        return f"({rendered[0]} / {rendered[1]})"
    if op == "and":
        return f"({rendered[0]} & {rendered[1]})"
    if op == "or":
        return f"({rendered[0]} | {rendered[1]})"
    if op == "xor":
        return f"({rendered[0]} ^ {rendered[1]})"
    if op == "copy":
        return rendered[0]
    if op == "cast":
        return f"(({render_base_type_c(typ)})({rendered[0]}))"
    if op.startswith("load"):
        return render_load_c(op, rendered[0])
    return f"/* unsupported op {op} */ {rendered[0]}"


def render_load_c(op: str, addr: str) -> str:
    if op in ("loadw", "loadsw", "loaduw"):
        return f"*(uint32_t*)({addr})"
    if op == "loadl":
        return f"*(uint64_t*)({addr})"
    if op == "loads":
        return f"*(float*)({addr})"
    if op == "loadd":
        return f"*(double*)({addr})"
    return f"*(uint64_t*)({addr})"


def render_store_c(instr: StoreInstr, ctx: CRenderContext) -> str:
    addr = render_value_c(instr.addr, ctx)
    value = render_value_c(instr.value, ctx)
    if instr.op.value == "storew":
        return f"*(uint32_t*)({addr}) = {value};"
    if instr.op.value == "storel":
        return f"*(uint64_t*)({addr}) = {value};"
    if instr.op.value == "stored":
        return f"*(double*)({addr}) = {value};"
    if instr.op.value == "stores":
        return f"*(float*)({addr}) = {value};"
    if instr.op.value == "storeb":
        return f"*(uint8_t*)({addr}) = {value};"
    if instr.op.value == "storeh":
        return f"*(uint16_t*)({addr}) = {value};"
    return f"*(uint64_t*)({addr}) = {value};"


def render_jump_c(
    jump: Jump,
    ctx: CRenderContext,
    *,
    current_label: Label,
    label_ids: Dict[Label, int],
    has_phi: bool,
) -> str:
    if isinstance(jump, Jmp):
        if has_phi:
            prev = label_ids[current_label]
            return f"__prev = {prev}; goto {sanitize_ident(jump.label)};"
        return f"goto {sanitize_ident(jump.label)};"
    if isinstance(jump, Jnz):
        if has_phi:
            prev = label_ids[current_label]
            return (
                f"if ({render_value_c(jump.cond, ctx)} != 0) "
                f"{{ __prev = {prev}; goto {sanitize_ident(jump.if_true)}; }} "
                f"else {{ __prev = {prev}; goto {sanitize_ident(jump.if_false)}; }}"
            )
        return (
            f"if ({render_value_c(jump.cond, ctx)} != 0) "
            f"goto {sanitize_ident(jump.if_true)}; "
            f"else goto {sanitize_ident(jump.if_false)};"
        )
    if isinstance(jump, Ret):
        if jump.value is None:
            return "return;"
        return f"return {render_value_c(jump.value, ctx)};"
    raise TypeError(f"Unknown jump: {jump}")


def render_operand_c(value: Value | Label, ctx: CRenderContext) -> str:
    if isinstance(value, str):
        return sanitize_ident(value)
    return render_value_c(value, ctx)


def render_value_c(value: Value, ctx: CRenderContext) -> str:
    if isinstance(value, Temp):
        return sanitize_ident(value.name)
    if isinstance(value, Const):
        return render_const_c(value, ctx)
    raise TypeError(f"Unknown value: {value}")


def render_const_c(const: Const, ctx: CRenderContext) -> str:
    if const.kind == ConstKind.INT:
        return const.value
    if const.kind == ConstKind.SINGLE:
        return const.value
    if const.kind == ConstKind.DOUBLE:
        return const.value
    if const.kind == ConstKind.GLOBAL:
        name = ctx.data_names.get(const.value, sanitize_ident(const.value))
        return f"(uintptr_t){name}"
    if const.kind == ConstKind.THREAD_GLOBAL:
        name = ctx.data_names.get(const.value, sanitize_ident(const.value))
        return f"(uintptr_t){name}"
    raise TypeError(f"Unknown const: {const}")


def render_abity_c(value: AbiType, ctx: CRenderContext) -> str:
    if isinstance(value, str):
        return sanitize_ident(value)
    if isinstance(value, BaseType):
        return render_base_type_c(value)
    return "uint64_t"


def render_subty_c(value: ExtType | str) -> str:
    if isinstance(value, str):
        return value
    if value == ExtType.B:
        return "uint8_t"
    if value == ExtType.H:
        return "uint16_t"
    if value == ExtType.W:
        return "uint32_t"
    if value == ExtType.L:
        return "uint64_t"
    if value == ExtType.S:
        return "float"
    if value == ExtType.D:
        return "double"
    return "uint64_t"


def render_base_type_c(value: BaseType) -> str:
    if value == BaseType.W:
        return "uint32_t"
    if value == BaseType.L:
        return "uint64_t"
    if value == BaseType.S:
        return "float"
    if value == BaseType.D:
        return "double"
    return "uint64_t"


def render_externs(module: Module, ctx: CRenderContext) -> List[str]:
    defined = {d.name for d in module.definitions if isinstance(d, FuncDef)}
    calls: Dict[str, CallInstr] = {}
    for definition in module.definitions:
        if not isinstance(definition, FuncDef):
            continue
        for block in definition.blocks:
            for instr in block.instrs:
                if isinstance(instr, CallInstr):
                    calls.setdefault(instr.callee, instr)
    lines: List[str] = []
    for name, instr in sorted(calls.items()):
        if name in defined:
            continue
        ret = "void" if instr.typ is None else render_base_type_c(instr.typ)
        arg_types = [render_abity_c(arg.typ, ctx) for arg in instr.args]
        args = ", ".join(arg_types) if arg_types else "void"
        lines.append(f"extern {ret} {sanitize_ident(name)}({args});")
    if lines:
        lines.append("")
    return lines


def render_call_arg_c(arg: CallArg, ctx: CRenderContext) -> str:
    value = render_value_c(arg.value, ctx)
    target = render_abity_c(arg.typ, ctx)
    return f"({target}){value}"


def sanitize_ident(name: str) -> str:
    if not name:
        return "_"
    sanitized = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in name)
    if sanitized[0].isdigit():
        sanitized = "_" + sanitized
    return sanitized


def find_predecessors(blocks: Sequence[Block]) -> Dict[Label, List[Label]]:
    preds: Dict[Label, List[Label]] = {block.label: [] for block in blocks}
    for block in blocks:
        jump = block.jump
        if isinstance(jump, Jmp):
            preds[jump.label].append(block.label)
        elif isinstance(jump, Jnz):
            preds[jump.if_true].append(block.label)
            preds[jump.if_false].append(block.label)
    return preds


def render_phi_c(
    block: Block,
    ctx: CRenderContext,
    label_ids: Dict[Label, int],
    preds: Dict[Label, List[Label]],
) -> List[str]:
    if not block.phis:
        return []
    lines: List[str] = []
    pred_ids = {label: label_ids[label] for label in preds.get(block.label, [])}
    for phi in block.phis:
        for idx, arg in enumerate(phi.args):
            pred_id = pred_ids.get(arg.label)
            if pred_id is None:
                continue
            value = render_value_c(arg.value, ctx)
            target = sanitize_ident(phi.dest.name)
            if idx == 0:
                lines.append(f"    if (__prev == {pred_id}) {target} = {value};")
            else:
                lines.append(f"    else if (__prev == {pred_id}) {target} = {value};")
    if lines:
        lines.append("    else { /* no phi match */ }")
    return lines
