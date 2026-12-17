# -*- coding: utf-8 -*-
"""شريط البحث والاستبدال داخل المحرر."""

from __future__ import annotations

from PyQt6.QtCore import QEvent, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .editor import CodeEditor


class FindBar(QWidget):
    closed = pyqtSignal()
    statusMessage = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("FindBar")
        self.editor: CodeEditor | None = None
        self._connected_editor: CodeEditor | None = None
        self._updating = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(5)

        row1 = QHBoxLayout()
        row1.setSpacing(6)
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("بحث...")
        self.find_edit.setClearButtonEnabled(True)
        row1.addWidget(self.find_edit, 1)

        self.count_label = QLabel("")
        self.count_label.setMinimumWidth(64)
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row1.addWidget(self.count_label)

        self.prev_btn = QPushButton("السابق")
        self.next_btn = QPushButton("التالي")
        row1.addWidget(self.prev_btn)
        row1.addWidget(self.next_btn)

        self.case_check = QCheckBox("مطابقة الحالة")
        self.whole_check = QCheckBox("كلمة كاملة")
        row1.addWidget(self.case_check)
        row1.addWidget(self.whole_check)

        self.close_btn = QToolButton()
        self.close_btn.setText("✕")
        self.close_btn.setToolTip("إغلاق البحث (Esc)")
        row1.addWidget(self.close_btn)
        root.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.replace_edit = QLineEdit()
        self.replace_edit.setPlaceholderText("استبدال بـ...")
        row2.addWidget(self.replace_edit, 1)
        self.replace_btn = QPushButton("استبدال")
        self.replace_all_btn = QPushButton("استبدال الكل")
        row2.addWidget(self.replace_btn)
        row2.addWidget(self.replace_all_btn)
        root.addLayout(row2)

        self.find_edit.textChanged.connect(self._update_search)
        self.case_check.toggled.connect(self._update_search)
        self.whole_check.toggled.connect(self._update_search)
        self.find_edit.returnPressed.connect(self.find_next)
        self.find_edit.installEventFilter(self)
        self.replace_edit.returnPressed.connect(self.replace_one)
        self.prev_btn.clicked.connect(self.find_prev)
        self.next_btn.clicked.connect(self.find_next)
        self.replace_btn.clicked.connect(self.replace_one)
        self.replace_all_btn.clicked.connect(self.replace_all)
        self.close_btn.clicked.connect(self.close_bar)
        self.hide()

    # ------------------------------------------------------------ الإعداد
    def set_theme(self, palette: dict) -> None:
        self.setStyleSheet(
            f"#FindBar {{ background:{palette['panel_alt']}; "
            f"border-bottom:1px solid {palette['border']}; }}"
        )

    def set_editor(self, editor: CodeEditor | None) -> None:
        if editor is self._connected_editor:
            self.editor = editor
            return
        if self._connected_editor is not None:
            try:
                self._connected_editor.textChanged.disconnect(self._on_editor_text_changed)
            except Exception:
                pass
        self._connected_editor = editor
        self.editor = editor
        if editor is not None:
            editor.textChanged.connect(self._on_editor_text_changed)
        if self.isVisible():
            self._update_search()

    def show_find(self, replace: bool = False, selected: str = "") -> None:
        if selected and "\n" not in selected and len(selected) <= 200:
            self.find_edit.blockSignals(True)
            self.find_edit.setText(selected)
            self.find_edit.blockSignals(False)
        self.show()
        self.raise_()
        self._update_search()
        if replace:
            self.replace_edit.setFocus()
            self.replace_edit.selectAll()
        else:
            self.find_edit.setFocus()
            self.find_edit.selectAll()

    def close_bar(self) -> None:
        if self.editor is not None:
            self.editor.set_search_pattern("")
        self.hide()
        self.closed.emit()
        if self.editor is not None:
            self.editor.setFocus()

    # ------------------------------------------------------------ البحث
    def _on_editor_text_changed(self) -> None:
        if not self._updating and self.isVisible():
            self._update_search()

    def _update_search(self, *_args) -> None:
        pattern = self.find_edit.text()
        if self.editor is None:
            self.count_label.setText("")
            return
        self._updating = True
        try:
            self.editor.set_search_pattern(
                pattern, self.case_check.isChecked(), self.whole_check.isChecked()
            )
        finally:
            self._updating = False
        self._update_count()

    def _update_count(self) -> None:
        if self.editor is None or not self.find_edit.text():
            self.count_label.setText("")
            return
        idx, total = self.editor.search_match_index()
        if total == 0:
            self.count_label.setText("لا نتائج")
        elif idx >= 0:
            self.count_label.setText(f"{idx + 1} / {total}")
        else:
            self.count_label.setText(f"{total} نتيجة")

    def find_next(self) -> bool:
        if self.editor is None:
            return False
        found = self.editor.find_text(
            self.find_edit.text(), True,
            self.case_check.isChecked(), self.whole_check.isChecked(),
        )
        self._update_count()
        if not found and self.find_edit.text():
            self.statusMessage.emit("لم يتم العثور على نتائج")
        return found

    def find_prev(self) -> bool:
        if self.editor is None:
            return False
        found = self.editor.find_text(
            self.find_edit.text(), False,
            self.case_check.isChecked(), self.whole_check.isChecked(),
        )
        self._update_count()
        if not found and self.find_edit.text():
            self.statusMessage.emit("لم يتم العثور على نتائج")
        return found

    # ------------------------------------------------------------ الاستبدال
    def replace_one(self) -> None:
        if self.editor is None:
            return
        pattern = self.find_edit.text()
        if not pattern:
            return
        cursor = self.editor.textCursor()
        selected = cursor.selectedText()
        flags = Qt.MatchFlag(0)
        # مقارنة بسيطة للنص المحدد مع خيارات البحث
        cs = self.case_check.isChecked()
        if cs:
            matches = selected == pattern
        else:
            matches = selected.lower() == pattern.lower()
        if cursor.hasSelection() and matches:
            cursor.insertText(self.replace_edit.text())
            self.editor.setTextCursor(cursor)
        self.find_next()

    def replace_all(self) -> int:
        if self.editor is None:
            return 0
        pattern = self.find_edit.text()
        if not pattern:
            return 0
        replacement = self.replace_edit.text()
        doc = self.editor.document()
        flags = self.editor._search_flags
        count = 0
        edit = self.editor.textCursor()
        edit.beginEditBlock()
        cursor = edit
        cursor.setPosition(0)
        while True:
            found = doc.find(pattern, cursor, flags)
            if found.isNull():
                break
            found.insertText(replacement)
            cursor = found
            count += 1
            if count > 100000:
                break
        edit.endEditBlock()
        self._update_search()
        self.statusMessage.emit(f"تم استبدال {count} نتيجة")
        return count

    # ------------------------------------------------------------ مفاتيح
    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close_bar()
            return
        super().keyPressEvent(event)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if obj is self.find_edit and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    self.find_prev()
                    return True
        return super().eventFilter(obj, event)
