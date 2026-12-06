# MarkItDown Desktop

基于微软开源 [markitdown](https://github.com/microsoft/markitdown) 的 Windows 桌面客户端，把 PDF / Word / PPT / Excel / 网页 / 压缩包等文档一键转换成干净的 Markdown。

> 转换引擎已同步至上游 **markitdown v0.1.10**（2026-12-03 发布），依赖版本下限与上游保持一致。
> 上游自 v0.1.10 起对 PDF 与 ZIP 增加了资源上限（输入体积、字符数、解压体积、条目数等），本程序在「设置」里提供了对应开关，超限时给出中文提示。

## 特性

- **三种输入方式** — 文件批量转换、文本直转（粘贴 HTML/CSV/JSON/XML）、网页链接转换
- **批量处理** — 一次拖入多个文件或整个文件夹，队列显示每个文件的状态、字符数与耗时
- **随时取消** — 转换在后台线程执行，界面不卡顿，可随时中断
- **结果预览** — Markdown 语法高亮，显示字符数 / 行数 / 耗时；点击队列项切换查看
- **灵活保存** — 复制到剪贴板、保存当前结果、一键把全部结果存到指定目录
- **深色 / 浅色主题** — 一键切换，记忆上次选择
- **转换设置** — 启用 markitdown 第三方插件、调整 PDF 与压缩包的资源上限
- **历史记录** — 记录最近 30 次转换（来源、字符数、时间）
- **中文错误提示** — 缺依赖、格式不支持、超资源上限、文件损坏等都有明确说明
- **日志与配置** — 写入 `%APPDATA%\MarkItDownDesktop\`，EXE 也能正常记录

## 界面结构

```
┌───────────────────────────────────────────────────────────┐
│  MarkItDown · 智能文档转换 · markitdown v0.1.10            │  ← 渐变标题栏
├───────────────────────────────────────────────────────────┤
│  [文件转换] [文本直转] [网页转换]      [主题] [设置] [历史] │
├───────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────┐  │
│  │           📁  拖拽文件到此处（支持多选）              │  │
│  └─────────────────────────────────────────────────────┘  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ ✓ a.html · 1024 字符 · 0.42s                         │  │
│  │ ⏳ b.csv                                             │  │
│  │ ✗ c.pdf · 文档超出资源上限                            │  │
│  └─────────────────────────────────────────────────────┘  │
│  [选择文件][选择文件夹][移除所选][清空列表]  [取消][一键转换]│
├───────────────────────────────────────────────────────────┤
│  ● 转换完成：共 3 个                            3/3       │
│  ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ │
│  Markdown 预览                        1024 字符 · 35 行    │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ # 标题                                               │  │
│  │ 正文内容…                                            │  │
│  └─────────────────────────────────────────────────────┘  │
│                    [复制结果] [保存文件] [保存全部] [清空结果]│
└───────────────────────────────────────────────────────────┘
```

## 快速开始

### 方式一：直接用打包好的 EXE

1. 从 [Releases](../../releases) 下载 `MarkItDown_Desktop.exe`
2. 双击运行，无需安装 Python

### 方式二：从源码运行

需要 Python 3.10 ~ 3.14（markitdown 0.1.10 要求 `>=3.10,<3.15`）。

```bash
pip install -r requirements.txt
python app.py
```

### 打包 EXE

```bash
python build.py                # 单文件模式 → dist/MarkItDown_Desktop.exe
python build.py --onedir       # 目录模式，启动更快
python build.py --no-install   # 跳过依赖安装（CI 场景）
python build.py --clean        # 打包前清理 build/ 与 dist/
```

## 支持的格式

| 分类 | 扩展名 |
|------|--------|
| PDF | `.pdf` |
| Word | `.docx` |
| PowerPoint | `.pptx` |
| Excel | `.xlsx` `.xls` |
| 网页 | `.html` `.htm` |
| 电子书 | `.epub` |
| 笔记本 | `.ipynb` |
| 订阅源 | `.rss` `.atom` |
| 数据 | `.csv` `.json` `.xml` |
| 文本 | `.txt` `.md` `.markdown` |
| 邮件 | `.msg` |
| 图片 | `.jpg` `.jpeg` `.png` `.gif` `.bmp` `.webp` `.tiff` |
| 压缩包 | `.zip` |

> 图片转换依赖本机安装 [ExifTool](https://exiftool.org/) 才能提取元数据；不安装时仍可转换，但内容较少。
> `.xls` 需要额外安装 `xlrd`（`pip install xlrd`）。

## 快捷键

| 快捷键 | 功能 |
|--------|------|
| `Ctrl+O` / `Ctrl+Shift+O` | 选择文件 / 选择文件夹 |
| `Ctrl+Enter` | 开始转换 |
| `Esc` | 取消转换 |
| `Ctrl+S` / `Ctrl+Shift+S` | 保存当前结果 / 保存全部 |
| `Ctrl+Shift+C` | 复制结果 |
| `Ctrl+L` | 清空结果 |
| `Ctrl+T` | 切换深色 / 浅色主题 |
| `Ctrl+H` | 历史记录 |
| `Ctrl+,` | 转换设置 |
| `F1` | 关于 |

## 转换设置说明

| 设置项 | 对应上游参数 | 默认值 |
|--------|--------------|--------|
| 启用第三方插件 | `MarkItDown(enable_plugins=...)` | 关闭 |
| PDF 输入体积上限 | `PdfLimits(max_input_bytes=...)` | 128 MB |
| PDF 总字符数上限 | `PdfLimits(max_total_chars=...)` | 2,000,000 |
| 压缩包解压体积上限 | `ArchiveLimits(max_total_bytes=...)` | 128 MB |
| 压缩包条目数上限 | `ArchiveLimits(max_entries=...)` | 10,000 |

## 项目结构

```
markitDown/
├── app.py                      # 入口（启动画面 + 主窗口）
├── build.py                    # 一键打包脚本
├── markitdown_desktop/
│   ├── converter.py            # 转换引擎封装、错误映射、格式清单
│   ├── config.py               # 配置持久化（JSON）
│   ├── logging_setup.py        # 日志与全局异常钩子
│   ├── theme.py                # 浅色 / 深色主题与全局样式表
│   ├── widgets.py              # 标题栏、Tab 切换器、拖拽区、Toast
│   ├── highlighter.py          # Markdown 语法高亮
│   ├── workers.py              # 后台批量转换线程（可取消）
│   └── main_window.py          # 主窗口与交互逻辑
├── tests/                      # pytest 单元测试
├── .github/workflows/build.yml # Windows 自动构建与发布
├── requirements.txt            # 运行时依赖
├── requirements-dev.txt        # 开发依赖（含 pytest）
└── pytest.ini
```

## 开发与测试

```bash
pip install -r requirements-dev.txt
pytest
```

测试覆盖：格式清单、错误映射（含 `ArchiveLimitExceeded` 继承关系）、转换选项校验与上限注入、引擎实例复用、配置文件读写与容错、历史记录上限。

## 自动构建

推送到 `main` 后可在 Actions 里手动触发 `Build Windows EXE`；推送 `v*` 标签会自动构建并把 EXE 附到 Release。

```bash
git tag v2.0.0 && git push origin v2.0.0
```

## 与上游同步

本项目只依赖 markitdown 的公开 API（`MarkItDown` / `convert` / `PdfLimits` / `ArchiveLimits`），升级上游时通常只需改 `requirements.txt` 与 `build.py` 中的版本约束和模块清单。若上游新增资源上限或异常类型，`converter.describe_error()` 会自动降级为通用提示，不会崩溃。

## 许可证

本项目基于 MIT 许可证。MarkItDown 由 Microsoft 开源，同样遵循 MIT 许可证。
