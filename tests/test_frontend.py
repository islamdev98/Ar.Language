# -*- coding: utf-8 -*-
"""اختبارات الواجهة الأمامية: التطبيع، الـ lexer، الـ parser، الدلالة، CLI check."""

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

from ar_lang import ast_nodes as A  # noqa: E402
from ar_lang.cli import _runtime_namespace  # noqa: E402
from ar_lang.diagnostics import TranslationError  # noqa: E402
from ar_lang.frontend import analyze_file, analyze_source, format_diagnostics  # noqa: E402
from ar_lang.lexer import tokenize  # noqa: E402
from ar_lang.normalize import normalize_word  # noqa: E402
from ar_lang.parser import parse_source  # noqa: E402
from ar_lang.tokens import DEDENT, EOF, INDENT, KEYWORD, NEWLINE, NUMBER, OP, STRING  # noqa: E402
from ar_lang.translator import translate  # noqa: E402


def _run_ar(source: str) -> dict:
    py = translate(source, add_runtime_import=False)
    ns = _runtime_namespace()
    ns["__name__"] = "__main__"
    exec(compile(py, "<test>", "exec"), ns)
    return ns


class NormalizationTests(unittest.TestCase):
    def test_keyword_normalization(self):
        self.assertEqual(normalize_word("إِذَا"), "اذا")
        self.assertEqual(normalize_word("دَالَةٌ"), "داله")
        self.assertEqual(normalize_word("دالـــة"), "داله")
        self.assertEqual(normalize_word("إلى"), "الي")
        self.assertEqual(normalize_word("قيمة"), "قيمه")

    def test_user_identifiers_are_not_normalized(self):
        ns = _run_ar("قيمه = 1\nقيمة = 2\nناتج = قيمه + قيمة\n")
        self.assertEqual(ns["قيمه"], 1)
        self.assertEqual(ns["قيمة"], 2)
        self.assertEqual(ns["ناتج"], 3)

    def test_diacritics_in_keywords_parse_and_run(self):
        ns = _run_ar(
            "دَالَة ضعف(س):\n"
            "    إِذَا س > 0:\n"
            "        ارجع س * 2\n"
            "    وَإِلَّا:\n"
            "        ارجع 0\n"
            "ناتج = ضعف(4)\n"
        )
        self.assertEqual(ns["ناتج"], 8)


class LexerTests(unittest.TestCase):
    def test_tokens_kinds_and_operators(self):
        tokens = tokenize("س = 5\nاذا س يساوي 5:\n    اطبع('أ')\n")
        kinds = {t.kind for t in tokens}
        for expected in (KEYWORD, OP, NUMBER, STRING, NEWLINE, INDENT, DEDENT, EOF):
            self.assertIn(expected, kinds)
        self.assertIn("==", [t.canonical for t in tokens if t.kind == OP])
        self.assertIn("if", [t.canonical for t in tokens if t.kind == KEYWORD])

    def test_indent_dedent_and_arabic_punctuation(self):
        tokens = tokenize("اذا صحيح:\n    ق = [1، 2]\n    ق.أضف(3)؛ ق.فرز()\n")
        canon = [(t.kind, t.canonical) for t in tokens]
        self.assertIn((INDENT, "INDENT"), canon)
        self.assertIn((DEDENT, "DEDENT"), canon)
        self.assertIn((OP, ","), canon)
        self.assertIn((OP, ";"), canon)

    def test_lexer_errors(self):
        cases = [
            ("س = $\n", "AR100"),
            ("س = 'نص غير مغلق\n", "AR101"),
            ("اذا صحيح:\n    س = 1\n  س = 2\n", "AR104"),
            ("اذا صحيح:\n \tس = 1\n", "AR102"),
            ("س = 0b_\n", "AR103"),
        ]
        for src, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(TranslationError) as ctx:
                    tokenize(src, "t.ar")
                self.assertEqual(ctx.exception.code, code)
                self.assertIsNotNone(ctx.exception.lineno)
                self.assertIsNotNone(ctx.exception.offset)


class ParserTests(unittest.TestCase):
    def test_function_annotations_ast(self):
        module = parse_source(
            "دالة جمع(أ: عدد, ب: عدد) -> عدد:\n"
            "    ارجع أ + ب\n",
            "t.ar",
        )
        fn = module.body[0]
        self.assertIsInstance(fn, A.FunctionDef)
        self.assertEqual(fn.name, "جمع")
        self.assertEqual(fn.returns.name, "عدد")
        self.assertEqual([p.name for p in fn.params], ["أ", "ب"])
        self.assertEqual([p.annotation.name for p in fn.params], ["عدد", "عدد"])
        self.assertIsInstance(fn.body[0], A.Return)
        self.assertGreaterEqual(fn.span.line, 1)

    def test_union_and_function_types(self):
        module = parse_source(
            "دالة ف(م: دالة(عدد, عدد) -> عدد, س: عدد | لاشيء) -> نص أو لاشيء:\n"
            "    تجاوز\n",
            "t.ar",
        )
        fn = module.body[0]
        hof = fn.params[0].annotation
        self.assertEqual(hof.name, "دالة")
        self.assertEqual([a.name for a in hof.args], ["عدد", "عدد"])
        self.assertEqual(hof.returns.name, "عدد")
        optional = fn.params[1].annotation
        self.assertTrue(optional.is_union)
        self.assertEqual([o.name for o in optional.options], ["عدد", "لاشيء"])
        ret = fn.returns
        self.assertTrue(ret.is_union)
        self.assertEqual([o.name for o in ret.options], ["نص", "لاشيء"])

    def test_elif_chain_and_constructor_name(self):
        module = parse_source(
            "اذا س == 1:\n"
            "    تجاوز\n"
            "أو س == 2:\n"
            "    تجاوز\n"
            "وإلا:\n"
            "    تجاوز\n"
            "\n"
            "فئة أ:\n"
            "    دالة منشئ(ذاتية):\n"
            "        تجاوز\n",
            "t.ar",
        )
        if_node = module.body[0]
        self.assertIsInstance(if_node, A.If)
        self.assertIsInstance(if_node.orelse[0], A.If)
        self.assertTrue(if_node.orelse[0].orelse)
        cls = module.body[1]
        self.assertIsInstance(cls, A.ClassDef)
        self.assertEqual(cls.body[0].name, "__init__")

    def test_parser_error_codes(self):
        cases = [
            ("اذا س يساوي 1\n    اطبع(1)\n", "AR116"),
            ("اذا س يساوي 1:\nتجاوز\n", "AR113"),
            ("س = (1 + 2\n", "AR111"),
            ("س =\n", "AR112"),
            ("1 = س\n", "AR114"),
            ("أو س:\n    تجاوز\n", "AR117"),
            ("دالة ف():\n    اطبع(س=1, س=2)\n", "AR118"),
        ]
        for src, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(TranslationError) as ctx:
                    parse_source(src, "t.ar")
                self.assertEqual(ctx.exception.code, code)


class SemanticTests(unittest.TestCase):
    def _codes(self, source: str):
        return [(d.code, d.severity) for d in analyze_source(source, "t.ar").diagnostics]

    def test_undefined_name_with_hint(self):
        result = analyze_source("عدد_كلي = 1\nاطبع(عدد_كل)\n", "t.ar")
        self.assertFalse(result.ok)
        diag = result.diagnostics[0]
        self.assertEqual(diag.code, "AR201")
        self.assertIsNotNone(diag.hint)
        self.assertIn("عدد_كلي", diag.hint)

    def test_context_errors(self):
        self.assertEqual(self._codes("ارجع 1\n"), [("AR203", "error")])
        self.assertEqual(self._codes("كسر\n"), [("AR204", "error")])
        self.assertEqual(self._codes("استمرار\n"), [("AR205", "error")])
        self.assertEqual(self._codes("انبعث 1\n"), [("AR206", "error")])

    def test_duplicate_definition_is_warning(self):
        result = analyze_source(
            "دالة ف():\n    تجاوز\nدالة ف():\n    تجاوز\n",
            "t.ar",
        )
        self.assertTrue(result.ok)
        self.assertEqual([(d.code, d.severity) for d in result.diagnostics], [("AR202", "warning")])

    def test_closures_and_class_scope(self):
        closure = analyze_source(
            "دالة خارج():\n"
            "    س = 1\n"
            "    دالة داخل():\n"
            "        ارجع س\n"
            "    ارجع داخل()\n",
            "t.ar",
        )
        self.assertEqual(closure.diagnostics, [])

        class_scope = analyze_source(
            "فئة أ:\n"
            "    س = 1\n"
            "    دالة ف(ذاتية):\n"
            "        ارجع س\n",
            "t.ar",
        )
        codes = [d.code for d in class_scope.diagnostics]
        self.assertIn("AR201", codes)

    def test_comprehension_scope_does_not_leak(self):
        result = analyze_source("ق = [س لكل س في [1, 2]]\nاطبع(س)\n", "t.ar")
        self.assertEqual([d.code for d in result.diagnostics], ["AR201"])

    def test_star_import_opens_scope(self):
        result = analyze_source(
            "من مكتبة_التطبيقات استخرج *\nاطبع(شيء_من_المكتبة)\n",
            "t.ar",
        )
        self.assertTrue(result.ok)

    def test_star_import_inside_function_rejected(self):
        result = analyze_source(
            "دالة ف():\n    من مكتبة_التطبيقات استخرج *\n",
            "t.ar",
        )
        self.assertEqual([d.code for d in result.diagnostics], ["AR119"])


class FrontendTests(unittest.TestCase):
    def test_analyze_source_syntax_error(self):
        result = analyze_source("اذا س:\n", "bad.ar")
        self.assertIsNone(result.module)
        self.assertEqual(len(result.diagnostics), 1)
        self.assertEqual(result.diagnostics[0].code, "AR113")
        self.assertEqual(result.diagnostics[0].filename, "bad.ar")
        self.assertFalse(result.ok)
        text = format_diagnostics(result.diagnostics)
        self.assertIn("[AR113]", text)
        self.assertIn("bad.ar", text)

    def test_analyze_file_handles_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ok.ar")
            with open(path, "w", encoding="utf-8-sig") as fh:
                fh.write("س: عدد = 5\nاطبع(س)\n")
            result = analyze_file(path)
            self.assertTrue(result.ok)
            self.assertEqual(result.diagnostics, [])


class CliCheckTests(unittest.TestCase):
    def _run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, os.path.join(ROOT, "ar.py"), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )

    def test_check_valid_and_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = os.path.join(tmp, "good.ar")
            bad = os.path.join(tmp, "bad.ar")
            with open(good, "w", encoding="utf-8") as fh:
                fh.write("س: عدد = 5\nاطبع(س)\n")
            with open(bad, "w", encoding="utf-8") as fh:
                fh.write("س: عدد = 'نص'\n")

            ok = self._run_cli("check", good)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn("0 خطأ", ok.stdout)

            fail = self._run_cli("check", bad)
            self.assertEqual(fail.returncode, 1)
            self.assertIn("AR300", fail.stdout)

    def test_run_and_compile_validate_before_executing(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "bad.ar")
            out = os.path.join(tmp, "bad.py")
            with open(bad, "w", encoding="utf-8") as fh:
                fh.write("س: عدد = 'نص'\nاطبع('SHOULD_NOT_PRINT')\n")

            run = self._run_cli("run", bad)
            self.assertEqual(run.returncode, 1)
            self.assertNotIn("SHOULD_NOT_PRINT", run.stdout)
            self.assertIn("AR300", run.stderr)

            comp = self._run_cli("compile", bad, "-o", out)
            self.assertEqual(comp.returncode, 1)
            self.assertFalse(os.path.exists(out))
            self.assertIn("AR300", comp.stderr)


if __name__ == "__main__":
    unittest.main()
