# -*- coding: utf-8 -*-
"""اختبارات مسار التنفيذ المستقل AST → bytecode → VM."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from ar_lang.bytecode import compile_module, dump, load  # noqa: E402
from ar_lang.frontend import analyze_source  # noqa: E402
from ar_lang.vm import VM  # noqa: E402


def run_vm(source: str):
    result = analyze_source(source, "vm.ar")
    assert result.ok, result.diagnostics
    return VM(filename="vm.ar").run(compile_module(result.module, name="vm.ar"))


class VmTests(unittest.TestCase):
    def test_values_conditionals_and_loops(self):
        ns = run_vm(
            "مجموع = 0\n"
            "لكل س في كرر(5):\n"
            "    اذا س % 2 == 0:\n"
            "        مجموع += س\n"
            "بينما مجموع < 10:\n"
            "    مجموع += 1\n"
        )
        self.assertEqual(ns["مجموع"], 10)

    def test_functions_collections_and_fstrings(self):
        ns = run_vm(
            "دالة ضعف(س, مقدار=2):\n"
            "    ارجع س * مقدار\n"
            "ق = [ضعف(3), ضعف(4, مقدار=3)]\n"
            "نص = f\"الناتج {ق[0] + ق[1]}\"\n"
        )
        self.assertEqual(ns["ق"], [6, 12])
        self.assertEqual(ns["نص"], "الناتج 18")

    def test_bytecode_round_trip(self):
        result = analyze_source("ن = 7 * 6\n", "round.ar")
        code = compile_module(result.module, name="round.ar")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "round.arbc")
            dump(code, path)
            self.assertEqual(VM(filename=path).run(load(path))["ن"], 42)

    def test_classes_attributes_and_methods(self):
        ns = run_vm(
            "فئة عداد:\n"
            "    دالة منشئ(ذاتية, بداية):\n"
            "        ذاتية.قيمة = بداية\n"
            "    دالة زد(ذاتية):\n"
            "        ذاتية.قيمة += 1\n"
            "        ارجع ذاتية.قيمة\n"
            "ع = عداد(4)\n"
            "نتيجة = ع.زد()\n"
        )
        self.assertEqual(ns["نتيجة"], 5)

    def test_cli_build_and_run_bytecode(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "program.ar")
            bytecode = os.path.join(tmp, "program.arbc")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write("ن = 5 + 7\nاطبع(ن)\n")
            build = subprocess.run([sys.executable, os.path.join(ROOT, "ar.py"), "build", src, "-o", bytecode], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([sys.executable, os.path.join(ROOT, "ar.py"), "run", bytecode], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("12", run.stdout)
