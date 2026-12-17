# -*- coding: utf-8 -*-
"""مستكشف المشروع (شجرة الملفات) + لوحة مخطط الرموز (Outline)."""

from __future__ import annotations

import os
import re
import subprocess
import sys

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .dialogs import ask_text
from .icons import make_icon

SKIP_DIRS = {".git", "__pycache__", "node_modules", "venv", ".venv", "comp"}
FILE_PATH_ROLE = Qt.ItemDataRole.UserRole


def make_file_icon(name: str, ext: str = "", color: str = "#d5d9e0") -> QPixmap:
    size = 32
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(size / 24.0, size / 24.0)
    pen = p.pen()
    pen.setColor(QColor(color))
    pen.setWidthF(1.6)
    p.setPen(pen)
    p.drawRoundedRect(QRectF(5, 2.5, 14, 19), 2, 2)
    ext = (ext or "").lower().lstrip(".")
    if ext in ("ar", "py"):
        badge = "#e67e22" if ext == "ar" else "#3776ab"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(badge))
        p.drawRoundedRect(QRectF(2, 12, 20, 9), 2, 2)
        f = QFont("Segoe UI")
        f.setBold(True)
        f.setPixelSize(8)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(2, 12, 20, 9, Qt.AlignmentFlag.AlignCenter, ext)
    else:
        p.drawLine(8, 8, 16, 8)
        p.drawLine(8, 12, 16, 12)
        p.drawLine(8, 16, 13, 16)
    p.end()
    return pix


class ProjectExplorer(QWidget):
    fileActivated = pyqtSignal(str)
    runRequested = pyqtSignal(str)
    folderChanged = pyqtSignal(str)
    statusMessage = pyqtSignal(str)

    def __init__(self, palette: dict, parent=None):
        super().__init__(parent)
        self._palette = palette
        self.root_path = ""
        self._icon_cache: dict[tuple, object] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(6, 4, 6, 4)
        header_layout.setSpacing(2)
        self.path_label = QLabel("لم يتم فتح مجلد")
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        header_layout.addWidget(self.path_label, 1)

        self._tool_buttons = []
        for name, tooltip, slot in (
            ("folder", "فتح مجلد", self.open_folder_dialog),
            ("refresh", "تحديث", self.refresh),
            ("new", "ملف جديد", self.new_file),
            ("new", "مجلد جديد", self.new_folder),
        ):
            btn = QToolButton()
            btn.setToolTip(tooltip)
            btn.setAutoRaise(True)
            btn.clicked.connect(slot)
            header_layout.addWidget(btn)
            self._tool_buttons.append((btn, name))
        layout.addWidget(header)

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("تصفية الملفات...")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setStyleSheet("margin:4px 6px;")
        layout.addWidget(self.filter_edit)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(15)
        self.tree.setUniformRowHeights(True)
        self.tree.setAnimated(False)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        layout.addWidget(self.tree, 1)

        self.tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree.itemExpanded.connect(self._on_item_expanded)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)
        self.filter_edit.textChanged.connect(self._apply_filter)
        self.set_theme(palette)

    # ------------------------------------------------------------ الثيم والأيقونات
    def set_theme(self, palette: dict) -> None:
        self._palette = palette
        self._icon_cache.clear()
        color = palette["fg"]
        for btn, name in self._tool_buttons:
            btn.setIcon(make_icon(name, color, palette["panel"]))
        if self.root_path:
            self._rebuild()

    def _icon(self, key: tuple):
        if key not in self._icon_cache:
            if key[0] == "folder":
                icon = make_icon("folder", "#e0b04f", self._palette["panel"])
            else:
                pix = make_file_icon("file", key[1], self._palette["fg"])
                icon = make_icon("new", self._palette["fg"], self._palette["panel"])
                from PyQt6.QtGui import QIcon
                icon = QIcon(pix)
            self._icon_cache[key] = icon
        return self._icon_cache[key]

    # ------------------------------------------------------------ الجذر
    def set_root(self, path: str) -> None:
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            return
        self.root_path = path
        self.path_label.setText(os.path.basename(path) or path)
        self.path_label.setToolTip(path)
        self.filter_edit.blockSignals(True)
        self.filter_edit.clear()
        self.filter_edit.blockSignals(False)
        self._rebuild()
        self.folderChanged.emit(path)

    def _rebuild(self) -> None:
        self.tree.clear()
        if not self.root_path or not os.path.isdir(self.root_path):
            return
        root = self._make_item(self.root_path, is_dir=True)
        root.setText(0, os.path.basename(self.root_path) or self.root_path)
        self.tree.addTopLevelItem(root)
        self._populate(root)
        root.setExpanded(True)

    def refresh(self) -> None:
        if self.filter_edit.text().strip():
            self._apply_filter(self.filter_edit.text())
        else:
            self._rebuild()

    def open_folder_dialog(self) -> None:
        from PyQt6.QtWidgets import QFileDialog

        start = self.root_path or os.path.expanduser("~")
        path = QFileDialog.getExistingDirectory(self, "اختر مجلد المشروع", start)
        if path:
            self.set_root(path)

    # ------------------------------------------------------------ بناء الشجرة
    def _make_item(self, path: str, is_dir: bool) -> QTreeWidgetItem:
        item = QTreeWidgetItem([os.path.basename(path) or path])
        item.setData(0, FILE_PATH_ROLE, path)
        if is_dir:
            item.setIcon(0, self._icon(("folder", "")))
            item.setChildIndicatorPolicy(
                QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator
            )
        else:
            ext = os.path.splitext(path)[1]
            item.setIcon(0, self._icon(("file", ext)))
        item.setToolTip(0, path)
        return item

    def _populate(self, item: QTreeWidgetItem) -> None:
        path = item.data(0, FILE_PATH_ROLE)
        if not path or not os.path.isdir(path):
            return
        item.takeChildren()
        try:
            entries = sorted(
                os.scandir(path),
                key=lambda e: (not e.is_dir(), e.name.lower()),
            )
        except OSError:
            return
        for entry in entries:
            name = entry.name
            if name.startswith(".") or name in SKIP_DIRS:
                continue
            if entry.is_dir():
                child = self._make_item(entry.path, is_dir=True)
                child.setText(0, name)
                item.addChild(child)
                # مؤشر فقط إن كان المجلد يحتوي عناصر فعلية
                try:
                    with os.scandir(entry.path) as sub_it:
                        has_visible = any(
                            (not sub.name.startswith(".")) and sub.name not in SKIP_DIRS
                            for sub in sub_it
                        )
                except OSError:
                    has_visible = False
                if not has_visible:
                    child.setChildIndicatorPolicy(
                        QTreeWidgetItem.ChildIndicatorPolicy.DontShowIndicator
                    )
            elif entry.is_file():
                ext = os.path.splitext(name)[1]
                if ext.lower() in (".ar", ".py", ".md", ".txt", ".json", ".toml", ".bat", ".sh"):
                    child = self._make_item(entry.path, is_dir=False)
                    child.setText(0, name)
                    item.addChild(child)

    def _on_item_expanded(self, item: QTreeWidgetItem) -> None:
        path = item.data(0, FILE_PATH_ROLE)
        if path and os.path.isdir(path) and item.childCount() <= 1:
            # نتجنب إعادة التعبئة لو كانت مملوءة بالفعل
            first_child = item.child(0) if item.childCount() else None
            if first_child is None or not first_child.data(0, FILE_PATH_ROLE):
                self._populate(item)

    def _on_item_double_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        path = item.data(0, FILE_PATH_ROLE)
        if not path:
            return
        if os.path.isdir(path):
            item.setExpanded(not item.isExpanded())
            return
        if path.lower().endswith(".ar"):
            self.fileActivated.emit(path)
        else:
            try:
                if sys.platform.startswith("win"):
                    os.startfile(path)  # type: ignore[attr-defined]
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", path])
                else:
                    subprocess.Popen(["xdg-open", path])
            except Exception as exc:
                self.statusMessage.emit(f"تعذر فتح الملف: {exc}")

    # ------------------------------------------------------------ التصفية
    def _apply_filter(self, text: str) -> None:
        text = text.strip().lower()
        if not self.root_path:
            return
        if not text:
            self._rebuild()
            return
        self.tree.clear()
        matches: list[str] = []
        count = 0
        for base, dirs, files in os.walk(self.root_path):
            dirs[:] = [
                d for d in dirs
                if not d.startswith(".") and d not in SKIP_DIRS
            ]
            for name in files:
                if name.startswith("."):
                    continue
                count += 1
                if text in name.lower():
                    matches.append(os.path.join(base, name))
                    if len(matches) >= 300:
                        break
            if len(matches) >= 300 or count > 5000:
                break
        for path in sorted(matches, key=str.lower):
            rel = os.path.relpath(path, self.root_path)
            item = QTreeWidgetItem([rel])
            item.setData(0, FILE_PATH_ROLE, path)
            item.setIcon(0, self._icon(("file", os.path.splitext(path)[1])))
            item.setToolTip(0, path)
            self.tree.addTopLevelItem(item)

    # ------------------------------------------------------------ القائمة السياقية
    def _target_dir(self, item: QTreeWidgetItem | None) -> str:
        if item is None:
            return self.root_path
        path = item.data(0, FILE_PATH_ROLE)
        if path and os.path.isdir(path):
            return path
        return os.path.dirname(path) if path else self.root_path

    def _show_context_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        if item is None:
            return
        path = item.data(0, FILE_PATH_ROLE)
        if not path:
            return
        is_dir = os.path.isdir(path)
        menu = QMenu(self)

        def add(text: str, slot):
            action = menu.addAction(text)
            action.triggered.connect(lambda _c=False, s=slot: s())
            return action

        if not is_dir and path.lower().endswith(".ar"):
            add("فتح", lambda: self.fileActivated.emit(path))
            add("تشغيل", lambda: self.runRequested.emit(path))
            menu.addSeparator()
        if is_dir:
            add("ملف جديد", lambda: self._create_file(path))
            add("مجلد جديد", lambda: self._create_folder(path))
            menu.addSeparator()
        add("إعادة تسمية", lambda: self._rename_item(item, path))
        add("حذف", lambda: self._delete_item(item, path))
        add("نسخ المسار", lambda: self._copy_path(path))
        add("إظهار في المستكشف", lambda: self._reveal(path))
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _refresh_parent(self, path: str) -> None:
        if not self.root_path:
            return
        parent_dir = os.path.dirname(path)
        if os.path.normcase(parent_dir) == os.path.normcase(self.root_path):
            self._rebuild()
            return
        # نعيد بناء الجذر مع الحفاظ على البساطة
        self._rebuild()

    def new_file(self) -> None:
        if not self.root_path:
            return
        item = self.tree.currentItem()
        self._create_file(self._target_dir(item))

    def new_folder(self) -> None:
        if not self.root_path:
            return
        item = self.tree.currentItem()
        self._create_folder(self._target_dir(item))

    def _create_file(self, directory: str) -> None:
        name = ask_text(self, "ملف جديد", "اسم الملف:", "جديد.ar")
        if not name:
            return
        if not os.path.splitext(name)[1]:
            name += ".ar"
        path = os.path.join(directory, name)
        if os.path.exists(path):
            QMessageBox.warning(self, "ملف موجود", f"الملف موجود بالفعل:\n{name}")
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("")
        except OSError as exc:
            QMessageBox.critical(self, "خطأ", f"تعذر إنشاء الملف: {exc}")
            return
        self._refresh_parent(path)
        self.fileActivated.emit(path)

    def _create_folder(self, directory: str) -> None:
        name = ask_text(self, "مجلد جديد", "اسم المجلد:")
        if not name:
            return
        path = os.path.join(directory, name)
        try:
            os.makedirs(path, exist_ok=False)
        except OSError as exc:
            QMessageBox.critical(self, "خطأ", f"تعذر إنشاء المجلد: {exc}")
            return
        self._refresh_parent(path)

    def _rename_item(self, item: QTreeWidgetItem, path: str) -> None:
        new_name = ask_text(self, "إعادة تسمية", "الاسم الجديد:", os.path.basename(path))
        if not new_name or new_name == os.path.basename(path):
            return
        target = os.path.join(os.path.dirname(path), new_name)
        if os.path.exists(target):
            QMessageBox.warning(self, "موجود", "يوجد عنصر بنفس الاسم بالفعل.")
            return
        try:
            os.rename(path, target)
        except OSError as exc:
            QMessageBox.critical(self, "خطأ", f"تعذر إعادة التسمية: {exc}")
            return
        self._rebuild()

    def _delete_item(self, item: QTreeWidgetItem, path: str) -> None:
        name = os.path.basename(path)
        reply = QMessageBox.question(
            self,
            "تأكيد الحذف",
            f"هل أنت متأكد من حذف \"{name}\"؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            if os.path.isdir(path):
                import shutil
                shutil.rmtree(path)
            else:
                os.remove(path)
        except OSError as exc:
            QMessageBox.critical(self, "خطأ", f"تعذر الحذف: {exc}")
            return
        self._rebuild()

    def _copy_path(self, path: str) -> None:
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().setText(path)
        self.statusMessage.emit("تم نسخ المسار")

    def _reveal(self, path: str) -> None:
        try:
            if sys.platform.startswith("win"):
                subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", path])
            else:
                subprocess.Popen(["xdg-open", os.path.dirname(path)])
        except Exception as exc:
            self.statusMessage.emit(f"تعذر الفتح في المستكشف: {exc}")


CLASS_RE = re.compile(r"^(\s*)(?:فئة|صنف|class)\s+([\w\u0600-\u06FF]+)")
DEF_RE = re.compile(r"^(\s*)(?:دالة|داله|def)\s+([\w\u0600-\u06FF]+)")


class OutlinePanel(QWidget):
    symbolActivated = pyqtSignal(int)

    def __init__(self, palette: dict, parent=None):
        super().__init__(parent)
        self._palette = palette
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["الرمز", "سطر"])
        self.tree.setRootIsDecorated(True)
        self.tree.setIndentation(14)
        self.tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.tree)
        self.tree.itemDoubleClicked.connect(self._on_activated)
        self.set_theme(palette)

    def set_theme(self, palette: dict) -> None:
        self._palette = palette

    def clear(self) -> None:
        self.tree.clear()

    def update_symbols(self, text: str) -> None:
        self.tree.clear()
        stack: list[tuple[int, QTreeWidgetItem]] = []
        for line_no, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            class_match = CLASS_RE.match(line)
            if class_match:
                indent = len(class_match.group(1).expandtabs(4))
                name = class_match.group(2)
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                item = QTreeWidgetItem([f"⬡ {name}", str(line_no)])
                item.setData(0, Qt.ItemDataRole.UserRole, line_no)
                if stack and indent > stack[-1][0]:
                    stack[-1][1].addChild(item)
                else:
                    self.tree.addTopLevelItem(item)
                stack.append((indent, item))
                continue
            def_match = DEF_RE.match(line)
            if def_match:
                indent = len(def_match.group(1).expandtabs(4))
                name = def_match.group(2)
                display = "منشئ" if name == "منشئ" else name
                item = QTreeWidgetItem([f"ƒ {display}()", str(line_no)])
                item.setData(0, Qt.ItemDataRole.UserRole, line_no)
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                if stack and indent > stack[-1][0]:
                    stack[-1][1].addChild(item)
                else:
                    if indent == 0 or not stack:
                        self.tree.addTopLevelItem(item)
                    else:
                        self.tree.addTopLevelItem(item)
        self.tree.expandAll()
        if self.tree.topLevelItemCount() == 0:
            placeholder = QTreeWidgetItem(["لا توجد دوال أو أصناف"])
            placeholder.setFlags(Qt.ItemFlag.NoItemFlags)
            self.tree.addTopLevelItem(placeholder)

    def _on_activated(self, item: QTreeWidgetItem, _col: int) -> None:
        line = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(line, int):
            self.symbolActivated.emit(line)
