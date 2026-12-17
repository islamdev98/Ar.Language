# -*- coding: utf-8 -*-
"""نوافذ الحوار: الإعدادات، الانتقال إلى سطر، الاختصارات، حول البرنامج."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QFontComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from .icons import app_icon


def _dialog_buttons(dialog: QDialog, ok_text: str, cancel_text: str = "إلغاء") -> QHBoxLayout:
    row = QHBoxLayout()
    row.addStretch(1)
    cancel_btn = QPushButton(cancel_text)
    cancel_btn.clicked.connect(dialog.reject)
    ok_btn = QPushButton(ok_text)
    ok_btn.setDefault(True)
    ok_btn.clicked.connect(dialog.accept)
    row.addWidget(cancel_btn)
    row.addWidget(ok_btn)
    return row


def ask_text(parent, title: str, label: str, default: str = "") -> str | None:
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setMinimumWidth(360)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel(label))
    edit = QLineEdit(default)
    edit.selectAll()
    layout.addWidget(edit)
    layout.addLayout(_dialog_buttons(dialog, "موافق"))
    edit.setFocus()
    if dialog.exec() == QDialog.DialogCode.Accepted:
        text = edit.text().strip()
        return text or None
    return None


class GoToLineDialog(QDialog):
    def __init__(self, parent, max_line: int, current: int = 1):
        super().__init__(parent)
        self.setWindowTitle("الانتقال إلى سطر")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"رقم السطر (1 - {max_line}):"))
        self.spin = QSpinBox()
        self.spin.setRange(1, max(1, max_line))
        self.spin.setValue(max(1, min(current, max(1, max_line))))
        self.spin.selectAll()
        layout.addWidget(self.spin)
        layout.addLayout(_dialog_buttons(self, "انتقال"))
        self.spin.setFocus()

    def line(self) -> int:
        return self.spin.value()


class SettingsDialog(QDialog):
    def __init__(self, parent, values: dict):
        super().__init__(parent)
        self.setWindowTitle("الإعدادات")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        editor_group = QGroupBox("المحرر")
        form = QFormLayout(editor_group)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("داكن", "dark")
        self.theme_combo.addItem("فاتح", "light")
        idx = self.theme_combo.findData(values.get("theme", "dark"))
        self.theme_combo.setCurrentIndex(max(0, idx))
        form.addRow("المظهر:", self.theme_combo)

        self.font_combo = QFontComboBox()
        self.font_combo.setFontFilters(QFontComboBox.FontFilter.MonospacedFonts)
        current_font = QFont(values.get("font_family", "Consolas"))
        self.font_combo.setCurrentFont(current_font)
        form.addRow("الخط:", self.font_combo)

        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(6, 48)
        self.font_size_spin.setValue(int(values.get("font_size", 12)))
        form.addRow("حجم الخط:", self.font_size_spin)

        self.tab_spin = QSpinBox()
        self.tab_spin.setRange(1, 16)
        self.tab_spin.setValue(int(values.get("tab_size", 4)))
        form.addRow("حجم المسافة البادئة (مسافات):", self.tab_spin)

        self.wrap_check = QCheckBox("لف الأسطر الطويلة")
        self.wrap_check.setChecked(bool(values.get("word_wrap", False)))
        form.addRow("", self.wrap_check)

        self.line_numbers_check = QCheckBox("إظهار أرقام الأسطر")
        self.line_numbers_check.setChecked(bool(values.get("line_numbers", True)))
        form.addRow("", self.line_numbers_check)

        self.auto_close_check = QCheckBox("إغلاق الأقواس والعلامات تلقائيًا")
        self.auto_close_check.setChecked(bool(values.get("auto_close", True)))
        form.addRow("", self.auto_close_check)

        self.restore_check = QCheckBox("استعادة الملفات المفتوحة عند بدء التشغيل")
        self.restore_check.setChecked(bool(values.get("restore_session", True)))
        form.addRow("", self.restore_check)

        layout.addWidget(editor_group)
        layout.addLayout(_dialog_buttons(self, "حفظ"))

    def values(self) -> dict:
        return {
            "theme": self.theme_combo.currentData(),
            "font_family": self.font_combo.currentFont().family(),
            "font_size": self.font_size_spin.value(),
            "tab_size": self.tab_spin.value(),
            "word_wrap": self.wrap_check.isChecked(),
            "line_numbers": self.line_numbers_check.isChecked(),
            "auto_close": self.auto_close_check.isChecked(),
            "restore_session": self.restore_check.isChecked(),
        }


SHORTCUTS = [
    ("ملف جديد", "Ctrl+N"),
    ("فتح ملف", "Ctrl+O"),
    ("فتح مجلد", "Ctrl+Shift+O"),
    ("حفظ", "Ctrl+S"),
    ("حفظ باسم", "Ctrl+Shift+S"),
    ("إغلاق التبويب", "Ctrl+W"),
    ("تشغيل الملف الحالي", "F5 / Ctrl+Enter"),
    ("إيقاف التشغيل", "Shift+F5"),
    ("تشغيل في الطرفية", "Ctrl+F5"),
    ("فحص الصياغة", "F7"),
    ("بحث", "Ctrl+F"),
    ("بحث واستبدال", "Ctrl+H"),
    ("البحث التالي / السابق", "F3 / Shift+F3"),
    ("الانتقال إلى سطر", "Ctrl+G"),
    ("تعليق / إلغاء التعليق", "Ctrl+/"),
    ("تكرار السطر", "Ctrl+D"),
    ("حذف السطر", "Ctrl+Shift+K"),
    ("تحريك السطر لأعلى / لأسفل", "Alt+↑ / Alt+↓"),
    ("إكمال تلقائي", "Ctrl+Space"),
    ("تكبير / تصغير الخط", "Ctrl+= / Ctrl+-"),
    ("إعادة حجم الخط", "Ctrl+0"),
    ("تبديل المظهر", "Ctrl+Shift+T"),
    ("الإعدادات", "Ctrl+,"),
    ("ملء الشاشة", "F11"),
    ("هذه القائمة", "F1"),
]


class ShortcutsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("الاختصارات")
        self.resize(440, 520)
        layout = QVBoxLayout(self)
        table = QTableWidget(len(SHORTCUTS), 2)
        table.setHorizontalHeaderLabels(["الأمر", "الاختصار"])
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        for row, (name, keys) in enumerate(SHORTCUTS):
            table.setItem(row, 0, QTableWidgetItem(name))
            key_item = QTableWidgetItem(keys)
            key_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(row, 1, key_item)
        layout.addWidget(table)
        close_btn = QPushButton("إغلاق")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignLeft)


class AboutDialog(QDialog):
    def __init__(self, parent=None, version: str = "2.0"):
        super().__init__(parent)
        self.setWindowTitle("حول AR Editor")
        self.setFixedWidth(420)
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(72, 72))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(logo)
        title = QLabel("AR Editor")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size:22px;font-weight:700;")
        layout.addWidget(title)
        sub = QLabel(f"الإصدار {version} — محرر لغة ar (ltc)")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(sub)
        desc = QLabel(
            "محرر أكواد احترافي مبني بـ PyQt6 للغة البرمجة العربية ar (ltc).\n"
            "يدعم تلوين الصياغة، الإكمال التلقائي، تشغيل البرامج، فحص الأخطاء،\n"
            "واستكشاف المشاريع — بسورس كود مفتوح بالكامل."
        )
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc)
        link = QLabel(
            '<a href="https://github.com/islamdev98/Ar.Language">'
            "github.com/islamdev98/Ar.Language</a>"
        )
        link.setOpenExternalLinks(True)
        link.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(link)
        close_btn = QPushButton("إغلاق")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignCenter)
