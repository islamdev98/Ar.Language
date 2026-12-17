# -*- coding: utf-8 -*-
"""التحليل الدلالي (Semantic Analysis) للغة ar (ltc).

يتحقق من:
- تعريف الأسماء قبل الاستخدام (مع اقتراحات تصحيح عربية).
- النطاقات: الملف، الدوال، الأصناف، الإغلاقات (closures)، الفهم الضمني.
- صحة الأماكن: return/break/continue/yield داخل السياق المناسب.
- الاستيراد الشامل داخل الدوال (غير مسموح).
- إعادة تعريف الدوال/الأصناف (تحذير AR202).
"""

from __future__ import annotations

import builtins
import difflib
from dataclasses import dataclass, field

from . import ast_nodes as A
from . import runtime
from .diagnostics import (
    AR_BREAK_OUTSIDE_LOOP,
    AR_CONTINUE_OUTSIDE_LOOP,
    AR_DUPLICATE_DEFINITION,
    AR_INVALID_IMPORT,
    AR_RETURN_OUTSIDE_FUNCTION,
    AR_UNDEFINED_NAME,
    AR_YIELD_OUTSIDE_FUNCTION,
    Diagnostic,
)
from .normalize import normalize_word

PYTHON_BUILTIN_NAMES = set(dir(builtins)) | set(runtime.__all__) | {
    "__name__", "__file__", "__doc__", "__package__",
}


class Scope:
    def __init__(self, kind: str, parent: "Scope | None" = None):
        self.kind = kind  # module | function | class | comprehension | lambda
        self.parent = parent
        self.locals: set[str] = set()
        self.definitions: dict[str, str] = {}  # name -> function/class/import/variable
        self.has_star_import = False


@dataclass
class SemanticResult:
    diagnostics: list[Diagnostic] = field(default_factory=list)

    @property
    def errors(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "error"]

    @property
    def warnings(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "warning"]


class SemanticAnalyzer:
    def __init__(self, filename: str = ""):
        self.filename = filename
        self.diagnostics: list[Diagnostic] = []
        self._in_function = False
        self._loop_depth = 0
        self._module_scope: Scope | None = None

    # ------------------------------------------------------------------
    # الإبلاغ
    # ------------------------------------------------------------------
    def _report(self, code: str, message: str, node, *, severity: str = "error", hint: str | None = None):
        span = getattr(node, "span", None)
        line = span.line if span else 1
        col = span.col if span else 1
        end_line = span.end_line if span else None
        end_col = span.end_col if span else None
        self.diagnostics.append(
            Diagnostic(
                code=code,
                message=message,
                line=line,
                col=col,
                end_line=end_line,
                end_col=end_col,
                severity=severity,
                hint=hint,
                filename=self.filename,
            )
        )

    # ------------------------------------------------------------------
    # جمع التعريفات في نطاق
    # ------------------------------------------------------------------
    def _bind(self, scope: Scope, name: str, kind: str = "variable", node=None, *, warn_duplicate: bool = False):
        if warn_duplicate and kind in ("function", "class") and scope.definitions.get(name) == kind:
            label = "الدالة" if kind == "function" else "الصنف"
            self._report(
                AR_DUPLICATE_DEFINITION,
                f"{label} '{name}' معرّفة أكثر من مرة في نفس النطاق",
                node,
                severity="warning",
                hint="أعد تسمية النسخة الثانية أو احذف القديمة",
            )
        scope.locals.add(name)
        scope.definitions.setdefault(name, kind)
        if kind in ("function", "class"):
            scope.definitions[name] = kind

    def _bind_target(self, target: A.Expr, scope: Scope, kind: str = "variable"):
        if isinstance(target, A.Name):
            self._bind(scope, target.id, kind)
        elif isinstance(target, (A.Tuple, A.List)):
            for elt in target.elts:
                self._bind_target(elt, scope, kind)
        elif isinstance(target, A.Starred):
            self._bind_target(target.value, scope, kind)

    def _collect(self, stmts: list[A.Stmt], scope: Scope, is_module: bool = False):
        for stmt in stmts:
            self._collect_stmt(stmt, scope, is_module)

    def _collect_stmt(self, stmt: A.Stmt, scope: Scope, is_module: bool):
        if isinstance(stmt, A.FunctionDef):
            self._bind(scope, stmt.name, "function", stmt, warn_duplicate=True)
        elif isinstance(stmt, A.ClassDef):
            self._bind(scope, stmt.name, "class", stmt, warn_duplicate=True)
        elif isinstance(stmt, A.Assign):
            for t in stmt.targets:
                self._bind_target(t, scope)
        elif isinstance(stmt, (A.AnnAssign, A.AugAssign)):
            self._bind_target(stmt.target, scope)
        elif isinstance(stmt, A.For):
            self._bind_target(stmt.target, scope)
            self._collect(stmt.body, scope, is_module)
            self._collect(stmt.orelse, scope, is_module)
        elif isinstance(stmt, A.While):
            self._collect(stmt.body, scope, is_module)
            self._collect(stmt.orelse, scope, is_module)
        elif isinstance(stmt, A.If):
            self._collect(stmt.body, scope, is_module)
            self._collect(stmt.orelse, scope, is_module)
        elif isinstance(stmt, A.Try):
            self._collect(stmt.body, scope, is_module)
            for handler in stmt.handlers:
                if handler.name:
                    self._bind(scope, handler.name, "variable")
                self._collect(handler.body, scope, is_module)
            self._collect(stmt.orelse, scope, is_module)
            self._collect(stmt.finalbody, scope, is_module)
        elif isinstance(stmt, A.With):
            for item in stmt.items:
                if item.optional_vars is not None:
                    self._bind_target(item.optional_vars, scope)
            self._collect(stmt.body, scope, is_module)
        elif isinstance(stmt, A.Import):
            for alias in stmt.names:
                if alias.asname:
                    self._bind(scope, alias.asname, "import")
                else:
                    self._bind(scope, alias.name.split(".")[0], "import")
        elif isinstance(stmt, A.ImportFrom):
            for alias in stmt.names:
                if alias.name == "*":
                    if is_module:
                        scope.has_star_import = True
                else:
                    self._bind(scope, alias.asname or alias.py_name or alias.name, "import")

    # ------------------------------------------------------------------
    # البحث عن الأسماء
    # ------------------------------------------------------------------
    @staticmethod
    def _step_out(scope: Scope) -> Scope | None:
        nxt = scope.parent
        if nxt is not None and nxt.kind == "class" and scope.kind in ("function", "comprehension", "lambda"):
            nxt = nxt.parent
        return nxt

    def _resolve(self, name: str, scope: Scope) -> Scope | None:
        cur: Scope | None = scope
        while cur is not None:
            if name in cur.locals:
                return cur
            cur = self._step_out(cur)
        return None

    def _visible_names(self, scope: Scope) -> set[str]:
        names: set[str] = set()
        cur: Scope | None = scope
        while cur is not None:
            names.update(cur.locals)
            cur = self._step_out(cur)
        names.update(PYTHON_BUILTIN_NAMES)
        return names

    def _suggest(self, name: str, scope: Scope) -> str | None:
        candidates = self._visible_names(scope)
        normed = normalize_word(name)
        norm_map: dict[str, str] = {}
        for cand in candidates:
            norm_map.setdefault(normalize_word(cand), cand)
        matches = difflib.get_close_matches(normed, list(norm_map), n=1, cutoff=0.6)
        if matches:
            return f"هل تقصد '{norm_map[matches[0]]}'؟"
        matches = difflib.get_close_matches(name, list(candidates), n=1, cutoff=0.7)
        if matches:
            return f"هل تقصد '{matches[0]}'؟"
        return None

    def _has_star_import(self, scope: Scope) -> bool:
        cur: Scope | None = scope
        while cur is not None:
            if cur.kind == "module" and cur.has_star_import:
                return True
            cur = self._step_out(cur)
        return False

    # ------------------------------------------------------------------
    # الزيارة
    # ------------------------------------------------------------------
    def analyze(self, module: A.Module) -> SemanticResult:
        module_scope = Scope("module")
        self._module_scope = module_scope
        self._collect(module.body, module_scope, is_module=True)
        for stmt in module.body:
            self._visit_stmt(stmt, module_scope)
        return SemanticResult(diagnostics=self.diagnostics)

    def _visit_stmt(self, stmt: A.Stmt, scope: Scope):
        if isinstance(stmt, A.ExprStmt):
            self._visit_expr(stmt.value, scope)
        elif isinstance(stmt, A.Assign):
            self._visit_expr(stmt.value, scope)
            for t in stmt.targets:
                self._visit_target(t, scope)
        elif isinstance(stmt, A.AnnAssign):
            if stmt.value is not None:
                self._visit_expr(stmt.value, scope)
            if not isinstance(stmt.target, A.Name):
                self._visit_target(stmt.target, scope)
        elif isinstance(stmt, A.AugAssign):
            self._visit_target(stmt.target, scope)
            self._visit_expr(stmt.value, scope)
        elif isinstance(stmt, A.Return):
            if not self._in_function:
                self._report(AR_RETURN_OUTSIDE_FUNCTION, "'ارجع' مستخدمة خارج تعريف دالة", stmt)
            if stmt.value is not None:
                self._visit_expr(stmt.value, scope)
        elif isinstance(stmt, A.Break):
            if self._loop_depth <= 0:
                self._report(AR_BREAK_OUTSIDE_LOOP, "'كسر' مستخدمة خارج حلقة تكرار", stmt)
        elif isinstance(stmt, A.Continue):
            if self._loop_depth <= 0:
                self._report(AR_CONTINUE_OUTSIDE_LOOP, "'استمرار' مستخدمة خارج حلقة تكرار", stmt)
        elif isinstance(stmt, A.Pass):
            pass
        elif isinstance(stmt, A.Delete):
            for t in stmt.targets:
                self._visit_target(t, scope)
        elif isinstance(stmt, A.Assert):
            self._visit_expr(stmt.test, scope)
            if stmt.msg is not None:
                self._visit_expr(stmt.msg, scope)
        elif isinstance(stmt, A.Raise):
            if stmt.exc is not None:
                self._visit_expr(stmt.exc, scope)
            if stmt.cause is not None:
                self._visit_expr(stmt.cause, scope)
        elif isinstance(stmt, A.FunctionDef):
            for dec in stmt.decorators:
                self._visit_expr(dec, scope)
            for param in stmt.params:
                if param.default is not None:
                    self._visit_expr(param.default, scope)
            func_scope = Scope("function", parent=scope)
            for param in stmt.params:
                func_scope.locals.add(param.name)
            self._collect(stmt.body, func_scope)
            saved_fn, saved_loop = self._in_function, self._loop_depth
            self._in_function, self._loop_depth = True, 0
            try:
                for item in stmt.body:
                    self._visit_stmt(item, func_scope)
            finally:
                self._in_function, self._loop_depth = saved_fn, saved_loop
        elif isinstance(stmt, A.ClassDef):
            for dec in stmt.decorators:
                self._visit_expr(dec, scope)
            for base in stmt.bases:
                self._visit_expr(base, scope)
            for kw in stmt.keywords:
                self._visit_expr(kw.value, scope)
            class_scope = Scope("class", parent=scope)
            self._collect(stmt.body, class_scope)
            saved_fn, saved_loop = self._in_function, self._loop_depth
            self._in_function, self._loop_depth = False, 0
            try:
                for item in stmt.body:
                    self._visit_stmt(item, class_scope)
            finally:
                self._in_function, self._loop_depth = saved_fn, saved_loop
        elif isinstance(stmt, A.If):
            self._visit_expr(stmt.test, scope)
            for item in stmt.body:
                self._visit_stmt(item, scope)
            for item in stmt.orelse:
                self._visit_stmt(item, scope)
        elif isinstance(stmt, A.While):
            self._visit_expr(stmt.test, scope)
            self._loop_depth += 1
            try:
                for item in stmt.body:
                    self._visit_stmt(item, scope)
            finally:
                self._loop_depth -= 1
            for item in stmt.orelse:
                self._visit_stmt(item, scope)
        elif isinstance(stmt, A.For):
            self._visit_expr(stmt.iter, scope)
            self._visit_target(stmt.target, scope)
            self._loop_depth += 1
            try:
                for item in stmt.body:
                    self._visit_stmt(item, scope)
            finally:
                self._loop_depth -= 1
            for item in stmt.orelse:
                self._visit_stmt(item, scope)
        elif isinstance(stmt, A.Try):
            for item in stmt.body:
                self._visit_stmt(item, scope)
            for handler in stmt.handlers:
                if handler.type is not None:
                    self._visit_expr(handler.type, scope)
                for item in handler.body:
                    self._visit_stmt(item, scope)
            for item in stmt.orelse:
                self._visit_stmt(item, scope)
            for item in stmt.finalbody:
                self._visit_stmt(item, scope)
        elif isinstance(stmt, A.With):
            for item in stmt.items:
                self._visit_expr(item.context_expr, scope)
                if item.optional_vars is not None:
                    self._visit_target(item.optional_vars, scope)
            for item in stmt.body:
                self._visit_stmt(item, scope)
        elif isinstance(stmt, A.Import):
            pass
        elif isinstance(stmt, A.ImportFrom):
            for alias in stmt.names:
                if alias.name == "*" and scope.kind != "module":
                    self._report(
                        AR_INVALID_IMPORT,
                        "الاستيراد الشامل بـ '*' مسموح فقط على مستوى الملف (خارج الدوال والأصناف)",
                        stmt,
                    )
        elif isinstance(stmt, (A.Global, A.Nonlocal)):
            pass

    def _visit_target(self, target: A.Expr, scope: Scope):
        if isinstance(target, A.Name):
            return
        if isinstance(target, (A.Tuple, A.List)):
            for elt in target.elts:
                self._visit_target(elt, scope)
            return
        if isinstance(target, A.Starred):
            self._visit_target(target.value, scope)
            return
        self._visit_expr(target, scope)

    def _visit_expr(self, expr: A.Expr, scope: Scope):
        if isinstance(expr, A.Name):
            if self._resolve(expr.id, scope) is None and not self._has_star_import(scope):
                if expr.id not in PYTHON_BUILTIN_NAMES:
                    self._report(
                        AR_UNDEFINED_NAME,
                        f"الاسم '{expr.id}' غير معرّف",
                        expr,
                        hint=self._suggest(expr.id, scope),
                    )
            return
        if isinstance(expr, A.Literal):
            return
        if isinstance(expr, A.Attribute):
            self._visit_expr(expr.value, scope)
            return
        if isinstance(expr, A.Subscript):
            self._visit_expr(expr.value, scope)
            self._visit_expr(expr.slice, scope)
            return
        if isinstance(expr, A.Slice):
            if expr.lower is not None:
                self._visit_expr(expr.lower, scope)
            if expr.upper is not None:
                self._visit_expr(expr.upper, scope)
            if expr.step is not None:
                self._visit_expr(expr.step, scope)
            return
        if isinstance(expr, A.Call):
            self._visit_expr(expr.func, scope)
            for a in expr.args:
                self._visit_expr(a, scope)
            for kw in expr.keywords:
                self._visit_expr(kw.value, scope)
            return
        if isinstance(expr, A.BinOp):
            self._visit_expr(expr.left, scope)
            self._visit_expr(expr.right, scope)
            return
        if isinstance(expr, A.UnaryOp):
            self._visit_expr(expr.operand, scope)
            return
        if isinstance(expr, A.BoolOp):
            for v in expr.values:
                self._visit_expr(v, scope)
            return
        if isinstance(expr, A.Compare):
            self._visit_expr(expr.left, scope)
            for c in expr.comparators:
                self._visit_expr(c, scope)
            return
        if isinstance(expr, A.IfExp):
            self._visit_expr(expr.test, scope)
            self._visit_expr(expr.body, scope)
            self._visit_expr(expr.orelse, scope)
            return
        if isinstance(expr, (A.List, A.Tuple, A.Set)):
            for e in expr.elts:
                self._visit_expr(e, scope)
            return
        if isinstance(expr, A.Dict):
            for k, v in zip(expr.keys, expr.values):
                if k is not None:
                    self._visit_expr(k, scope)
                self._visit_expr(v, scope)
            return
        if isinstance(expr, A.Starred):
            self._visit_expr(expr.value, scope)
            return
        if isinstance(expr, A.NamedExpr):
            self._visit_expr(expr.value, scope)
            if not self._resolve(expr.target.id, scope):
                scope.locals.add(expr.target.id)
            return
        if isinstance(expr, A.Await):
            self._visit_expr(expr.value, scope)
            return
        if isinstance(expr, A.Yield):
            if not self._in_function:
                self._report(AR_YIELD_OUTSIDE_FUNCTION, "'انبعث' مستخدمة خارج تعريف دالة", expr)
            if expr.value is not None:
                self._visit_expr(expr.value, scope)
            return
        if isinstance(expr, (A.ListComp, A.SetComp, A.GeneratorExp, A.DictComp)):
            self._visit_comprehension(expr, scope)
            return
        if isinstance(expr, A.Lambda):
            return

    def _visit_comprehension(self, expr: A.Expr, scope: Scope):
        comp_scope = Scope("comprehension", parent=scope)
        for idx, gen in enumerate(expr.generators):
            self._visit_expr(gen.iter, scope if idx == 0 else comp_scope)
            self._bind_target(gen.target, comp_scope)
            self._visit_target(gen.target, comp_scope)
            for cond in gen.ifs:
                self._visit_expr(cond, comp_scope)
        if isinstance(expr, A.DictComp):
            self._visit_expr(expr.key, comp_scope)
            self._visit_expr(expr.value, comp_scope)
        else:
            self._visit_expr(expr.elt, comp_scope)


def analyze(module: A.Module, filename: str = "") -> SemanticResult:
    return SemanticAnalyzer(filename).analyze(module)
