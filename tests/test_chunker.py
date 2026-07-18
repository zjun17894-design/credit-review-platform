"""Test chunker module — smart text segmentation with three-level fallback."""
import pytest

from src.credit_review.docs.chunker import (
    CHUNK_SIZE,
    OVERLAP_SIZE,
    split_by_headings,
    split_by_paragraphs,
    split_by_length,
    chunk,
)


class TestSplitByHeadings:
    """按标题分段"""

    def test_markdown_headings(self):
        """## 和 # 标题分段"""
        text = """# 一级标题
内容1

## 二级标题
内容2

### 三级标题
内容3"""
        result = split_by_headings(text)
        assert len(result) == 3
        assert all(isinstance(s, str) for s in result)

    def test_chinese_chapter_headings(self):
        """第X章 分段"""
        text = """第一章 总则
这是第一章内容

第二章 贷款申请
这是第二章内容"""
        result = split_by_headings(text)
        assert len(result) == 2

    def test_chinese_article_headings(self):
        """第X条 分段"""
        text = """第一条 为了规范贷款业务，制定本规定。
内容内容

第二条 贷款申请条件。
条件内容"""
        result = split_by_headings(text)
        assert len(result) == 2

    def test_chinese_section_headings(self):
        """第X节 分段"""
        text = """第一节 基本规定
基本规定内容

第二节 审批流程
审批流程内容"""
        result = split_by_headings(text)
        assert len(result) == 2

    def test_no_headings_returns_empty(self):
        """没有标题时返回空列表，触发降级"""
        text = "这是一段普通文本。没有标题。"
        result = split_by_headings(text)
        assert result == []

    def test_empty_text_returns_empty(self):
        """空文本返回空列表"""
        result = split_by_headings("")
        assert result == []


class TestSplitByParagraphs:
    """按段落分段"""

    def test_double_newline_separates(self):
        """双换行分段"""
        text = "第一段内容，足够长超过二十个字的分段测试。\n\n第二段内容，也足够长超过二十个字的分段测试。\n\n第三段内容，同样足够长超过二十个字的分段测试。"
        result = split_by_paragraphs(text)
        assert len(result) == 3

    def test_filters_short_paragraphs(self):
        """过滤少于 20 字的段落"""
        text = "短\n\n这是一段超过二十个字的完整段落内容，需要保留。\n\n短2"
        result = split_by_paragraphs(text)
        assert len(result) == 1
        assert "超过二十个字" in result[0]

    def test_no_double_newline_returns_empty(self):
        """没有双换行时返回空列表"""
        text = "只有一段话，没有双换行符分割。"
        result = split_by_paragraphs(text)
        assert result == []

    def test_empty_returns_empty(self):
        """空文本返回空列表"""
        result = split_by_paragraphs("")
        assert result == []


class TestSplitByLength:
    """按长度分段"""

    def test_short_text_single_chunk(self):
        """短于 CHUNK_SIZE 的文本返回一段"""
        text = "短文本"
        result = split_by_length(text)
        assert len(result) == 1
        assert result[0] == text

    def test_long_text_split_into_chunks(self):
        """长文本按 500 字分段"""
        # 创建一个 1200 字的文本
        text = "测" * 1200
        result = split_by_length(text)
        assert len(result) == 3  # 500 + 500 + 200

    def test_overlap_between_chunks(self):
        """相邻段有 50 字重叠"""
        # 创建一个 600 字的文本，确保有 2 段且有重叠
        text = "测" * 600
        result = split_by_length(text)
        assert len(result) == 2
        # 两段之和 > 600 （因为有重叠）
        total = sum(len(s) for s in result)
        assert total > 600

    def test_custom_size_and_overlap(self):
        """自定义 size 和 overlap"""
        text = "A" * 200
        result = split_by_length(text, size=80, overlap=10)
        assert len(result) == 3  # 80 + 80 + 40

    def test_empty_returns_empty(self):
        """空文本返回空列表"""
        result = split_by_length("")
        assert result == []


class TestChunk:
    """入口函数：三段式降级"""

    def test_empty(self):
        """空文本返回空列表"""
        assert chunk("") == []
        assert chunk("   ") == []
        assert chunk("\n\n") == []

    def test_heading_first(self):
        """标题优先于段落"""
        text = """第一章 测试
内容内容内容

## 二级标题
更多内容"""
        result = chunk(text)
        # 应该按标题分
        assert len(result) >= 2

    def test_fallback_to_paragraph(self):
        """无标题时按段落分段"""
        text = "这是第一段内容，足够长超过二十个字以保证不被过滤掉。\n\n这是第二段内容，也足够长超过二十个字以保证不被过滤掉。"
        result = chunk(text)
        assert len(result) == 2

    def test_fallback_to_length(self):
        """无标题无段落时按长度兜底"""
        text = "短文本。"
        result = chunk(text)
        assert len(result) == 1

    def test_long_text_fallback_to_length(self):
        """无标题无段落的长文本按长度兜底"""
        text = "无标题" + "，无段落分隔。" * 100
        result = chunk(text)
        assert len(result) >= 1
        # 确保每个分段不超过 CHUNK_SIZE + overlap
        max_len = CHUNK_SIZE + OVERLAP_SIZE
        for seg in result:
            assert len(seg) <= max_len
