# -*- coding: utf-8 -*-
"""مشغّل اختبارات المطابقة (Conformance Suite) للغة ar (ltc).

انظر docs/spec/conformance.md لوصف البنية والقواعد.
"""

from __future__ import annotations

import ast
import contextlib
import glob
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from ar_lang.cli import _runtime_namespace  # noqa: E402
from ar_lang.bytecode import compile_module  # noqa: E402
from ar_lang.codegen import generate  # noqa: E402
from ar_lang.frontend import analyze_source  # noqa: E402
from ar_lang.vm import VM  # noqa: E402

CONFORMANCE_DIR = os.path.join(ROOT, "tests", "conformance")
VALID_DIR = os.path.join(CONFORMANCE_DIR, "valid")
INVALID_DIR = os.path.join(CONFORMANCE_DIR, "invalid")


def _read(path: str) -> str:
    with open(path, "r", encoding="utf-8-sig") as fh:
        return fh.read()


def _norm(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")


class ConformanceValidTests(unittest.TestCase):
    def test_valid_cases_exist(self):
        files = sorted(glob.glob(os.path.join(VALID_DIR, "*.ar")))
        self.assertGreaterEqual(len(files), 1)

    def test_valid_programs(self):
        files = sorted(glob.glob(os.path.join(VALID_DIR, "*.ar")))
        for path in files:
            name = os.path.basename(path)
            with self.subTest(case=name):
                source = _read(path)
                result = analyze_source(source, path)
                self.assertEqual(
                    [(d.code, d.line, d.message) for d in result.diagnostics],
                    [],
                    f"تشخيصات غير متوقعة في {name}",
                )
                self.assertIsNotNone(result.module)
                code = generate(result.module, add_runtime_import=False)
                ast.parse(code)

                expected_path = os.path.splitext(path)[0] + ".out"
                self.assertTrue(os.path.isfile(expected_path), f"ملف الناتج مفقود: {expected_path}")
                expected = _norm(_read(expected_path))

                ns = _runtime_namespace()
                ns["__name__"] = "__main__"
                compiled = compile(code, path, "exec")
                buf = io.StringIO()
                old_cwd = os.getcwd()
                with tempfile.TemporaryDirectory() as tmp:
                    try:
                        os.chdir(tmp)
                        with contextlib.redirect_stdout(buf):
                            exec(compiled, ns)
                    finally:
                        os.chdir(old_cwd)
                actual = _norm(buf.getvalue())
                self.assertEqual(actual, expected)

    def test_valid_programs_vm(self):
        files = sorted(glob.glob(os.path.join(VALID_DIR, "*.ar")))
        for path in files:
            name = os.path.basename(path)
            with self.subTest(case=name):
                source = _read(path)
                result = analyze_source(source, path)
                self.assertTrue(result.ok, f"فشل التحليل في {name}")
                expected_path = os.path.splitext(path)[0] + ".out"
                expected = _norm(_read(expected_path))
                code = compile_module(result.module, name=name)
                buf = io.StringIO()
                old_cwd = os.getcwd()
                with tempfile.TemporaryDirectory() as tmp:
                    try:
                        os.chdir(tmp)
                        with contextlib.redirect_stdout(buf):
                            VM(filename=path).run(code)
                    finally:
                        os.chdir(old_cwd)
                self.assertEqual(_norm(buf.getvalue()), expected)


class ConformanceInvalidTests(unittest.TestCase):
    def test_invalid_cases_exist(self):
        files = sorted(glob.glob(os.path.join(INVALID_DIR, "*.ar")))
        self.assertGreaterEqual(len(files), 1)

    def test_invalid_programs(self):
        files = sorted(glob.glob(os.path.join(INVALID_DIR, "*.ar")))
        for path in files:
            name = os.path.basename(path)
            with self.subTest(case=name):
                source = _read(path)
                result = analyze_source(source, path)
                codes_path = os.path.splitext(path)[0] + ".codes"
                self.assertTrue(os.path.isfile(codes_path), f"ملف الأكواد مفقود: {codes_path}")
                expected = [
                    line.strip()
                    for line in _read(codes_path).splitlines()
                    if line.strip()
                ]
                actual = [d.code for d in result.diagnostics]
                self.assertEqual(actual, expected)
                for diag in result.diagnostics:
                    self.assertEqual(diag.severity, "error")
                    self.assertTrue(diag.message)


if __name__ == "__main__":
    unittest.main()
