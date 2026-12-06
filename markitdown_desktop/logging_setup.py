"""日志与全局异常钩子。

日志文件统一写到用户数据目录（%APPDATA%\\MarkItDownDesktop\\logs），
打包成 EXE 后也不会因为安装目录无写权限而丢失日志。
"""

from __future__ import annotations

import logging
import os
import sys
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable, Optional

LOGGER_ROOT = "markitdown_desktop"
_LOG_FILE: Optional[Path] = None


def app_data_dir() -> Path:
    """返回应用数据目录，不存在则创建。"""
    base = os.environ.get("APPDATA") or str(Path.home())
    path = Path(base) / "MarkItDownDesktop"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        path = Path.cwd()
    return path


def log_dir() -> Path:
    path = app_data_dir() / "logs"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        path = app_data_dir()
    return path


def setup_logging(level: int = logging.INFO) -> Path:
    """初始化根日志器（文件轮转 + 控制台），返回日志文件路径。"""
    global _LOG_FILE

    root = logging.getLogger(LOGGER_ROOT)
    if root.handlers:  # 避免重复初始化
        return _LOG_FILE or log_dir() / "app.log"

    root.setLevel(level)
    root.propagate = False

    _LOG_FILE = log_dir() / "app.log"
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"
    )

    try:
        file_handler = RotatingFileHandler(
            _LOG_FILE, maxBytes=1024 * 1024, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)
    except OSError:  # 极端情况下目录不可写
        _LOG_FILE = None

    # 控制台仅在有终端时启用（--noconsole 打包后 stdout 可能为 None）
    if sys.stdout is not None:
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(fmt)
        root.addHandler(stream_handler)

    return _LOG_FILE or log_dir() / "app.log"


def get_logger(name: str) -> logging.Logger:
    """获取子日志器，name 传模块名即可。"""
    if name.startswith(LOGGER_ROOT):
        return logging.getLogger(name)
    return logging.getLogger(f"{LOGGER_ROOT}.{name}")


def install_excepthook(notify: Optional[Callable[[str], None]] = None) -> None:
    """安装全局异常钩子：未捕获异常写入日志，并可选地弹窗提示。

    notify 接收一段可读文本（GUI 侧传 QMessageBox 弹窗）。
    """

    def _hook(exc_type, exc_value, exc_tb):
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        get_logger("excepthook").error("未捕获异常:\n%s", text)
        if notify is not None:
            try:
                notify(f"发生未捕获的异常：\n\n{exc_value}\n\n详细信息已写入日志文件。")
            except Exception:  # 弹窗本身失败时不要再抛
                pass

    sys.excepthook = _hook
