"""Markdown 语法高亮（用于结果预览区）。"""

from __future__ import annotations

import re
from typing import List, Tuple

from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextDocument

from . import theme


def _format(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    fmt = QTextCharFormat()
    fmt.setForeground(QColor(color))
    if bold:
        fmt.setFontWeight(QFont.Weight.Bold)
    if italic:
        fmt.setFontItalic(True)
    return fmt


class MarkdownHighlighter(QSyntaxHighlighter):
    """轻量 Markdown 高亮器：标题、强调、行内/围栏代码、链接、引用、列表。"""

    def __init__(self, document: QTextDocument):
        super().__init__(document)
        self._rules: List[Tuple[re.Pattern, QTextCharFormat]] = []
        self.rebuild()

    # ---- 规则 ----
    def rebuild(self) -> None:
        """调色板变化后重建规则。"""
        p = theme.current()
        self._rules = [
            (re.compile(r"^#{1,6}\s.*$"), _format(p.md_heading, bold=True)),
            (re.compile(r"^\s*>\s.*$"), _format(p.md_quote, italic=True)),
            (re.compile(r"^\s*(?:[-*+]|\d+\.)\s"), _format(p.md_list, bold=True)),
            (re.compile(r"^\s*(?:---+|\*\*\*+|___+)\s*$"), _format(p.text_mute)),
            (re.compile(r"\*\*[^*\n]+\*\*"), _format(p.md_bold, bold=True)),
            (re.compile(r"__[^_\n]+__"), _format(p.md_bold, bold=True)),
            (re.compile(r"(?<!\*)\*[^*\n]+\*(?!\*)"), _format(p.text, italic=True)),
            (re.compile(r"`[^`\n]+`"), _format(p.md_code)),
            (
                re.compile(r"\[[^\]\n]*\]\([^)\n]*\)"),
                _format(p.md_link, italic=True),
            ),
            (re.compile(r"https?://\S+"), _format(p.md_link)),
        ]
        self._fence = _format(p.md_code)
        self._fence_bg = QColor(p.input_bg)
        self.rehighlight()

    # ---- 高亮 ----
    def highlightBlock(self, text: str) -> None:  # noqa: N802 - Qt 接口
        # 围栏代码块：``` 之间的内容整体按代码色显示
        if text.lstrip().startswith("```"):
            self.setFormat(0, len(text), self._fence)
            self.setCurrentBlockState(1 if self.previousBlockState() != 1 else 0)
            return

        if self.previousBlockState() == 1:
            self.setFormat(0, len(text), self._fence)
            self.setCurrentBlockState(1)
            return

        self.setCurrentBlockState(0)
        for pattern, fmt in self._rules:
            for match in pattern.finditer(text):
                start, end = match.span()
                self.setFormat(start, end - start, fmt)
