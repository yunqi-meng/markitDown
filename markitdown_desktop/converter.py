"""markitdown 转换引擎封装。

职责：
    * 统一构造 MarkItDown 实例（复用实例，避免每次转换都重新加载 magika 模型）
    * 把 markitdown 的异常翻译成可读的中文提示
    * 维护支持格式清单，供文件对话框与拖拽校验使用
"""

from __future__ import annotations

import os
import tempfile
import threading
import time
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional
from urllib.parse import urlparse

from .logging_setup import get_logger

log = get_logger(__name__)


# ============================================================
#  支持格式
# ============================================================
# 分类 -> (显示名, 扩展名列表)
FORMAT_GROUPS: Dict[str, tuple] = {
    "PDF 文档": [".pdf"],
    "Word 文档": [".docx"],
    "PowerPoint 演示": [".pptx"],
    "Excel 表格": [".xlsx", ".xls"],
    "网页": [".html", ".htm"],
    "电子书": [".epub"],
    "笔记本": [".ipynb"],
    "订阅源": [".rss", ".atom"],
    "数据": [".csv", ".json", ".xml"],
    "文本": [".txt", ".md", ".markdown"],
    "邮件": [".msg"],
    "图片": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff"],
    "压缩包": [".zip"],
}

SUPPORTED_EXTENSIONS: List[str] = [
    ext for exts in FORMAT_GROUPS.values() for ext in exts
]

# 文本直转模式：界面显示名 -> 临时文件后缀
TEXT_FORMAT_MAP: Dict[str, str] = {
    "HTML": ".html",
    "纯文本": ".txt",
    "CSV": ".csv",
    "JSON": ".json",
    "XML": ".xml",
    "Markdown": ".md",
}


def file_dialog_filter() -> str:
    """生成 QFileDialog 用的过滤器字符串。"""
    all_supported = " ".join(f"*{ext}" for ext in SUPPORTED_EXTENSIONS)
    parts = [f"所有支持的文件 ({all_supported})"]
    for name, exts in FORMAT_GROUPS.items():
        parts.append(f"{name} ({' '.join(f'*{e}' for e in exts)})")
    parts.append("所有文件 (*.*)")
    return ";;".join(parts)


def is_supported(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in SUPPORTED_EXTENSIONS


def split_supported(paths: Iterable[str]) -> tuple:
    """把路径分成（支持, 不支持）两组。"""
    ok, bad = [], []
    for p in paths:
        (ok if is_supported(p) else bad).append(p)
    return ok, bad


# ============================================================
#  版本与错误映射
# ============================================================
def markitdown_version() -> str:
    try:
        from markitdown import __version__

        return __version__
    except Exception:  # noqa: BLE001 - 版本读取失败不应影响主流程
        return "未知"


@dataclass(frozen=True)
class ErrorInfo:
    """面向用户的中文错误信息。"""

    title: str
    message: str
    hint: str = ""

    def full_text(self) -> str:
        parts = [self.message]
        if self.hint:
            parts.append(self.hint)
        return "\n\n".join(parts)


def describe_error(exc: BaseException) -> ErrorInfo:
    """把 markitdown / 系统异常翻译成中文提示。"""
    try:
        from markitdown import (
            ArchiveLimitExceeded,
            FileConversionException,
            MissingDependencyException,
            ResourceLimitExceeded,
            UnsupportedFormatException,
        )
    except Exception:  # noqa: BLE001 - 旧版本无这些异常类型
        return ErrorInfo("转换失败", str(exc) or exc.__class__.__name__)

    # 注意：ArchiveLimitExceeded 继承自 ResourceLimitExceeded，必须先判子类
    if isinstance(exc, ArchiveLimitExceeded):
        return ErrorInfo(
            "压缩包超出解压上限",
            str(exc) or "ZIP 内容超出 markitdown 允许的解压规模。",
            "可在「设置」中调大压缩包总大小与条目数上限。",
        )
    if isinstance(exc, ResourceLimitExceeded):
        return ErrorInfo(
            "文档超出资源上限",
            str(exc) or "PDF 超出 markitdown 允许的体积或字符数。",
            "可在「设置」中调大 PDF 输入体积与总字符数上限。",
        )
    if isinstance(exc, MissingDependencyException):
        return ErrorInfo(
            "缺少依赖",
            str(exc) or "转换该格式所需的依赖未安装。",
            "请重新执行：pip install -r requirements.txt",
        )
    if isinstance(exc, UnsupportedFormatException):
        return ErrorInfo(
            "不支持的格式",
            str(exc) or "markitdown 无法识别该文件格式。",
            "可尝试先用其他工具转成 PDF / DOCX / HTML 再转换。",
        )
    if isinstance(exc, FileConversionException):
        return ErrorInfo(
            "转换失败",
            str(exc) or "所有候选转换器都失败了。",
            "文件可能已损坏或受密码保护。",
        )
    if isinstance(exc, FileNotFoundError):
        return ErrorInfo("文件不存在", str(exc))
    if isinstance(exc, PermissionError):
        return ErrorInfo("没有访问权限", str(exc), "请关闭占用该文件的程序后重试。")
    return ErrorInfo("转换失败", str(exc) or exc.__class__.__name__)


class ConversionError(Exception):
    """携带中文错误信息的转换异常。"""

    def __init__(self, info: ErrorInfo):
        super().__init__(info.message)
        self.info = info


# ============================================================
#  转换选项
# ============================================================
@dataclass
class ConvertOptions:
    """构造 MarkItDown 实例所需的选项（与上游 v0.1.10 的限制参数对应）。"""

    enable_plugins: bool = False
    pdf_max_input_mb: int = 128
    pdf_max_total_chars: int = 2_000_000
    archive_max_total_mb: int = 128
    archive_max_entries: int = 10_000

    def __post_init__(self) -> None:
        for name in (
            "pdf_max_input_mb",
            "pdf_max_total_chars",
            "archive_max_total_mb",
            "archive_max_entries",
        ):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                raise ValueError(f"{name} 必须是正整数")

    def build_markitdown(self):
        """按选项构造 MarkItDown 实例；旧版本缺少限制参数时自动降级。"""
        from markitdown import MarkItDown

        kwargs = {"enable_plugins": self.enable_plugins}
        try:
            from markitdown import ArchiveLimits, PdfLimits

            kwargs["pdf_limits"] = PdfLimits(
                max_input_bytes=self.pdf_max_input_mb * 1024 * 1024,
                max_total_chars=self.pdf_max_total_chars,
            )
            kwargs["archive_limits"] = ArchiveLimits(
                max_total_bytes=self.archive_max_total_mb * 1024 * 1024,
                max_entries=self.archive_max_entries,
            )
        except ImportError:
            log.info("当前 markitdown 版本不支持资源上限参数，已忽略")

        return MarkItDown(**kwargs)


# ============================================================
#  转换器
# ============================================================
@dataclass
class ConversionResult:
    markdown: str
    title: Optional[str] = None
    seconds: float = 0.0

    @property
    def chars(self) -> int:
        return len(self.markdown)

    @property
    def lines(self) -> int:
        return self.markdown.count("\n") + 1 if self.markdown else 0


class Converter:
    """线程安全的转换器：内部复用同一个 MarkItDown 实例并串行化转换。"""

    def __init__(self, options: Optional[ConvertOptions] = None):
        self.options = options or ConvertOptions()
        self._md = None
        self._engine_lock = threading.Lock()
        self._convert_lock = threading.Lock()

    # ---- 引擎 ----
    def _engine(self):
        if self._md is None:
            with self._engine_lock:
                if self._md is None:
                    log.info("初始化 markitdown 引擎 (v%s)", markitdown_version())
                    self._md = self.options.build_markitdown()
        return self._md

    def reset(self, options: Optional[ConvertOptions] = None) -> None:
        """选项变化后丢弃旧实例，下次转换时重建。"""
        with self._engine_lock:
            if options is not None:
                self.options = options
            self._md = None

    # ---- 三种入口 ----
    def convert_file(self, path: str) -> ConversionResult:
        if not os.path.isfile(path):
            raise ConversionError(ErrorInfo("文件不存在", f"找不到文件：\n{path}"))
        return self._convert(path)

    def convert_url(self, url: str) -> ConversionResult:
        url = url.strip()
        scheme = urlparse(url).scheme.lower()
        if scheme not in ("http", "https"):
            raise ConversionError(
                ErrorInfo("网址无效", f"仅支持 http / https 链接：\n{url}")
            )
        return self._convert(url)

    def convert_text(self, text: str, ext: str = ".txt") -> ConversionResult:
        """把粘贴的文本写成临时文件再转换（markitdown 依赖扩展名判断类型）。"""
        if not text.strip():
            raise ConversionError(ErrorInfo("内容为空", "请先输入或粘贴要转换的文本。"))
        if not ext.startswith("."):
            ext = "." + ext

        fd, tmp_path = tempfile.mkstemp(suffix=ext, prefix="markitdown_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
            return self._convert(tmp_path)
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                log.warning("临时文件删除失败: %s", tmp_path)

    # ---- 内部 ----
    def _convert(self, source: str) -> ConversionResult:
        start = time.perf_counter()
        try:
            with self._convert_lock:
                result = self._engine().convert(source)
        except ConversionError:
            raise
        except Exception as exc:  # noqa: BLE001 - 统一翻译成中文错误
            log.exception("转换失败: %s", source)
            raise ConversionError(describe_error(exc)) from exc

        markdown = getattr(result, "markdown", None)
        if markdown is None:  # 兼容更早的版本
            markdown = getattr(result, "text_content", "") or ""
        return ConversionResult(
            markdown=markdown,
            title=getattr(result, "title", None),
            seconds=time.perf_counter() - start,
        )
