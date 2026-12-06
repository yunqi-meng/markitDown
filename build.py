"""一键打包脚本（PyInstaller）。

用法：
    python build.py                    # 默认 onefile，生成 dist/MarkItDown_Desktop.exe
    python build.py --onedir           # 目录模式，启动更快、体积更小
    python build.py --no-install       # 跳过依赖安装（CI 里已 pip install 过）
    python build.py --clean            # 打包前清理 build/ 与旧 spec
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP_NAME = "MarkItDown_Desktop"

# 修复 Windows 控制台 GBK 编码无法输出中文/emoji 的问题
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# ============================================================
#  依赖安装
# ============================================================
def install_dependencies() -> None:
    print("正在安装打包所需的依赖项…")

    core_deps = ["pyinstaller", "PySide6"]
    # markitdown 本体不加 [all]，避免拉取 torch/whisper 等多 GB 依赖
    format_deps = [
        "pdfminer.six>=20251230",
        "pdfplumber>=0.11.9",
        "python-pptx",
        "pandas",
        "openpyxl",
        "mammoth>=1.12.2,<2",
        "beautifulsoup4",
        "lxml",
        "charset-normalizer",
        "certifi>=2026.10.19",
    ]

    subprocess.check_call([sys.executable, "-m", "pip", "install", *core_deps])

    print("\n正在检查 markitdown 安装方式…")
    # editable 安装的包 PyInstaller 无法正确收集，会导致打包后 No module named 'markitdown'
    subprocess.call(
        [sys.executable, "-m", "pip", "uninstall", "-y", "markitdown"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "markitdown>=0.1.10"]
    )

    for dep in format_deps:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", dep])
        except subprocess.CalledProcessError:
            print(f"  [!] 无法安装 {dep}（可能暂不支持当前 Python 版本），跳过。")

    heavy_pkgs = [
        "torch",
        "torchvision",
        "torchaudio",
        "openai-whisper",
        "whisper",
        "openai",
        "pydub",
        "SpeechRecognition",
        "youtube-transcript-api",
        "yt-dlp",
        "tensorflow",
        "tensorboard",
    ]
    print("\n清理可能存在的重型依赖（torch/whisper 等）…")
    subprocess.call(
        [sys.executable, "-m", "pip", "uninstall", "-y", *heavy_pkgs],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print("依赖安装步骤完成。\n")


# ============================================================
#  打包参数
# ============================================================
HIDDEN_IMPORTS = [
    # 本项目
    "markitdown_desktop",
    "markitdown_desktop.converter",
    "markitdown_desktop.config",
    "markitdown_desktop.logging_setup",
    "markitdown_desktop.theme",
    "markitdown_desktop.widgets",
    "markitdown_desktop.highlighter",
    "markitdown_desktop.workers",
    "markitdown_desktop.main_window",
    # markitdown 0.1.10 包结构
    "markitdown",
    "markitdown._markitdown",
    "markitdown._base_converter",
    "markitdown._stream_info",
    "markitdown._uri_utils",
    "markitdown._exceptions",
    "markitdown._archive",
    "markitdown._pdf_limits",
    "markitdown.__about__",
    "markitdown.converters",
    "markitdown.converters._docx_converter",
    "markitdown.converters._xlsx_converter",
    "markitdown.converters._pptx_converter",
    "markitdown.converters._pdf_converter",
    "markitdown.converters._image_converter",
    "markitdown.converters._html_converter",
    "markitdown.converters._csv_converter",
    "markitdown.converters._zip_converter",
    "markitdown.converters._plain_text_converter",
    "markitdown.converters._ipynb_converter",
    "markitdown.converters._rss_converter",
    "markitdown.converters._epub_converter",
    "markitdown.converters._bing_serp_converter",
    "markitdown.converters._wikipedia_converter",
    "markitdown.converters._outlook_msg_converter",
    "markitdown.converters._exiftool",
    "markitdown.converters._llm_caption",
    "markitdown.converters._audio_converter",
    "markitdown.converters._transcribe_audio",
    "markitdown.converters._youtube_converter",
    "markitdown.converters._doc_intel_converter",
    "markitdown.converters._cu_converter",
    "markitdown.converters._markdownify",
    "markitdown.converter_utils",
    "markitdown.converter_utils._image",
    "markitdown.converter_utils._pdf",
    "markitdown.converter_utils._xlsx_images",
    "markitdown.converter_utils.docx",
    "markitdown.converter_utils.docx.pre_process",
    "markitdown.converter_utils.docx._images",
    "markitdown.converter_utils.docx.math",
    "markitdown.converter_utils.docx.math.latex_dict",
    "markitdown.converter_utils.docx.math.omml",
    # 第三方
    "numpy",
    "numpy.core",
    "pandas",
    "openpyxl",
    "pptx",
    "pdfplumber",
    "pdfminer",
    "pdfminer.high_level",
    "mammoth",
    "bs4",
    "lxml",
    "lxml._elementpath",
    "PIL",
    "PIL.Image",
    "onnxruntime",
    "magika",
    "jinja2",
    "requests",
    "certifi",
    "pydantic",
    "defusedxml",
    "markdownify",
    "soupsieve",
    "charset_normalizer",
]

COLLECT_ALL = [
    "markitdown",
    "markitdown.converters",
    "markitdown.converter_utils",
    "numpy",
    "onnxruntime",
    "magika",
    "pandas",
    "openpyxl",
    "pptx",
    "pdfminer",
    "pdfplumber",
    "mammoth",
    "bs4",
    "lxml",
    "PIL",
    "defusedxml",
    "markdownify",
    "charset_normalizer",
    "certifi",
]

EXCLUDE_MODULES = [
    # 与本项目无关的重型依赖
    "torch",
    "torchvision",
    "torchaudio",
    "whisper",
    "openai",
    "pydub",
    "speech_recognition",
    "youtube_transcript_api",
    "yt_dlp",
    "tensorflow",
    "tensorboard",
    "sympy",
    "pygame",
    "pygame_ce",
    "_pytest",
    "pytest",
    "IPython",
    "jupyter",
    "notebook",
    "matplotlib",
    "tkinter",
]

# PySide6 中用不到的重型 Qt 模块，剔除后可显著减小体积
EXCLUDE_QT = [
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtSerialPort",
    "PySide6.QtSensors",
    "PySide6.QtSpatialAudio",
    "PySide6.QtTextToSpeech",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtStateMachine",
]


# ============================================================
#  打包
# ============================================================
def clean() -> None:
    for path in (ROOT / "build", ROOT / "dist"):
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
            print(f"已清理 {path}")
    for spec in ROOT.glob("*.spec"):
        spec.unlink()
        print(f"已删除 {spec.name}")


def build_exe(onedir: bool = False) -> Path:
    mode = "目录模式 (onedir)" if onedir else "单文件模式 (onefile)"
    print(f"开始打包 MarkItDown 桌面客户端 · {mode}…")

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--noupx",
        "--noconsole",
        f"--name={APP_NAME}",
        "--onedir" if onedir else "--onefile",
        str(ROOT / "app.py"),
    ]

    for imp in HIDDEN_IMPORTS:
        cmd.extend(["--hidden-import", imp])
    for mod in EXCLUDE_MODULES + EXCLUDE_QT:
        cmd.extend(["--exclude-module", mod])
    for pkg in COLLECT_ALL:
        cmd.extend(["--collect-all", pkg])

    print(f"  hidden-import: {len(HIDDEN_IMPORTS)} 个")
    print(f"  exclude-module: {len(EXCLUDE_MODULES) + len(EXCLUDE_QT)} 个")
    print(f"  collect-all: {len(COLLECT_ALL)} 个\n")

    subprocess.check_call(cmd, cwd=str(ROOT))

    target = ROOT / "dist" / (APP_NAME if onedir else f"{APP_NAME}.exe")
    print("\n" + "=" * 55)
    print("[OK] 打包完成")
    print(f"     输出: {target}")
    if target.exists():
        size = target.stat().st_size
        if target.is_file():
            print(f"     体积: {size / 1024 / 1024:.1f} MB")
        else:
            total = sum(f.stat().st_size for f in target.rglob("*") if f.is_file())
            print(f"     体积: {total / 1024 / 1024:.1f} MB（目录合计）")
    print("=" * 55)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="打包 MarkItDown Desktop")
    parser.add_argument("--onedir", action="store_true", help="目录模式（启动更快）")
    parser.add_argument("--no-install", action="store_true", help="跳过依赖安装")
    parser.add_argument("--clean", action="store_true", help="打包前清理 build/ 与 dist/")
    args = parser.parse_args()

    try:
        if args.clean:
            clean()
        if not args.no_install:
            install_dependencies()
        build_exe(onedir=args.onedir)
        return 0
    except Exception as exc:  # noqa: BLE001 - 打包脚本需要友好输出
        print(f"\n[ERROR] 打包过程中遇到错误: {exc}")
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
