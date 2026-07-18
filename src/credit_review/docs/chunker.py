"""智能分段模块 — 三段式降级策略：按标题 → 按段落 → 按长度。

Usage:
    from src.credit_review.docs.chunker import chunk
    segments = chunk(long_text)
"""

import re

CHUNK_SIZE = 500       # 字
OVERLAP_SIZE = 50      # 重叠窗口

# 标题匹配正则：## 标题 / # 标题 / 第X章 / 第X条 / 第X节
_HEADING_PATTERN = re.compile(
    r"^(#{1,6}\s+|第[一二三四五六七八九十百千万\d]+[章节条]\s+)",
    re.MULTILINE,
)


def split_by_headings(text: str) -> list[str]:
    """按标题分段：匹配 ##、#、第X章、第X条、第X节，返回分段列表。

    如果结果只有一段（没找到标题），返回空列表，让调用者降级。
    """
    if not text or not text.strip():
        return []

    matches = list(_HEADING_PATTERN.finditer(text))
    if not matches:
        return []

    segments = []
    for i, match in enumerate(matches):
        start = match.start()
        # 下一段从下一个匹配开始，或到文本末尾
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        segment = text[start:end].strip()
        if segment:
            segments.append(segment)

    # 如果只有一段，说明没有有效标题，返回空让调用者降级
    if len(segments) <= 1:
        return []

    return segments


def split_by_paragraphs(text: str) -> list[str]:
    """按段落分段（双换行符 \\n\\n），返回分段列表。

    过滤掉少于 20 字的段落。
    如果没有有效段落，返回空列表，让调用者降级。
    """
    if not text or not text.strip():
        return []

    raw_paragraphs = re.split(r"\n\s*\n", text.strip())
    # 没有双换行符 → 不是段落文本，让调用者降级
    if len(raw_paragraphs) <= 1:
        return []

    segments = [p.strip() for p in raw_paragraphs if p.strip() and len(p.strip()) >= 20]

    if not segments:
        return []

    return segments


def split_by_length(text: str, size: int = CHUNK_SIZE, overlap: int = OVERLAP_SIZE) -> list[str]:
    """按长度兜底分段，相邻重叠 overlap 字。

    Args:
        text: 输入文本
        size: 每段最大字数（默认 CHUNK_SIZE）
        overlap: 相邻段重叠字数（默认 OVERLAP_SIZE）

    Returns:
        分段列表
    """
    if not text:
        return []

    if len(text) <= size:
        return [text]

    segments = []
    start = 0
    while start < len(text):
        end = start + size
        if end >= len(text):
            segments.append(text[start:].strip())
            break
        segments.append(text[start:end].strip())
        start += size - overlap

    return segments


def chunk(text: str) -> list[str]:
    """入口函数：优先按标题 → 次优按段落 → 兜底按长度。"""
    if not text or not text.strip():
        return []

    text = text.strip()

    # 1. 尝试按标题分段
    result = split_by_headings(text)
    if result:
        return result

    # 2. 尝试按段落分段
    result = split_by_paragraphs(text)
    if result:
        return result

    # 3. 兜底按长度分段
    return split_by_length(text)
