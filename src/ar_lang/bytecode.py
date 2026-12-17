# -*- coding: utf-8 -*-
"""الـ backend المستقل الأول للغة ar: AST إلى bytecode قابل للحفظ.

لا تعتمد هذه الوحدة على ``compile`` أو ``exec``.  الـ VM في :mod:`ar_lang.vm`
تنفذ التعليمات الناتجة مباشرة.  صيغة ``.arbc`` هي JSON مقروءة ومُرقّمة، كي
تكون مستقرة وقابلة للفحص قبل نقل وقت التشغيل إلى Rust.
"""

from __future__ import annotations

import ast as py_ast
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import ast_nodes as A
from .keywords import map_attr, map_kwarg

FORMAT = "arbc"
VERSION = 1


@dataclass
class Instruction:
    op: str
    arg: Any = None
    line: int = 1
    col: int = 1


@dataclass
class Code:
    name: str
    instructions: list[Instruction] = field(default_factory=list)
    params: list[str] = field(default_factory=list)
    defaults: int = 0


class CompileError(Exception):
    pass


class Compiler:
    def __init__(self, name: str = "<module>"):
        self.code = Code(name=name)
        self.loops: list[dict[str, Any]] = []

    def emit(self, op: str, arg: Any = None, node: A.Node | None = None) -> int:
        span = getattr(node, "span", None)
        self.code.instructions.append(Instruction(op, arg, span.line if span else 1, span.col if span else 1))
        return len(self.code.instructions) - 1

    def patch(self, at: int, target: int) -> None:
        self.code.instructions[at].arg = target

    def compile(self, module: A.Module) -> Code:
        self.body(module.body)
        self.emit("CONST", None, module)
        self.emit("RETURN", None, module)
        return self.code

    def body(self, body: list[A.Stmt]) -> None:
        for stmt in body:
            self.stmt(stmt)

    def stmt(self, node: A.Stmt) -> None:
        if isinstance(node, A.ExprStmt):
            self.expr(node.value); self.emit("POP", node=node)
        elif isinstance(node, (A.Assign, A.AnnAssign)):
            value = node.value if isinstance(node, A.Assign) else node.value
            if value is None:
                return
            self.expr(value)
            targets = node.targets if isinstance(node, A.Assign) else [node.target]
            for i, target in enumerate(targets):
                if i + 1 < len(targets): self.emit("DUP", node=node)
                self.store(target, node)
        elif isinstance(node, A.AugAssign):
            self.load_target(node.target); self.expr(node.value); self.emit("BINARY", node.op, node); self.store(node.target, node)
        elif isinstance(node, A.Return):
            if node.value is None: self.emit("CONST", None, node)
            else: self.expr(node.value)
            self.emit("RETURN", node=node)
        elif isinstance(node, A.Pass):
            return
        elif isinstance(node, A.Delete):
            for target in node.targets:
                if isinstance(target, A.Name): self.emit("DELETE", target.id, target)
                else: raise CompileError("الحذف مدعوم للأسماء فقط في الـ VM حاليًا")
        elif isinstance(node, A.Assert):
            self.expr(node.test); ok = self.emit("JUMP_IF_TRUE", None, node)
            if node.msg is None: self.emit("CONST", "فشل التحقق", node)
            else: self.expr(node.msg)
            self.emit("RAISE_ASSERT", node=node); self.patch(ok, len(self.code.instructions))
        elif isinstance(node, A.If):
            self.expr(node.test); otherwise = self.emit("JUMP_IF_FALSE", None, node)
            self.body(node.body); end = self.emit("JUMP", None, node)
            self.patch(otherwise, len(self.code.instructions)); self.body(node.orelse); self.patch(end, len(self.code.instructions))
        elif isinstance(node, A.While):
            start = len(self.code.instructions); self.expr(node.test)
            finish = self.emit("JUMP_IF_FALSE", None, node)
            loop = {"breaks": [], "continue": start}; self.loops.append(loop)
            self.body(node.body); self.emit("JUMP", start, node)
            end = len(self.code.instructions); self.patch(finish, end)
            self.body(node.orelse)
            end = len(self.code.instructions)
            for place in loop["breaks"]: self.patch(place, end)
            self.loops.pop()
        elif isinstance(node, A.For):
            self.expr(node.iter); self.emit("ITER", node=node); start = len(self.code.instructions)
            finish = self.emit("FOR_ITER", None, node); self.store(node.target, node)
            loop = {"breaks": [], "continue": start}; self.loops.append(loop)
            self.body(node.body); self.emit("JUMP", start, node)
            end = len(self.code.instructions); self.patch(finish, end)
            self.body(node.orelse)
            end = len(self.code.instructions)
            for place in loop["breaks"]: self.patch(place, end)
            self.loops.pop()
        elif isinstance(node, A.Break):
            if not self.loops: raise CompileError("كسر خارج حلقة")
            self.loops[-1]["breaks"].append(self.emit("JUMP", None, node))
        elif isinstance(node, A.Continue):
            if not self.loops: raise CompileError("استمرار خارج حلقة")
            self.emit("JUMP", self.loops[-1]["continue"], node)
        elif isinstance(node, A.FunctionDef):
            nested = Compiler(node.name)
            nested.code.params = [p.name for p in node.params]
            nested.code.defaults = sum(p.default is not None for p in node.params)
            nested.body(node.body); nested.emit("CONST", None, node); nested.emit("RETURN", node=node)
            for p in node.params:
                if p.default is not None: self.expr(p.default)
            self.emit("MAKE_FUNCTION", nested.code, node); self.emit("STORE", node.name, node)
        elif isinstance(node, A.ClassDef):
            nested = Compiler(node.name); nested.body(node.body); nested.emit("CONST", None, node); nested.emit("RETURN", node=node)
            for base in node.bases: self.expr(base)
            self.emit("MAKE_CLASS", (node.name, nested.code, len(node.bases)), node); self.emit("STORE", node.name, node)
        elif isinstance(node, A.Import):
            for alias in node.names: self.emit("IMPORT", (alias.py_name, alias.asname or alias.name), node)
        elif isinstance(node, A.ImportFrom):
            for alias in node.names: self.emit("IMPORT_FROM", (node.py_module, alias.py_name, alias.asname or alias.name), node)
        elif isinstance(node, (A.Global, A.Nonlocal)):
            return
        else:
            raise CompileError(f"الجملة {type(node).__name__} غير مدعومة بعد في الـ VM")

    def store(self, target: A.Expr, node: A.Node) -> None:
        if isinstance(target, A.Name): self.emit("STORE", target.id, target)
        elif isinstance(target, A.Attribute):
            self.expr(target.value); self.emit("SET_ATTR", map_attr(target.attr), target)
        elif isinstance(target, A.Subscript):
            self.expr(target.value); self.expr(target.slice); self.emit("SET_ITEM", node=node)
        elif isinstance(target, (A.Tuple, A.List)):
            self.emit("UNPACK", len(target.elts), target)
            for item in reversed(target.elts): self.store(item, target)
        else: raise CompileError("هدف الإسناد غير مدعوم في الـ VM")

    def load_target(self, target: A.Expr) -> None:
        self.expr(target)

    def expr(self, node: A.Expr) -> None:
        if isinstance(node, A.Name): self.emit("LOAD", node.id, node)
        elif isinstance(node, A.Literal):
            if node.kind == "str":
                if node.is_fstring: self.emit("FSTRING", node.raw, node)
                else:
                    try: value = py_ast.literal_eval(node.raw) if node.raw else node.value
                    except (SyntaxError, ValueError): value = node.value
                    self.emit("CONST", value, node)
            else: self.emit("CONST", node.value, node)
        elif isinstance(node, A.Attribute): self.expr(node.value); self.emit("GET_ATTR", map_attr(node.attr), node)
        elif isinstance(node, A.Subscript): self.expr(node.value); self.expr(node.slice); self.emit("GET_ITEM", node=node)
        elif isinstance(node, A.Slice):
            for part in (node.lower, node.upper, node.step):
                if part is None: self.emit("CONST", None, node)
                else: self.expr(part)
            self.emit("SLICE", node=node)
        elif isinstance(node, A.Call):
            self.expr(node.func)
            for arg in node.args:
                if isinstance(arg, A.Starred): self.expr(arg.value); self.emit("EXPAND_ARGS", node=arg)
                else: self.expr(arg)
            names = []
            for kw in node.keywords:
                if kw.name is None: raise CompileError("**kwargs غير مدعومة في الـ VM حاليًا")
                names.append(map_kwarg(kw.name)); self.expr(kw.value)
            self.emit("CALL", (len(node.args), names), node)
        elif isinstance(node, A.BinOp): self.expr(node.left); self.expr(node.right); self.emit("BINARY", node.op, node)
        elif isinstance(node, A.UnaryOp): self.expr(node.operand); self.emit("UNARY", node.op, node)
        elif isinstance(node, A.BoolOp):
            self.expr(node.values[0])
            for value in node.values[1:]:
                jump = self.emit("JUMP_IF_FALSE_KEEP" if node.op == "and" else "JUMP_IF_TRUE_KEEP", None, node)
                self.emit("POP", node=node); self.expr(value); self.patch(jump, len(self.code.instructions))
        elif isinstance(node, A.Compare):
            # تقييم كل مقارنة مستقل؛ هذا يحافظ على النتيجة المنطقية الواضحة.
            self.expr(node.left)
            for comp, op in zip(node.comparators, node.ops): self.expr(comp); self.emit("COMPARE", op, node)
        elif isinstance(node, A.IfExp):
            self.expr(node.test); other = self.emit("JUMP_IF_FALSE", None, node); self.expr(node.body); end = self.emit("JUMP", None, node)
            self.patch(other, len(self.code.instructions)); self.expr(node.orelse); self.patch(end, len(self.code.instructions))
        elif isinstance(node, (A.List, A.Tuple, A.Set)):
            for value in node.elts: self.expr(value)
            self.emit({A.List: "BUILD_LIST", A.Tuple: "BUILD_TUPLE", A.Set: "BUILD_SET"}[type(node)], len(node.elts), node)
        elif isinstance(node, A.Dict):
            if any(key is None for key in node.keys): raise CompileError("دمج القواميس غير مدعوم في الـ VM حاليًا")
            for key, value in zip(node.keys, node.values): self.expr(key); self.expr(value)
            self.emit("BUILD_DICT", len(node.keys), node)
        else: raise CompileError(f"التعبير {type(node).__name__} غير مدعوم في الـ VM")


def compile_module(module: A.Module, *, name: str = "<module>") -> Code:
    compiler = Compiler(name)
    return compiler.compile(module)


def _encode_arg(value: Any) -> Any:
    if isinstance(value, Code): return {"$code": _code_to_data(value)}
    if isinstance(value, tuple): return {"$tuple": [_encode_arg(v) for v in value]}
    return value


def _decode_arg(value: Any) -> Any:
    if isinstance(value, dict) and "$code" in value: return _code_from_data(value["$code"])
    if isinstance(value, dict) and "$tuple" in value: return tuple(_decode_arg(v) for v in value["$tuple"])
    return value


def _code_to_data(code: Code) -> dict[str, Any]:
    return {"name": code.name, "params": code.params, "defaults": code.defaults,
            "instructions": [{"op": i.op, "arg": _encode_arg(i.arg), "line": i.line, "col": i.col} for i in code.instructions]}


def _code_from_data(data: dict[str, Any]) -> Code:
    return Code(data["name"], [Instruction(i["op"], _decode_arg(i.get("arg")), i.get("line", 1), i.get("col", 1)) for i in data["instructions"]], data.get("params", []), data.get("defaults", 0))


def dump(code: Code, path: str | Path) -> None:
    payload = {"format": FORMAT, "version": VERSION, "code": _code_to_data(code)}
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load(path: str | Path) -> Code:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("format") != FORMAT or payload.get("version") != VERSION: raise ValueError("ملف bytecode غير متوافق")
    return _code_from_data(payload["code"])
