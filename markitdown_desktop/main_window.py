"""主窗口：文件批量转换 / 文本直转 / 网页转换 + 结果预览。"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, QThread, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QSpinBox,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import __version__ as APP_VERSION
from . import theme
from .config import Config
from .converter import (
    TEXT_FORMAT_MAP,
    ConversionResult,
    ConvertOptions,
    ErrorInfo,
    file_dialog_filter,
    markitdown_version,
    split_supported,
)
from .highlighter import MarkdownHighlighter
from .logging_setup import get_logger
from .widgets import (
    DragDropArea,
    GradientHeader,
    TabSwitcher,
    make_button,
    repolish,
    show_toast,
)
from .workers import ConversionWorker, Job

log = get_logger(__name__)

MODE_FILE, MODE_TEXT, MODE_URL = 0, 1, 2
MODE_NAMES = {MODE_FILE: "文件转换", MODE_TEXT: "文本直转", MODE_URL: "网页转换"}


class MarkItDownApp(QMainWindow):
    def __init__(self, config: Optional[Config] = None):
        super().__init__()
        self.config = config or Config.load()
        self._jobs: List[Job] = []
        self._results: Dict[int, Tuple[bool, object, float]] = {}
        self._busy = False
        self._worker: Optional[ConversionWorker] = None
        self._thread: Optional[QThread] = None
        self._mode = MODE_FILE

        self._init_window()
        self._build_ui()
        self._build_menu()
        self._apply_theme(self.config.theme, save=False)
        self._refresh_queue_state()
        self._fade_in()

    # ============================================================
    #  窗口与菜单
    # ============================================================
    def _init_window(self) -> None:
        self.setWindowTitle("MarkItDown — 文档转 Markdown")
        self.resize(self.config.window_width, self.config.window_height)
        self.setMinimumSize(820, 620)

    def _fade_in(self) -> None:
        from PySide6.QtCore import QEasingCurve, QPropertyAnimation
        from PySide6.QtWidgets import QGraphicsOpacityEffect

        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(260)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        self._fade_anim = anim  # 保持引用

    def _build_menu(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件(&F)")
        self._add_action(file_menu, "选择文件…", "Ctrl+O", self._select_files)
        self._add_action(file_menu, "选择文件夹…", "Ctrl+Shift+O", self._select_folder)
        file_menu.addSeparator()
        self._add_action(file_menu, "保存当前结果", "Ctrl+S", self._save_current)
        self._add_action(file_menu, "保存全部结果", "Ctrl+Shift+S", self._save_all)
        file_menu.addSeparator()
        self._add_action(file_menu, "退出", "Ctrl+Q", self.close)

        edit_menu = menubar.addMenu("编辑(&E)")
        self._add_action(edit_menu, "开始转换", "Ctrl+Return", self._start_convert)
        self._add_action(edit_menu, "取消转换", "Esc", self._cancel_convert)
        edit_menu.addSeparator()
        self._add_action(edit_menu, "复制结果", "Ctrl+Shift+C", self._copy_result)
        self._add_action(edit_menu, "清空结果", "Ctrl+L", self._clear_result)

        view_menu = menubar.addMenu("视图(&V)")
        self._add_action(view_menu, "切换深色 / 浅色", "Ctrl+T", self._toggle_theme)
        self._add_action(view_menu, "历史记录", "Ctrl+H", self._open_history)

        help_menu = menubar.addMenu("帮助(&H)")
        self._add_action(help_menu, "转换设置", "Ctrl+,", self._open_settings)
        self._add_action(help_menu, "关于", "F1", self._about)

    def _add_action(self, menu, text: str, shortcut: str, slot) -> QAction:
        action = QAction(text, self)
        action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(slot)
        menu.addAction(action)
        self.addAction(action)
        return action

    # ============================================================
    #  界面搭建
    # ============================================================
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.header = GradientHeader(
            "MarkItDown",
            f"智能文档转换 · markitdown v{markitdown_version()} · 本程序 v{APP_VERSION}",
        )
        root.addWidget(self.header)

        content = QWidget()
        root.addWidget(content, 1)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 14, 24, 20)
        layout.setSpacing(12)

        # ---- 顶部：Tab + 工具按钮 ----
        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        self.tab_switcher = TabSwitcher([MODE_NAMES[i] for i in (MODE_FILE, MODE_TEXT, MODE_URL)])
        self.tab_switcher.tabChanged.connect(self._on_tab_changed)
        top_row.addWidget(self.tab_switcher)

        self.btn_theme = make_button("🌗 主题", "ghost", "切换深色 / 浅色 (Ctrl+T)")
        self.btn_theme.clicked.connect(self._toggle_theme)
        self.btn_settings = make_button("⚙ 设置", "ghost", "转换设置 (Ctrl+,)")
        self.btn_settings.clicked.connect(self._open_settings)
        self.btn_history = make_button("🕘 历史", "ghost", "历史记录 (Ctrl+H)")
        self.btn_history.clicked.connect(self._open_history)
        for btn in (self.btn_theme, self.btn_settings, self.btn_history):
            top_row.addWidget(btn)
        layout.addLayout(top_row)

        # ---- 三大功能页 ----
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_file_page())
        self.stack.addWidget(self._build_text_page())
        self.stack.addWidget(self._build_url_page())
        layout.addWidget(self.stack, 3)

        # ---- 状态与进度 ----
        status_row = QHBoxLayout()
        self.status_dot = QLabel("●")
        self.status_dot.setFixedWidth(16)
        self.status_label = QLabel("准备就绪")
        self.status_label.setProperty("role", "hint")
        self.progress_label = QLabel("")
        self.progress_label.setProperty("role", "mute")
        status_row.addWidget(self.status_dot)
        status_row.addWidget(self.status_label)
        status_row.addStretch()
        status_row.addWidget(self.progress_label)
        layout.addLayout(status_row)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        # ---- 预览 ----
        preview_header = QHBoxLayout()
        preview_title = QLabel("Markdown 预览")
        preview_title.setProperty("role", "section")
        self.stats_label = QLabel("0 字符")
        self.stats_label.setProperty("role", "mute")
        preview_header.addWidget(preview_title)
        preview_header.addStretch()
        preview_header.addWidget(self.stats_label)
        layout.addLayout(preview_header)

        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setFont(_mono_font())
        self.preview.setPlaceholderText("转换结果将显示在这里…")
        self._highlighter = MarkdownHighlighter(self.preview.document())
        layout.addWidget(self.preview, 4)

        # ---- 底部按钮 ----
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(8)
        self.btn_copy = make_button("复制结果", "ghost", "Ctrl+Shift+C")
        self.btn_copy.clicked.connect(self._copy_result)
        self.btn_save = make_button("保存文件", "success", "Ctrl+S")
        self.btn_save.clicked.connect(self._save_current)
        self.btn_save_all = make_button("保存全部", "ghost", "Ctrl+Shift+S")
        self.btn_save_all.clicked.connect(self._save_all)
        self.btn_clear_result = make_button("清空结果", "ghost", "Ctrl+L")
        self.btn_clear_result.clicked.connect(self._clear_result)
        bottom_row.addStretch()
        for btn in (self.btn_copy, self.btn_save, self.btn_save_all, self.btn_clear_result):
            bottom_row.addWidget(btn)
        layout.addLayout(bottom_row)

    # ---- 文件页 ----
    def _build_file_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.drop_area = DragDropArea()
        self.drop_area.filesDropped.connect(self._add_paths)
        layout.addWidget(self.drop_area)

        self.queue = QListWidget()
        self.queue.setAlternatingRowColors(False)
        self.queue.currentRowChanged.connect(self._on_queue_selected)
        layout.addWidget(self.queue, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_select = make_button("选择文件", "ghost", "Ctrl+O")
        self.btn_select.clicked.connect(self._select_files)
        self.btn_folder = make_button("选择文件夹", "ghost", "Ctrl+Shift+O")
        self.btn_folder.clicked.connect(self._select_folder)
        self.btn_remove = make_button("移除所选", "ghost")
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear_queue = make_button("清空列表", "ghost")
        self.btn_clear_queue.clicked.connect(self._clear_queue)
        self.btn_convert_file = make_button("一键转换", "primary", "Ctrl+Enter")
        self.btn_convert_file.clicked.connect(self._start_convert)
        self.btn_cancel = make_button("取消", "danger", "Esc")
        self.btn_cancel.clicked.connect(self._cancel_convert)

        for btn in (self.btn_select, self.btn_folder, self.btn_remove, self.btn_clear_queue):
            row.addWidget(btn)
        row.addStretch()
        row.addWidget(self.btn_cancel)
        row.addWidget(self.btn_convert_file)
        layout.addLayout(row)
        return page

    # ---- 文本页 ----
    def _build_text_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        fmt_row = QHBoxLayout()
        fmt_row.setSpacing(8)
        fmt_label = QLabel("输入格式")
        fmt_label.setProperty("role", "section")
        self.combo_format = QComboBox()
        self.combo_format.addItems(list(TEXT_FORMAT_MAP.keys()))
        self.btn_paste = make_button("从剪贴板粘贴", "ghost")
        self.btn_paste.clicked.connect(self._paste_clipboard)
        fmt_row.addWidget(fmt_label)
        fmt_row.addWidget(self.combo_format)
        fmt_row.addStretch()
        fmt_row.addWidget(self.btn_paste)
        layout.addLayout(fmt_row)

        self.text_input = QTextEdit()
        self.text_input.setFont(_mono_font())
        self.text_input.setPlaceholderText(
            "在此粘贴或输入原始文本…\n\n"
            "• 粘贴 HTML 网页代码 → 选择「HTML」\n"
            "• 粘贴 CSV 数据 → 选择「CSV」\n"
            "• 粘贴 JSON / XML → 选择对应格式"
        )
        self.text_input.textChanged.connect(self._on_text_changed)
        layout.addWidget(self.text_input, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.input_count = QLabel("0 字符")
        self.input_count.setProperty("role", "mute")
        self.btn_clear_text = make_button("清空输入", "ghost")
        self.btn_clear_text.clicked.connect(lambda: self.text_input.clear())
        self.btn_convert_text = make_button("一键转换", "primary", "Ctrl+Enter")
        self.btn_convert_text.clicked.connect(self._start_convert)
        row.addWidget(self.input_count)
        row.addStretch()
        row.addWidget(self.btn_clear_text)
        row.addWidget(self.btn_convert_text)
        layout.addLayout(row)
        return page

    # ---- 网页页 ----
    def _build_url_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://example.com/article")
        self.url_input.returnPressed.connect(self._start_convert)
        self.btn_convert_url = make_button("一键转换", "primary", "Ctrl+Enter")
        self.btn_convert_url.clicked.connect(self._start_convert)
        row.addWidget(self.url_input, 1)
        row.addWidget(self.btn_convert_url)
        layout.addLayout(row)

        hint = QLabel(
            "支持普通网页、维基百科、YouTube 视频页、Bing 搜索结果页等 markitdown 内置转换器。\n"
            "部分站点需要登录或存在反爬限制，转换可能失败。"
        )
        hint.setProperty("role", "hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch()
        return page

    # ============================================================
    #  主题
    # ============================================================
    def _apply_theme(self, name: str, save: bool = True) -> None:
        palette = theme.set_current(name)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(theme.app_stylesheet(palette))
            for widget in app.allWidgets():
                repolish(widget)
        self._highlighter.rebuild()
        self.header.update()
        self.config.theme = palette.name
        if save:
            self.config.save()
        self._set_status("已切换到深色主题" if palette.name == "dark" else "已切换到浅色主题")

    def _toggle_theme(self) -> None:
        self._apply_theme("dark" if self.config.theme == "light" else "light")

    # ============================================================
    #  状态管理
    # ============================================================
    def _set_status(self, text: str, color: Optional[str] = None) -> None:
        p = theme.current()
        color = color or p.text_sec
        self.status_label.setText(text)
        self.status_dot.setStyleSheet(f"color: {color};")
        self.status_label.setStyleSheet(f"color: {color};")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.btn_convert_file.setEnabled(not busy and self.queue.count() > 0)
        self.btn_convert_text.setEnabled(not busy and bool(self.text_input.toPlainText().strip()))
        self.btn_convert_url.setEnabled(not busy and bool(self.url_input.text().strip()))
        self.btn_cancel.setEnabled(busy)
        for btn in (
            self.btn_select,
            self.btn_folder,
            self.btn_remove,
            self.btn_clear_queue,
            self.btn_paste,
            self.btn_clear_text,
            self.btn_theme,
            self.btn_settings,
        ):
            btn.setEnabled(not busy)
        self._refresh_result_buttons()

    def _refresh_result_buttons(self) -> None:
        has_text = bool(self.preview.toPlainText())
        has_batch = self._mode == MODE_FILE and any(
            ok for ok, _, _ in self._results.values()
        )
        self.btn_copy.setEnabled(has_text and not self._busy)
        self.btn_save.setEnabled(has_text and not self._busy)
        self.btn_save_all.setEnabled(has_batch and not self._busy)

    def _refresh_queue_state(self) -> None:
        count = self.queue.count()
        self.btn_convert_file.setEnabled(count > 0 and not self._busy)
        self.btn_remove.setEnabled(count > 0 and not self._busy)
        self.btn_clear_queue.setEnabled(count > 0 and not self._busy)
        if count:
            self.drop_area.set_loaded(
                f"已添加 {count} 个文件", "点击「一键转换」开始批量处理"
            )
        else:
            self.drop_area.reset()

    def _on_tab_changed(self, idx: int) -> None:
        self._mode = idx
        self.stack.setCurrentIndex(idx)
        self._results.clear()
        self._clear_result()
        self._set_status(f"{MODE_NAMES.get(idx, '')}模式 · 准备就绪")
        self._refresh_queue_state()
        self._refresh_result_buttons()

    # ============================================================
    #  文件队列
    # ============================================================
    def _select_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择要转换的文档", self.config.last_dir, file_dialog_filter()
        )
        if paths:
            self._add_paths(paths)

    def _select_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "选择文件夹（递归查找支持的文件）", self.config.last_dir
        )
        if folder:
            self._add_paths([folder])

    def _add_paths(self, paths: List[str]) -> None:
        collected: List[str] = []
        for path in paths:
            if os.path.isdir(path):
                for root, _dirs, files in os.walk(path):
                    for name in files:
                        collected.append(os.path.join(root, name))
            else:
                collected.append(path)

        ok, bad = split_supported(collected)
        existing = {
            self.queue.item(i).data(Qt.UserRole) for i in range(self.queue.count())
        }
        added = 0
        for path in ok:
            if path in existing:
                continue
            item = QListWidgetItem(f"○  {os.path.basename(path)}")
            item.setData(Qt.UserRole, path)
            item.setToolTip(path)
            self.queue.addItem(item)
            existing.add(path)
            added += 1

        if added:
            self.config.last_dir = os.path.dirname(ok[0])
            self._set_status(f"已添加 {added} 个文件", theme.current().primary)
        if bad:
            preview = "、".join(os.path.basename(p) for p in bad[:5])
            more = f" 等 {len(bad)} 个" if len(bad) > 5 else ""
            self._set_status(f"已跳过不支持的文件：{preview}{more}", theme.current().warning)
        self._refresh_queue_state()

    def _remove_selected(self) -> None:
        for item in self.queue.selectedItems():
            self.queue.takeItem(self.queue.row(item))
        self._refresh_queue_state()

    def _clear_queue(self) -> None:
        self.queue.clear()
        self._results.clear()
        self._clear_result()
        self._refresh_queue_state()

    def _on_queue_selected(self, row: int) -> None:
        if self._mode == MODE_FILE and row >= 0:
            self._show_result(row)

    # ============================================================
    #  转换流程
    # ============================================================
    def _current_options(self) -> ConvertOptions:
        c = self.config
        return ConvertOptions(
            enable_plugins=c.enable_plugins,
            pdf_max_input_mb=c.pdf_max_input_mb,
            pdf_max_total_chars=c.pdf_max_total_chars,
            archive_max_total_mb=c.archive_max_total_mb,
            archive_max_entries=c.archive_max_entries,
        )

    def _start_convert(self) -> None:
        if self._busy:
            return

        jobs: List[Job] = []
        if self._mode == MODE_FILE:
            for i in range(self.queue.count()):
                item = self.queue.item(i)
                path = item.data(Qt.UserRole)
                jobs.append(Job("file", path, label=os.path.basename(path)))
            if not jobs:
                self._set_status("请先添加要转换的文件", theme.current().warning)
                return
        elif self._mode == MODE_TEXT:
            text = self.text_input.toPlainText()
            if not text.strip():
                self._set_status("请先输入或粘贴文本", theme.current().warning)
                return
            fmt = self.combo_format.currentText()
            jobs.append(Job("text", text, ext=TEXT_FORMAT_MAP.get(fmt, ".txt"), label=f"{fmt} 文本"))
        else:
            url = self.url_input.text().strip()
            if not url:
                self._set_status("请先输入网址", theme.current().warning)
                return
            jobs.append(Job("url", url, label=url))

        self._jobs = jobs
        self._results.clear()
        self._clear_result()
        self.progress.setRange(0, len(jobs))
        self.progress.setValue(0)
        self.progress_label.setText(f"0/{len(jobs)}")
        self._set_busy(True)
        self._set_status("正在转换…", theme.current().warning)
        self._start_worker(jobs)

    def _start_worker(self, jobs: List[Job]) -> None:
        self._stop_thread()
        self._worker = ConversionWorker(jobs, self._current_options())
        self._thread = QThread(self)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.itemStarted.connect(self._on_item_started)
        self._worker.itemFinished.connect(self._on_item_finished)
        self._worker.message.connect(lambda msg: self._set_status(msg, theme.current().warning))
        self._worker.allFinished.connect(self._on_all_finished)
        self._worker.allFinished.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()

    def _stop_thread(self) -> None:
        """安全收尾后台线程。

        线程结束后 Qt 会销毁 C++ 对象，此时旧引用调用任何方法都会抛
        RuntimeError，所以这里统一做保护并清空引用。
        """
        thread, worker = self._thread, self._worker
        self._thread = None
        self._worker = None
        if thread is None:
            return

        try:
            running = thread.isRunning()
        except RuntimeError:  # 对象已被销毁
            return

        if not running:
            return

        if worker is not None:
            try:
                worker.cancel()
            except RuntimeError:
                pass
        thread.quit()
        if not thread.wait(5000):
            log.warning("转换线程未在 5 秒内退出，强制结束")
            thread.terminate()
            thread.wait(1000)

    def _cancel_convert(self) -> None:
        worker = self._worker
        if worker is None:
            return
        try:
            worker.cancel()
        except RuntimeError:  # 线程已结束
            return
        self._set_status("正在取消…", theme.current().warning)

    def _on_item_started(self, index: int, label: str) -> None:
        if self._mode == MODE_FILE and 0 <= index < self.queue.count():
            item = self.queue.item(index)
            item.setText(f"⏳  {label}")

    def _on_item_finished(self, index: int, ok: bool, payload: object, seconds: float) -> None:
        self._results[index] = (ok, payload, seconds)
        done = len(self._results)
        self.progress.setValue(done)
        self.progress_label.setText(f"{done}/{len(self._jobs)}")

        if self._mode == MODE_FILE and 0 <= index < self.queue.count():
            item = self.queue.item(index)
            label = self._jobs[index].label if index < len(self._jobs) else item.text()
            if ok and isinstance(payload, ConversionResult):
                item.setText(f"✓  {label}  ·  {payload.chars} 字符  ·  {seconds:.2f}s")
            else:
                title = payload.title if isinstance(payload, ErrorInfo) else "转换失败"
                item.setText(f"✗  {label}  ·  {title}")

        # 单任务模式（文本 / 网页）直接展示结果
        if self._mode != MODE_FILE:
            self._show_result(index)

    def _on_all_finished(self, ok: int, failed: int, cancelled: bool) -> None:
        self._set_busy(False)
        p = theme.current()

        if cancelled:
            self._set_status(f"已取消：成功 {ok} 个，失败 {failed} 个", p.warning)
            show_toast(self, "已取消")
        elif failed == 0:
            self._set_status(f"转换完成：共 {ok} 个", p.success)
            show_toast(self, "转换成功")
        else:
            self._set_status(f"完成：成功 {ok} 个，失败 {failed} 个", p.danger)
            show_toast(self, f"有 {failed} 个任务失败")

        # 记录历史
        for index, (is_ok, payload, _sec) in self._results.items():
            if not is_ok or index >= len(self._jobs):
                continue
            job = self._jobs[index]
            chars = payload.chars if isinstance(payload, ConversionResult) else 0
            self.config.add_history(job.kind, job.display(), chars)
        self.config.save()

        # 单任务失败时给出明确弹窗
        if self._mode != MODE_FILE and failed:
            payload = self._results.get(0, (False, None, 0.0))[1]
            if isinstance(payload, ErrorInfo):
                QMessageBox.critical(self, payload.title, payload.full_text())
        elif self._mode == MODE_FILE and failed:
            self._show_failure_summary()

        self._refresh_result_buttons()

    def _show_failure_summary(self) -> None:
        lines = []
        for index, (ok, payload, _sec) in sorted(self._results.items()):
            if ok or index >= len(self._jobs):
                continue
            title = payload.title if isinstance(payload, ErrorInfo) else "转换失败"
            lines.append(f"• {self._jobs[index].label}：{title}")
        if not lines:
            return
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("部分文件转换失败")
        box.setText("\n".join(lines[:12]))
        if len(lines) > 12:
            box.setInformativeText(f"…… 共 {len(lines)} 个失败项")
        box.exec()

    # ============================================================
    #  结果展示
    # ============================================================
    def _show_result(self, index: int) -> None:
        entry = self._results.get(index)
        if entry is None:
            self.preview.clear()
            self.stats_label.setText("0 字符")
            self._refresh_result_buttons()
            return

        ok, payload, seconds = entry
        if ok and isinstance(payload, ConversionResult):
            self.preview.setPlainText(payload.markdown)
            self.stats_label.setText(
                f"{payload.chars} 字符 · {payload.lines} 行 · {seconds:.2f} 秒"
            )
        elif isinstance(payload, ErrorInfo):
            self.preview.setPlainText(f"[{payload.title}]\n\n{payload.full_text()}")
            self.stats_label.setText("转换失败")
        self._refresh_result_buttons()

    def _clear_result(self) -> None:
        self.preview.clear()
        self.stats_label.setText("0 字符")
        self.progress.setValue(0)
        self.progress_label.setText("")
        self._refresh_result_buttons()

    def _copy_result(self) -> None:
        text = self.preview.toPlainText()
        if not text:
            return
        QApplication.clipboard().setText(text)
        self._set_status("已复制到剪贴板", theme.current().success)
        show_toast(self, "已复制到剪贴板")

    def _save_current(self) -> None:
        text = self.preview.toPlainText()
        if not text:
            return
        default_name = self._default_output_name()
        path, _ = QFileDialog.getSaveFileName(
            self,
            "保存 Markdown 文件",
            os.path.join(self.config.last_dir, default_name),
            "Markdown 文件 (*.md);;文本文件 (*.txt)",
        )
        if not path:
            return
        try:
            Path(path).write_text(text, encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "保存失败", f"无法写入文件：\n{exc}")
            return
        self.config.last_dir = os.path.dirname(path)
        self.config.save()
        self._set_status(f"已保存：{os.path.basename(path)}", theme.current().success)
        show_toast(self, "文件已保存")

    def _default_output_name(self) -> str:
        if self._mode == MODE_FILE:
            row = self.queue.currentRow()
            if 0 <= row < self.queue.count():
                stem = Path(self.queue.item(row).data(Qt.UserRole)).stem
                return f"{stem}.md"
            return "转换结果.md"
        if self._mode == MODE_URL:
            return "网页转换结果.md"
        return "文本转换结果.md"

    def _save_all(self) -> None:
        items = [
            (index, payload)
            for index, (ok, payload, _s) in sorted(self._results.items())
            if ok and isinstance(payload, ConversionResult)
        ]
        if not items:
            self._set_status("没有可保存的结果", theme.current().warning)
            return
        folder = QFileDialog.getExistingDirectory(
            self, "选择保存目录", self.config.last_dir
        )
        if not folder:
            return

        saved = 0
        for index, payload in items:
            if index >= len(self._jobs):
                continue
            stem = Path(self._jobs[index].label).stem or f"result_{index}"
            target = Path(folder) / f"{stem}.md"
            counter = 1
            while target.exists():
                target = Path(folder) / f"{stem} ({counter}).md"
                counter += 1
            try:
                target.write_text(payload.markdown, encoding="utf-8")
                saved += 1
            except OSError as exc:
                log.warning("保存失败 %s: %s", target, exc)
        self.config.last_dir = folder
        self.config.save()
        self._set_status(f"已保存 {saved} 个文件到 {folder}", theme.current().success)
        show_toast(self, f"已保存 {saved} 个文件")

    # ============================================================
    #  文本页辅助
    # ============================================================
    def _on_text_changed(self) -> None:
        text = self.text_input.toPlainText()
        self.input_count.setText(f"{len(text)} 字符")
        self.btn_convert_text.setEnabled(bool(text.strip()) and not self._busy)

    def _paste_clipboard(self) -> None:
        text = QApplication.clipboard().text()
        if text:
            self.text_input.setPlainText(text)
            self._set_status("已从剪贴板粘贴", theme.current().primary)
        else:
            self._set_status("剪贴板里没有文本", theme.current().warning)

    # ============================================================
    #  设置 / 历史 / 关于
    # ============================================================
    def _open_settings(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("转换设置")
        dialog.setMinimumWidth(420)
        layout = QVBoxLayout(dialog)

        form = QFormLayout()
        chk_plugins = QCheckBox("启用 markitdown 第三方插件转换器")
        chk_plugins.setChecked(self.config.enable_plugins)

        spin_pdf_mb = _spin(1, 4096, self.config.pdf_max_input_mb, " MB")
        spin_pdf_chars = _spin(10_000, 50_000_000, self.config.pdf_max_total_chars, " 字符")
        spin_zip_mb = _spin(1, 8192, self.config.archive_max_total_mb, " MB")
        spin_zip_entries = _spin(1, 1_000_000, self.config.archive_max_entries, " 个")

        form.addRow(chk_plugins)
        form.addRow("PDF 输入体积上限", spin_pdf_mb)
        form.addRow("PDF 总字符数上限", spin_pdf_chars)
        form.addRow("压缩包解压体积上限", spin_zip_mb)
        form.addRow("压缩包条目数上限", spin_zip_entries)
        layout.addLayout(form)

        note = QLabel(
            "以上对应 markitdown v0.1.10 的资源上限参数。\n"
            "调大上限会增加内存占用，超限时程序会给出中文提示。"
        )
        note.setProperty("role", "hint")
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.Accepted:
            return

        self.config.enable_plugins = chk_plugins.isChecked()
        self.config.pdf_max_input_mb = spin_pdf_mb.value()
        self.config.pdf_max_total_chars = spin_pdf_chars.value()
        self.config.archive_max_total_mb = spin_zip_mb.value()
        self.config.archive_max_entries = spin_zip_entries.value()
        self.config.save()
        self._set_status("设置已保存，下次转换生效", theme.current().success)
        show_toast(self, "设置已保存")

    def _open_history(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("转换历史")
        dialog.resize(640, 420)
        layout = QVBoxLayout(dialog)

        list_widget = QListWidget()
        for entry in self.config.history:
            kind = {"file": "文件", "text": "文本", "url": "网页"}.get(
                entry.get("kind", ""), "未知"
            )
            list_widget.addItem(
                f"[{kind}] {entry.get('source', '')}  ·  {entry.get('chars', 0)} 字符"
                f"  ·  {entry.get('time', '')}"
            )
        layout.addWidget(list_widget, 1)

        if not self.config.history:
            empty = QLabel("暂无历史记录")
            empty.setProperty("role", "hint")
            empty.setAlignment(Qt.AlignCenter)
            layout.addWidget(empty)

        row = QHBoxLayout()
        btn_clear = make_button("清空历史", "danger")
        btn_clear.clicked.connect(
            lambda: (self.config.clear_history(), self.config.save(), dialog.accept())
        )
        btn_close = make_button("关闭", "primary")
        btn_close.clicked.connect(dialog.accept)
        row.addStretch()
        row.addWidget(btn_clear)
        row.addWidget(btn_close)
        layout.addLayout(row)

        dialog.exec()

    def _about(self) -> None:
        from PySide6.QtCore import qVersion

        QMessageBox.information(
            self,
            "关于 MarkItDown Desktop",
            f"MarkItDown Desktop v{APP_VERSION}\n\n"
            f"转换引擎：微软 markitdown v{markitdown_version()}\n"
            f"Python {sys.version.split()[0]} · Qt {qVersion()}\n\n"
            "基于微软开源项目 microsoft/markitdown（MIT 许可证）。",
        )

    # ============================================================
    #  关闭
    # ============================================================
    def closeEvent(self, event):  # noqa: N802 - Qt 接口
        self._stop_thread()
        self.config.window_width = self.width()
        self.config.window_height = self.height()
        self.config.save()
        event.accept()


# ============================================================
#  辅助
# ============================================================
def _mono_font():
    from PySide6.QtGui import QFont

    font = QFont("Consolas", 10)
    font.setStyleHint(QFont.StyleHint.Monospace)
    return font


def _spin(minimum: int, maximum: int, value: int, suffix: str) -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(minimum, maximum)
    spin.setValue(value)
    spin.setSingleStep(max(1, (maximum - minimum) // 100))
    spin.setSuffix(suffix)
    return spin
