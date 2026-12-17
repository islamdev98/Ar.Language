# -*- coding: utf-8 -*-
"""لوحة المشاكل (الأخطاء والتحذيرات) مع ربطها بالمحرر."""

from __future__ import annotations

from dataclasses import dataclass, field

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .icons import make_icon


@dataclass
class Problem:
    severity: str  # "error" | "warning"
    message: str
    name: str = ""
    path: str = ""
    line: int = 0
    column: int = 0
    extra: dict = field(default_factory=dict)


class ProblemsPanel(QWidget):
    problemActivated = pyqtSignal(object)  # Problem

    def __init__(self, palette: dict, parent=None):
        super().__init__(parent)
        self._palette = palette
        self._problems: list[Problem] = []
        self._icon_error = make_icon("error", "#f85149", palette["panel"])
        self._icon_warning = make_icon("warning", "#d29922", palette["panel"])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(8, 5, 8, 5)
        self.count_label = QLabel("لا توجد مشاكل")
        header_layout.addWidget(self.count_label)
        header_layout.addStretch(1)
        layout.addWidget(header)

        self.table = QTableWidget(0, 4)
        self.table.setObjectName("ProblemsWidget")
        self.table.setHorizontalHeaderLabels(["النوع", "الرسالة", "الملف", "سطر"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(False)
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setDefaultSectionSize(26)
        layout.addWidget(self.table, 1)

        self.table.cellDoubleClicked.connect(self._on_double_clicked)

    def set_theme(self, palette: dict) -> None:
        self._palette = palette
        self._icon_error = make_icon("error", palette["error"], palette["panel"])
        self._icon_warning = make_icon("warning", palette["warning"], palette["panel"])
        self.set_problems(self._problems)

    def set_problems(self, problems: list[Problem]) -> None:
        self._problems = list(problems)
        errors = sum(1 for p in problems if p.severity == "error")
        warnings = len(problems) - errors
        if not problems:
            self.count_label.setText("لا توجد مشاكل")
        elif errors and warnings:
            self.count_label.setText(f"{errors} خطأ، {warnings} تحذير")
        elif errors:
            self.count_label.setText(f"{errors} خطأ")
        else:
            self.count_label.setText(f"{warnings} تحذير")

        self.table.setRowCount(len(problems))
        for row, problem in enumerate(problems):
            sev_item = QTableWidgetItem()
            sev_item.setIcon(self._icon_error if problem.severity == "error" else self._icon_warning)
            sev_item.setData(Qt.ItemDataRole.UserRole, problem)
            self.table.setItem(row, 0, sev_item)

            msg_item = QTableWidgetItem(problem.message)
            msg_item.setToolTip(problem.message)
            self.table.setItem(row, 1, msg_item)

            name_item = QTableWidgetItem(problem.name)
            name_item.setToolTip(problem.path or problem.name)
            self.table.setItem(row, 2, name_item)

            line_item = QTableWidgetItem(str(problem.line) if problem.line else "-")
            line_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 3, line_item)

    def problems(self) -> list[Problem]:
        return list(self._problems)

    def _on_double_clicked(self, row: int, _col: int) -> None:
        item = self.table.item(row, 0)
        if item is None:
            return
        problem = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(problem, Problem):
            self.problemActivated.emit(problem)
