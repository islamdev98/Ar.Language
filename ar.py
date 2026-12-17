# -*- coding: utf-8 -*-
"""مشغّل لغة ar (ltc) — نقطة الدخول من جذر المشروع.

أمثلة::

    python ar.py run "projects ( .ar)/calculator.ar"
    python ar.py compile "projects ( .ar)/calculator.ar"
    python ar.py keywords
"""

import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from ar_lang.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
