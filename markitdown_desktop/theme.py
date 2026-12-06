"""浅色 / 深色主题。

所有控件统一走全局样式表（QSS），控件只声明 ``variant`` / ``objectName``，
切换主题时只需替换样式表并让自绘控件重绘。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    name: str
    # 基础
    bg: str
    card: str
    text: str
    text_sec: str
    text_mute: str
    border: str
    input_bg: str
    selection: str
    # 语义色
    primary: str
    primary_hover: str
    primary_pressed: str
    accent: str
    success: str
    danger: str
    warning: str
    # 渐变标题栏
    grad_top: str
    grad_bot: str
    # Markdown 高亮
    md_heading: str
    md_bold: str
    md_code: str
    md_link: str
    md_quote: str
    md_list: str


LIGHT = Palette(
    name="light",
    bg="#F0F2F5",
    card="#FFFFFF",
    text="#1E293B",
    text_sec="#64748B",
    text_mute="#94A3B8",
    border="#E2E8F0",
    input_bg="#F8FAFC",
    selection="#C7D2FE",
    primary="#4F6AF0",
    primary_hover="#3D56D4",
    primary_pressed="#2E41B8",
    accent="#7B5CFA",
    success="#22C55E",
    danger="#EF4444",
    warning="#F59E0B",
    grad_top="#4F6AF0",
    grad_bot="#7B5CFA",
    md_heading="#3D56D4",
    md_bold="#1E293B",
    md_code="#B42318",
    md_link="#0B7285",
    md_quote="#64748B",
    md_list="#7B5CFA",
)

DARK = Palette(
    name="dark",
    bg="#0F172A",
    card="#1E293B",
    text="#E2E8F0",
    text_sec="#94A3B8",
    text_mute="#64748B",
    border="#334155",
    input_bg="#0B1220",
    selection="#3730A3",
    primary="#6366F1",
    primary_hover="#818CF8",
    primary_pressed="#4F46E5",
    accent="#A78BFA",
    success="#34D399",
    danger="#F87171",
    warning="#FBBF24",
    grad_top="#4338CA",
    grad_bot="#6D28D9",
    md_heading="#818CF8",
    md_bold="#F8FAFC",
    md_code="#FCA5A5",
    md_link="#67E8F9",
    md_quote="#94A3B8",
    md_list="#A78BFA",
)

_PALETTES = {"light": LIGHT, "dark": DARK}
_current = LIGHT


def get_palette(name: str) -> Palette:
    return _PALETTES.get(name, LIGHT)


def current() -> Palette:
    """当前生效的调色板（自绘控件在 paintEvent 里读取）。"""
    return _current


def set_current(name: str) -> Palette:
    global _current
    _current = get_palette(name)
    return _current


def app_stylesheet(p: Palette) -> str:
    """生成全局样式表。"""
    return f"""
    QWidget {{
        color: {p.text};
        font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
        font-size: 13px;
    }}
    QMainWindow, QDialog {{ background-color: {p.bg}; }}

    /* ---------- 按钮：variant = primary / success / danger / ghost ---------- */
    QPushButton {{
        background-color: {p.card};
        color: {p.text};
        border: 1.5px solid {p.border};
        border-radius: 10px;
        padding: 0 18px;
        min-height: 36px;
        font-weight: 600;
    }}
    QPushButton:hover {{ border-color: {p.primary}; color: {p.primary}; }}
    QPushButton:pressed {{ background-color: {p.input_bg}; }}
    QPushButton:disabled {{
        background-color: {p.border};
        color: {p.text_mute};
        border-color: {p.border};
    }}
    QPushButton[variant="primary"] {{
        background-color: {p.primary};
        color: #FFFFFF;
        border: none;
        padding: 0 22px;
    }}
    QPushButton[variant="primary"]:hover {{ background-color: {p.primary_hover}; color: #FFFFFF; }}
    QPushButton[variant="primary"]:pressed {{ background-color: {p.primary_pressed}; }}
    QPushButton[variant="primary"]:disabled {{
        background-color: {p.border};
        color: {p.text_mute};
    }}
    QPushButton[variant="success"] {{
        background-color: {p.success};
        color: #FFFFFF;
        border: none;
        padding: 0 22px;
    }}
    QPushButton[variant="success"]:hover {{ background-color: #16A34A; color: #FFFFFF; }}
    QPushButton[variant="success"]:disabled {{
        background-color: {p.border};
        color: {p.text_mute};
    }}
    QPushButton[variant="danger"] {{
        background-color: {p.danger};
        color: #FFFFFF;
        border: none;
    }}
    QPushButton[variant="danger"]:hover {{ background-color: #DC2626; color: #FFFFFF; }}
    QPushButton[variant="danger"]:disabled {{
        background-color: {p.border};
        color: {p.text_mute};
    }}
    QPushButton[variant="ghost"] {{
        background-color: transparent;
        color: {p.text};
        border: 1.5px solid {p.border};
    }}
    QPushButton[variant="ghost"]:hover {{
        background-color: {p.input_bg};
        border-color: {p.primary};
        color: {p.primary};
    }}
    QPushButton[variant="tab"] {{
        background-color: {p.border};
        color: {p.text_sec};
        border: none;
        border-radius: 8px;
        padding: 0 20px;
        min-height: 32px;
    }}
    QPushButton[variant="tab"]:hover {{ color: {p.text}; }}
    QPushButton[variant="tab"][active="true"] {{
        background-color: {p.primary};
        color: #FFFFFF;
    }}

    /* ---------- 输入类 ---------- */
    QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {{
        background-color: {p.card};
        border: 1.5px solid {p.border};
        border-radius: 10px;
        padding: 6px 12px;
        selection-background-color: {p.selection};
        selection-color: {p.text};
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
    QComboBox:focus, QSpinBox:focus {{ border-color: {p.primary}; }}
    QTextEdit, QPlainTextEdit {{ padding: 12px; }}
    QComboBox::drop-down {{ border: none; width: 28px; }}
    QComboBox::down-arrow {{
        image: none;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 5px solid {p.text_sec};
        margin-right: 10px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.card};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 4px;
        selection-background-color: {p.primary};
        selection-color: #FFFFFF;
        outline: none;
    }}

    /* ---------- 列表 ---------- */
    QListWidget {{
        background-color: {p.card};
        border: 1.5px solid {p.border};
        border-radius: 12px;
        padding: 6px;
        outline: none;
    }}
    QListWidget::item {{
        border-radius: 8px;
        padding: 8px 10px;
        margin: 2px 0;
    }}
    QListWidget::item:hover {{ background-color: {p.input_bg}; }}
    QListWidget::item:selected {{
        background-color: {p.selection};
        color: {p.text};
    }}

    /* ---------- 进度条 ---------- */
    QProgressBar {{
        background-color: {p.border};
        border: none;
        border-radius: 3px;
        height: 6px;
        text-align: center;
    }}
    QProgressBar::chunk {{ background-color: {p.primary}; border-radius: 3px; }}

    /* ---------- 其他 ---------- */
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{
        width: 18px; height: 18px;
        border: 1.5px solid {p.border};
        border-radius: 5px;
        background-color: {p.card};
    }}
    QCheckBox::indicator:checked {{
        background-color: {p.primary};
        border-color: {p.primary};
    }}
    QLabel[role="title"] {{ font-size: 15px; font-weight: 600; }}
    QLabel[role="hint"] {{ color: {p.text_sec}; }}
    QLabel[role="mute"] {{ color: {p.text_mute}; }}
    QLabel[role="section"] {{ color: {p.text}; font-weight: 600; }}
    QFrame[role="card"] {{
        background-color: {p.card};
        border: 1px solid {p.border};
        border-radius: 14px;
    }}
    /* ---------- 拖拽区：state = normal / active / loaded ---------- */
    QFrame#dropArea {{
        border: 2px dashed {p.border};
        border-radius: 16px;
        background-color: {p.input_bg};
    }}
    QFrame#dropArea[state="active"] {{
        border-color: {p.primary};
        background-color: {p.selection};
    }}
    QFrame#dropArea[state="loaded"] {{
        border: 2px solid {p.primary};
        background-color: {p.card};
    }}
    QScrollBar:vertical {{
        background: transparent; width: 10px; margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {p.border}; border-radius: 5px; min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{ background: {p.text_mute}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar:horizontal {{
        background: transparent; height: 10px; margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {p.border}; border-radius: 5px; min-width: 30px;
    }}
    QToolTip {{
        background-color: {p.card};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 6px 8px;
    }}
    """
