"""配置持久化（纯 JSON，不依赖 Qt，便于单元测试）。

配置文件位置：%APPDATA%\\MarkItDownDesktop\\config.json
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .logging_setup import app_data_dir, get_logger

log = get_logger(__name__)

MAX_HISTORY = 30


@dataclass
class Config:
    """用户可调配置。字段名即 JSON 键名。"""

    theme: str = "light"  # light / dark
    last_dir: str = ""
    window_width: int = 1000
    window_height: int = 760
    # 转换选项（对应 converter.ConvertOptions）
    enable_plugins: bool = False
    pdf_max_input_mb: int = 128
    pdf_max_total_chars: int = 2_000_000
    archive_max_total_mb: int = 128
    archive_max_entries: int = 10_000
    # 历史记录：[{kind, source, output, chars, time}]
    history: List[Dict[str, Any]] = field(default_factory=list)

    # ---------- 读写 ----------
    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Config":
        path = path or default_path()
        cfg = cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            log.info("未找到配置文件，使用默认值: %s", path)
            return cfg
        except (OSError, json.JSONDecodeError) as exc:
            log.warning("配置文件损坏，已回退默认值: %s (%s)", path, exc)
            return cfg

        if not isinstance(raw, dict):
            return cfg

        valid = {f for f in cls.__dataclass_fields__}
        for key, value in raw.items():
            if key not in valid:
                continue
            try:
                setattr(cfg, key, value)
            except (TypeError, ValueError):
                log.warning("忽略非法配置项: %s=%r", key, value)

        # 兜底：类型不对时回退默认
        if cfg.theme not in ("light", "dark"):
            cfg.theme = "light"
        if not isinstance(cfg.history, list):
            cfg.history = []
        for name in (
            "window_width",
            "window_height",
            "pdf_max_input_mb",
            "pdf_max_total_chars",
            "archive_max_total_mb",
            "archive_max_entries",
        ):
            value = getattr(cfg, name)
            if not isinstance(value, int) or value <= 0:
                setattr(cfg, name, cls.__dataclass_fields__[name].default)
        return cfg

    def save(self, path: Optional[Path] = None) -> bool:
        path = path or default_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(asdict(self), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return True
        except OSError as exc:
            log.warning("保存配置失败: %s (%s)", path, exc)
            return False

    # ---------- 历史记录 ----------
    def add_history(
        self, kind: str, source: str, chars: int, output: str = ""
    ) -> None:
        self.history.insert(
            0,
            {
                "kind": kind,
                "source": source,
                "output": output,
                "chars": int(chars),
                "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
        )
        del self.history[MAX_HISTORY:]

    def clear_history(self) -> None:
        self.history = []


def default_path() -> Path:
    return app_data_dir() / "config.json"
