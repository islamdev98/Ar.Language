# -*- coding: utf-8 -*-
"""النافذة الرئيسية لمحرر AR Editor."""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys

from PyQt6.QtCore import QSettings, QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QIcon, QKeySequence, QTextCursor
from PyQt6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QStackedWidget,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ar_lang.keywords import KEYWORDS
from ar_lang.translator import TranslationError, translate

from . import __version__
from .console import ConsolePanel
from .dialogs import (
    AboutDialog,
    GoToLineDialog,
    SettingsDialog,
    ShortcutsDialog,
)
from .editor import CodeEditor
from .explorer import OutlinePanel, ProjectExplorer, make_file_icon
from .finder import FindBar
from .icons import app_icon, make_icon
from .problems import Problem, ProblemsPanel
from .theme import build_stylesheet, get_theme
from .welcome import WelcomePage

SYNTAX_MESSAGES = {
    "invalid syntax": "صياغة غير صحيحة",
    "expected ':'": "متوقع ':'",
    "unexpected indent": "مسافة بادئة غير متوقعة",
    "unindent does not match any outer indentation level": "محاذاة المسافات البادئة غير صحيحة",
    "unmatched ')'": "قوس إغلاق بدون فتح",
    "unmatched ']'": "قوس مربع إغلاق بدون فتح",
    "unmatched '}'": "قوس مجعد إغلاق بدون فتح",
    "was never closed": "قوس أو علامة لم يتم إغلاقها",
    "unterminated string literal": "نص غير مغلق",
    "unterminated triple-quoted string literal": "نص ثلاثي غير مغلق",
    "unexpected EOF while parsing": "نهاية غير متوقعة للكود",
    "unexpected character after line continuation character": "حرف غير متوقع بعد علامة الاستمرار",
    "invalid character": "حرف غير صالح",
    "cannot assign to expression": "لا يمكن الإسناد إلى تعبير",
    "cannot assign to literal": "لا يمكن الإسناد إلى قيمة ثابتة",
    "expected an indented block after": "متوقع كتلة بادئة بعد السطر",
    "identifier expected": "متوقع اسم",
}


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None, restore_session: bool = True):
        super().__init__()
        self.settings = settings if settings is not None else QSettings("ArLanguage", "AREditor")
        self._frozen = bool(getattr(sys, "frozen", False))
        self.ar_runner = ""
        if self._frozen:
            # نسخة مبنية بـ PyInstaller: المشغّل ar.exe بجوار المحرر أو داخل مجلد الحزمة
            app_dir = os.path.dirname(os.path.abspath(sys.executable))
            bundle_dir = getattr(sys, "_MEIPASS", app_dir)
            self.repo_root = app_dir
            self.ar_py = ""
            for candidate in (
                os.path.join(app_dir, "ar.exe"),
                os.path.join(bundle_dir, "ar.exe"),
                os.path.join(app_dir, "ar"),
                os.path.join(bundle_dir, "ar"),
            ):
                if os.path.isfile(candidate):
                    self.ar_runner = candidate
                    break
            samples_dir = os.path.join(bundle_dir, "projects ( .ar)")
            if not os.path.isdir(samples_dir):
                samples_dir = os.path.join(app_dir, "projects ( .ar)")
            self.samples_dir = samples_dir
        else:
            self.repo_root = os.path.dirname(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            )
            self.ar_py = os.path.join(self.repo_root, "ar.py")
            self.samples_dir = os.path.join(self.repo_root, "projects ( .ar)")
        self.samples = self._scan_samples()

        # الحالة
        self._untitled_counter = 0
        self._icon_cache: dict[tuple, object] = {}
        self._icon_actions: list[tuple[QAction, str]] = []
        self._problems: dict[str, list[Problem]] = {}
        self._recent_files: list[str] = []
        self._last_run_path: str | None = None
        self._run_editor_key: str | None = None
        self._closing = False

        self._load_preferences()
        self.setWindowIcon(app_icon())
        self.resize(1280, 820)
        self.setMinimumSize(900, 560)
        self.setAcceptDrops(True)
        self.setDockOptions(
            QMainWindow.DockOption.AnimatedDocks | QMainWindow.DockOption.AllowTabbedDocks
        )

        self._build_central()
        self._build_docks()
        self._build_actions()
        self._build_menus()
        self._build_toolbar()
        self._build_statusbar()
        self._connect_signals()
        self._apply_theme()

        self._outline_timer = QTimer(self)
        self._outline_timer.setSingleShot(True)
        self._outline_timer.setInterval(350)
        self._outline_timer.timeout.connect(self._update_outline)

        self._check_timer = QTimer(self)
        self._check_timer.setSingleShot(True)
        self._check_timer.setInterval(700)
        self._check_timer.timeout.connect(self._check_current_editor)

        self._restore_session(restore_session)
        QTimer.singleShot(0, self._initial_dock_sizes)

    # ================================================================== تفضيلات
    def _load_preferences(self) -> None:
        s = self.settings
        self._theme_name = str(s.value("theme", "dark") or "dark")
        if self._theme_name not in ("dark", "light"):
            self._theme_name = "dark"
        self._palette = get_theme(self._theme_name)
        self._font_family = str(s.value("fontFamily", "Consolas") or "Consolas")
        try:
            self._font_size = int(s.value("fontSize", 12))
        except (TypeError, ValueError):
            self._font_size = 12
        try:
            self._tab_size = int(s.value("tabSize", 4))
        except (TypeError, ValueError):
            self._tab_size = 4

        def as_bool(value, default: bool) -> bool:
            if value is None:
                return default
            if isinstance(value, bool):
                return value
            return str(value).strip().lower() in ("true", "1", "yes")

        self._word_wrap = as_bool(s.value("wordWrap"), False)
        self._show_line_numbers = as_bool(s.value("lineNumbers"), True)
        self._auto_close = as_bool(s.value("autoClose"), True)
        self._restore_session_enabled = as_bool(s.value("restoreSession"), True)
        raw_recent = s.value("recentFiles", [])
        if isinstance(raw_recent, str):
            raw_recent = [raw_recent]
        self._recent_files = [p for p in (raw_recent or []) if isinstance(p, str)][:10]

    def _save_preferences(self) -> None:
        s = self.settings
        s.setValue("theme", self._theme_name)
        s.setValue("fontFamily", self._font_family)
        s.setValue("fontSize", self._font_size)
        s.setValue("tabSize", self._tab_size)
        s.setValue("wordWrap", self._word_wrap)
        s.setValue("lineNumbers", self._show_line_numbers)
        s.setValue("autoClose", self._auto_close)
        s.setValue("restoreSession", self._restore_session_enabled)
        s.setValue("recentFiles", self._recent_files)
        if hasattr(self, "explorer_panel") and self.explorer_panel.root_path:
            s.setValue("lastFolder", self.explorer_panel.root_path)
        s.sync()

    def _scan_samples(self) -> list[str]:
        if not os.path.isdir(self.samples_dir):
            return []
        try:
            names = sorted(
                n for n in os.listdir(self.samples_dir) if n.lower().endswith(".ar")
            )
        except OSError:
            return []
        return [os.path.join(self.samples_dir, n) for n in names]

    # ================================================================== بناء الواجهة
    def _build_central(self) -> None:
        self.stack = QStackedWidget()
        self.welcome_page = WelcomePage(self.samples, self._palette)
        self.stack.addWidget(self.welcome_page)

        editor_container = QWidget()
        container_layout = QVBoxLayout(editor_container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)

        self.find_bar = FindBar(editor_container)
        container_layout.addWidget(self.find_bar)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideMiddle)
        container_layout.addWidget(self.tabs, 1)
        self.stack.addWidget(editor_container)
        self.stack.setCurrentIndex(0)

        new_tab_btn = QToolButton()
        new_tab_btn.setText("＋")
        new_tab_btn.setToolTip("ملف جديد (Ctrl+N)")
        new_tab_btn.setAutoRaise(True)
        new_tab_btn.clicked.connect(self.new_file)
        self.tabs.setCornerWidget(new_tab_btn, Qt.Corner.TopRightCorner)

        self.setCentralWidget(self.stack)

    def _build_docks(self) -> None:
        self.explorer_panel = ProjectExplorer(self._palette)
        self.outline_panel = OutlinePanel(self._palette)
        self.explorer_tabs = QTabWidget()
        self.explorer_tabs.setDocumentMode(True)
        self.explorer_tabs.addTab(self.explorer_panel, "الملفات")
        self.explorer_tabs.addTab(self.outline_panel, "الرموز")

        self.explorer_dock = QDockWidget("المستكشف", self)
        self.explorer_dock.setObjectName("ExplorerDock")
        self.explorer_dock.setWidget(self.explorer_tabs)
        self.explorer_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetFloatable
            | QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.explorer_dock)

        self.console_panel = ConsolePanel(self._palette)
        self.problems_panel = ProblemsPanel(self._palette)
        self.bottom_tabs = QTabWidget()
        self.bottom_tabs.setDocumentMode(True)
        self.bottom_tabs.addTab(self.console_panel, "الكونسول")
        self.bottom_tabs.addTab(self.problems_panel, "المشاكل")

        self.bottom_dock = QDockWidget("لوحة الإخراج", self)
        self.bottom_dock.setObjectName("OutputDock")
        self.bottom_dock.setWidget(self.bottom_tabs)
        self.bottom_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetFloatable
            | QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.bottom_dock)
        self.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.setCorner(Qt.Corner.BottomRightCorner, Qt.DockWidgetArea.BottomDockWidgetArea)

    def _initial_dock_sizes(self) -> None:
        try:
            self.resizeDocks([self.explorer_dock], [260], Qt.Orientation.Horizontal)
            self.resizeDocks([self.bottom_dock], [190], Qt.Orientation.Vertical)
        except Exception:
            pass

    def _make_action(self, text: str, icon_name: str, shortcut, slot, checkable: bool = False) -> QAction:
        action = QAction(text, self)
        if shortcut:
            if isinstance(shortcut, (list, tuple)):
                action.setShortcuts([QKeySequence(s) for s in shortcut])
            else:
                action.setShortcut(QKeySequence(shortcut))
        if icon_name:
            self._icon_actions.append((action, icon_name))
        action.setCheckable(checkable)
        if checkable:
            action.toggled.connect(slot)
        else:
            action.triggered.connect(lambda _checked=False, s=slot: s())
        return action

    def _build_actions(self) -> None:
        # ملف
        self.action_new = self._make_action("ملف جديد", "new", "Ctrl+N", self.new_file)
        self.action_open = self._make_action("فتح ملف...", "open", "Ctrl+O", self.open_file_dialog)
        self.action_open_folder = self._make_action(
            "فتح مجلد...", "folder", "Ctrl+Shift+O", self.choose_folder
        )
        self.action_save = self._make_action("حفظ", "save", "Ctrl+S", self.save_current)
        self.action_save_as = self._make_action(
            "حفظ باسم...", "save_as", "Ctrl+Shift+S", self.save_current_as
        )
        self.action_save_all = self._make_action(
            "حفظ الكل", "save", "Ctrl+Alt+S", self.save_all
        )
        self.action_close_tab = self._make_action(
            "إغلاق التبويب", "close", "Ctrl+W", self.close_current_tab
        )
        self.action_close_all = self._make_action("إغلاق الكل", "", "", self.close_all_tabs)
        self.action_export = self._make_action(
            "تصدير إلى Python...", "python", "Ctrl+Shift+E", self.export_python
        )
        self.action_exit = self._make_action("خروج", "", "Ctrl+Q", self.close)

        # تحرير
        self.action_undo = self._make_action(
            "تراجع", "", QKeySequence.StandardKey.Undo, lambda: self._editor_call("undo")
        )
        self.action_redo = self._make_action(
            "إعادة", "", QKeySequence.StandardKey.Redo, lambda: self._editor_call("redo")
        )
        self.action_cut = self._make_action(
            "قص", "", QKeySequence.StandardKey.Cut, lambda: self._editor_call("cut")
        )
        self.action_copy = self._make_action(
            "نسخ", "", QKeySequence.StandardKey.Copy, lambda: self._editor_call("copy")
        )
        self.action_paste = self._make_action(
            "لصق", "", QKeySequence.StandardKey.Paste, lambda: self._editor_call("paste")
        )
        self.action_select_all = self._make_action(
            "تحديد الكل", "", QKeySequence.StandardKey.SelectAll,
            lambda: self._editor_call("selectAll"),
        )
        self.action_find = self._make_action(
            "بحث...", "search", "Ctrl+F", lambda: self.show_find(False)
        )
        self.action_replace = self._make_action(
            "بحث واستبدال...", "search", "Ctrl+H", lambda: self.show_find(True)
        )
        self.action_find_next = self._make_action("البحث التالي", "", "F3", self.find_next)
        self.action_find_prev = self._make_action(
            "البحث السابق", "", "Shift+F3", self.find_prev
        )
        self.action_goto = self._make_action(
            "الانتقال إلى سطر...", "", "Ctrl+G", self.goto_line_dialog
        )
        self.action_comment = self._make_action(
            "تعليق / إلغاء التعليق", "", "Ctrl+/",
            lambda: self._editor_call("toggle_comment"),
        )
        self.action_duplicate = self._make_action(
            "تكرار السطر", "", "Ctrl+D", lambda: self._editor_call("duplicate_line")
        )
        self.action_delete_line = self._make_action(
            "حذف السطر", "", "Ctrl+Shift+K", lambda: self._editor_call("delete_line")
        )
        self.action_move_up = self._make_action(
            "تحريك السطر لأعلى", "", "Alt+Up",
            lambda: self._editor_call("move_line", -1),
        )
        self.action_move_down = self._make_action(
            "تحريك السطر لأسفل", "", "Alt+Down",
            lambda: self._editor_call("move_line", 1),
        )
        self.action_zoom_in = self._make_action(
            "تكبير الخط", "", ["Ctrl+=", "Ctrl++"], lambda: self._zoom_by(1)
        )
        self.action_zoom_out = self._make_action(
            "تصغير الخط", "", "Ctrl+-", lambda: self._zoom_by(-1)
        )
        self.action_zoom_reset = self._make_action(
            "إعادة حجم الخط", "", "Ctrl+0", self._zoom_reset
        )

        # عرض
        self.action_theme_toggle = self._make_action(
            "تبديل المظهر", "theme", "Ctrl+Shift+T", self._toggle_theme
        )
        self.action_theme_dark = QAction("داكن", self, checkable=True)
        self.action_theme_light = QAction("فاتح", self, checkable=True)
        theme_group = QActionGroup(self)
        theme_group.setExclusive(True)
        theme_group.addAction(self.action_theme_dark)
        theme_group.addAction(self.action_theme_light)
        self.action_theme_dark.triggered.connect(lambda: self.set_theme_name("dark"))
        self.action_theme_light.triggered.connect(lambda: self.set_theme_name("light"))

        self.action_word_wrap = QAction("لف الأسطر الطويلة", self, checkable=True)
        self.action_word_wrap.setChecked(self._word_wrap)
        self.action_word_wrap.toggled.connect(self.set_word_wrap)

        self.action_fullscreen = self._make_action(
            "ملء الشاشة", "", "F11", self.toggle_fullscreen
        )

        # تشغيل
        self.action_run = self._make_action(
            "تشغيل الملف الحالي", "run", ["F5", "Ctrl+Return"], self.run_current
        )
        self.action_stop = self._make_action(
            "إيقاف التشغيل", "stop", "Shift+F5", self.console_stop
        )
        self.action_run_external = self._make_action(
            "تشغيل في الطرفية الخارجية", "terminal", "Ctrl+F5", self.run_external
        )
        self.action_check = self._make_action(
            "فحص الصياغة", "check", "F7", self.check_current_file
        )
        self.action_clear_console = self._make_action(
            "مسح الكونسول", "clear", "", self.console_panel.clear
        )
        self.action_stop.setEnabled(False)

        # أدوات / مساعدة
        self.action_settings = self._make_action(
            "الإعدادات...", "settings", "Ctrl+,", self.open_settings
        )
        self.action_check_all = self._make_action(
            "فحص كل الملفات المفتوحة", "", "", self.check_all_files
        )
        self.action_shortcuts = self._make_action(
            "الاختصارات", "book", "F1", self.show_shortcuts
        )
        self.action_about = self._make_action(
            "حول البرنامج", "help", "", self.show_about
        )

    def _build_menus(self) -> None:
        bar = self.menuBar()

        file_menu = bar.addMenu("&ملف")
        file_menu.addAction(self.action_new)
        file_menu.addAction(self.action_open)
        file_menu.addAction(self.action_open_folder)
        file_menu.addSeparator()
        file_menu.addAction(self.action_save)
        file_menu.addAction(self.action_save_as)
        file_menu.addAction(self.action_save_all)
        file_menu.addSeparator()
        file_menu.addAction(self.action_export)
        file_menu.addSeparator()
        file_menu.addAction(self.action_close_tab)
        file_menu.addAction(self.action_close_all)
        file_menu.addSeparator()
        file_menu.addAction(self.action_exit)

        edit_menu = bar.addMenu("&تحرير")
        edit_menu.addAction(self.action_undo)
        edit_menu.addAction(self.action_redo)
        edit_menu.addSeparator()
        edit_menu.addAction(self.action_cut)
        edit_menu.addAction(self.action_copy)
        edit_menu.addAction(self.action_paste)
        edit_menu.addAction(self.action_select_all)
        edit_menu.addSeparator()
        edit_menu.addAction(self.action_find)
        edit_menu.addAction(self.action_replace)
        edit_menu.addAction(self.action_find_next)
        edit_menu.addAction(self.action_find_prev)
        edit_menu.addSeparator()
        edit_menu.addAction(self.action_goto)
        edit_menu.addSeparator()
        edit_menu.addAction(self.action_comment)
        edit_menu.addAction(self.action_duplicate)
        edit_menu.addAction(self.action_delete_line)
        edit_menu.addAction(self.action_move_up)
        edit_menu.addAction(self.action_move_down)
        edit_menu.addSeparator()
        edit_menu.addAction(self.action_zoom_in)
        edit_menu.addAction(self.action_zoom_out)
        edit_menu.addAction(self.action_zoom_reset)

        view_menu = bar.addMenu("&عرض")
        theme_menu = view_menu.addMenu("المظهر")
        theme_menu.addAction(self.action_theme_dark)
        theme_menu.addAction(self.action_theme_light)
        view_menu.addAction(self.action_theme_toggle)
        view_menu.addSeparator()
        view_menu.addAction(self.action_word_wrap)
        view_menu.addSeparator()
        self.action_toggle_explorer = self.explorer_dock.toggleViewAction()
        self.action_toggle_explorer.setText("المستكشف")
        view_menu.addAction(self.action_toggle_explorer)
        self.action_toggle_output = self.bottom_dock.toggleViewAction()
        self.action_toggle_output.setText("لوحة الإخراج")
        view_menu.addAction(self.action_toggle_output)
        view_menu.addSeparator()
        view_menu.addAction(self.action_fullscreen)

        run_menu = bar.addMenu("&تشغيل")
        run_menu.addAction(self.action_run)
        run_menu.addAction(self.action_stop)
        run_menu.addAction(self.action_run_external)
        run_menu.addSeparator()
        run_menu.addAction(self.action_check)
        run_menu.addAction(self.action_check_all)
        run_menu.addAction(self.action_clear_console)

        tools_menu = bar.addMenu("&أدوات")
        tools_menu.addAction(self.action_settings)

        help_menu = bar.addMenu("&مساعدة")
        help_menu.addAction(self.action_shortcuts)
        help_menu.addAction(self.action_about)

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("شريط الأدوات", self)
        toolbar.setObjectName("MainToolBar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setIconSize(QSize(20, 20))
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        toolbar.addAction(self.action_new)
        toolbar.addAction(self.action_open)
        toolbar.addAction(self.action_save)
        toolbar.addSeparator()
        toolbar.addAction(self.action_run)
        toolbar.addAction(self.action_stop)
        toolbar.addAction(self.action_check)
        toolbar.addSeparator()
        toolbar.addAction(self.action_find)
        toolbar.addAction(self.action_replace)
        toolbar.addSeparator()
        toolbar.addAction(self.action_export)
        toolbar.addSeparator()
        toolbar.addAction(self.action_theme_toggle)
        toolbar.addAction(self.action_settings)
        self.addToolBar(toolbar)
        self.toolbar = toolbar

    def _build_statusbar(self) -> None:
        sb = self.statusBar()
        self.run_status_label = QLabel("● جاهز")
        self.run_status_label.setObjectName("RunStatus")
        self.lang_label = QLabel("ar (ltc)")
        self.indent_label = QLabel(f"مسافات: {self._tab_size}")
        self.encoding_label = QLabel("UTF-8")
        self.cursor_label = QLabel("سطر 1، عمود 1")
        for widget in (
            self.run_status_label,
            self.lang_label,
            self.indent_label,
            self.encoding_label,
            self.cursor_label,
        ):
            sb.addPermanentWidget(widget)

    def _connect_signals(self) -> None:
        self.welcome_page.newRequested.connect(self.new_file)
        self.welcome_page.openFileRequested.connect(self.open_file_dialog)
        self.welcome_page.openFolderRequested.connect(self.choose_folder)
        self.welcome_page.sampleRequested.connect(self.open_file)
        self.welcome_page.recentRequested.connect(self._open_recent)

        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.tabCloseRequested.connect(self.close_tab)

        self.find_bar.closed.connect(self._on_find_closed)
        self.find_bar.statusMessage.connect(lambda msg: self.statusBar().showMessage(msg, 3000))

        self.explorer_panel.fileActivated.connect(self.open_file)
        self.explorer_panel.runRequested.connect(self._run_path)
        self.explorer_panel.folderChanged.connect(self._on_folder_changed)
        self.explorer_panel.statusMessage.connect(
            lambda msg: self.statusBar().showMessage(msg, 3000)
        )
        self.outline_panel.symbolActivated.connect(self._goto_line_in_current)
        self.problems_panel.problemActivated.connect(self._on_problem_activated)

        self.console_panel.started.connect(lambda: self._set_running_ui(True))
        self.console_panel.finished.connect(self._on_run_finished)

    # ================================================================== المظهر والأيقونات
    def _make_icon(self, name: str) -> QIcon:
        color = self._palette["fg"]
        if name == "run":
            color = "#3fb950"
        elif name == "stop":
            color = "#f85149"
        elif name == "check":
            color = "#3fb950"
        key = (name, color)
        if key not in self._icon_cache:
            self._icon_cache[key] = make_icon(name, color, self._palette["panel"])
        return self._icon_cache[key]

    def _refresh_icons(self) -> None:
        for action, icon_name in self._icon_actions:
            action.setIcon(self._make_icon(icon_name))
        if hasattr(self, "action_toggle_explorer"):
            self.action_toggle_explorer.setIcon(self._make_icon("explorer"))
            self.action_toggle_output.setIcon(self._make_icon("terminal"))
        for i in range(self.tabs.count()):
            editor = self.tabs.widget(i)
            if isinstance(editor, CodeEditor):
                self.tabs.setTabIcon(i, self._tab_icon(editor.file_path))

    def _tab_icon(self, path: str | None) -> QIcon:
        ext = os.path.splitext(path)[1] if path else ".ar"
        key = ("tab", ext)
        if key not in self._icon_cache:
            self._icon_cache[key] = QIcon(make_file_icon("file", ext, self._palette["fg"]))
        return self._icon_cache[key]

    def _apply_theme(self) -> None:
        palette = self._palette
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(palette))
        self._icon_cache.clear()
        self._refresh_icons()
        for i in range(self.tabs.count()):
            editor = self.tabs.widget(i)
            if isinstance(editor, CodeEditor):
                editor.apply_theme(palette)
                editor.set_font_family(self._font_family)
                editor.set_font_size(self._font_size)
                editor.set_tab_size(self._tab_size)
                editor.set_word_wrap(self._word_wrap)
                editor.set_show_line_numbers(self._show_line_numbers)
                editor.set_auto_close(self._auto_close)
        self.console_panel.set_theme(palette)
        self.problems_panel.set_theme(palette)
        self.explorer_panel.set_theme(palette)
        self.outline_panel.set_theme(palette)
        self.find_bar.set_theme(palette)
        self.welcome_page.set_theme(palette)
        self.action_theme_dark.blockSignals(True)
        self.action_theme_light.blockSignals(True)
        self.action_theme_dark.setChecked(self._theme_name == "dark")
        self.action_theme_light.setChecked(self._theme_name == "light")
        self.action_theme_dark.blockSignals(False)
        self.action_theme_light.blockSignals(False)
        self._update_run_status_style()

    def set_theme_name(self, name: str) -> None:
        if name not in ("dark", "light") or name == self._theme_name:
            return
        self._theme_name = name
        self._palette = get_theme(name)
        self._apply_theme()
        self.settings.setValue("theme", name)
        self.statusBar().showMessage(f"تم تغيير المظهر إلى: {self._palette['display_name']}", 2500)

    def _toggle_theme(self) -> None:
        self.set_theme_name("light" if self._theme_name == "dark" else "dark")

    def _zoom_by(self, delta: int) -> None:
        new_size = max(6, min(48, self._font_size + delta))
        if new_size == self._font_size:
            return
        self._font_size = new_size
        for i in range(self.tabs.count()):
            editor = self.tabs.widget(i)
            if isinstance(editor, CodeEditor):
                editor.set_font_size(new_size)
        self.settings.setValue("fontSize", new_size)
        self.statusBar().showMessage(f"حجم الخط: {new_size}", 2000)

    def _zoom_reset(self) -> None:
        self._zoom_by(12 - self._font_size)

    def set_word_wrap(self, enabled: bool) -> None:
        self._word_wrap = bool(enabled)
        if self.action_word_wrap.isChecked() != self._word_wrap:
            self.action_word_wrap.blockSignals(True)
            self.action_word_wrap.setChecked(self._word_wrap)
            self.action_word_wrap.blockSignals(False)
        for i in range(self.tabs.count()):
            editor = self.tabs.widget(i)
            if isinstance(editor, CodeEditor):
                editor.set_word_wrap(self._word_wrap)
        self.settings.setValue("wordWrap", self._word_wrap)

    # ================================================================== المحررات والتبويبات
    def current_editor(self) -> CodeEditor | None:
        widget = self.tabs.currentWidget()
        return widget if isinstance(widget, CodeEditor) else None

    def _editor_call(self, method: str, *args) -> None:
        editor = self.current_editor()
        if editor is not None and hasattr(editor, method):
            getattr(editor, method)(*args)

    def _editor_key(self, editor: CodeEditor) -> str:
        return editor.file_path or f"untitled:{id(editor)}"

    def _create_editor(self, path: str | None = None, name: str | None = None) -> CodeEditor:
        editor = CodeEditor(
            self._palette,
            self._font_family,
            self._font_size,
            self._tab_size,
            self._word_wrap,
            self._show_line_numbers,
            self._auto_close,
        )
        editor.file_path = path
        if name:
            editor.untitled_name = name
        editor.runRequested.connect(self.run_current)
        editor.zoomRequested.connect(self._zoom_by)
        editor.searchRequested.connect(lambda: self.show_find(False))
        editor.fileDropped.connect(self.open_file)
        editor.cursorPositionChanged.connect(self._update_cursor_status)
        editor.textChanged.connect(lambda ed=editor: self._on_editor_text_changed(ed))
        editor.document().modificationChanged.connect(
            lambda _modified, ed=editor: self._on_modification_changed(ed)
        )
        return editor

    def _tab_title(self, editor: CodeEditor) -> str:
        base = os.path.basename(editor.file_path) if editor.file_path else editor.untitled_name
        return base

    def _attach_editor(self, editor: CodeEditor) -> int:
        title = self._tab_title(editor)
        index = self.tabs.addTab(editor, title)
        self.tabs.setTabToolTip(index, editor.file_path or title)
        self.tabs.setTabIcon(index, self._tab_icon(editor.file_path))
        return index

    def new_file(self) -> CodeEditor:
        self._untitled_counter += 1
        if self._untitled_counter == 1:
            name = "غير_معنون.ar"
        else:
            name = f"غير_معنون_{self._untitled_counter}.ar"
        editor = self._create_editor(None, name)
        editor.setPlainText("")
        editor.document().setModified(False)
        self._attach_editor(editor)
        self.tabs.setCurrentIndex(self.tabs.count() - 1)
        self.stack.setCurrentIndex(1)
        editor.setFocus()
        self._on_tab_changed(self.tabs.currentIndex())
        self._update_window_title()
        return editor

    def open_file_dialog(self) -> None:
        editor = self.current_editor()
        start_dir = self.explorer_panel.root_path or self.samples_dir or self.repo_root
        if editor and editor.file_path:
            start_dir = os.path.dirname(editor.file_path)
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "فتح ملفات ar",
            start_dir,
            "ملفات ar (*.ar);;كل الملفات (*)",
        )
        for path in paths:
            self.open_file(path)

    def open_file(self, path: str, line: int | None = None, col: int | None = None) -> CodeEditor | None:
        if not path:
            return None
        path = os.path.abspath(path)
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, CodeEditor) and widget.file_path:
                if os.path.normcase(os.path.abspath(widget.file_path)) == os.path.normcase(path):
                    self.tabs.setCurrentIndex(i)
                    if line:
                        widget.goto_line(line, col or 1)
                    return widget
        if not os.path.isfile(path):
            self.statusBar().showMessage(f"الملف غير موجود: {path}", 4000)
            return None
        try:
            with open(path, "r", encoding="utf-8-sig") as fh:
                content = fh.read()
        except UnicodeDecodeError:
            try:
                with open(path, "r", encoding="cp1256") as fh:
                    content = fh.read()
            except Exception as exc:
                QMessageBox.warning(self, "تعذر الفتح", f"تعذر قراءة الملف:\n{exc}")
                return None
        except OSError as exc:
            QMessageBox.warning(self, "تعذر الفتح", f"تعذر قراءة الملف:\n{exc}")
            return None

        editor = self._create_editor(path)
        editor.setPlainText(content)
        editor.document().setModified(False)
        self._attach_editor(editor)
        self.tabs.setCurrentIndex(self.tabs.count() - 1)
        self.stack.setCurrentIndex(1)
        self._add_recent(path)
        self._check_editor(editor)
        self._update_window_title()
        self._on_tab_changed(self.tabs.currentIndex())
        if line:
            editor.goto_line(line, col or 1)
        editor.setFocus()
        return editor

    def _add_recent(self, path: str) -> None:
        path = os.path.abspath(path)
        normalized = os.path.normcase(path)
        self._recent_files = [
            p for p in self._recent_files if os.path.normcase(os.path.abspath(p)) != normalized
        ]
        self._recent_files.insert(0, path)
        self._recent_files = self._recent_files[:10]
        self.settings.setValue("recentFiles", self._recent_files)
        self.welcome_page.set_recent_files(self._recent_files)

    def _open_recent(self, path: str) -> None:
        if os.path.isfile(path):
            self.open_file(path)
        else:
            self._recent_files = [p for p in self._recent_files if p != path]
            self.settings.setValue("recentFiles", self._recent_files)
            self.welcome_page.set_recent_files(self._recent_files)
            QMessageBox.information(self, "الملف غير موجود", f"الملف لم يعد موجودًا:\n{path}")

    def _on_modification_changed(self, editor: CodeEditor) -> None:
        index = self.tabs.indexOf(editor)
        if index < 0:
            return
        modified = editor.document().isModified()
        title = self._tab_title(editor)
        self.tabs.setTabText(index, ("● " if modified else "") + title)
        self.tabs.setTabToolTip(index, editor.file_path or title)
        self._update_window_title()

    def _update_window_title(self) -> None:
        editor = self.current_editor()
        if editor is None:
            self.setWindowTitle("AR Editor — محرر لغة ar (ltc)")
            return
        modified = editor.document().isModified()
        self.setWindowTitle(f"{'● ' if modified else ''}{self._tab_title(editor)} — AR Editor")

    def _on_tab_changed(self, index: int) -> None:
        editor = self.tabs.widget(index) if index >= 0 else None
        if not isinstance(editor, CodeEditor):
            self.find_bar.set_editor(None)
            self.stack.setCurrentIndex(0)
            self.outline_panel.clear()
            self.welcome_page.set_recent_files(self._recent_files)
            self._refresh_problems_panel()
            self._update_window_title()
            self.cursor_label.setText("سطر 1، عمود 1")
            return
        self.stack.setCurrentIndex(1)
        self.find_bar.set_editor(editor)
        self._update_outline()
        self._refresh_problems_panel()
        self._update_window_title()
        self._update_cursor_status()
        if self._editor_key(editor) not in self._problems:
            self._check_editor(editor)

    def _update_cursor_status(self) -> None:
        editor = self.current_editor()
        if editor is None:
            self.cursor_label.setText("سطر 1، عمود 1")
            return
        cursor = editor.textCursor()
        line = cursor.blockNumber() + 1
        col = cursor.positionInBlock() + 1
        text = f"سطر {line}، عمود {col}"
        if cursor.hasSelection():
            selected = cursor.selectedText().replace("\u2029", "\n")
            text += f"  |  محدد: {len(selected)}"
        self.cursor_label.setText(text)

    def _on_editor_text_changed(self, editor: CodeEditor) -> None:
        if self._closing:
            return
        if editor is self.current_editor():
            self._outline_timer.start()
            self._check_timer.start()

    def _on_find_closed(self) -> None:
        editor = self.current_editor()
        if editor is not None:
            editor.setFocus()

    # ================================================================== الحفظ والإغلاق
    def save_current(self) -> bool:
        return self.save_editor(self.current_editor())

    def save_editor(self, editor: CodeEditor | None = None) -> bool:
        editor = editor or self.current_editor()
        if editor is None:
            return False
        if not editor.file_path:
            return self.save_editor_as(editor)
        return self._write_file(editor, editor.file_path)

    def save_current_as(self) -> bool:
        editor = self.current_editor()
        if editor is None:
            return False
        return self.save_editor_as(editor)

    def save_editor_as(self, editor: CodeEditor | None = None) -> bool:
        editor = editor or self.current_editor()
        if editor is None:
            return False
        start_dir = (
            os.path.dirname(editor.file_path)
            if editor.file_path
            else self.explorer_panel.root_path or self.repo_root
        )
        default_name = (
            os.path.basename(editor.file_path) if editor.file_path else editor.untitled_name
        )
        path, _ = QFileDialog.getSaveFileName(
            self,
            "حفظ باسم",
            os.path.join(start_dir, default_name),
            "ملفات ar (*.ar);;كل الملفات (*)",
        )
        if not path:
            return False
        if not os.path.splitext(path)[1]:
            path += ".ar"
        return self._write_file(editor, os.path.abspath(path))

    def _write_file(self, editor: CodeEditor, path: str) -> bool:
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(editor.toPlainText())
        except OSError as exc:
            QMessageBox.critical(self, "تعذر الحفظ", f"تعذر حفظ الملف:\n{exc}")
            return False
        editor.file_path = path
        editor.document().setModified(False)
        index = self.tabs.indexOf(editor)
        if index >= 0:
            self.tabs.setTabText(index, self._tab_title(editor))
            self.tabs.setTabToolTip(index, path)
            self.tabs.setTabIcon(index, self._tab_icon(path))
        self._add_recent(path)
        self.explorer_panel.refresh()
        self._check_editor(editor)
        self._update_window_title()
        self.statusBar().showMessage(f"تم الحفظ: {path}", 3000)
        return True

    def save_all(self) -> bool:
        for i in range(self.tabs.count()):
            editor = self.tabs.widget(i)
            if isinstance(editor, CodeEditor) and editor.document().isModified():
                if not self.save_editor(editor):
                    return False
        return True

    def _maybe_save(self, editor: CodeEditor) -> bool:
        if not editor.document().isModified():
            return True
        name = self._tab_title(editor)
        box = QMessageBox(self)
        box.setWindowTitle("حفظ التغييرات")
        box.setIcon(QMessageBox.Icon.Question)
        box.setText(f"هل تريد حفظ التغييرات في \"{name}\" قبل الإغلاق؟")
        save_btn = box.addButton("حفظ", QMessageBox.ButtonRole.AcceptRole)
        discard_btn = box.addButton("عدم الحفظ", QMessageBox.ButtonRole.DestructiveRole)
        cancel_btn = box.addButton("إلغاء", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_btn:
            return self.save_editor(editor)
        if clicked is discard_btn:
            return True
        _ = cancel_btn
        return False

    def close_tab(self, index: int) -> bool:
        widget = self.tabs.widget(index)
        if not isinstance(widget, CodeEditor):
            return False
        if not self._maybe_save(widget):
            return False
        key = self._editor_key(widget)
        self._problems.pop(key, None)
        self.tabs.removeTab(index)
        widget.deleteLater()
        if self.tabs.count() == 0:
            self.stack.setCurrentIndex(0)
            self.find_bar.hide()
            self.find_bar.set_editor(None)
            self.outline_panel.clear()
            self.welcome_page.set_recent_files(self._recent_files)
            self._update_window_title()
        self._refresh_problems_panel()
        self._on_tab_changed(self.tabs.currentIndex())
        return True

    def close_current_tab(self) -> None:
        index = self.tabs.currentIndex()
        if index >= 0:
            self.close_tab(index)

    def close_all_tabs(self) -> None:
        while self.tabs.count() > 0:
            if not self.close_tab(0):
                break

    def export_python(self) -> None:
        editor = self.current_editor()
        if editor is None:
            return
        start_dir = (
            os.path.dirname(editor.file_path)
            if editor.file_path
            else self.explorer_panel.root_path or self.repo_root
        )
        if editor.file_path:
            default_name = os.path.splitext(os.path.basename(editor.file_path))[0] + ".py"
        else:
            default_name = "برنامج.py"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "تصدير إلى Python",
            os.path.join(start_dir, default_name),
            "ملفات Python (*.py);;كل الملفات (*)",
        )
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".py"
        try:
            python_code = "# -*- coding: utf-8 -*-\n" + translate(
                editor.toPlainText(), add_runtime_import=True
            )
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(python_code)
        except (TranslationError, OSError) as exc:
            QMessageBox.warning(self, "تعذر التصدير", f"تعذر تصدير الملف:\n{exc}")
            return
        self.console_panel.append_system(f"تم تصدير Python: {path}")
        self.statusBar().showMessage(f"تم التصدير: {path}", 4000)

    # ================================================================== الفحص والمشاكل
    def _friendly_syntax_message(self, msg: str) -> str:
        low = (msg or "").lower()
        for key, arabic in SYNTAX_MESSAGES.items():
            if key in low:
                return arabic
        return msg

    def _check_editor(self, editor: CodeEditor) -> list[Problem]:
        if self._closing:
            return []
        key = self._editor_key(editor)
        name = os.path.basename(editor.file_path) if editor.file_path else editor.untitled_name
        path = editor.file_path or ""
        problems: list[Problem] = []
        source = editor.toPlainText()
        try:
            python_code = translate(source, add_runtime_import=False)
            try:
                ast.parse(python_code)
            except SyntaxError as exc:
                line = exc.lineno or 1
                col = exc.offset or 1
                message = self._friendly_syntax_message(exc.msg or str(exc))
                problems.append(Problem("error", message, name, path, line, col))
        except TranslationError as exc:
            problems.append(
                Problem("error", str(exc), name, path, exc.lineno or 1, exc.offset or 1)
            )
        except Exception as exc:  # pragma: no cover - حماية إضافية
            problems.append(Problem("error", f"خطأ غير متوقع في الفحص: {exc}", name, path, 1, 1))
        self._problems[key] = problems
        editor.set_error_lines([p.line for p in problems if p.line])
        if editor is self.current_editor():
            self._refresh_problems_panel()
        return problems

    def _check_current_editor(self) -> None:
        editor = self.current_editor()
        if editor is not None:
            self._check_editor(editor)

    def _update_outline(self) -> None:
        editor = self.current_editor()
        if editor is None:
            self.outline_panel.clear()
        else:
            self.outline_panel.update_symbols(editor.toPlainText())

    def _refresh_problems_panel(self) -> None:
        all_problems: list[Problem] = []
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, CodeEditor):
                all_problems.extend(self._problems.get(self._editor_key(widget), []))
        self.problems_panel.set_problems(all_problems)
        self.bottom_tabs.setTabText(1, f"المشاكل ({len(all_problems)})" if all_problems else "المشاكل")

    def check_current_file(self) -> None:
        editor = self.current_editor()
        if editor is None:
            return
        problems = self._check_editor(editor)
        self._refresh_problems_panel()
        if problems:
            self.bottom_dock.show()
            self.bottom_tabs.setCurrentWidget(self.problems_panel)
            self.statusBar().showMessage(f"تم العثور على {len(problems)} خطأ", 4000)
        else:
            self.statusBar().showMessage("لا توجد أخطاء — الصياغة سليمة ✓", 4000)

    def check_all_files(self) -> None:
        total = 0
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, CodeEditor):
                total += len(self._check_editor(widget))
        self._refresh_problems_panel()
        self.bottom_dock.show()
        self.bottom_tabs.setCurrentWidget(self.problems_panel)
        if total:
            self.statusBar().showMessage(f"إجمالي المشاكل: {total}", 4000)
        else:
            self.statusBar().showMessage("كل الملفات المفتوحة سليمة ✓", 4000)

    def _on_problem_activated(self, problem: Problem) -> None:
        if problem.path:
            self.open_file(problem.path, problem.line, problem.column or 1)
        else:
            editor = self.current_editor()
            if editor is not None and problem.line:
                editor.goto_line(problem.line, problem.column or 1)

    def _goto_line_in_current(self, line: int) -> None:
        editor = self.current_editor()
        if editor is not None:
            editor.goto_line(line, 1)

    def goto_line_dialog(self) -> None:
        editor = self.current_editor()
        if editor is None:
            return
        current = editor.textCursor().blockNumber() + 1
        dialog = GoToLineDialog(self, editor.blockCount(), current)
        if dialog.exec():
            editor.goto_line(dialog.line(), 1)

    # ================================================================== التشغيل
    def _ensure_saved_for_run(self, editor: CodeEditor) -> bool:
        if not editor.file_path:
            return self.save_editor(editor) and bool(editor.file_path)
        if editor.document().isModified():
            return self._write_file(editor, editor.file_path)
        return True

    def run_current(self) -> None:
        editor = self.current_editor()
        if editor is None:
            self.statusBar().showMessage("افتح ملفًا أو أنشئ ملفًا جديدًا أولًا", 3000)
            return
        if self.console_panel.is_running:
            self.statusBar().showMessage("يوجد برنامج قيد التشغيل — أوقفه أولًا (Shift+F5)", 4000)
            return
        if not self._ensure_saved_for_run(editor):
            return
        path = editor.file_path
        if not path:
            return
        self._last_run_path = path
        self._run_editor_key = self._editor_key(editor)
        self.bottom_dock.show()
        self.bottom_tabs.setCurrentWidget(self.console_panel)
        cwd = os.path.dirname(path) or self.repo_root
        program, args = self._run_command(path)
        self.console_panel.start(program, args, cwd, label=os.path.basename(path))

    def _run_command(self, path: str) -> tuple[str, list[str]]:
        if self._frozen:
            if self.ar_runner:
                return self.ar_runner, ["run", path]
            return sys.executable, ["--run-ar", path]
        return sys.executable, ["-u", self.ar_py, "run", path]

    def _run_path(self, path: str) -> None:
        editor = self.open_file(path)
        if editor is not None:
            self.run_current()

    def console_stop(self) -> None:
        self.console_panel.stop()

    def run_external(self) -> None:
        editor = self.current_editor()
        if editor is None:
            return
        if not self._ensure_saved_for_run(editor):
            return
        path = editor.file_path
        if not path:
            return
        cwd = os.path.dirname(path) or self.repo_root
        program, run_args = self._run_command(path)
        quoted = " ".join(f'"{a}"' for a in [program, *run_args])
        try:
            if sys.platform.startswith("win"):
                command = f"chcp 65001 >nul & {quoted}"
                subprocess.Popen(
                    ["cmd.exe", "/c", "start", "AR Editor", "cmd.exe", "/k", command],
                    cwd=cwd,
                )
            elif sys.platform == "darwin":
                script = f"{quoted}; echo"
                subprocess.Popen(["osascript", "-e", f'tell app "Terminal" to do script "{script}"'])
            else:
                subprocess.Popen(["xterm", "-e", program, *run_args], cwd=cwd)
            self.statusBar().showMessage("تم فتح البرنامج في الطرفية الخارجية", 3000)
        except Exception as exc:
            self.statusBar().showMessage(f"تعذر فتح الطرفية: {exc}", 4000)

    def _editor_for_path(self, path: str) -> CodeEditor | None:
        target = os.path.normcase(os.path.abspath(path))
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, CodeEditor) and widget.file_path:
                if os.path.normcase(os.path.abspath(widget.file_path)) == target:
                    return widget
        return None

    def _parse_runtime_errors(self, stderr: str, path: str) -> list[Problem]:
        if not stderr.strip():
            return []
        name = os.path.basename(path)
        problems: list[Problem] = []
        match = re.search(r"خطأ في الصياغة \(سطر (\d+)\):\s*(.+)", stderr)
        if match:
            message = self._friendly_syntax_message(match.group(2).strip())
            problems.append(
                Problem("error", message, name, path, int(match.group(1)), 1)
            )
            return problems
        target = os.path.normcase(os.path.abspath(path))
        frames = re.findall(r'File "([^"]+)", line (\d+)(?:, in ([^\n]+))?', stderr)
        target_frame = None
        for file_name, line_no, func in frames:
            try:
                normalized = os.path.normcase(os.path.abspath(file_name))
            except Exception:
                continue
            if normalized == target:
                target_frame = (line_no, func or "")
        lines = [ln.strip() for ln in stderr.splitlines() if ln.strip()]
        if target_frame is not None:
            line_no = int(target_frame[0])
            func = target_frame[1].strip()
            message = lines[-1] if lines else "خطأ أثناء التشغيل"
            if func and func != "<module>":
                message += f" — داخل {func}()"
            problems.append(Problem("error", message, name, path, line_no, 1))
        elif lines:
            problems.append(Problem("error", lines[-1], name, path, 1, 1))
        return problems

    def _on_run_finished(self, exit_code: int, crashed: bool) -> None:
        path = self._last_run_path
        was_stopped = self.console_panel.was_stopped
        if path and not was_stopped:
            editor = self._editor_for_path(path)
            if exit_code == 0 and not crashed:
                if editor is not None:
                    self._check_editor(editor)
            else:
                stderr = self.console_panel.last_stderr()
                runtime_problems = self._parse_runtime_errors(stderr, path)
                if editor is not None:
                    key = self._editor_key(editor)
                    if runtime_problems:
                        self._problems[key] = runtime_problems
                        editor.set_error_lines([p.line for p in runtime_problems if p.line])
                    elif key not in self._problems or not self._problems[key]:
                        self._check_editor(editor)
                    self._refresh_problems_panel()
        if was_stopped:
            self._run_state = "stopped"
        elif exit_code == 0 and not crashed:
            self._run_state = "success"
        else:
            self._run_state = "error"
        self._run_code = exit_code
        self._set_running_ui(False)

    def _set_running_ui(self, running: bool) -> None:
        self.action_run.setEnabled(not running)
        self.action_stop.setEnabled(running)
        self.action_run_external.setEnabled(not running)
        if running:
            self._run_state = "running"
            self._run_code = 0
        self._update_run_status_style()

    def _update_run_status_style(self) -> None:
        p = self._palette
        state = getattr(self, "_run_state", "idle")
        if state == "running":
            text, color = "● يعمل...", p["accent_hover"]
        elif state == "success":
            text, color = "● اكتمل التشغيل", p["success"]
        elif state == "error":
            text, color = f"● خطأ (رمز {getattr(self, '_run_code', 1)})", p["error"]
        elif state == "stopped":
            text, color = "● تم الإيقاف", p["warning"]
        else:
            text, color = "● جاهز", p["muted"]
        self.run_status_label.setText(text)
        self.run_status_label.setStyleSheet(f"color:{color};padding:0 8px;font-weight:600;")

    # ================================================================== البحث والتنقل
    def show_find(self, replace: bool = False) -> None:
        editor = self.current_editor()
        if editor is None:
            return
        selected = editor.textCursor().selectedText().replace("\u2029", "\n")
        if "\n" in selected:
            selected = ""
        self.find_bar.show_find(replace, selected)

    def find_next(self) -> None:
        editor = self.current_editor()
        if editor is None:
            return
        if not self.find_bar.find_edit.text():
            self.show_find(False)
        else:
            self.find_bar.find_next()

    def find_prev(self) -> None:
        editor = self.current_editor()
        if editor is None:
            return
        if not self.find_bar.find_edit.text():
            self.show_find(False)
        else:
            self.find_bar.find_prev()

    # ================================================================== إعدادات ونوافذ
    def open_settings(self) -> None:
        values = {
            "theme": self._theme_name,
            "font_family": self._font_family,
            "font_size": self._font_size,
            "tab_size": self._tab_size,
            "word_wrap": self._word_wrap,
            "line_numbers": self._show_line_numbers,
            "auto_close": self._auto_close,
            "restore_session": self._restore_session_enabled,
        }
        dialog = SettingsDialog(self, values)
        if not dialog.exec():
            return
        vals = dialog.values()
        self._theme_name = vals["theme"]
        self._palette = get_theme(self._theme_name)
        self._font_family = vals["font_family"]
        self._font_size = vals["font_size"]
        self._tab_size = vals["tab_size"]
        self._word_wrap = vals["word_wrap"]
        self._show_line_numbers = vals["line_numbers"]
        self._auto_close = vals["auto_close"]
        self._restore_session_enabled = vals["restore_session"]
        self.action_word_wrap.blockSignals(True)
        self.action_word_wrap.setChecked(self._word_wrap)
        self.action_word_wrap.blockSignals(False)
        self.indent_label.setText(f"مسافات: {self._tab_size}")
        self._apply_theme()
        self._save_preferences()
        self.statusBar().showMessage("تم حفظ الإعدادات", 3000)

    def choose_folder(self) -> None:
        start = self.explorer_panel.root_path or self.repo_root
        path = QFileDialog.getExistingDirectory(self, "اختر مجلد المشروع", start)
        if path:
            self.explorer_panel.set_root(path)
            self.statusBar().showMessage(f"تم فتح المجلد: {path}", 3000)

    def _on_folder_changed(self, path: str) -> None:
        self.settings.setValue("lastFolder", path)

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def show_shortcuts(self) -> None:
        ShortcutsDialog(self).exec()

    def show_about(self) -> None:
        AboutDialog(self, __version__).exec()

    # ================================================================== الجلسة
    def _restore_session(self, restore_session: bool) -> None:
        root = self.settings.value("lastFolder")
        if not (isinstance(root, str) and os.path.isdir(root)):
            root = self.repo_root if os.path.isdir(self.repo_root) else self.samples_dir
        self.explorer_panel.set_root(root)
        self.welcome_page.set_recent_files(self._recent_files)

        if restore_session and self._restore_session_enabled:
            geometry = self.settings.value("geometry")
            if geometry is not None:
                try:
                    self.restoreGeometry(geometry)
                except Exception:
                    pass
            state = self.settings.value("windowState")
            if state is not None:
                try:
                    self.restoreState(state)
                except Exception:
                    pass
            open_files = self.settings.value("openFiles", [])
            if isinstance(open_files, str):
                open_files = [open_files]
            for path in open_files or []:
                if isinstance(path, str) and os.path.isfile(path):
                    self.open_file(path)
            current = self.settings.value("currentFile")
            if isinstance(current, str) and current:
                cur_norm = os.path.normcase(os.path.abspath(current))
                for i in range(self.tabs.count()):
                    widget = self.tabs.widget(i)
                    if isinstance(widget, CodeEditor) and widget.file_path:
                        if os.path.normcase(os.path.abspath(widget.file_path)) == cur_norm:
                            self.tabs.setCurrentIndex(i)
                            break
        if self.tabs.count() == 0:
            self.stack.setCurrentIndex(0)
            self._on_tab_changed(-1)

    def _save_session(self) -> None:
        s = self.settings
        open_files: list[str] = []
        current = ""
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, CodeEditor) and widget.file_path:
                open_files.append(widget.file_path)
                if i == self.tabs.currentIndex():
                    current = widget.file_path
        s.setValue("openFiles", open_files)
        s.setValue("currentFile", current)
        s.setValue("geometry", self.saveGeometry())
        s.setValue("windowState", self.saveState())
        self._save_preferences()

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self._closing:
            self._closing = True
            for i in range(self.tabs.count()):
                widget = self.tabs.widget(i)
                if isinstance(widget, CodeEditor) and not self._maybe_save(widget):
                    self._closing = False
                    event.ignore()
                    return
        self._save_session()
        if self.console_panel.is_running:
            self.console_panel.stop()
        super().closeEvent(event)

    # ================================================================== السحب والإفلات
    def dragEnterEvent(self, event) -> None:  # noqa: N802
        mime = event.mimeData()
        if mime.hasUrls():
            for url in mime.urls():
                if url.isLocalFile():
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dropEvent(self, event) -> None:  # noqa: N802
        mime = event.mimeData()
        if mime.hasUrls():
            for url in mime.urls():
                if url.isLocalFile():
                    path = url.toLocalFile()
                    if os.path.isdir(path):
                        self.explorer_panel.set_root(path)
                    elif path.lower().endswith(".ar"):
                        self.open_file(path)
            event.acceptProposedAction()
            return
        super().dropEvent(event)




