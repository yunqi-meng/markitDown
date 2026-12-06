"""MarkItDown Desktop 入口。

用法：
    python app.py
打包后的 EXE 同样从本文件启动（见 build.py）。
"""

from __future__ import annotations

import sys

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox, QSplashScreen

from markitdown_desktop import __version__, theme
from markitdown_desktop.config import Config
from markitdown_desktop.logging_setup import get_logger, install_excepthook, setup_logging
from markitdown_desktop.main_window import MarkItDownApp


def _splash_pixmap() -> QPixmap:
    """启动画面：渐变底 + 标题。"""
    p = theme.current()
    pix = QPixmap(380, 180)
    pix.fill(Qt.transparent)

    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)

    grad = QLinearGradient(0, 0, 380, 180)
    grad.setColorAt(0.0, QColor(p.grad_top))
    grad.setColorAt(1.0, QColor(p.grad_bot))
    painter.setBrush(grad)
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(0, 0, 380, 180, 16, 16)

    painter.setPen(QColor(255, 255, 255))
    painter.setFont(QFont("Microsoft YaHei", 18, QFont.Weight.Bold))
    painter.drawText(QRect(0, 34, 380, 40), Qt.AlignCenter, "MarkItDown")

    painter.setPen(QColor(255, 255, 255, 210))
    painter.setFont(QFont("Microsoft YaHei", 9))
    painter.drawText(QRect(0, 78, 380, 24), Qt.AlignCenter, "文档一键转 Markdown")
    painter.drawText(QRect(0, 104, 380, 24), Qt.AlignCenter, "正在加载…")
    painter.end()
    return pix


def main() -> int:
    log_path = setup_logging()
    log = get_logger("app")
    log.info("MarkItDown Desktop v%s 启动，日志: %s", __version__, log_path)

    install_excepthook(notify=lambda msg: QMessageBox.critical(None, "程序异常", msg))

    # 高分屏缩放更平滑（必须在创建 QApplication 之前设置）
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("MarkItDown Desktop")
    app.setApplicationVersion(__version__)

    config = Config.load()
    palette = theme.set_current(config.theme)
    app.setStyleSheet(theme.app_stylesheet(palette))

    splash = QSplashScreen(_splash_pixmap())
    splash.show()
    app.processEvents()

    window = MarkItDownApp(config)
    QTimer.singleShot(350, lambda: (splash.finish(window), window.show()))

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
