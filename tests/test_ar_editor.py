# -*- coding: utf-8 -*-
"""اختبارات محرر AR Editor (PyQt6) — تعمل في وضع offscreen بدون شاشة."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from PyQt6.QtCore import QEventLoop, QSettings, Qt, QTimer
from PyQt6.QtGui import QTextCursor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from ar_editor.editor import CodeEditor
from ar_editor.mainwindow import MainWindow
from ar_editor.theme import DARK, LIGHT

PROJECTS_DIR = os.path.join(ROOT, "projects ( .ar)")


class EditorBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def make_window(self):
        fd, path = tempfile.mkstemp(suffix=".ini")
        os.close(fd)
        settings = QSettings(path, QSettings.Format.IniFormat)
        settings.clear()
        window = MainWindow(settings=settings, restore_session=False)
        window.show()
        self.app.processEvents()
        self.addCleanup(self._close_window, window)
        return window

    def _close_window(self, window):
        window._closing = True
        for i in range(window.tabs.count()):
            widget = window.tabs.widget(i)
            if isinstance(widget, CodeEditor):
                widget.document().setModified(False)
        window.close()
        self.app.processEvents()


class CodeEditorTests(EditorBase):
    def make_editor(self):
        editor = CodeEditor(DARK)
        self.addCleanup(editor.deleteLater)
        return editor

    def test_auto_indent_after_colon(self):
        editor = self.make_editor()
        editor.setPlainText("اذا س == 1:")
        editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClick(editor, Qt.Key.Key_Return)
        self.assertEqual(editor.toPlainText(), "اذا س == 1:\n    ")

    def test_toggle_comment_and_duplicate(self):
        editor = self.make_editor()
        editor.setPlainText("س = 1\nص = 2")
        editor.selectAll()
        editor.toggle_comment()
        self.assertEqual(editor.toPlainText(), "# س = 1\n# ص = 2")
        editor.selectAll()
        editor.toggle_comment()
        self.assertEqual(editor.toPlainText(), "س = 1\nص = 2")
        cursor = editor.textCursor()
        cursor.setPosition(0)
        editor.setTextCursor(cursor)
        editor.duplicate_line()
        self.assertEqual(editor.toPlainText(), "س = 1\nس = 1\nص = 2")

    def test_move_and_delete_line(self):
        editor = self.make_editor()
        editor.setPlainText("أ\nب\nج")
        cursor = editor.textCursor()
        cursor.setPosition(0)
        editor.setTextCursor(cursor)
        editor.move_line(1)
        self.assertEqual(editor.toPlainText(), "ب\nأ\nج")
        editor.delete_line()
        self.assertEqual(editor.toPlainText(), "ب\nج")

    def test_find_and_search_highlights(self):
        editor = self.make_editor()
        editor.setPlainText("نافذة = نافذة()\nاطبع(نافذة)")
        self.assertTrue(editor.find_text("نافذة", True))
        editor.set_search_pattern("نافذة")
        self.assertEqual(editor.search_matches_count(), 3)

    def test_indent_selection(self):
        editor = self.make_editor()
        editor.setPlainText("س = 1\nص = 2")
        editor.selectAll()
        editor._indent_selection(True)
        self.assertEqual(editor.toPlainText(), "    س = 1\n    ص = 2")
        editor._indent_selection(False)
        self.assertEqual(editor.toPlainText(), "س = 1\nص = 2")

    def test_goto_line(self):
        editor = self.make_editor()
        editor.setPlainText("أ\nب\nج")
        editor.goto_line(2, 1)
        self.assertEqual(editor.textCursor().blockNumber(), 1)


class MainWindowTests(EditorBase):
    def test_welcome_and_open_samples(self):
        window = self.make_window()
        self.assertEqual(window.stack.currentIndex(), 0)
        self.assertEqual(window.tabs.count(), 0)
        for name in ("calculator.ar", "لعبة تخمين الارقام.ar", "لعبة.ar"):
            editor = window.open_file(os.path.join(PROJECTS_DIR, name))
            self.assertIsNotNone(editor)
            self.assertEqual(window._problems[window._editor_key(editor)], [])
        self.assertEqual(window.tabs.count(), 3)
        self.assertEqual(window.stack.currentIndex(), 1)
        self.assertGreater(window.outline_panel.tree.topLevelItemCount(), 0)
        self.assertEqual(window.current_editor().file_path, os.path.join(PROJECTS_DIR, "لعبة.ar"))

    def test_syntax_check_marks_error(self):
        window = self.make_window()
        editor = window.new_file()
        editor.setPlainText("اذا س == 1:\nاطبع(\"مرحبا\"\n")
        problems = window._check_editor(editor)
        self.assertEqual(len(problems), 1)
        self.assertEqual(problems[0].severity, "error")
        self.assertTrue(editor.error_lines())
        self.assertIn("المشاكل", window.bottom_tabs.tabText(1))
        self.assertIn("(1)", window.bottom_tabs.tabText(1))

    def test_theme_switch_and_zoom(self):
        window = self.make_window()
        editor = window.open_file(os.path.join(PROJECTS_DIR, "calculator.ar"))
        window.set_theme_name("light")
        self.assertEqual(window._theme_name, "light")
        window.set_theme_name("dark")
        self.assertEqual(window._theme_name, "dark")
        before = editor.font().pointSize()
        window._zoom_by(1)
        self.assertEqual(editor.font().pointSize(), before + 1)
        window._zoom_reset()
        self.assertEqual(editor.font().pointSize(), 12)

    def test_save_and_reload_file(self):
        window = self.make_window()
        fd, path = tempfile.mkstemp(suffix=".ar")
        os.close(fd)
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("اطبع(\"قديم\")\n")
        editor = window.open_file(path)
        editor.selectAll()
        editor.insertPlainText("اطبع(\"جديد\")\n")
        self.assertTrue(editor.document().isModified())
        self.assertTrue(window.save_editor(editor))
        self.assertFalse(editor.document().isModified())
        with open(path, "r", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "اطبع(\"جديد\")\n")
        self.assertEqual(window._recent_files[0], os.path.abspath(path))

    def test_find_bar_replace_all(self):
        window = self.make_window()
        editor = window.new_file()
        editor.setPlainText("س = 1\nص = س + س\n")
        window.show_find(True)
        window.find_bar.find_edit.setText("س")
        window.find_bar.replace_edit.setText("ع")
        count = window.find_bar.replace_all()
        self.assertEqual(count, 3)
        self.assertEqual(editor.toPlainText(), "ع = 1\nص = ع + ع\n")
        window.find_bar.close_bar()
        self.assertFalse(window.find_bar.isVisible())

    def test_export_python(self):
        window = self.make_window()
        editor = window.open_file(os.path.join(PROJECTS_DIR, "calculator.ar"))
        from ar_lang.translator import translate

        translated = translate(editor.toPlainText(), add_runtime_import=True)
        self.assertIn("from ar_lang.runtime import *", translated)
        compile(translated, "export.py", "exec")

    def test_run_program_in_console(self):
        window = self.make_window()
        fd, path = tempfile.mkstemp(suffix=".ar")
        os.close(fd)
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("اطبع(\"مرحبا من المحرر\")\n")
        window.open_file(path)
        window.run_current()
        self.assertTrue(window.console_panel.is_running)
        loop = QEventLoop()
        window.console_panel.finished.connect(lambda *_: QTimer.singleShot(100, loop.quit))
        QTimer.singleShot(20000, loop.quit)
        loop.exec()
        self.app.processEvents()
        output = window.console_panel.output.toPlainText()
        self.assertIn("مرحبا من المحرر", output)
        self.assertEqual(window._run_state, "success")

    def test_runtime_error_marked(self):
        window = self.make_window()
        fd, path = tempfile.mkstemp(suffix=".ar")
        os.close(fd)
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("انتاج = 10 / 0\nاطبع(انتاج)\n")
        editor = window.open_file(path)
        window.run_current()
        loop = QEventLoop()
        window.console_panel.finished.connect(lambda *_: QTimer.singleShot(100, loop.quit))
        QTimer.singleShot(20000, loop.quit)
        loop.exec()
        self.app.processEvents()
        self.assertEqual(window._run_state, "error")
        problems = window._problems[window._editor_key(editor)]
        self.assertTrue(problems)
        self.assertEqual(problems[0].line, 1)
        self.assertIn(1, editor.error_lines())


if __name__ == "__main__":
    unittest.main()
