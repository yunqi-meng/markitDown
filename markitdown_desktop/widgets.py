"""通用控件：渐变标题栏、Tab 切换器、拖拽区、Toast 提示。"""

from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QLinearGradient,
    QPainter,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import theme


def repolish(widget: QWidget) -> None:
    """属性变化后让样式表重新生效。"""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


# ============================================================
#  渐变标题栏
# ============================================================
class GradientHeader(QWidget):
    """自绘渐变标题栏，颜色跟随当前主题。"""

    def __init__(self, title: str = "MarkItDown", subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setFixedHeight(68)
        self._title = title
        self._subtitle = subtitle

    def set_subtitle(self, text: str) -> None:
        self._subtitle = text
        self.update()

    def paintEvent(self, event):  # noqa: N802 - Qt 接口
        p = theme.current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()

        grad = QLinearGradient(0, 0, rect.width(), 0)
        grad.setColorAt(0.0, QColor(p.grad_top))
        grad.setColorAt(1.0, QColor(p.grad_bot))
        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.NoPen)
        painter.drawRect(rect)

        painter.setBrush(QColor(255, 255, 255, 30))
        painter.drawEllipse(QPoint(rect.width() - 120, 20), 60, 60)
        painter.setBrush(QColor(255, 255, 255, 20))
        painter.drawEllipse(QPoint(rect.width() - 40, 50), 40, 40)

        painter.setPen(QColor(255, 255, 255))
        painter.setFont(QFont("Microsoft YaHei", 15, QFont.Weight.Bold))
        painter.drawText(
            QRect(24, 10, 500, 32), Qt.AlignLeft | Qt.AlignVCenter, self._title
        )

        painter.setPen(QColor(255, 255, 255, 210))
        painter.setFont(QFont("Microsoft YaHei", 8))
        painter.drawText(
            QRect(24, 40, 600, 22), Qt.AlignLeft | Qt.AlignVCenter, self._subtitle
        )


# ============================================================
#  Tab 切换器
# ============================================================
class TabSwitcher(QWidget):
    tabChanged = Signal(int)

    def __init__(self, tabs: List[str], parent=None):
        super().__init__(parent)
        self._current = 0
        self._buttons: List[QPushButton] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        for i, name in enumerate(tabs):
            btn = QPushButton(name)
            btn.setProperty("variant", "tab")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, idx=i: self.set_active(idx))
            self._buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()
        self.set_active(0, emit=False)

    def current(self) -> int:
        return self._current

    def set_active(self, idx: int, emit: bool = True) -> None:
        if not 0 <= idx < len(self._buttons):
            return
        changed = idx != self._current
        self._current = idx
        for i, btn in enumerate(self._buttons):
            btn.setProperty("active", "true" if i == idx else "false")
            repolish(btn)
        if changed and emit:
            self.tabChanged.emit(idx)


# ============================================================
#  拖拽区
# ============================================================
class DragDropArea(QFrame):
    """支持一次拖入多个文件的拖拽区。"""

    filesDropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("dropArea")
        self.setProperty("state", "normal")
        self.setAcceptDrops(True)
        self.setMinimumHeight(150)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(6)

        self.icon_label = QLabel("📁")
        self.icon_label.setFont(QFont("Segoe UI Emoji", 30))
        self.icon_label.setAlignment(Qt.AlignCenter)

        self.title_label = QLabel("拖拽文件到此处")
        self.title_label.setProperty("role", "title")
        self.title_label.setAlignment(Qt.AlignCenter)

        self.hint_label = QLabel("或点击下方按钮选择文件 · 支持 PDF / Word / PPT / Excel / 图片 / 压缩包等")
        self.hint_label.setProperty("role", "hint")
        self.hint_label.setAlignment(Qt.AlignCenter)
        self.hint_label.setWordWrap(True)

        layout.addStretch()
        layout.addWidget(self.icon_label)
        layout.addWidget(self.title_label)
        layout.addWidget(self.hint_label)
        layout.addStretch()

    # ---- 状态 ----
    def _set_state(self, state: str) -> None:
        self.setProperty("state", state)
        repolish(self)

    def set_loaded(self, title: str, hint: str) -> None:
        self.icon_label.setText("📄")
        self.title_label.setText(title)
        self.hint_label.setText(hint)
        self._set_state("loaded")

    def reset(self) -> None:
        self.icon_label.setText("📁")
        self.title_label.setText("拖拽文件到此处")
        self.hint_label.setText(
            "或点击下方按钮选择文件 · 支持 PDF / Word / PPT / Excel / 图片 / 压缩包等"
        )
        self._set_state("normal")

    # ---- 拖拽事件 ----
    def dragEnterEvent(self, event: QDragEnterEvent):  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._set_state("active")
            self.icon_label.setText("📂")

    def dragLeaveEvent(self, event):  # noqa: N802
        self._set_state("normal")
        self.icon_label.setText("📁")

    def dropEvent(self, event: QDropEvent):  # noqa: N802
        paths = [
            url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()
        ]
        self._set_state("normal")
        self.icon_label.setText("📁")
        if paths:
            self.filesDropped.emit(paths)
            event.acceptProposedAction()


# ============================================================
#  Toast 提示
# ============================================================
def show_toast(parent: QWidget, message: str, duration: int = 1800) -> None:
    """在窗口底部居中显示一条自动淡出的提示。"""
    if parent is None:
        return
    p = theme.current()
    toast = QLabel(message, parent)
    toast.setAlignment(Qt.AlignCenter)
    toast.setStyleSheet(
        f"""
        QLabel {{
            background-color: {p.text};
            color: {p.card};
            padding: 10px 24px;
            border-radius: 20px;
            font-weight: 600;
        }}
        """
    )
    toast.adjustSize()
    toast.move((parent.width() - toast.width()) // 2, parent.height() - 110)
    toast.show()
    toast.raise_()

    effect = QGraphicsOpacityEffect(toast)
    toast.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", toast)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setKeyValueAt(0.15, 1.0)
    anim.setKeyValueAt(0.75, 1.0)
    anim.setEndValue(0.0)
    anim.finished.connect(toast.deleteLater)
    anim.start()
    # 防止动画对象被回收
    toast._anim = anim  # noqa: SLF001 - 保持引用


def make_button(text: str, variant: str = "ghost", tooltip: Optional[str] = None):
    """创建统一风格的按钮。"""
    btn = QPushButton(text)
    btn.setProperty("variant", variant)
    btn.setCursor(Qt.PointingHandCursor)
    if tooltip:
        btn.setToolTip(tooltip)
    return btn


def make_card(parent=None) -> QFrame:
    """创建卡片容器。"""
    frame = QFrame(parent)
    frame.setProperty("role", "card")
    return frame
