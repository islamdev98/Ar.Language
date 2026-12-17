# -*- coding: utf-8 -*-
"""آلة ar الافتراضية ذات المكدس.

الـ VM تنفذ bytecode الخاص باللغة، وتستخدم فقط الدوال العربية الموجودة في
``runtime`` كجسر مؤقت للمكتبة القياسية وواجهات النظام.
"""
from __future__ import annotations

import importlib
import operator
from dataclasses import dataclass, field
from typing import Any

from . import runtime
from .bytecode import Code, Instruction


class ArRuntimeError(RuntimeError):
    def __init__(self, message: str, *, filename: str = "", instruction: Instruction | None = None, frames: list[str] | None = None):
        self.filename, self.instruction, self.frames = filename, instruction, frames or []
        where = f"{filename}: السطر {instruction.line}، العمود {instruction.col}: " if filename and instruction else ""
        trace = "\n".join(f"  في {name}" for name in reversed(self.frames))
        super().__init__(where + message + ("\nتتبّع التنفيذ:\n" + trace if trace else ""))


@dataclass
class Frame:
    code: Code
    globals: dict[str, Any]
    parent: "Frame | None" = None
    locals: dict[str, Any] = field(default_factory=dict)
    stack: list[Any] = field(default_factory=list)
    ip: int = 0

    def get(self, name: str) -> Any:
        frame: Frame | None = self
        while frame is not None:
            if name in frame.locals: return frame.locals[name]
            frame = frame.parent
        if name in self.globals: return self.globals[name]
        raise NameError(f"الاسم '{name}' غير معرّف")


@dataclass
class ArFunction:
    code: Code
    closure: Frame
    defaults: list[Any] = field(default_factory=list)
    vm: "VM | None" = None

    def __get__(self, instance, owner):
        if instance is None:
            return self
        return BoundArFunction(self, instance)


@dataclass
class BoundArFunction:
    function: ArFunction
    instance: Any

    def __call__(self, *args, **kwargs):
        if self.function.vm is None:
            raise RuntimeError("دالة VM بلا آلة تنفيذ")
        return self.function.vm.call(self.function, [self.instance, *args], dict(kwargs), self.function.closure, Instruction("CALL"))


_BIN = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv, "//": operator.floordiv,
        "%": operator.mod, "**": operator.pow, "&": operator.and_, "|": operator.or_, "^": operator.xor,
        "<<": operator.lshift, ">>": operator.rshift}
_CMP = {"==": operator.eq, "!=": operator.ne, "<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
        "in": lambda a, b: a in b, "not in": lambda a, b: a not in b, "is": operator.is_, "is not": operator.is_not}


class VM:
    def __init__(self, *, filename: str = ""):
        self.filename = filename
        self.frames: list[Frame] = []
        self.globals = {name: getattr(runtime, name) for name in runtime.__all__}
        self.globals["__name__"] = "__main__"
        self.globals["__file__"] = filename

    def run(self, code: Code, namespace: dict[str, Any] | None = None) -> dict[str, Any]:
        if namespace: self.globals.update(namespace)
        # مساحة أسماء الوحدة هي المساحة العامة التي نعيدها للمضيف.
        self.execute(Frame(code, self.globals, locals=self.globals))
        return self.globals

    def call(self, func: Any, args: list[Any], kwargs: dict[str, Any], caller: Frame, instruction: Instruction) -> Any:
        if isinstance(func, BoundArFunction):
            return self.call(func.function, [func.instance, *args], kwargs, caller, instruction)
        if isinstance(func, ArFunction):
            params = func.code.params
            if len(args) + len(kwargs) > len(params): raise TypeError(f"عدد معاملات زائد للدالة '{func.code.name}'")
            values = list(args)
            for name in params[len(values):]:
                if name in kwargs: values.append(kwargs.pop(name))
                elif len(params) - len(values) <= len(func.defaults): values.append(func.defaults[len(values) - (len(params) - len(func.defaults))])
                else: raise TypeError(f"المعامل '{name}' مطلوب للدالة '{func.code.name}'")
            if kwargs: raise TypeError(f"معامل غير معروف: {next(iter(kwargs))}")
            frame = Frame(func.code, self.globals, func.closure, dict(zip(params, values)))
            return self.execute(frame)
        return func(*args, **kwargs)

    def execute(self, frame: Frame) -> Any:
        self.frames.append(frame)
        try:
            while frame.ip < len(frame.code.instructions):
                ins = frame.code.instructions[frame.ip]; frame.ip += 1; s = frame.stack
                try:
                    op = ins.op
                    if op == "CONST": s.append(ins.arg)
                    elif op == "POP": s.pop()
                    elif op == "DUP": s.append(s[-1])
                    elif op == "LOAD": s.append(frame.get(ins.arg))
                    elif op == "STORE": frame.locals[ins.arg] = s.pop()
                    elif op == "DELETE": del frame.locals[ins.arg]
                    elif op == "GET_ATTR": s.append(getattr(s.pop(), ins.arg))
                    elif op == "SET_ATTR": obj = s.pop(); value = s.pop(); setattr(obj, ins.arg, value)
                    elif op == "GET_ITEM": key = s.pop(); s.append(s.pop()[key])
                    elif op == "SET_ITEM": key = s.pop(); obj = s.pop(); value = s.pop(); obj[key] = value
                    elif op == "SLICE": step, upper, lower = s.pop(), s.pop(), s.pop(); s.append(slice(lower, upper, step))
                    elif op == "BUILD_LIST":
                        values = s[-ins.arg:] if ins.arg else []
                        if ins.arg: del s[len(s)-ins.arg:]
                        s.append(values)
                    elif op == "BUILD_TUPLE": values = s[-ins.arg:] if ins.arg else []; del s[len(s)-ins.arg:]; s.append(tuple(values))
                    elif op == "BUILD_SET": values = s[-ins.arg:] if ins.arg else []; del s[len(s)-ins.arg:]; s.append(set(values))
                    elif op == "BUILD_DICT":
                        values = s[-2 * ins.arg:] if ins.arg else []; del s[len(s)-2 * ins.arg:]; s.append(dict(zip(values[::2], values[1::2])))
                    elif op == "UNPACK":
                        values = list(s.pop())
                        if len(values) != ins.arg: raise ValueError(f"متوقع {ins.arg} قيمة عند التفكيك، وجدت {len(values)}")
                        s.extend(values)
                    elif op == "BINARY": b, a = s.pop(), s.pop(); s.append(_BIN[ins.arg](a, b))
                    elif op == "UNARY": a = s.pop(); s.append({"+": operator.pos, "-": operator.neg, "~": operator.invert, "not": operator.not_}[ins.arg](a))
                    elif op == "COMPARE": b, a = s.pop(), s.pop(); s.append(_CMP[ins.arg](a, b))
                    elif op == "JUMP": frame.ip = ins.arg
                    elif op == "JUMP_IF_FALSE":
                        if not s.pop(): frame.ip = ins.arg
                    elif op == "JUMP_IF_TRUE":
                        if s.pop(): frame.ip = ins.arg
                    elif op == "JUMP_IF_FALSE_KEEP":
                        if not s[-1]: frame.ip = ins.arg
                    elif op == "JUMP_IF_TRUE_KEEP":
                        if s[-1]: frame.ip = ins.arg
                    elif op == "ITER": s.append(iter(s.pop()))
                    elif op == "FOR_ITER":
                        try: s.append(next(s[-1]))
                        except StopIteration: s.pop(); frame.ip = ins.arg
                    elif op == "CALL":
                        count, names = ins.arg; kw_values = [s.pop() for _ in names][::-1]; args = [s.pop() for _ in range(count)][::-1]; func = s.pop()
                        s.append(self.call(func, args, dict(zip(names, kw_values)), frame, ins))
                    elif op == "MAKE_FUNCTION":
                        defaults = [s.pop() for _ in range(ins.arg.defaults)][::-1]; s.append(ArFunction(ins.arg, frame, defaults, self))
                    elif op == "MAKE_CLASS":
                        name, body, count = ins.arg; bases = tuple([s.pop() for _ in range(count)][::-1]) or (object,)
                        class_frame = Frame(body, self.globals, frame); self.execute(class_frame); s.append(type(name, bases, class_frame.locals))
                    elif op == "IMPORT": module, target = ins.arg; frame.locals[target] = importlib.import_module(module)
                    elif op == "IMPORT_FROM": module, name, target = ins.arg; frame.locals[target] = getattr(importlib.import_module(module), name)
                    elif op == "FSTRING":
                        scope = dict(self.globals); chain: list[Frame] = []; cur: Frame | None = frame
                        while cur: chain.append(cur); cur = cur.parent
                        for item in reversed(chain): scope.update(item.locals)
                        s.append(eval(ins.arg, {"__builtins__": {}}, scope))
                    elif op == "RAISE_ASSERT": raise AssertionError(s.pop())
                    elif op == "RETURN": return s.pop()
                    else: raise RuntimeError(f"تعليمة غير معروفة: {op}")
                except Exception as exc:
                    if isinstance(exc, ArRuntimeError): raise
                    raise ArRuntimeError(str(exc), filename=self.filename, instruction=ins, frames=[f.code.name for f in self.frames]) from exc
            return None
        finally:
            self.frames.pop()
