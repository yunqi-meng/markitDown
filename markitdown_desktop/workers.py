"""后台转换线程：支持单任务与批量任务，可随时取消。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from PySide6.QtCore import QObject, Signal, Slot

from .converter import (
    ConversionError,
    ConversionResult,
    Converter,
    ConvertOptions,
    ErrorInfo,
)
from .logging_setup import get_logger

log = get_logger(__name__)


@dataclass
class Job:
    """一个待转换任务。

    kind: file / text / url
    source: 文件路径 / 原始文本 / 链接
    ext: 仅 text 模式使用，决定临时文件后缀
    """

    kind: str
    source: str
    ext: str = ".txt"
    label: str = ""

    def display(self) -> str:
        if self.label:
            return self.label
        if self.kind == "text":
            return "文本直转"
        return self.source


class ConversionWorker(QObject):
    """在独立线程里顺序执行一批转换任务。

    信号：
        itemStarted(index, label)
        itemFinished(index, ok, payload, seconds)
            payload 为 ConversionResult（成功）或 ErrorInfo（失败）
        message(text)                进度文本
        allFinished(ok, failed, cancelled)
    """

    itemStarted = Signal(int, str)
    itemFinished = Signal(int, bool, object, float)
    message = Signal(str)
    allFinished = Signal(int, int, bool)

    def __init__(self, jobs: List[Job], options: ConvertOptions):
        super().__init__()
        self._jobs = list(jobs)
        self._options = options
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    @Slot()
    def run(self) -> None:
        converter = Converter(self._options)
        ok = failed = 0
        cancelled = False
        total = len(self._jobs)

        for index, job in enumerate(self._jobs):
            if self._cancel:
                cancelled = True
                log.info("用户取消转换，已完成 %d/%d", index, total)
                break

            label = job.display()
            self.itemStarted.emit(index, label)
            self.message.emit(f"正在转换 ({index + 1}/{total})：{label}")

            try:
                if job.kind == "file":
                    result = converter.convert_file(job.source)
                elif job.kind == "url":
                    result = converter.convert_url(job.source)
                elif job.kind == "text":
                    result = converter.convert_text(job.source, job.ext)
                else:
                    raise ConversionError(ErrorInfo("未知任务类型", job.kind))

                ok += 1
                self.itemFinished.emit(index, True, result, result.seconds)
            except ConversionError as exc:
                failed += 1
                self.itemFinished.emit(index, False, exc.info, 0.0)
            except Exception as exc:  # noqa: BLE001 - 兜底，避免线程静默退出
                failed += 1
                log.exception("任务执行异常: %s", label)
                self.itemFinished.emit(index, False, ErrorInfo("转换失败", str(exc)), 0.0)

        self.allFinished.emit(ok, failed, cancelled)
