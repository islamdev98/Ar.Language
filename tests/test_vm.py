# -*- coding: utf-8 -*-
"""اختبارات مسار التنفيذ المستقل AST → bytecode → VM."""
from __future__ import annotations

import contextlib
import io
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
from ar_lang.keywords import map_attr  # noqa: E402
from ar_lang.vm import ArRuntimeError, VM  # noqa: E402


def run_vm(source: str):
    result = analyze_source(source, "vm.ar")
    assert result.ok, result.diagnostics
    return VM(filename="vm.ar").run(
        compile_module(result.module, name="vm.ar")
    )


def run_vm_capture(source: str) -> tuple[dict, str]:
    result = analyze_source(source, "vm.ar")
    assert result.ok, result.diagnostics
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        ns = VM(filename="vm.ar").run(
            compile_module(result.module, name="vm.ar")
        )
    return ns, buffer.getvalue()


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
        result = analyze_source(
            "دالة جمع(أ, ب=1):\n"
            "    ارجع أ + ب\n"
            "ن = جمع(7 * 6)\n"
            "ح = b\"abc\"\n",
            "round.ar",
        )
        code = compile_module(result.module, name="round.ar")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "round.arbc")
            dump(code, path)
            ns = VM(filename=path).run(load(path))
            self.assertEqual(ns["ن"], 43)
            self.assertEqual(ns["ح"], b"abc")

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
            build = subprocess.run(
                [
                    sys.executable,
                    os.path.join(ROOT, "ar.py"),
                    "build",
                    src,
                    "-o",
                    bytecode,
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run(
                [
                    sys.executable,
                    os.path.join(ROOT, "ar.py"),
                    "run",
                    bytecode,
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("12", run.stdout)

    def test_try_except_else_finally_and_alias(self):
        ns = run_vm(
            "سجل = []\n"
            "حاول:\n"
            "    ع = 1 // 0\n"
            "امسك ZeroDivisionError كال غلط:\n"
            "    سجل.أضف(نوع(غلط).__name__)\n"
            "وإلا:\n"
            "    سجل.أضف('لن')\n"
            "أخيراً:\n"
            "    سجل.أضف('أخير')\n"
            "حاول:\n"
            "    اطبع(غلط)\n"
            "امسك NameError:\n"
            "    سجل.أضف('محذوف')\n"
            "حاول:\n"
            "    سجل.أضف('جسم')\n"
            "امسك ValueError:\n"
            "    سجل.أضف('لن-خطأ')\n"
            "وإلا:\n"
            "    سجل.أضف('نجح')\n"
            "أخيراً:\n"
            "    سجل.أضف('أخير2')\n"
            "متغير = 1\n"
            "احذف متغير\n"
            "حاول:\n"
            "    احذف متغير\n"
            "امسك NameError:\n"
            "    سجل.أضف('محذوف-مرتين')\n"
        )
        self.assertEqual(
            ns["سجل"],
            [
                "ZeroDivisionError",
                "أخير",
                "محذوف",
                "جسم",
                "نجح",
                "أخير2",
                "محذوف-مرتين",
            ],
        )

    def test_nested_finally_pending_and_overrides(self):
        ns = run_vm(
            "سجل = []\n"
            "دالة ف():\n"
            "    حاول:\n"
            "        حاول:\n"
            "            ارجع 'داخلي'\n"
            "        أخيراً:\n"
            "            سجل.أضف('داخلي-أخير')\n"
            "            حاول:\n"
            "                ع = 1 // 0\n"
            "            امسك ZeroDivisionError:\n"
            "                سجل.أضف('امسك-داخلي')\n"
            "            سجل.أضف('بعد')\n"
            "    أخيراً:\n"
            "        سجل.أضف('خارجي-أخير')\n"
            "        ارجع 'خارجي'\n"
            "دالة ز():\n"
            "    حاول:\n"
            "        ع = 1 // 0\n"
            "    أخيراً:\n"
            "        سجل.أضف('أ')\n"
            "        حاول:\n"
            "            سجل.أضف('ب')\n"
            "        أخيراً:\n"
            "            سجل.أضف('ج')\n"
            "        سجل.أضف('د')\n"
            "حاول:\n"
            "    ز()\n"
            "امسك ZeroDivisionError:\n"
            "    سجل.أضف('امسك-خارجي')\n"
            "دالة فوق():\n"
            "    حاول:\n"
            "        ارجع 1\n"
            "    أخيراً:\n"
            "        ع = 1 // 0\n"
            "حاول:\n"
            "    فوق()\n"
            "امسك ZeroDivisionError:\n"
            "    سجل.أضف('قسمة')\n"
            "نتيجة = ف()\n"
        )
        self.assertEqual(ns["نتيجة"], "خارجي")
        self.assertEqual(
            ns["سجل"],
            [
                "أ",
                "ب",
                "ج",
                "د",
                "امسك-خارجي",
                "قسمة",
                "داخلي-أخير",
                "امسك-داخلي",
                "بعد",
                "خارجي-أخير",
            ],
        )

    def test_break_continue_in_try_finally(self):
        ns = run_vm(
            "سجل = []\n"
            "لكل ن في [1, 2]:\n"
            "    حاول:\n"
            "        سجل.أضف(ن)\n"
            "        اذا ن == 1:\n"
            "            ع = 1 // 0\n"
            "    أخيراً:\n"
            "        سجل.أضف('ن' + تحويل_إلي_نص(ن))\n"
            "        كسر\n"
            "لكل ن في [1, 2, 3]:\n"
            "    حاول:\n"
            "        اذا ن == 2:\n"
            "            استمرار\n"
            "        سجل.أضف('ج' + تحويل_إلي_نص(ن))\n"
            "    أخيراً:\n"
            "        سجل.أضف('أ' + تحويل_إلي_نص(ن))\n"
        )
        self.assertEqual(
            ns["سجل"],
            [1, "ن1", "ج1", "أ1", "أ2", "ج3", "أ3"],
        )

    def test_with_managers_multiple_and_suppression(self):
        ns = run_vm(
            "سجل = []\n"
            "فئة كاتم:\n"
            "    دالة منشئ(ذاتية, اسم, يكتم=خطأ, يفشل=خطأ):\n"
            "        ذاتية.اسم = اسم\n"
            "        ذاتية.يكتم = يكتم\n"
            "        ذاتية.يفشل = يفشل\n"
            "    دالة __enter__(ذاتية):\n"
            "        سجل.أضف('دخول ' + ذاتية.اسم)\n"
            "        اذا ذاتية.يفشل:\n"
            "            ع = 1 // 0\n"
            "        ارجع ذاتية.اسم\n"
            "    دالة __exit__(ذاتية, ن_خطأ, قيمة, تتبع):\n"
            "        اذا ن_خطأ == لاشيء:\n"
            "            سجل.أضف('خروج-عادي ' + ذاتية.اسم)\n"
            "        وإلا:\n"
            "            سجل.أضف('خروج-خطأ ' + ذاتية.اسم)\n"
            "        ارجع ذاتية.يكتم\n"
            "مع كاتم('أ', خطأ) كال س1, كاتم('ب', صحيح) كال س2:\n"
            "    سجل.أضف('جسم')\n"
            "    ع = 1 // 0\n"
            "سجل.أضف('بعد')\n"
            "حاول:\n"
            "    مع كاتم('ج', خطأ) كال س3, كاتم('د', خطأ) كال س4:\n"
            "        ع = 1 // 0\n"
            "امسك ZeroDivisionError:\n"
            "    سجل.أضف('لم-يكتم')\n"
            "حاول:\n"
            "    مع كاتم('هـ', خطأ) كال س5, كاتم('و', خطأ, صحيح) كال س6:\n"
            "        سجل.أضف('لن')\n"
            "امسك ZeroDivisionError:\n"
            "    سجل.أضف('فشل-دخول')\n"
        )
        self.assertEqual(
            ns["سجل"],
            [
                "دخول أ",
                "دخول ب",
                "جسم",
                "خروج-خطأ ب",
                "خروج-عادي أ",
                "بعد",
                "دخول ج",
                "دخول د",
                "خروج-خطأ د",
                "خروج-خطأ ج",
                "لم-يكتم",
                "دخول هـ",
                "دخول و",
                "خروج-خطأ هـ",
                "فشل-دخول",
            ],
        )

    def test_comprehensions_and_lazy_generator(self):
        ns = run_vm(
            "سجل = []\n"
            "دالة اثر(س):\n"
            "    سجل.أضف(س)\n"
            "    ارجع س * 2\n"
            "م = (اثر(س) لكل س في [1, 2, 3] اذا س > 1)\n"
            "ع = iter(م)\n"
            "أول = next(ع)\n"
            "سجل_بعد_الأول = قائمة(سجل)\n"
            "بق2 = قائمة(ع)\n"
            "ق1 = [س * س لكل س في كرر(4)]\n"
            "مج = {س % 3 لكل س في كرر(6)}\n"
            "قام = {س: س + 1 لكل س في [1, 2]}\n"
        )
        self.assertEqual(ns["أول"], 4)
        self.assertEqual(ns["سجل_بعد_الأول"], [2])
        self.assertEqual(ns["بق2"], [6])
        self.assertEqual(ns["سجل"], [2, 3])
        self.assertEqual(ns["ق1"], [0, 1, 4, 9])
        self.assertEqual(ns["مج"], {0, 1, 2})
        self.assertEqual(ns["قام"], {1: 2, 2: 3})

    def test_decorators_evaluation_order(self):
        ns = run_vm(
            "سجل = []\n"
            "دالة افتراضي():\n"
            "    سجل.أضف('افتراضي')\n"
            "    ارجع 5\n"
            "دالة ديكو(اسم):\n"
            "    سجل.أضف('تقييم ' + اسم)\n"
            "    دالة زخرف(د):\n"
            "        سجل.أضف('تطبيق ' + اسم)\n"
            "        دالة غلاف(*أ, **ب):\n"
            "            سجل.أضف('نداء ' + اسم)\n"
            "            ارجع د(*أ, **ب)\n"
            "        ارجع غلاف\n"
            "    ارجع زخرف\n"
            "@ديكو('أ')\n"
            "@ديكو('ب')\n"
            "دالة ف(س=افتراضي()):\n"
            "    ارجع س * 2\n"
            "نتيجة = ف(3)\n"
            "نتيجة2 = ف()\n"
        )
        self.assertEqual(ns["نتيجة"], 6)
        self.assertEqual(ns["نتيجة2"], 10)
        self.assertEqual(
            ns["سجل"],
            [
                "تقييم أ",
                "تقييم ب",
                "افتراضي",
                "تطبيق ب",
                "تطبيق أ",
                "نداء أ",
                "نداء ب",
                "نداء أ",
                "نداء ب",
            ],
        )

    def test_aug_assign_single_evaluation(self):
        ns = run_vm(
            "سجل = []\n"
            "فئة صندوق:\n"
            "    دالة منشئ(ذاتية):\n"
            "        ذاتية.قيمة = 10\n"
            "        ذاتية.عناصر = [1, 2]\n"
            "    دالة ذات(ذاتية):\n"
            "        سجل.أضف('نداء')\n"
            "        ارجع ذاتية\n"
            "ص = صندوق()\n"
            "ص.قيمة += 5\n"
            "ص.ذات().قيمة += 2\n"
            "ص.ذات().عناصر[0] += 100\n"
            "ص.عناصر[1] *= 5\n"
            "ق = [1]\n"
            "ق2 = ق\n"
            "ق += [2]\n"
        )
        self.assertEqual(ns["ص"].قيمة, 17)
        self.assertEqual(
            getattr(ns["ص"], map_attr("عناصر")), [101, 10]
        )
        self.assertEqual(ns["سجل"], ["نداء", "نداء"])
        self.assertEqual(ns["ق"], [1, 2])
        self.assertEqual(ns["ق2"], [1, 2])

    def test_function_binding_varargs_kwargs_errors(self):
        ns = run_vm(
            "دالة تجميع(أ, ب=2, *بقية, خيار=5, **إضافي):\n"
            "    ارجع [أ, ب, قائمة(بقية), خيار, إضافي]\n"
            "دالة بسيط(أ):\n"
            "    ارجع أ\n"
            "دالة مرر(د, *أ, **ب):\n"
            "    ارجع د(*أ, **ب)\n"
            "ن1 = تجميع(1)\n"
            "ن2 = تجميع(1, 3, 4, 5, خيار=9, س=7)\n"
            "حاول:\n"
            "    مرر(تجميع)\n"
            "امسك TypeError:\n"
            "    خطأ_ناقص = صحيح\n"
            "حاول:\n"
            "    مرر(تجميع, 1, أ=2)\n"
            "امسك TypeError:\n"
            "    خطأ_مكرر = صحيح\n"
            "حاول:\n"
            "    مرر(بسيط, 1, غير_معروف=2)\n"
            "امسك TypeError:\n"
            "    خطأ_غير_معروف = صحيح\n"
        )
        self.assertEqual(ns["ن1"], [1, 2, [], 5, {}])
        self.assertEqual(ns["ن2"], [1, 3, [4, 5], 9, {"س": 7}])
        self.assertTrue(ns["خطأ_ناقص"])
        self.assertTrue(ns["خطأ_مكرر"])
        self.assertTrue(ns["خطأ_غير_معروف"])

    def test_callbacks_builtins_wildcard_imports(self):
        ns = run_vm(
            "من مكتبة_الرياضيات استخرج *\n"
            "استورد مكتبة_الرياضيات كال رياضيات\n"
            "دالة سالب(س):\n"
            "    ارجع -س\n"
            "دالة ضعف(س):\n"
            "    ارجع س * 2\n"
            "دالة زوجي(س):\n"
            "    ارجع س % 2 == 0\n"
            "م1 = مرتب([3, 1, 2], مفتاح_العنصر=سالب)\n"
            "م2 = قائمة(طبق(ضعف, [1, 2, 3]))\n"
            "م3 = قائمة(صفي(زوجي, [1, 2, 3, 4]))\n"
            "ج1 = جذر_تربيعي(16)\n"
            "ج2 = رياضيات.جذر_تربيعي(25)\n"
            "ج3 = رياضيات.تقريب_لأعلى(3.2)\n"
        )
        self.assertEqual(ns["م1"], [3, 2, 1])
        self.assertEqual(ns["م2"], [2, 4, 6])
        self.assertEqual(ns["م3"], [2, 4])
        self.assertEqual(ns["ج1"], 4.0)
        self.assertEqual(ns["ج2"], 5.0)
        self.assertEqual(ns["ج3"], 4)

    def test_class_scope_and_fstring_scope(self):
        ns = run_vm(
            "قيمة = 5\n"
            "فئة ك:\n"
            "    قيمة = 10\n"
            "    اخرى = قيمة + 1\n"
            "    دالة قياس(ذاتية):\n"
            "        ارجع قيمة\n"
            "دالة خارج():\n"
            "    قيمة = 7\n"
            "    فئة ل:\n"
            "        دالة قياس(ذاتية):\n"
            "            ارجع قيمة\n"
            "    ارجع ل().قياس()\n"
            "نتيجة_صنف = ك().قياس()\n"
            "قيمة_صنف = ك.اخرى\n"
            "نتيجة_دالة = خارج()\n"
            "ع = 'خارجية'\n"
            "فئة ك2:\n"
            "    ع = 'صنف'\n"
            "    نص1 = f\"داخل {ع}\"\n"
            "    دالة نص(ذاتية):\n"
            "        ع2 = 'داخلية'\n"
            "        ارجع f\"{ع2}-{ع}\"\n"
            "نص_صنف = ك2().نص()\n"
            "نص_داخل = ك2.نص1\n"
        )
        self.assertEqual(ns["نتيجة_صنف"], 5)
        self.assertEqual(ns["قيمة_صنف"], 11)
        self.assertEqual(ns["نتيجة_دالة"], 7)
        self.assertEqual(ns["نص_صنف"], "داخلية-خارجية")
        self.assertEqual(ns["نص_داخل"], "داخل صنف")

    def test_boolop_short_circuit_and_duplicate_kwargs(self):
        ns = run_vm(
            "سجل = []\n"
            "فئة صندوق:\n"
            "    دالة منشئ(ذاتية, ق):\n"
            "        ذاتية.ق = ق\n"
            "    دالة __bool__(ذاتية):\n"
            "        سجل.أضف('فحص')\n"
            "        ارجع ذاتية.ق\n"
            "ص_خطأ = صندوق(خطأ)\n"
            "نتيجة1 = ص_خطأ و 1 و 2\n"
            "نفس1 = نتيجة1 == ص_خطأ\n"
            "سجل1 = قائمة(سجل)\n"
            "سجل = []\n"
            "ص_صح = صندوق(صحيح)\n"
            "نتيجة2 = ص_صح أو 1 أو 2\n"
            "نفس2 = نتيجة2 == ص_صح\n"
            "سجل2 = قائمة(سجل)\n"
            "سجل = []\n"
            "دالة اثر():\n"
            "    سجل.أضف('نداء')\n"
            "    ارجع صحيح\n"
            "نتيجة3 = خطأ و اثر()\n"
            "نتيجة4 = صحيح أو اثر()\n"
            "عدد_النداءات = طول(سجل)\n"
            "دالة ف(**ب):\n"
            "    ارجع ب\n"
            "حاول:\n"
            "    ف(أ=1, **{'أ': 2})\n"
            "امسك TypeError:\n"
            "    مكرر = صحيح\n"
        )
        self.assertTrue(ns["نفس1"])
        self.assertEqual(ns["سجل1"], ["فحص"])
        self.assertTrue(ns["نفس2"])
        self.assertEqual(ns["سجل2"], ["فحص"])
        self.assertEqual(ns["نتيجة3"], False)
        self.assertEqual(ns["نتيجة4"], True)
        self.assertEqual(ns["عدد_النداءات"], 0)
        self.assertTrue(ns["مكرر"])

    def test_runtime_error_reporting_and_assert(self):
        with self.assertRaises(ArRuntimeError) as ctx:
            run_vm(
                "دالة ف():\n"
                "    ارجع 1 // 0\n"
                "ف()\n"
            )
        error = ctx.exception
        self.assertEqual(error.filename, "vm.ar")
        self.assertEqual(error.instruction.line, 2)
        self.assertIsInstance(error.original, ZeroDivisionError)
        self.assertIn("في ف", str(error))
        self.assertIn("في vm.ar", str(error))

        with self.assertRaises(ArRuntimeError) as ctx2:
            run_vm("تأكد خطأ، 'رسالة'\n")
        self.assertIsInstance(ctx2.exception.original, AssertionError)
        self.assertIn("رسالة", str(ctx2.exception))
