"""config 模块单元测试。"""

from __future__ import annotations

from markitdown_desktop.config import MAX_HISTORY, Config


def test_missing_file_returns_defaults(tmp_path):
    cfg = Config.load(tmp_path / "config.json")
    assert cfg.theme == "light"
    assert cfg.history == []
    assert cfg.pdf_max_input_mb == 128


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "config.json"
    cfg = Config.load(path)
    cfg.theme = "dark"
    cfg.pdf_max_input_mb = 256
    cfg.enable_plugins = True
    assert cfg.save(path) is True

    again = Config.load(path)
    assert again.theme == "dark"
    assert again.pdf_max_input_mb == 256
    assert again.enable_plugins is True


def test_invalid_values_fall_back(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        '{"theme": "weird", "window_width": -5, "history": "nope", "unknown": 1}',
        encoding="utf-8",
    )
    cfg = Config.load(path)
    assert cfg.theme == "light"
    assert cfg.window_width == Config().window_width
    assert cfg.history == []


def test_broken_json_falls_back(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{ not json", encoding="utf-8")
    assert Config.load(path).theme == "light"


def test_history_is_capped_and_newest_first():
    cfg = Config()
    for i in range(MAX_HISTORY + 10):
        cfg.add_history("file", f"f{i}", 10)
    assert len(cfg.history) == MAX_HISTORY
    assert cfg.history[0]["source"] == f"f{MAX_HISTORY + 9}"

    cfg.clear_history()
    assert cfg.history == []
