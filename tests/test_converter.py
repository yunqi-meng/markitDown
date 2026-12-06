"""converter 模块单元测试。"""

from __future__ import annotations

import pytest

from markitdown_desktop.converter import (
    ConversionError,
    Converter,
    ConvertOptions,
    describe_error,
    file_dialog_filter,
    is_supported,
    split_supported,
)


# ---------- 格式清单 ----------
def test_is_supported_is_case_insensitive():
    assert is_supported("报告.PDF")
    assert is_supported("a.docx")
    assert not is_supported("a.exe")


def test_split_supported():
    ok, bad = split_supported(["x.docx", "y.exe", "z.pptx"])
    assert ok == ["x.docx", "z.pptx"]
    assert bad == ["y.exe"]


def test_file_dialog_filter_contains_all_groups():
    text = file_dialog_filter()
    assert "*.pdf" in text
    assert "*.xlsx" in text
    assert text.endswith("所有文件 (*.*)")


# ---------- 错误映射 ----------
def test_archive_limit_checked_before_resource_limit():
    from markitdown import ArchiveLimitExceeded, ResourceLimitExceeded

    # ArchiveLimitExceeded 继承自 ResourceLimitExceeded，必须命中更具体的分支
    assert "压缩包" in describe_error(ArchiveLimitExceeded("boom")).title
    assert "资源上限" in describe_error(ResourceLimitExceeded("boom")).title


def test_missing_dependency_and_unsupported():
    from markitdown import MissingDependencyException, UnsupportedFormatException

    assert describe_error(MissingDependencyException("x")).title == "缺少依赖"
    assert describe_error(UnsupportedFormatException("x")).title == "不支持的格式"


def test_unknown_exception_falls_back():
    info = describe_error(ValueError("普通错误"))
    assert info.title == "转换失败"
    assert "普通错误" in info.message


# ---------- 选项 ----------
def test_convert_options_rejects_non_positive():
    with pytest.raises(ValueError):
        ConvertOptions(pdf_max_input_mb=0)
    with pytest.raises(ValueError):
        ConvertOptions(archive_max_entries=-1)


def test_build_markitdown_applies_limits():
    md = ConvertOptions(pdf_max_input_mb=1, archive_max_entries=5).build_markitdown()
    assert md._pdf_limits.max_input_bytes == 1024 * 1024
    assert md._archive_limits.max_entries == 5


# ---------- 转换 ----------
def test_convert_text_html():
    result = Converter().convert_text("<h1>标题</h1><p>正文</p>", ".html")
    assert "标题" in result.markdown
    assert result.chars > 0
    assert result.lines >= 1


def test_convert_text_empty_rejected():
    with pytest.raises(ConversionError) as exc:
        Converter().convert_text("   ", ".txt")
    assert exc.value.info.title == "内容为空"


def test_convert_file_missing():
    with pytest.raises(ConversionError) as exc:
        Converter().convert_file("绝对不存在的文件.pdf")
    assert exc.value.info.title == "文件不存在"


def test_convert_url_rejects_bad_scheme():
    with pytest.raises(ConversionError) as exc:
        Converter().convert_url("ftp://example.com")
    assert exc.value.info.title == "网址无效"


def test_engine_instance_is_reused():
    converter = Converter()
    converter.convert_text("hello", ".txt")
    engine = converter._md
    converter.convert_text("world", ".txt")
    assert converter._md is engine


def test_reset_rebuilds_engine():
    converter = Converter()
    converter.convert_text("hello", ".txt")
    first = converter._md
    converter.reset(ConvertOptions(pdf_max_input_mb=64))
    converter.convert_text("hello", ".txt")
    assert converter._md is not first
