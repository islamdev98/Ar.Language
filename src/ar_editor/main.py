# -*- coding: utf-8 -*-
"""نقطة تشغيل محرر AR Editor."""

from __future__ import annotations

import os
import sys


def main(argv: list[str] | None = None) -> int:
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QFont
    from PyQt6.QtWidgets import QApplication

    from .icons import app_icon
    from .mainwindow import MainWindow

    args = list(sys.argv if argv is None else argv)
    app = QApplication(args)
    app.setApplicationName("AR Editor")
    app.setOrganizationName("ArLanguage")
    app.setStyle("Fusion")
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app.setFont(QFont("Segoe UI", 9))
    app.setWindowIcon(app_icon())

    window = MainWindow()
    window.show()

    # فتح ملف إذا مُرر كوسيط من سطر الأوامر
    for arg in args[1:]:
        if os.path.isfile(arg) and arg.lower().endswith(".ar"):
            window.open_file(arg)
            break

    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
