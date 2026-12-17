# -*- coding: utf-8 -*-
"""اختبارات نظام الأنواع التدريجي (المرحلة 2) — AR3xx والاستنتاج والتوافق."""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from ar_lang.frontend import analyze_source  # noqa: E402


def _codes(source: str) -> list[str]:
    return [d.code for d in analyze_source(source, "t.ar").diagnostics]


class TypeDiagnosticTests(unittest.TestCase):
    def assertCode(self, source: str, code: str):
        self.assertEqual(_codes(source), [code])

    def test_ar300_type_mismatch(self):
        self.assertCode("عمر: عدد = 'خمسة'\n", "AR300")
        self.assertCode("س: عدد = 1\nس = 'نص'\n", "AR300")
        self.assertCode("س: عدد = 1.5\n", "AR300")
        self.assertCode("ق: قائمة[عدد] = [1]\nع = ق['أ']\n", "AR300")
        self.assertCode("س: عدد | نص = 1\nس = [1]\n", "AR300")

    def test_ar301_unknown_type(self):
        result = analyze_source("س: عد = 5\n", "t.ar")
        self.assertEqual([d.code for d in result.diagnostics], ["AR301"])
        self.assertIn("عدد", result.diagnostics[0].hint or "")

    def test_ar302_invalid_operand(self):
        self.assertCode("س = 'نص' + 5\n", "AR302")
        self.assertCode("س = -'نص'\n", "AR302")
        self.assertCode("س = 'أ' * 'ب'\n", "AR302")

    def test_ar303_invalid_return(self):
        self.assertCode("دالة ف() -> عدد:\n    ارجع 'نص'\n", "AR303")
        self.assertCode("دالة ف() -> عدد:\n    تجاوز\n", "AR303")
        self.assertCode("دالة ف() -> عدد:\n    ارجع\n", "AR303")

    def test_ar304_invalid_argument(self):
        self.assertCode(
            "دالة جمع(أ: عدد, ب: عدد) -> عدد:\n    ارجع أ + ب\n\nجمع(1, 'اثنان')\n",
            "AR304",
        )
        self.assertCode(
            "دالة جمع(أ: عدد, ب: عدد) -> عدد:\n    ارجع أ + ب\nجمع(أ=1, ب='نص')\n",
            "AR304",
        )

    def test_ar305_argument_count(self):
        self.assertCode(
            "دالة جمع(أ: عدد, ب: عدد) -> عدد:\n    ارجع أ + ب\n\nجمع(1)\n",
            "AR305",
        )
        self.assertCode(
            "دالة جمع(أ: عدد, ب: عدد) -> عدد:\n    ارجع أ + ب\n\nجمع(1, 2, 3)\n",
            "AR305",
        )
        self.assertCode(
            "دالة جمع(أ: عدد):\n    ارجع أ\nجمع(أ=1, ب=2)\n",
            "AR305",
        )

    def test_ar306_unsupported_operation(self):
        self.assertCode("لكل س في 5:\n    اطبع(س)\n", "AR306")
        self.assertCode("س: عدد = 5\nع = س[0]\n", "AR306")
        self.assertCode("س: عدد = 5\nاذا 'أ' في س:\n    تجاوز\n", "AR306")

    def test_ar307_not_callable(self):
        self.assertCode("س: عدد = 5\nس()\n", "AR307")

    def test_ar308_invalid_annotation(self):
        self.assertCode("س: عدد[نص] = 1\n", "AR308")
        self.assertCode("س: قاموس[عدد] = {}\n", "AR308")
        self.assertCode("س: قائمة[عدد, نص] = []\n", "AR308")


class TypeInferenceTests(unittest.TestCase):
    def test_untyped_code_is_gradual(self):
        src = (
            "س = 1\n"
            "س = 'نص'\n"
            "س = [1, 2]\n"
            "اطبع(س)\n"
        )
        self.assertEqual(_codes(src), [])

    def test_inferred_list_method_checked(self):
        self.assertEqual(_codes("ق = [1, 2]\nق.أضف(3)\n"), [])
        self.assertEqual(_codes("ق = [1, 2]\nق.أضف('نص')\n"), ["AR304"])

    def test_inferred_return_type(self):
        self.assertEqual(_codes("دالة ف():\n    ارجع 1\nس: عدد = ف()\n"), [])
        self.assertEqual(_codes("دالة ف():\n    ارجع 1\nس: نص = ف()\n"), ["AR300"])

    def test_branch_union_merge(self):
        src = (
            "اذا صحيح:\n"
            "    س = 1\n"
            "وإلا:\n"
            "    س = 'أ'\n"
            "ع: نص = س\n"
        )
        self.assertEqual(_codes(src), ["AR300"])
        diag = analyze_source(src, "t.ar").diagnostics[0]
        self.assertIn("عدد أو نص", diag.message)

    def test_loop_variable_inference(self):
        bad = "ق: قائمة[نص] = ['أ']\nلكل س في ق:\n    ع: عدد = س\n"
        self.assertEqual(_codes(bad), ["AR300"])
        good = "ق: قائمة[عدد] = [1, 2]\nلكل س في ق:\n    ع: عدد = س + 1\n"
        self.assertEqual(_codes(good), [])


class TypedProgramTests(unittest.TestCase):
    def test_typed_functions_and_generics(self):
        src = (
            "دالة متوسط(أرقام: قائمة[عدد]) -> عدد_عشري:\n"
            "    مجموع: عدد = 0\n"
            "    لكل رقم في أرقام:\n"
            "        مجموع = مجموع + رقم\n"
            "    ارجع مجموع / طول(أرقام)\n"
            "\n"
            "دالة ابحث(ق: قائمة[نص], هدف: نص) -> نص | لاشيء:\n"
            "    لكل عنصر في ق:\n"
            "        اذا عنصر == هدف:\n"
            "            ارجع عنصر\n"
            "    ارجع لاشيء\n"
            "\n"
            "ن = متوسط([2, 4, 6])\n"
            "ع = ابحث(['أ', 'ب'], 'ب')\n"
            "اختياري: عدد | لاشيء = لاشيء\n"
            "اختياري = 5\n"
            "اذا اختياري == لاشيء:\n"
            "    تجاوز\n"
        )
        self.assertEqual(_codes(src), [])

    def test_higher_order_function_type(self):
        src = (
            "دالة تطبيق(م: دالة(عدد, عدد) -> عدد, ق: قائمة[عدد]) -> عدد:\n"
            "    مجموع: عدد = 0\n"
            "    لكل عنصر في ق:\n"
            "        مجموع = م(مجموع, عنصر)\n"
            "    ارجع مجموع\n"
            "\n"
            "دالة جمع(أ: عدد, ب: عدد) -> عدد:\n"
            "    ارجع أ + ب\n"
            "نتيجة: عدد = تطبيق(جمع, [1, 2, 3])\n"
        )
        self.assertEqual(_codes(src), [])

    def test_containers_and_methods(self):
        src = (
            "ق: قائمة[عدد] = [1, 2, 3]\n"
            "قام: قاموس[نص, عدد] = {'أ': 1}\n"
            "م: مجموعة[نص] = {'أ', 'ب'}\n"
            "ق.أضف(4)\n"
            "ق.فرز()\n"
            "قام['ب'] = 2\n"
            "م.أضف_للمجموعة('ج')\n"
            "ع = ق[0] + قام['أ']\n"
            "ص: عدد = طول(ق) + طول(م)\n"
        )
        self.assertEqual(_codes(src), [])

    def test_typed_class(self):
        good = (
            "فئة نقطة:\n"
            "    دالة منشئ(ذاتية, س: عدد, ص: عدد):\n"
            "        ذاتية.س = س\n"
            "        ذاتية.ص = ص\n"
            "    دالة مجموع_مع(ذاتية, أخرى: نقطة) -> عدد:\n"
            "        ارجع ذاتية.س + أخرى.س\n"
            "ن1 = نقطة(1, 2)\n"
            "ن2 = نقطة(3, 4)\n"
            "نتيجة: عدد = ن1.مجموع_مع(ن2)\n"
        )
        self.assertEqual(_codes(good), [])

        bad_ctor = (
            "فئة نقطة:\n"
            "    دالة منشئ(ذاتية, س: عدد):\n"
            "        ذاتية.س = س\n"
            "ن = نقطة('أ')\n"
        )
        self.assertEqual(_codes(bad_ctor), ["AR304"])

        bad_method = (
            "فئة عداد:\n"
            "    دالة منشئ(ذاتية):\n"
            "        ذاتية.قيمة = 0\n"
            "    دالة زد(ذاتية, خطوة: عدد) -> عدد:\n"
            "        ارجع خطوة\n"
            "ع = عداد()\n"
            "ع.زد('نص')\n"
        )
        self.assertEqual(_codes(bad_method), ["AR304"])

    def test_builtins_and_widening(self):
        good = (
            "عدد_عشري_قيمة: عدد_عشري = 5\n"
            "ق = [1, 2, 3]\n"
            "ن: عدد = طول(ق) + تحويل_إلي_عدد('2')\n"
            "سلسلة: نص = تحويل_إلي_نص(ن)\n"
        )
        self.assertEqual(_codes(good), [])
        bad = "ن: نص = طول('أبج')\n"
        self.assertEqual(_codes(bad), ["AR300"])

    def test_comparisons_and_membership(self):
        self.assertEqual(_codes("اذا 1 == 'أ':\n    تجاوز\n"), ["AR300"])
        self.assertEqual(_codes("اذا 1 > 'أ':\n    تجاوز\n"), ["AR300"])
        self.assertEqual(_codes("اذا 1 في ['أ', 'ب']:\n    تجاوز\n"), ["AR300"])
        self.assertEqual(_codes("اذا 'أ' في ['أ', 'ب']:\n    تجاوز\n"), [])


if __name__ == "__main__":
    unittest.main()
