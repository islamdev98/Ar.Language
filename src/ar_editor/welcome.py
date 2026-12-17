# -*- coding: utf-8 -*-
"""صفحة الترحيب التي تظهر عند عدم وجود ملفات مفتوحة."""

from __future__ import annotations

import os

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .icons import app_icon, make_icon


class WelcomePage(QWidget):
    newRequested = pyqtSignal()
    openFileRequested = pyqtSignal()
    openFolderRequested = pyqtSignal()
    sampleRequested = pyqtSignal(str)
    recentRequested = pyqtSignal(str)

    def __init__(self, samples: list[str], palette: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("WelcomePage")
        self._samples = list(samples)
        self._recent: list[str] = []
        self._palette = palette
        self._action_buttons: list[tuple[QPushButton, str]] = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        content = QWidget()
        content.setObjectName("WelcomePage")
        scroll.setWidget(content)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(40, 6, 40, 6)
        layout.setSpacing(2)
        layout.addStretch(1)

        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(44, 44))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(logo)

        title = QLabel("AR Editor")
        title.setObjectName("WelcomeTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("بيئة تطوير احترافية للغة البرمجة العربية ar (ltc)")
        subtitle.setObjectName("WelcomeSubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)

        layout.addSpacing(4)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        cards.addStretch(1)
        actions = [
            ("new", "ملف جديد", "Ctrl+N", self.newRequested.emit),
            ("open", "فتح ملف", "Ctrl+O", self.openFileRequested.emit),
            ("folder", "فتح مجلد", "Ctrl+Shift+O", self.openFolderRequested.emit),
        ]
        for icon_name, text, shortcut, slot in actions:
            btn = QPushButton(f"{text}\n{shortcut}")
            btn.setMinimumSize(160, 54)
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(slot)
            btn.setStyleSheet(
                f"QPushButton {{ background:{palette['panel']}; border:1px solid {palette['border']};"
                f" border-radius:8px; padding:4px 10px; font-size:13px; font-weight:600; }}"
                f"QPushButton:hover {{ background:{palette['button_hover']}; border-color:{palette['accent']}; }}"
            )
            cards.addWidget(btn)
            self._action_buttons.append((btn, icon_name))
        cards.addStretch(1)
        layout.addLayout(cards)

        layout.addSpacing(2)

        columns = QHBoxLayout()
        columns.setSpacing(20)

        # عمود الأمثلة
        samples_box = QVBoxLayout()
        samples_box.setSpacing(0)
        samples_title = QLabel("أمثلة جاهزة")
        samples_title.setObjectName("SectionLabel")
        samples_box.addWidget(samples_title)
        self.samples_container = QVBoxLayout()
        self.samples_container.setSpacing(0)
        samples_box.addLayout(self.samples_container)
        samples_box.addStretch(1)
        columns.addLayout(samples_box, 1)

        # عمود الملفات الأخيرة
        recent_box = QVBoxLayout()
        recent_box.setSpacing(0)
        recent_title = QLabel("الملفات الأخيرة")
        recent_title.setObjectName("SectionLabel")
        recent_box.addWidget(recent_title)
        self.recent_container = QVBoxLayout()
        self.recent_container.setSpacing(0)
        recent_box.addLayout(self.recent_container)
        recent_box.addStretch(1)
        columns.addLayout(recent_box, 1)

        layout.addLayout(columns)
        layout.addSpacing(2)

        tips = QLabel(
            "نصيحة: اضغط F5 لتشغيل الملف الحالي، وCtrl+Space للإكمال التلقائي، وF1 لعرض كل الاختصارات."
        )
        tips.setObjectName("WelcomeSubtitle")
        tips.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tips.setWordWrap(True)
        layout.addWidget(tips)
        layout.addStretch(1)

        self._rebuild_samples()
        self._rebuild_recent()

    def set_theme(self, palette: dict) -> None:
        self._palette = palette
        for btn, icon_name in self._action_buttons:
            btn.setIcon(make_icon(icon_name, palette["fg"], palette["panel"]))
        self._rebuild_samples()
        self._rebuild_recent()

    def set_recent_files(self, files: list[str]) -> None:
        self._recent = list(files)[:8]
        self._rebuild_recent()

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _make_link_button(self, text: str, slot) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName("LinkButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(text)
        btn.clicked.connect(slot)
        btn.setStyleSheet(
            f"QPushButton {{ text-align:left; background:transparent; border:none;"
            f" color:{self._palette['accent']}; padding:1px 2px; font-size:12px; }}"
            f"QPushButton:hover {{ color:{self._palette['accent_hover']}; }}"
        )
        return btn

    def _rebuild_samples(self) -> None:
        self._clear_layout(self.samples_container)
        if not self._samples:
            label = QLabel("لا توجد أمثلة")
            label.setObjectName("WelcomeSubtitle")
            self.samples_container.addWidget(label)
            return
        for path in self._samples[:5]:
            name = os.path.basename(path)
            btn = self._make_link_button(f"• {name}", lambda _c=False, p=path: self.sampleRequested.emit(p))
            self.samples_container.addWidget(btn)

    def _rebuild_recent(self) -> None:
        self._clear_layout(self.recent_container)
        if not self._recent:
            label = QLabel("لا توجد ملفات حديثة")
            label.setObjectName("WelcomeSubtitle")
            self.recent_container.addWidget(label)
            return
        for path in self._recent[:5]:
            label = f"• {os.path.basename(path)}  —  {os.path.dirname(path)}"
            btn = self._make_link_button(label, lambda _c=False, p=path: self.recentRequested.emit(p))
            self.recent_container.addWidget(btn)
