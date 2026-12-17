# -*- coding: utf-8 -*-
"""لوحة الكونسول: تشغيل ملفات .ar داخل عملية منفصلة مع إدخال تفاعلي."""

from __future__ import annotations

import codecs
import os
import sys
import time

from PyQt6.QtCore import QProcess, QProcessEnvironment, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPalette, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .icons import make_icon


class ConsolePanel(QWidget):
    started = pyqtSignal()
    finished = pyqtSignal(int, bool)  # exit_code, crashed
    stopped = pyqtSignal()

    def __init__(self, palette: dict, parent=None):
        super().__init__(parent)
        self._palette = palette
        self._process: QProcess | None = None
        self._running = False
        self._chunks: list[tuple[str, str]] = []
        self._stdout_decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._stderr_decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._stderr_buffer: list[str] = []
        self._start_time = 0.0
        self._last_duration = 0.0
        self._kill_timer: QTimer | None = None
        self._closed_by_user = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        bar = QWidget()
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(8, 5, 8, 5)
        bar_layout.setSpacing(8)
        self.status_label = QLabel("جاهز")
        bar_layout.addWidget(self.status_label)
        bar_layout.addStretch(1)
        self.auto_clear_check = QCheckBox("مسح قبل التشغيل")
        self.auto_clear_check.setChecked(True)
        bar_layout.addWidget(self.auto_clear_check)
        self.clear_btn = QPushButton("مسح")
        self.stop_btn = QPushButton("إيقاف")
        self.stop_btn.setEnabled(False)
        bar_layout.addWidget(self.clear_btn)
        bar_layout.addWidget(self.stop_btn)
        layout.addWidget(bar)

        self.output = QPlainTextEdit()
        self.output.setObjectName("ConsoleOutput")
        self.output.setReadOnly(True)
        self.output.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.output.setFont(QFont("Consolas", 11))
        self.output.setMaximumBlockCount(20000)
        layout.addWidget(self.output, 1)

        input_row = QWidget()
        input_layout = QHBoxLayout(input_row)
        input_layout.setContentsMargins(8, 6, 8, 6)
        input_layout.setSpacing(6)
        input_layout.addWidget(QLabel("الإدخال:"))
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("اكتب الإدخال هنا واضغط Enter أثناء تشغيل البرنامج...")
        self.input_edit.setEnabled(False)
        input_layout.addWidget(self.input_edit, 1)
        self.send_btn = QPushButton("إرسال")
        self.send_btn.setEnabled(False)
        input_layout.addWidget(self.send_btn)
        layout.addWidget(input_row)

        self.clear_btn.clicked.connect(self.clear)
        self.stop_btn.clicked.connect(self.stop)
        self.send_btn.clicked.connect(self._send_input)
        self.input_edit.returnPressed.connect(self._send_input)

        self.set_theme(palette)

    # ------------------------------------------------------------ الثيم
    def set_theme(self, palette: dict) -> None:
        self._palette = palette
        pal = self.output.palette()
        pal.setColor(QPalette.ColorRole.Base, QColor(palette["console_bg"]))
        pal.setColor(QPalette.ColorRole.Text, QColor(palette["fg"]))
        self.output.setPalette(pal)
        self.status_label.setStyleSheet(f"color:{palette['muted']};padding:0 4px;")
        fg = palette["fg"]
        bg = palette["panel"]
        self.clear_btn.setIcon(make_icon("clear", fg, bg))
        self.stop_btn.setIcon(make_icon("stop", fg, bg))
        self._render_all()

    def _color_for(self, kind: str) -> str:
        p = self._palette
        return {
            "stdout": p["fg"],
            "stderr": p["error"],
            "system": p["accent"],
            "success": p["success"],
            "warning": p["warning"],
            "input": p["accent_hover"],
        }.get(kind, p["fg"])

    def _insert_chunk(self, kind: str, text: str) -> None:
        self._chunks.append((kind, text))
        if len(self._chunks) > 4000:
            self._chunks = self._chunks[-1500:]
            self._render_all()
            return
        bar = self.output.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 4
        cursor = QTextCursor(self.output.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(self._color_for(kind)))
        if kind in ("system", "success", "warning"):
            fmt.setFontWeight(QFont.Weight.DemiBold)
        cursor.insertText(text, fmt)
        if at_bottom:
            bar.setValue(bar.maximum())

    def _render_all(self) -> None:
        self.output.clear()
        cursor = QTextCursor(self.output.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        for kind, text in self._chunks:
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(self._color_for(kind)))
            if kind in ("system", "success", "warning"):
                fmt.setFontWeight(QFont.Weight.DemiBold)
            cursor.insertText(text, fmt)
        bar = self.output.verticalScrollBar()
        bar.setValue(bar.maximum())

    # ------------------------------------------------------------ واجهة
    def append_system(self, text: str, kind: str = "system") -> None:
        if not text.endswith("\n"):
            text += "\n"
        self._insert_chunk(kind, text)

    def clear(self) -> None:
        self._chunks.clear()
        self.output.clear()

    @property
    def is_running(self) -> bool:
        return self._running

    def last_stderr(self) -> str:
        return "".join(self._stderr_buffer)

    @property
    def last_duration(self) -> float:
        return self._last_duration

    @property
    def was_stopped(self) -> bool:
        return self._closed_by_user

    def _set_running_ui(self, running: bool) -> None:
        self.stop_btn.setEnabled(running)
        self.input_edit.setEnabled(running)
        self.send_btn.setEnabled(running)
        if running:
            self.status_label.setText("● يعمل...")
            self.status_label.setStyleSheet(
                f"color:{self._palette['success']};padding:0 4px;font-weight:600;"
            )
        else:
            self.status_label.setText("جاهز")
            self.status_label.setStyleSheet(f"color:{self._palette['muted']};padding:0 4px;")

    # ------------------------------------------------------------ التشغيل
    def start(self, program: str, args: list[str], cwd: str, label: str = "") -> bool:
        if self._running:
            return False
        if self.auto_clear_check.isChecked():
            self.clear()
        self._stdout_decoder.reset()
        self._stderr_decoder.reset()
        self._stderr_buffer = []
        self._closed_by_user = False
        if self._process is not None:
            self._process.deleteLater()
            self._process = None

        self.append_system(f"▶ تشغيل: {label or program}")
        process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        env.insert("PYTHONUTF8", "1")
        env.insert("PYTHONUNBUFFERED", "1")
        process.setProcessEnvironment(env)
        process.setWorkingDirectory(cwd)
        process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        process.readyReadStandardOutput.connect(self._read_stdout)
        process.readyReadStandardError.connect(self._read_stderr)
        process.finished.connect(self._on_finished)
        process.errorOccurred.connect(self._on_error)
        self._process = process
        self._start_time = time.monotonic()
        self._running = True
        self._set_running_ui(True)
        process.start(program, args)
        self.started.emit()
        return True

    def _read_stdout(self) -> None:
        if self._process is None:
            return
        data = bytes(self._process.readAllStandardOutput())
        if not data:
            return
        text = self._stdout_decoder.decode(data)
        if text:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
            self._insert_chunk("stdout", text)

    def _read_stderr(self) -> None:
        if self._process is None:
            return
        data = bytes(self._process.readAllStandardError())
        if not data:
            return
        text = self._stderr_decoder.decode(data)
        if text:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
            self._stderr_buffer.append(text)
            self._insert_chunk("stderr", text)

    def _flush_readers(self) -> None:
        if self._process is None:
            return
        out = bytes(self._process.readAllStandardOutput())
        if out:
            text = self._stdout_decoder.decode(out, final=True)
            if text:
                self._insert_chunk("stdout", text.replace("\r\n", "\n"))
        err = bytes(self._process.readAllStandardError())
        if err:
            text = self._stderr_decoder.decode(err, final=True)
            if text:
                text = text.replace("\r\n", "\n")
                self._stderr_buffer.append(text)
                self._insert_chunk("stderr", text)

    def _send_input(self) -> None:
        if not self._running or self._process is None:
            return
        text = self.input_edit.text()
        self.input_edit.clear()
        self._insert_chunk("input", f"» {text}\n")
        self._process.write((text + "\n").encode("utf-8"))

    def stop(self) -> None:
        if not self._running or self._process is None:
            return
        self._closed_by_user = True
        self.append_system("⏹ جارٍ إيقاف البرنامج...", "warning")
        self._process.terminate()
        if self._kill_timer is not None:
            self._kill_timer.stop()
        self._kill_timer = QTimer(self)
        self._kill_timer.setSingleShot(True)
        self._kill_timer.timeout.connect(self._force_kill)
        self._kill_timer.start(1500)

    def _force_kill(self) -> None:
        if self._running and self._process is not None:
            if self._process.state() != QProcess.ProcessState.NotRunning:
                self._process.kill()

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart and self._running:
            self._running = False
            self._last_duration = 0.0
            self._set_running_ui(False)
            self.append_system("✗ تعذر تشغيل البرنامج (تأكد من مسار Python).", "stderr")
            self.finished.emit(-1, True)

    def _on_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        if not self._running:
            return
        self._flush_readers()
        self._running = False
        if self._kill_timer is not None:
            self._kill_timer.stop()
        self._last_duration = time.monotonic() - self._start_time
        self._set_running_ui(False)
        crashed = exit_status != QProcess.ExitStatus.NormalExit
        if self._closed_by_user or crashed:
            self.append_system(
                f"■ تم إيقاف البرنامج ({self._last_duration:.2f} ث)", "warning"
            )
            self.stopped.emit()
        elif exit_code == 0:
            self.append_system(
                f"✓ انتهى البرنامج بنجاح ({self._last_duration:.2f} ث)", "success"
            )
        else:
            self.append_system(
                f"✗ انتهى البرنامج برمز الخروج {exit_code} ({self._last_duration:.2f} ث)",
                "stderr",
            )
        self.finished.emit(exit_code, crashed or self._closed_by_user)
