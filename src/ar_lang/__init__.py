# -*- coding: utf-8 -*-
"""ar language (ltc) — نسخة مفتوحة المصدر مُعاد بناؤها.

المكونات:
- ``translator``: يحوّل كود ar إلى Python.
- ``runtime``: الدوال والمكتبات العربية (tkinter, turtle, random, ...).
- ``keywords``: جداول الكلمات المحجوزة.
- ``cli``: أوامر التشغيل والترجمة.
"""

from .frontend import AnalysisResult, analyze_file, analyze_source
from .translator import TranslationError, translate, translate_file

__version__ = "2.0.0-rebuilt"

__all__ = [
    "translate",
    "translate_file",
    "TranslationError",
    "analyze_source",
    "analyze_file",
    "AnalysisResult",
    "__version__",
]
