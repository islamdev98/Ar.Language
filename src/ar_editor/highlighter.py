# -*- coding: utf-8 -*-
"""تلوين الصياغة (Syntax Highlighting) للغة ar (ltc) والأكواد المختلطة مع Python."""

from __future__ import annotations

import re

from PyQt6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat

from ar_lang.keywords import ATTR_MAP, KEYWORDS, OR_WORDS

# كلمات محجوزة إضافية للاستيراد / الحلقات
EXTRA_KEYWORDS = {
    "من", "استورد", "استخرج", "كرر", "وإلا", "والا", "إذا", "حتى",
}

CONSTANT_WORDS = {"صحيح", "خطأ", "لاشيء", "لا_شيء", "True", "False", "None"}
SELF_WORDS = {"ذاتية", "self"}
DEF_PREV_WORDS = {"دالة", "داله", "فئة", "صنف", "class"}

KEYWORDS_SET = set(KEYWORDS.keys()) | set(OR_WORDS) | EXTRA_KEYWORDS
# كلمات إنجليزية شائعة قد تظهر في مشاريع مختلطة
EN_KEYWORDS = {
    "if", "elif", "else", "while", "for", "in", "def", "class", "return",
    "break", "continue", "pass", "try", "except", "finally", "with", "as",
    "import", "from", "yield", "assert", "del", "and", "or", "not", "is",
    "lambda", "global", "nonlocal", "raise",
}
KEYWORDS_SET |= EN_KEYWORDS

# الدوال والمكتبات المدمجة في وقت التشغيل + دوال Python الشائعة
BUILTIN_NAMES = {
    # runtime.py
    "اطبع", "ادخل", "مدخل", "نوع", "طول",
    "تحويل_إلي_نص", "تحويل_إلي_عدد", "تحويل_إلي_عدد_عشري", "تحويل_إلي_بايت",
    "قائمة", "قاموس", "مجموعة", "صفيف", "كرر",
    "مرتب", "مرقم", "مطابق", "طبق", "صفي", "عكس", "كل", "أي",
    "اجمع", "أقصى", "أدنى", "قيمة_مطلقة", "تحقق_من_النوع", "تحقق_من_الفراغ",
    "اخرج", "وقت", "نوم", "اقرأ_الوقت",
    "تجزئة_النص", "دمج_النصوص", "تحقق_من_المفتاح", "تحقق_من_القيمة",
    "استبدل", "فتح_ملف", "إغلاق_ملف", "قراءة_ملف",
    "أضف", "أزل", "أدرج", "عدد", "نسخ", "فرغ", "امتد",
    "عكس_العناصر", "فرز", "فهرس",
    "تحديث_القاموس", "احصل", "احصل_بشكل_آمن", "عناصر", "عناصر_القاموس",
    "قيم", "مفاتيح", "نسخ_القاموس", "أزل_بالمفتاح", "أزل_الأخير",
    "اضبط", "من_مفاتيح",
    "اجمع_بين", "فرق", "تشابه", "فرق_متماثل",
    "أضف_للمجموعة", "أزل_من_المجموعة",
    # واجهة رسومية
    "نافذة", "نافذة_فرعية", "مربع", "تسمية_مدخل", "زر", "مربع_ادخال",
    "لوحة_الكانفس", "إطار", "إطار_تخطيط", "شريط_تمرير", "لوحة_تمرير",
    "صندوق_اختيار", "زر_اختيار", "قائمة_عرض", "قائمة_منسدلة",
    "إدخال_نص", "تسجيل", "شريط_تقدم", "صورة", "صوره",
    # سلحفاة
    "كائن_التحريك", "شاشة",
    # Python
    "print", "input", "len", "range", "str", "int", "float", "bool",
    "list", "dict", "set", "tuple", "open", "type", "isinstance",
    "enumerate", "zip", "map", "filter", "reversed", "sorted", "sum",
    "min", "max", "abs", "any", "all", "round", "bytes", "super",
    "Exception", "ValueError", "TypeError", "KeyError", "IndexError",
    "ZeroDivisionError", "FileNotFoundError", "RuntimeError", "StopIteration",
    "tk", "ttk", "tkinter", "random", "math", "time", "sys", "os",
}

STRING_PREFIXES = {"f", "r", "b", "u", "fr", "rf", "br", "rb"}

_NUMBER_RE = re.compile(
    r"(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|"
    r"(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?)"
)


def is_ident_start(ch: str) -> bool:
    return ch.isalpha() or ch == "_" or "\u0600" <= ch <= "\u06FF"


def is_ident_char(ch: str) -> bool:
    return ch.isalnum() or ch == "_" or "\u0600" <= ch <= "\u06FF"


def _fmt(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    if bold:
        f.setFontWeight(QFont.Weight.Bold)
    if italic:
        f.setFontItalic(True)
    return f


class ArHighlighter(QSyntaxHighlighter):
    """مُلوِّن الصياغة: يتعامل مع النصوص المتعددة الأسطر والتعليقات والكلمات المحجوزة."""

    def __init__(self, document, palette: dict):
        super().__init__(document)
        self._palette = palette
        self._formats: dict[str, QTextCharFormat] = {}
        self._build_formats()

    def _build_formats(self) -> None:
        p = self._palette
        self._formats = {
            "keyword": _fmt(p["keyword"]),
            "builtin": _fmt(p["builtin"]),
            "string": _fmt(p["string"]),
            "comment": _fmt(p["comment"], italic=True),
            "number": _fmt(p["number"]),
            "function": _fmt(p["function"]),
            "class": _fmt(p["class"], bold=True),
            "decorator": _fmt(p["decorator"]),
            "self": _fmt(p["self"], italic=True),
            "constant": _fmt(p["constant"]),
            "operator": _fmt(p["operator"]),
        }

    def set_theme(self, palette: dict) -> None:
        self._palette = palette
        self._build_formats()
        self.rehighlight()

    def highlightBlock(self, text: str) -> None:  # noqa: N802
        n = len(text)
        state = self.previousBlockState()
        if state not in (1, 2):
            state = 0
        i = 0

        # استكمال نص ثلاثي مفتوح من سطر سابق
        if state in (1, 2):
            delim = '"""' if state == 1 else "'''"
            idx = text.find(delim)
            if idx == -1:
                self.setFormat(0, n, self._formats["string"])
                self.setCurrentBlockState(state)
                return
            end = idx + 3
            self.setFormat(0, end, self._formats["string"])
            i = end
            self.setCurrentBlockState(0)

        prev_word = None
        while i < n:
            ch = text[i]

            if ch == "#":
                self.setFormat(i, n - i, self._formats["comment"])
                break

            # نص ثلاثي على سطر واحد أو بداية نص متعدد الأسطر
            if text.startswith('"""', i) or text.startswith("'''", i):
                delim = text[i:i + 3]
                idx = text.find(delim, i + 3)
                if idx == -1:
                    self.setFormat(i, n - i, self._formats["string"])
                    self.setCurrentBlockState(1 if delim == '"""' else 2)
                    break
                end = idx + 3
                self.setFormat(i, end - i, self._formats["string"])
                i = end
                prev_word = None
                continue

            # نص عادي بين علامتي تنصيص
            if ch in ("'", '"'):
                quote = ch
                j = i + 1
                while j < n:
                    if text[j] == "\\":
                        j += 2
                        continue
                    if text[j] == quote:
                        j += 1
                        break
                    j += 1
                self.setFormat(i, min(j, n) - i, self._formats["string"])
                i = j
                prev_word = None
                continue

            # ديكوريتور @
            if ch == "@" and not text[:i].strip():
                j = i + 1
                while j < n and is_ident_char(text[j]):
                    j += 1
                self.setFormat(i, j - i, self._formats["decorator"])
                i = max(j, i + 1)
                continue

            # رقم
            if ch.isdigit() or (ch == "." and i + 1 < n and text[i + 1].isdigit()):
                m = _NUMBER_RE.match(text, i)
                if m:
                    self.setFormat(i, m.end() - i, self._formats["number"])
                    i = m.end()
                    prev_word = None
                    continue

            # معرّف (عربي أو إنجليزي)
            if is_ident_start(ch):
                j = i + 1
                while j < n and is_ident_char(text[j]):
                    j += 1
                word = text[i:j]

                # بادئات النصوص مثل f"..." أو r'...'
                if j < n and text[j] in ("'", '"') and word.lower() in STRING_PREFIXES:
                    if text.startswith('"""', j) or text.startswith("'''", j):
                        delim = text[j:j + 3]
                        idx = text.find(delim, j + 3)
                        if idx == -1:
                            self.setFormat(i, n - i, self._formats["string"])
                            self.setCurrentBlockState(1 if delim == '"""' else 2)
                            break
                        end = idx + 3
                        self.setFormat(i, end - i, self._formats["string"])
                        i = end
                        prev_word = None
                        continue
                    quote = text[j]
                    k = j + 1
                    while k < n:
                        if text[k] == "\\":
                            k += 2
                            continue
                        if text[k] == quote:
                            k += 1
                            break
                        k += 1
                    self.setFormat(i, min(k, n) - i, self._formats["string"])
                    i = k
                    prev_word = None
                    continue

                # الفحص السياقي
                k = j
                while k < n and text[k] in " \t":
                    k += 1
                nxt = text[k] if k < n else ""
                is_attr = i > 0 and text[i - 1] == "."
                is_call = nxt == "("

                if prev_word in ("دالة", "داله", "def"):
                    self.setFormat(i, j - i, self._formats["function"])
                    prev_word = None
                elif prev_word in ("فئة", "صنف", "class"):
                    self.setFormat(i, j - i, self._formats["class"])
                    prev_word = None
                elif word in CONSTANT_WORDS:
                    self.setFormat(i, j - i, self._formats["constant"])
                elif word in SELF_WORDS:
                    self.setFormat(i, j - i, self._formats["self"])
                elif word in KEYWORDS_SET:
                    self.setFormat(i, j - i, self._formats["keyword"])
                    prev_word = word
                elif word in BUILTIN_NAMES:
                    self.setFormat(i, j - i, self._formats["builtin"])
                elif is_attr and is_call:
                    self.setFormat(i, j - i, self._formats["function"])
                elif is_call:
                    self.setFormat(i, j - i, self._formats["function"])

                if word not in ("دالة", "داله", "فئة", "صنف", "def", "class"):
                    prev_word = None
                i = j
                continue

            i += 1
