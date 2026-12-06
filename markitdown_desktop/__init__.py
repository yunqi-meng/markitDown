"""MarkItDown Desktop —— 基于微软 markitdown 的 Windows 桌面客户端。

包结构：
    converter      转换引擎封装、错误映射、支持格式
    config         配置持久化（JSON）
    logging_setup  日志与全局异常钩子
    theme          浅色 / 深色主题
    widgets        通用控件
    highlighter    Markdown 语法高亮
    workers        后台转换线程
    main_window    主窗口
"""

__all__ = ["__version__"]

__version__ = "2.0.0"
