# -*- coding: utf-8 -*-
"""تشغيل محرر AR Editor من جذر المشروع.

    python AR_Editor.py
    python AR_Editor.py "projects ( .ar)\\calculator.ar"
"""

import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

if len(sys.argv) >= 3 and sys.argv[1] == "--run-ar":
    # وضع داخلي للنسخة المبنية (PyInstaller): تشغيل ملف .ar كعملية فرعية
    if sys.stdout is None:
        try:
            sys.stdout = open(1, "w", encoding="utf-8", closefd=False)
        except Exception:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        try:
            sys.stderr = open(2, "w", encoding="utf-8", closefd=False)
        except Exception:
            sys.stderr = open(os.devnull, "w", encoding="utf-8")
    from ar_lang.cli import main as cli_main  # noqa: E402

    raise SystemExit(cli_main(["run", sys.argv[2], *sys.argv[3:]]))

from ar_editor.main import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
