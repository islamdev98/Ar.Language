# -*- coding: utf-8 -*-
"""اختبارات أساسية لمترجم ووقت تشغيل لغة ar (ltc)."""

from __future__ import annotations

import ast
import glob
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from ar_lang import runtime  # noqa: E402
from ar_lang.cli import _runtime_namespace  # noqa: E402
from ar_lang.translator import translate  # noqa: E402

PROJECTS_DIR = os.path.join(ROOT, "projects ( .ar)")


def run_ar(source: str) -> dict:
    """يشغّل كود ar في مساحة أسماء وقت التشغيل ويرجعها."""
    py = translate(source, add_runtime_import=False)
    ns = _runtime_namespace()
    ns["__name__"] = "__main__"
    exec(compile(py, "<test>", "exec"), ns)
    return ns


class TranslatorTests(unittest.TestCase):
    def test_all_sample_projects_parse(self):
        files = sorted(glob.glob(os.path.join(PROJECTS_DIR, "*.ar")))
        self.assertGreaterEqual(len(files), 9)
        for path in files:
            with self.subTest(file=os.path.basename(path)):
                with open(path, "r", encoding="utf-8-sig") as fh:
                    py = translate(fh.read(), add_runtime_import=True)
                ast.parse(py)

    def test_if_elif_else(self):
        py = translate(
            "اذا س يساوي 1:\n"
            "    اطبع('أ')\n"
            "أو س يساوي 2:\n"
            "    اطبع('ب')\n"
            "وإلا:\n"
            "    اطبع('ج')\n",
            add_runtime_import=False,
        )
        self.assertIn("if س == 1:", py)
        self.assertIn("elif س == 2:", py)
        self.assertIn("else:", py)

    def test_or_and_operators(self):
        py = translate(
            "اذا س == 1 أو س == 2 و ص != 3:\n    اطبع(س)\n",
            add_runtime_import=False,
        )
        self.assertIn("if س == 1 or س == 2 and ص != 3:", py)

    def test_loops_and_functions(self):
        py = translate(
            "دالة اجمع(أ, ب):\n"
            "    لكل رقم في كرر(5):\n"
            "        بينما رقم > 0:\n"
            "            ارجع أ + ب\n",
            add_runtime_import=False,
        )
        self.assertIn("def اجمع(أ, ب):", py)
        self.assertIn("for رقم in كرر(5):", py)
        self.assertIn("while رقم > 0:", py)
        self.assertIn("return أ + ب", py)

    def test_imports(self):
        py = translate(
            "من مكتبة_التطبيقات استخرج *\n"
            "استورد مكتبة_عشوائية كال عشوائي\n"
            "استورد مكتبة_الرياضيات كال رياضيات\n",
            add_runtime_import=False,
        )
        self.assertIn("from tkinter import *", py)
        self.assertIn("import random as عشوائي", py)
        self.assertIn("import math as رياضيات", py)

    def test_oop(self):
        py = translate(
            "فئة سيارة:\n"
            "    دالة منشئ(ذاتية, لون):\n"
            "        ذاتية.اللون = لون\n"
            "    دالة تحرك(ذاتية):\n"
            "        ارجع ذاتية.اللون\n",
            add_runtime_import=False,
        )
        self.assertIn("class سيارة:", py)
        self.assertIn("def __init__(self, لون):", py)
        self.assertIn("self.اللون = لون", py)

    def test_exceptions_with(self):
        py = translate(
            "حاول:\n"
            "    مع فتح_ملف('x.txt', 'r') كال ملف:\n"
            "        ملف.اقرأ()\n"
            "امسك ValueError:\n"
            "    تجاوز\n"
            "أخيراً:\n"
            "    احذف ملف\n",
            add_runtime_import=False,
        )
        self.assertIn("try:", py)
        self.assertIn("with فتح_ملف('x.txt', 'r') as ملف:", py)
        self.assertIn("ملف.read()", py)
        self.assertIn("except ValueError:", py)
        self.assertIn("pass", py)
        self.assertIn("finally:", py)
        self.assertIn("del ملف", py)

    def test_method_names(self):
        py = translate(
            "ق.أضف(1)\nق.فرز()\nس.احصل('k')\n",
            add_runtime_import=False,
        )
        self.assertIn("ق.append(1)", py)
        self.assertIn("ق.sort()", py)
        self.assertIn("س.get('k')", py)

    def test_strings_and_comments_untouched(self):
        src = 'نص = "اذا هذا ليس كوداً"  # دالة بينما\n'
        py = translate(src, add_runtime_import=False)
        self.assertIn('"اذا هذا ليس كوداً"', py)
        self.assertNotIn("while", py)
        ns = run_ar(src)
        self.assertEqual(ns["نص"], "اذا هذا ليس كوداً")

    def test_fstring(self):
        py = translate('عمر = 5\nاطبع(f"عمري {عمر}")\n', add_runtime_import=False)
        self.assertIn('f"عمري {عمر}"', py)


class RuntimeTests(unittest.TestCase):
    def test_builtins_and_collections(self):
        ns = run_ar(
            "ق = قائمة([1, 2, 3])\n"
            "أضف(ق, 4)\n"
            "ق.عكس_العناصر()\n"
            "قام = قاموس(أ=1)\n"
            "قام.تحديث_القاموس(ب=2)\n"
            "نتيجة = [طول(ق), اجمع(ق)]\n"
        )
        self.assertEqual(ns["ق"], [4, 3, 2, 1])
        self.assertEqual(ns["قام"], {"أ": 1, "ب": 2})
        self.assertEqual(ns["نتيجة"], [4, 10])

    def test_math_and_random_aliases(self):
        ns = run_ar(
            "استورد مكتبة_الرياضيات كال رياضيات\n"
            "استورد مكتبة_عشوائية كال عشوائي\n"
            "ج = رياضيات.جذر_تربيعي(16)\n"
            "ر = عشوائي.رقم_عشوائي(1, 1)\n"
        )
        self.assertEqual(ns["ج"], 4.0)
        self.assertEqual(ns["ر"], 1)

    def test_string_helpers(self):
        ns = run_ar(
            "أ = تجزئة_النص('a,b,c', ',')\n"
            "ب = دمج_النصوص('-', أ)\n"
        )
        self.assertEqual(ns["أ"], ["a", "b", "c"])
        self.assertEqual(ns["ب"], "a-b-c")


class CliTests(unittest.TestCase):
    def test_run_calculator(self):
        path = os.path.join(PROJECTS_DIR, "calculator.ar")
        proc = subprocess.run(
            [sys.executable, os.path.join(ROOT, "ar.py"), "run", path],
            input="5\n+\n3\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("8", proc.stdout)


class TkTests(unittest.TestCase):
    def test_widgets_smoke(self):
        try:
            tk = runtime._patch_tk()
            root = runtime.نافذة()
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"tkinter غير متاح: {exc}")
        try:
            root.withdraw()
            lbl = runtime.مربع(root, نص="مرحبا", لون_النص="أحمر")
            lbl.config(نص="تم")
            lbl.place(x=1, y=1)
            entry = runtime.مربع_ادخال(root, عرض=10)
            entry.place(x=1, y=20)
            entry.insert(0, "abc")
            self.assertEqual(entry.get(), "abc")
            canvas = runtime.لوحة_الكانفس(root, عرض=50, ارتفاع=50)
            self.assertTrue(canvas.create_rectangle(0, 0, 5, 5))
            combo = runtime.قائمة_منسدلة(root, خيارات=["أ", "ب"])
            combo.ضبط_التخطيط()
            btn = runtime.زر(root, نص="زر", أمر=lambda: None)
            btn.ضبط_التخطيط()
            root.update()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
