# -*- coding: utf-8 -*-
"""محرر الأكواد (CodeEditor) — QPlainTextEdit مع أرقام أسطر، إكمال تلقائي، أخطاء، وبحث."""

from __future__ import annotations

import re

from PyQt6.QtCore import QRect, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QKeySequence,
    QPainter,
    QPalette,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextFormat,
)
from PyQt6.QtWidgets import (
    QCompleter,
    QMenu,
    QPlainTextEdit,
    QTextEdit,
    QWidget,
)

from .highlighter import ArHighlighter, BUILTIN_NAMES, KEYWORDS_SET, is_ident_char, is_ident_start

BRACKET_PAIRS = {"(": ")", "[": "]", "{": "}"}
CLOSERS = {v: k for k, v in BRACKET_PAIRS.items()}
AUTO_CLOSE = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}


def _completion_words() -> list[str]:
    words = set()
    for w in KEYWORDS_SET:
        if is_ident_start(w[0]):
            words.add(w)
    words |= {w for w in BUILTIN_NAMES if is_ident_start(w[0])}
    extra = [
        "نافذة", "مربع", "زر", "مربع_ادخال", "لوحة_الكانفس", "قائمة_منسدلة",
        "اطبع", "مدخل", "كرر", "تحويل_إلي_عدد", "تحويل_إلي_نص", "تحويل_إلي_عدد_عشري",
        "اذا", "وإلا", "بينما", "لكل", "في", "دالة", "فئة", "ارجع", "حاول", "امسك",
        "أخيراً", "ذاتية", "منشئ", "لاشيء", "صحيح", "خطأ", "فتح_ملف", "مع", "كال",
        "استورد", "من", "استخرج", "طول", "نوع", "قائمة", "قاموس", "مجموعة", "صفيف",
        "مدى", "احذف", "تأكد", "انبعث", "كسر", "استمرار", "تجاوز", "أضف", "أزل",
        "فرز", "عكس_العناصر", "عناصر", "قيم", "مفاتيح", "احصل", "فرغ", "امتد",
    ]
    words.update(extra)
    return sorted(words, key=lambda s: (len(s), s))


class LineNumberArea(QWidget):
    def __init__(self, editor: "CodeEditor"):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.editor.line_number_area_width(), 0)

    def paintEvent(self, event) -> None:  # noqa: N802
        self.editor.line_number_area_paint_event(event)


class CodeEditor(QPlainTextEdit):
    runRequested = pyqtSignal()
    zoomRequested = pyqtSignal(int)
    searchRequested = pyqtSignal()
    fileDropped = pyqtSignal(str)

    def __init__(
        self,
        palette: dict,
        font_family: str = "Consolas",
        font_size: int = 12,
        tab_size: int = 4,
        word_wrap: bool = False,
        show_line_numbers: bool = True,
        auto_close: bool = True,
        parent=None,
    ):
        super().__init__(parent)
        self.file_path: str | None = None
        self.untitled_name: str = "غير_معنون.ar"
        self._theme = palette
        self._tab_size = max(1, int(tab_size))
        self._show_line_numbers = show_line_numbers
        self._auto_close = auto_close
        self._error_lines: set[int] = set()
        self._search_matches: list[QTextCursor] = []
        self._search_pattern = ""
        self._search_flags = QTextDocument.FindFlag(0)

        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.setLineWrapMode(
            QPlainTextEdit.LineWrapMode.WidgetWidth if word_wrap
            else QPlainTextEdit.LineWrapMode.NoWrap
        )
        self.setCenterOnScroll(True)
        self.setTabChangesFocus(False)
        self.setMouseTracking(True)

        self._line_number_area = LineNumberArea(self)
        self._highlighter = ArHighlighter(self.document(), palette)

        self._completer = QCompleter(_completion_words(), self)
        self._completer.setWidget(self)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseSensitive)
        self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._completer.setFilterMode(Qt.MatchFlag.MatchStartsWith)
        try:
            self._completer.activated[str].connect(self._insert_completion)
        except Exception:
            self._completer.activated.connect(self._insert_completion)

        self.blockCountChanged.connect(self._update_line_number_area_width)
        self.updateRequest.connect(self._update_line_number_area)
        self.cursorPositionChanged.connect(self._refresh_extra_selections)

        self.set_font_family(font_family)
        self.set_font_size(font_size)
        self._apply_theme()
        self._update_line_number_area_width(0)

    # ------------------------------------------------------------------ خط/ثيم
    def set_font_family(self, family: str) -> None:
        font = QFont(family)
        self.setFont(font)
        self._update_tab_stop()
        self._line_number_area.setFont(font)
        self._update_line_number_area_width(0)

    def set_font_size(self, size: int) -> None:
        size = max(6, min(48, int(size)))
        font = self.font()
        font.setPointSize(size)
        self.setFont(font)
        self._update_tab_stop()
        self._line_number_area.setFont(font)
        self._update_line_number_area_width(0)

    def _update_tab_stop(self) -> None:
        adv = QFontMetrics(self.font()).horizontalAdvance(" ")
        self.setTabStopDistance(adv * self._tab_size)

    def set_tab_size(self, size: int) -> None:
        self._tab_size = max(1, min(16, int(size)))
        self._update_tab_stop()

    def set_word_wrap(self, enabled: bool) -> None:
        self.setLineWrapMode(
            QPlainTextEdit.LineWrapMode.WidgetWidth if enabled
            else QPlainTextEdit.LineWrapMode.NoWrap
        )

    def set_show_line_numbers(self, show: bool) -> None:
        self._show_line_numbers = show
        self._update_line_number_area_width(0)
        self._line_number_area.setVisible(show)

    def set_auto_close(self, enabled: bool) -> None:
        self._auto_close = enabled

    def apply_theme(self, palette: dict) -> None:
        self._theme = palette
        self._highlighter.set_theme(palette)
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Base, QColor(palette["editor_bg"]))
        pal.setColor(QPalette.ColorRole.Text, QColor(palette["fg"]))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(palette["selection"]))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        self.setPalette(pal)
        popup = self._completer.popup()
        popup.setStyleSheet(
            f"background:{palette['panel']};color:{palette['fg']};"
            f"border:1px solid {palette['border']};"
            f"selection-background-color:{palette['accent']};selection-color:#ffffff;"
            "padding:3px;outline:0;"
        )
        popup.setFont(self.font())
        self._line_number_area.update()
        self._refresh_extra_selections()

    def _apply_theme(self) -> None:
        self.apply_theme(self._theme)

    # ------------------------------------------------------- أرقام الأسطر
    def line_number_area_width(self) -> int:
        if not self._show_line_numbers:
            return 0
        digits = max(3, len(str(max(1, self.blockCount()))))
        fm = QFontMetrics(self.font())
        width = 18 + fm.horizontalAdvance("9") * digits
        if self._error_lines:
            width += 4
        return width

    def _update_line_number_area_width(self, _count: int = 0) -> None:
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_number_area(self, rect: QRect, dy: int) -> None:
        if dy:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(
                0, rect.y(), self._line_number_area.width(), rect.height()
            )
        if rect.contains(self.viewport().rect()):
            self._update_line_number_area_width(0)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_number_area.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height())
        )

    def line_number_area_paint_event(self, event) -> None:
        painter = QPainter(self._line_number_area)
        palette = self._theme
        painter.fillRect(event.rect(), QColor(palette["gutter_bg"]))

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        current_line = self.textCursor().blockNumber()
        fm = QFontMetrics(self.font())
        line_height = fm.height()
        width = self._line_number_area.width()
        normal_font = self.font()
        bold_font = QFont(normal_font)
        bold_font.setBold(True)
        marker_color = QColor(palette["error_marker"])
        marker_font = QFont(normal_font)
        marker_font.setBold(True)
        marker_font.setPointSize(max(6, normal_font.pointSize() - 1))
        marker_fm = QFontMetrics(marker_font)

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = block_number + 1
                is_current = block_number == current_line
                painter.setFont(bold_font if is_current else normal_font)
                painter.setPen(
                    QColor(palette["gutter_current"] if is_current else palette["gutter_fg"])
                )
                painter.drawText(
                    0, top, max(0, width - 4), line_height,
                    int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                    str(number),
                )
                if number in self._error_lines:
                    painter.setFont(marker_font)
                    painter.setPen(marker_color)
                    painter.drawText(
                        2, top, 10, line_height,
                        int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                        "●",
                    )
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_number += 1
        painter.end()

    # ------------------------------------------------- تحديد إضافي (حالي/أخطاء/بحث)
    def set_error_lines(self, lines) -> None:
        new_lines = {int(x) for x in lines if x and int(x) > 0}
        if new_lines == self._error_lines:
            return
        self._error_lines = new_lines
        self._update_line_number_area_width(0)
        self._line_number_area.update()
        self._refresh_extra_selections()

    def error_lines(self) -> set[int]:
        return set(self._error_lines)

    def _refresh_extra_selections(self) -> None:
        sels = []
        palette = self._theme

        # السطر الحالي
        cur = QTextEdit.ExtraSelection()
        cur.format.setBackground(QColor(palette["line_highlight"]))
        cur.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        cur.cursor = self.textCursor()
        cur.cursor.clearSelection()
        sels.append(cur)

        # أسطر الأخطاء
        for line in sorted(self._error_lines):
            block = self.document().findBlockByNumber(line - 1)
            if not block.isValid():
                continue
            es = QTextEdit.ExtraSelection()
            es.format.setBackground(QColor(palette["error_bg"]))
            es.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            es.cursor = QTextCursor(block)
            es.cursor.clearSelection()
            sels.append(es)

        # نتائج البحث
        cursor = self.textCursor()
        sel_start, sel_end = cursor.selectionStart(), cursor.selectionEnd()
        for match in self._search_matches:
            es = QTextEdit.ExtraSelection()
            is_current = (
                sel_start != sel_end
                and match.selectionStart() == sel_start
                and match.selectionEnd() == sel_end
            )
            es.format.setBackground(
                QColor(palette["search_current"] if is_current else palette["search_bg"])
            )
            es.cursor = QTextCursor(match)
            sels.append(es)

        # مطابقة الأقواس
        for bracket_cursor in self._matching_brackets():
            es = QTextEdit.ExtraSelection()
            es.format.setBackground(QColor(palette["bracket_bg"]))
            es.format.setForeground(QColor(palette["fg"]))
            es.format.setFontWeight(QFont.Weight.Bold)
            es.cursor = bracket_cursor
            sels.append(es)

        self.setExtraSelections(sels)

    def _matching_brackets(self) -> list[QTextCursor]:
        cursor = self.textCursor()
        if cursor.hasSelection():
            return []
        pos = cursor.position()
        doc = self.document()
        if pos < 0 or pos >= doc.characterCount() - 1:
            return []
        char_after = doc.characterAt(pos)
        char_before = doc.characterAt(pos - 1) if pos > 0 else ""

        def find_match(index: int, ch: str) -> int | None:
            if ch in BRACKET_PAIRS:
                open_ch, close_ch, step, depth = ch, BRACKET_PAIRS[ch], 1, 0
            elif ch in CLOSERS:
                open_ch, close_ch, step, depth = CLOSERS[ch], ch, -1, 0
            else:
                return None
            i = index
            limit = doc.characterCount() - 1
            checked = 0
            while 0 <= i < limit and checked < 20000:
                c = doc.characterAt(i)
                if c == open_ch:
                    depth += 1
                elif c == close_ch:
                    depth -= 1
                    if depth == 0:
                        return i
                i += step
                checked += 1
            return None

        target_index = None
        target_char = ""
        if char_before in BRACKET_PAIRS or char_before in CLOSERS:
            target_index, target_char = pos - 1, char_before
        elif char_after in BRACKET_PAIRS or char_after in CLOSERS:
            target_index, target_char = pos, char_after
        if target_index is None:
            return []
        other = find_match(target_index, target_char)
        if other is None:
            return []
        result = []
        for idx in (target_index, other):
            c = QTextCursor(doc)
            c.setPosition(idx)
            c.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor)
            result.append(c)
        return result

    # ------------------------------------------------------------ البحث
    def set_search_pattern(self, pattern: str, case_sensitive: bool = False, whole_words: bool = False) -> None:
        flags = QTextDocument.FindFlag(0)
        if case_sensitive:
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if whole_words:
            flags |= QTextDocument.FindFlag.FindWholeWords
        self._search_pattern = pattern or ""
        self._search_flags = flags
        self._recompute_search_matches()

    def _recompute_search_matches(self) -> None:
        matches: list[QTextCursor] = []
        pattern = self._search_pattern
        if pattern:
            doc = self.document()
            cursor = QTextCursor(doc)
            while True:
                cursor = doc.find(pattern, cursor, self._search_flags)
                if cursor.isNull():
                    break
                matches.append(QTextCursor(cursor))
                if len(matches) >= 2000:
                    break
        self._search_matches = matches
        self._refresh_extra_selections()

    def search_match_index(self) -> tuple[int, int]:
        cursor = self.textCursor()
        if not cursor.hasSelection():
            return (-1, len(self._search_matches))
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        for i, m in enumerate(self._search_matches):
            if m.selectionStart() == start and m.selectionEnd() == end:
                return (i, len(self._search_matches))
        return (-1, len(self._search_matches))

    def search_matches_count(self) -> int:
        return len(self._search_matches)

    def find_text(self, pattern: str, forward: bool = True, case_sensitive: bool = False, whole_words: bool = False) -> bool:
        if not pattern:
            return False
        flags = QTextDocument.FindFlag(0)
        if case_sensitive:
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if whole_words:
            flags |= QTextDocument.FindFlag.FindWholeWords
        search_flags = flags if forward else flags | QTextDocument.FindFlag.FindBackward
        doc = self.document()
        cursor = self.textCursor()
        if cursor.hasSelection():
            start_pos = cursor.selectionEnd() if forward else cursor.selectionStart()
            cursor.setPosition(start_pos)
        result = doc.find(pattern, cursor, search_flags)
        if result.isNull():
            wrap = QTextCursor(doc)
            wrap.movePosition(
                QTextCursor.MoveOperation.Start if forward else QTextCursor.MoveOperation.End
            )
            result = doc.find(pattern, wrap, search_flags)
        if result.isNull():
            return False
        self.setTextCursor(result)
        self.ensureCursorVisible()
        self._refresh_extra_selections()
        return True

    # ------------------------------------------------------------ الإكمال
    def _word_prefix(self) -> tuple[str, int, int]:
        cursor = self.textCursor()
        block_text = cursor.block().text()
        pos = cursor.positionInBlock()
        start = pos
        while start > 0 and is_ident_char(block_text[start - 1]):
            start -= 1
        end = pos
        while end < len(block_text) and is_ident_char(block_text[end]):
            end += 1
        return block_text[start:pos], start, end

    def _perform_completion(self, force: bool = False) -> None:
        prefix, _start, _end = self._word_prefix()
        popup = self._completer.popup()
        if not prefix:
            popup.hide()
            return
        if not force and len(prefix) < 2:
            popup.hide()
            return
        self._completer.setCompletionPrefix(prefix)
        model = self._completer.completionModel()
        if model.rowCount() == 0:
            popup.hide()
            return
        popup.setCurrentIndex(model.index(0, 0))
        rect = self.cursorRect()
        rect.setWidth(
            popup.sizeHintForColumn(0)
            + popup.verticalScrollBar().sizeHint().width()
            + 24
        )
        self._completer.complete(rect)

    def _insert_completion(self, completion) -> None:
        if not isinstance(completion, str):
            try:
                completion = completion.data()
            except Exception:
                return
        prefix = self._completer.completionPrefix()
        cursor = self.textCursor()
        prefix_len = len(prefix)
        if prefix_len:
            cursor.movePosition(
                QTextCursor.MoveOperation.Left,
                QTextCursor.MoveMode.KeepAnchor,
                prefix_len,
            )
        cursor.insertText(completion)
        self.setTextCursor(cursor)

    # ------------------------------------------------------------ تحرير متقدم
    def _auto_indent_newline(self) -> None:
        cursor = self.textCursor()
        cursor.beginEditBlock()
        if cursor.hasSelection():
            cursor.removeSelectedText()
        block_text = cursor.block().text()
        pos = cursor.positionInBlock()
        before = block_text[:pos]
        indent = block_text[: len(block_text) - len(block_text.lstrip(" \t"))]
        if before.rstrip().endswith(":"):
            indent += " " * self._tab_size
        cursor.insertText("\n" + indent)
        cursor.endEditBlock()
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def _indent_selection(self, increase: bool) -> None:
        cursor = self.textCursor()
        doc = self.document()
        if not cursor.hasSelection():
            block = cursor.block()
            edit = QTextCursor(block)
            if increase:
                edit.insertText(" " * self._tab_size)
            else:
                text = block.text()
                n = 0
                while n < len(text) and n < self._tab_size and text[n] == " ":
                    n += 1
                if n == 0 and text.startswith("\t"):
                    n = 1
                if n:
                    start = block.position()
                    edit.setPosition(start + n)
                    edit.setPosition(start, QTextCursor.MoveMode.KeepAnchor)
                    edit.removeSelectedText()
            return
        start_pos = cursor.selectionStart()
        end_pos = cursor.selectionEnd()
        first_no = doc.findBlock(start_pos).blockNumber()
        end_block = doc.findBlock(end_pos)
        if end_pos > start_pos and end_block.position() == end_pos:
            last_no = doc.findBlock(end_pos - 1).blockNumber()
        else:
            last_no = end_block.blockNumber()
        edit = QTextCursor(doc)
        edit.beginEditBlock()
        # من آخر سطر إلى أوله حتى لا تتأثر مواضع الأسطر التالية بالتعديل (مع النصوص العربية ثنائية الاتجاه)
        for no in range(last_no, first_no - 1, -1):
            block = doc.findBlockByNumber(no)
            bc = QTextCursor(block)
            if increase:
                bc.insertText(" " * self._tab_size)
            else:
                text = block.text()
                n = 0
                while n < len(text) and n < self._tab_size and text[n] == " ":
                    n += 1
                if n == 0 and text.startswith("\t"):
                    n = 1
                if n:
                    start = block.position()
                    bc.setPosition(start + n)
                    bc.setPosition(start, QTextCursor.MoveMode.KeepAnchor)
                    bc.removeSelectedText()
        edit.endEditBlock()
        new_first = doc.findBlockByNumber(first_no)
        new_last = doc.findBlockByNumber(last_no)
        if new_first.isValid() and new_last.isValid():
            sel = QTextCursor(doc)
            sel.setPosition(new_first.position())
            sel.setPosition(
                new_last.position() + new_last.length() - 1,
                QTextCursor.MoveMode.KeepAnchor,
            )
            self.setTextCursor(sel)

    def toggle_comment(self) -> None:
        cursor = self.textCursor()
        doc = self.document()
        start_pos, end_pos = cursor.selectionStart(), cursor.selectionEnd()
        first = doc.findBlock(start_pos)
        if end_pos > start_pos and doc.findBlock(end_pos).position() == end_pos:
            last = doc.findBlock(end_pos - 1)
        else:
            last = doc.findBlock(end_pos)
        first_no, last_no = first.blockNumber(), last.blockNumber()
        blocks = [
            doc.findBlockByNumber(no)
            for no in range(first_no, last_no + 1)
            if doc.findBlockByNumber(no).isValid()
        ]
        nonempty = [b for b in blocks if b.text().strip()]
        all_commented = bool(nonempty) and all(b.text().lstrip().startswith("#") for b in nonempty)
        edit = QTextCursor(doc)
        edit.beginEditBlock()
        # من الأسفل للأعلى للحفاظ على مواضع الأسطر عند الحذف (النصوص العربية ثنائية الاتجاه)
        for no in range(last_no, first_no - 1, -1):
            b = doc.findBlockByNumber(no)
            if not b.isValid():
                continue
            text = b.text()
            indent = len(text) - len(text.lstrip(" \t"))
            bc = QTextCursor(b)
            if all_commented:
                if not text.strip():
                    continue
                rest = text[indent:]
                remove_len = 2 if rest.startswith("# ") else (1 if rest.startswith("#") else 0)
                if remove_len:
                    start = b.position() + indent
                    bc.setPosition(start + remove_len)
                    bc.setPosition(start, QTextCursor.MoveMode.KeepAnchor)
                    bc.removeSelectedText()
            else:
                bc.setPosition(b.position() + indent)
                bc.insertText("# ")
        edit.endEditBlock()
        new_first = doc.findBlockByNumber(first_no)
        new_last = doc.findBlockByNumber(last_no)
        if new_first.isValid() and new_last.isValid() and start_pos != end_pos:
            sel = QTextCursor(doc)
            sel.setPosition(new_first.position())
            sel.setPosition(
                new_last.position() + max(0, new_last.length() - 1),
                QTextCursor.MoveMode.KeepAnchor,
            )
            self.setTextCursor(sel)

    def duplicate_line(self) -> None:
        cursor = self.textCursor()
        cursor.beginEditBlock()
        if cursor.hasSelection():
            selected = cursor.selectedText().replace("\u2029", "\n")
            end = cursor.selectionEnd()
            cursor.setPosition(end)
            cursor.insertText(selected)
        else:
            block = cursor.block()
            text = block.text()
            end = QTextCursor(block)
            end.movePosition(QTextCursor.MoveOperation.EndOfBlock)
            end.insertText("\n" + text)
        cursor.endEditBlock()

    def move_line(self, direction: int) -> None:
        cursor = self.textCursor()
        block = cursor.block()
        target = block.previous() if direction < 0 else block.next()
        if not target.isValid():
            return
        col = cursor.positionInBlock()
        t1, t2 = block.text(), target.text()
        edit = QTextCursor(self.document())
        edit.beginEditBlock()
        b1 = QTextCursor(block)
        b1.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        b1.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
        b1.insertText(t2)
        b2 = QTextCursor(target)
        b2.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        b2.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
        b2.insertText(t1)
        edit.endEditBlock()
        new_cursor = QTextCursor(target)
        new_cursor.setPosition(target.position() + min(col, len(target.text())))
        self.setTextCursor(new_cursor)

    def delete_line(self) -> None:
        cursor = self.textCursor()
        block = cursor.block()
        edit = QTextCursor(self.document())
        edit.beginEditBlock()
        edit.setPosition(block.position())
        edit.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
        if block.next().isValid():
            edit.movePosition(QTextCursor.MoveOperation.NextCharacter, QTextCursor.MoveMode.KeepAnchor)
        elif block.previous().isValid():
            edit.setPosition(block.position() - 1)
            edit.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
        edit.removeSelectedText()
        edit.endEditBlock()

    def goto_line(self, line: int, column: int = 1) -> None:
        block = self.document().findBlockByNumber(max(0, int(line) - 1))
        if not block.isValid():
            block = self.document().lastBlock()
        cursor = QTextCursor(block)
        cursor.setPosition(block.position() + max(0, min(int(column) - 1, block.length() - 1)))
        self.setTextCursor(cursor)
        self.centerCursor()
        self.setFocus()

    # ------------------------------------------------------------ أحداث
    def _char_at(self, pos: int) -> str:
        doc = self.document()
        if pos < 0 or pos >= doc.characterCount() - 1:
            return ""
        return doc.characterAt(pos)

    def wheelEvent(self, event) -> None:  # noqa: N802
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta:
                self.zoomRequested.emit(1 if delta > 0 else -1)
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        key = event.key()
        mods = event.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        alt = bool(mods & Qt.KeyboardModifier.AltModifier)
        text = event.text()

        popup = self._completer.popup()
        if popup.isVisible() and key in (
            Qt.Key.Key_Enter, Qt.Key.Key_Return, Qt.Key.Key_Escape,
            Qt.Key.Key_Tab, Qt.Key.Key_Backtab,
        ):
            event.ignore()
            return

        if ctrl and key == Qt.Key.Key_Space:
            self._perform_completion(force=True)
            return

        # Tab / Shift+Tab
        if key == Qt.Key.Key_Tab and not ctrl and not alt:
            cursor = self.textCursor()
            if cursor.hasSelection():
                self._indent_selection(True)
            else:
                col = cursor.positionInBlock()
                spaces = self._tab_size - (col % self._tab_size)
                cursor.insertText(" " * spaces)
            return
        if key == Qt.Key.Key_Backtab or (key == Qt.Key.Key_Tab and shift):
            self._indent_selection(False)
            return

        # Enter مع محاذاة تلقائية
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (ctrl or alt or shift):
            self._auto_indent_newline()
            return

        # Backspace بين قوسين فارغين
        if key == Qt.Key.Key_Backspace and self._auto_close and not (ctrl or shift or alt):
            cursor = self.textCursor()
            if not cursor.hasSelection():
                pos = cursor.position()
                prev_ch, next_ch = self._char_at(pos - 1), self._char_at(pos)
                if (prev_ch, next_ch) in (
                    ("(", ")"), ("[", "]"), ("{", "}"), ('"', '"'), ("'", "'"),
                ):
                    cursor.beginEditBlock()
                    cursor.deletePreviousChar()
                    cursor.deleteChar()
                    cursor.endEditBlock()
                    return

        # Home الذكي
        if key == Qt.Key.Key_Home and not (ctrl or alt or shift):
            cursor = self.textCursor()
            block = cursor.block()
            t = block.text()
            first_non_ws = len(t) - len(t.lstrip(" \t"))
            if cursor.positionInBlock() == first_non_ws and first_non_ws != 0:
                cursor.setPosition(block.position())
            else:
                cursor.setPosition(block.position() + first_non_ws)
            self.setTextCursor(cursor)
            return

        # إغلاق تلقائي للأقواس والعلامات
        if text and self._auto_close and not (ctrl or alt) and len(text) == 1:
            cursor = self.textCursor()
            next_ch = self._char_at(cursor.position())
            if text in AUTO_CLOSE:
                close_ch = AUTO_CLOSE[text]
                if cursor.hasSelection() and text in ("(", "[", "{", '"', "'"):
                    selected = cursor.selectedText()
                    cursor.insertText(text + selected + close_ch)
                    return
                if text in ('"', "'"):
                    if next_ch == text:
                        cursor.movePosition(QTextCursor.MoveOperation.Right)
                        self.setTextCursor(cursor)
                        return
                    if not cursor.hasSelection():
                        prev_ch = self._char_at(cursor.position() - 1)
                        if prev_ch and is_ident_char(prev_ch) and next_ch and is_ident_char(next_ch):
                            pass
                        else:
                            cursor.insertText(text + close_ch)
                            cursor.movePosition(QTextCursor.MoveOperation.Left)
                            self.setTextCursor(cursor)
                            return
                elif not cursor.hasSelection():
                    cursor.insertText(text + close_ch)
                    cursor.movePosition(QTextCursor.MoveOperation.Left)
                    self.setTextCursor(cursor)
                    return
            elif text in CLOSERS and next_ch == text and not cursor.hasSelection():
                cursor.movePosition(QTextCursor.MoveOperation.Right)
                self.setTextCursor(cursor)
                return

        super().keyPressEvent(event)

        if text and (is_ident_char(text) or key == Qt.Key.Key_Backspace):
            self._perform_completion(force=False)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)

        def add(text: str, slot, shortcut: str = ""):
            action = menu.addAction(text)
            action.triggered.connect(lambda _checked=False, s=slot: s())
            if shortcut:
                action.setShortcut(QKeySequence(shortcut))
                action.setShortcutVisibleInContextMenu(True)
            return action

        add("تراجع", self.undo, "Ctrl+Z")
        add("إعادة", self.redo, "Ctrl+Y")
        menu.addSeparator()
        add("قص", self.cut, "Ctrl+X")
        add("نسخ", self.copy, "Ctrl+C")
        add("لصق", self.paste, "Ctrl+V")
        add("تحديد الكل", self.selectAll, "Ctrl+A")
        menu.addSeparator()
        add("تعليق / إلغاء التعليق", self.toggle_comment, "Ctrl+/")
        add("تكرار السطر", self.duplicate_line, "Ctrl+D")
        add("حذف السطر", self.delete_line, "Ctrl+Shift+K")
        menu.addSeparator()
        add("بحث واستبدال", lambda: self.searchRequested.emit(), "Ctrl+F")
        add("تشغيل الملف", lambda: self.runRequested.emit(), "F5")
        menu.exec(event.globalPos())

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
                    self.fileDropped.emit(url.toLocalFile())
                    event.acceptProposedAction()
                    return
        super().dropEvent(event)
