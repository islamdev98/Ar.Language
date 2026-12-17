# -*- coding: utf-8 -*-
"""واجهة الأوامر الخاصة بلغة ar (ltc).

الاستخدام::

    python ar.py run "projects ( .ar)/calculator.ar"
    python ar.py compile "projects ( .ar)/calculator.ar" -o calculator.py
    python ar.py check "projects ( .ar)/calculator.ar"
"""

from __future__ import annotations

import argparse
import os
import sys

from . import runtime
from .diagnostics import Diagnostic, TranslationError
from .frontend import analyze_file
from .translator import translate_file


def _runtime_namespace() -> dict:
    ns = {name: getattr(runtime, name) for name in runtime.__all__}
    ns["__builtins__"] = __builtins__
    return ns


def _print_diagnostics(diagnostics: list[Diagnostic], stream=None) -> None:
    stream = stream or sys.stderr
    for diag in diagnostics:
        prefix = f"{diag.filename}: " if diag.filename else ""
        print(prefix + diag.format(), file=stream)


def _validate(path: str) -> tuple[bool, object]:
    """يحلل الملف ويرجع (هل يوجد أخطاء؟، نتيجة التحليل)."""
    result = analyze_file(path)
    _print_diagnostics(result.diagnostics)
    return result.ok, result


def cmd_run(args: argparse.Namespace) -> int:
    path = args.file
    if not os.path.isfile(path):
        print(f"الملف غير موجود: {path}", file=sys.stderr)
        return 2

    ok, _ = _validate(path)
    if not ok:
        return 1

    try:
        python_source = translate_file(path, add_runtime_import=False)
    except TranslationError as exc:
        print(f"خطأ في الترجمة: {exc}", file=sys.stderr)
        return 1

    try:
        code = compile(python_source, os.path.abspath(path), "exec")
    except SyntaxError as exc:
        line = exc.lineno or "?"
        print(f"خطأ في الصياغة (سطر {line}): {exc.msg}", file=sys.stderr)
        return 1

    namespace = _runtime_namespace()
    namespace["__name__"] = "__main__"
    namespace["__file__"] = os.path.abspath(path)

    old_argv = sys.argv
    sys.argv = [path, *args.rest]
    try:
        exec(code, namespace)
    except SystemExit as exc:
        code_val = exc.code
        if code_val is None:
            return 0
        if isinstance(code_val, int):
            return code_val
        print(code_val, file=sys.stderr)
        return 1
    finally:
        sys.argv = old_argv
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    path = args.file
    if not os.path.isfile(path):
        print(f"الملف غير موجود: {path}", file=sys.stderr)
        return 2

    ok, _ = _validate(path)
    if not ok:
        return 1

    try:
        python_source = translate_file(path, add_runtime_import=True)
    except TranslationError as exc:
        print(f"خطأ في الترجمة: {exc}", file=sys.stderr)
        return 1

    try:
        compile(python_source, path, "exec")
    except SyntaxError as exc:
        line = exc.lineno or "?"
        print(f"خطأ في الصياغة (سطر {line}): {exc.msg}", file=sys.stderr)
        return 1

    out = args.output
    if out is None:
        base, _ = os.path.splitext(path)
        out = base + ".py"

    with open(out, "w", encoding="utf-8") as fh:
        fh.write(python_source)
    print(f"تم إنشاء: {out}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    """يفحص ملفات .ar ويرجع كل التشخيصات برموز ARxxx."""
    total_errors = 0
    total_warnings = 0
    missing = False
    for path in args.files:
        if not os.path.isfile(path):
            print(f"الملف غير موجود: {path}", file=sys.stderr)
            missing = True
            continue
        result = analyze_file(path)
        if result.diagnostics:
            _print_diagnostics(result.diagnostics, sys.stdout)
        total_errors += len(result.errors)
        total_warnings += len(result.warnings)
        if result.ok:
            print(f"✓ {path}: لا توجد أخطاء.")
        else:
            print(f"✗ {path}: {len(result.errors)} خطأ، {len(result.warnings)} تحذير.")
    if missing:
        return 2
    print(f"النتيجة: {total_errors} خطأ، {total_warnings} تحذير.")
    return 1 if total_errors else 0


def cmd_tokens(args: argparse.Namespace) -> int:
    """يطبع كلمات اللغة المحجوزة الحالية."""
    from .keywords import ATTR_MAP, COLORS, KEYWORDS, MODULE_MAP

    print("الكلمات المحجوزة:", len(KEYWORDS))
    for ar, en in sorted(KEYWORDS.items(), key=lambda x: x[1]):
        print(f"  {ar} = {en}")
    print("\nالمكتبات:")
    for ar, en in MODULE_MAP.items():
        print(f"  {ar} = {en}")
    print("\nطرق بعد النقطة:", len(ATTR_MAP))
    print("الألوان:", ", ".join(COLORS))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ar",
        description="ar language (ltc) — تشغيل وترجمة وفحص ملفات .ar",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="تشغيل ملف .ar")
    p_run.add_argument("file", help="مسار ملف .ar")
    p_run.add_argument("rest", nargs=argparse.REMAINDER, help="وسائط للبرنامج")
    p_run.set_defaults(func=cmd_run)

    p_compile = sub.add_parser("compile", help="تحويل ملف .ar إلى ملف Python")
    p_compile.add_argument("file", help="مسار ملف .ar")
    p_compile.add_argument("-o", "--output", help="مسار ملف Python الناتج")
    p_compile.set_defaults(func=cmd_compile)

    p_check = sub.add_parser("check", help="فحص ملفات .ar وعرض الأخطاء والتحذيرات")
    p_check.add_argument("files", nargs="+", help="ملفات .ar المراد فحصها")
    p_check.set_defaults(func=cmd_check)

    p_tokens = sub.add_parser("keywords", help="عرض كلمات اللغة المحجوزة")
    p_tokens.set_defaults(func=cmd_tokens)

    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
