"""Test document management data models."""
import pytest
from datetime import datetime

from src.credit_review.models.docs import DocInfo, ChunkInfo, SearchResult


class TestDocInfo:
    def test_minimal(self):
        d = DocInfo(id="d1", filename="a.pdf", doc_type="pdf", file_size=100)
        assert d.id == "d1"
        assert d.chunk_count == 0
        assert d.tags == []

    def test_full(self):
        now = datetime(2025, 1, 1)
        d = DocInfo(
            id="d2",
            filename="report.docx",
            doc_type="docx",
            file_size=2048,
            chunk_count=5,
            tags=["finance", "2025"],
            created_at=now,
            updated_at=now,
        )
        assert d.chunk_count == 5
        assert "finance" in d.tags
        assert d.created_at == now

    def test_optional_dates_default_none(self):
        d = DocInfo(id="d3", filename="note.txt", doc_type="txt", file_size=50)
        assert d.created_at is None
        assert d.updated_at is None


class TestChunkInfo:
    def test_minimal(self):
        c = ChunkInfo(id="chunk_d1_0", doc_id="d1", text="hello", chunk_index=0)
        assert c.id == "chunk_d1_0"
        assert c.title == ""
        assert c.doc_type == ""

    def test_full(self):
        c = ChunkInfo(
            id="chunk_d2_3",
            doc_id="d2",
            text="some content",
            chunk_index=3,
            title="Introduction",
            doc_type="docx",
        )
        assert c.title == "Introduction"
        assert c.doc_type == "docx"


class TestSearchResult:
    def test_minimal(self):
        r = SearchResult(
            chunk_id="chunk_d1_0",
            doc_id="d1",
            text="matched text",
            score=0.95,
        )
        assert r.score == 0.95
        assert r.doc_type == ""
        assert r.title == ""

    def test_full(self):
        r = SearchResult(
            chunk_id="chunk_d2_1",
            doc_id="d2",
            text="another match",
            score=0.87,
            doc_type="pdf",
            title="Summary",
        )
        assert r.doc_type == "pdf"
        assert r.title == "Summary"

    def test_score_range(self):
        r = SearchResult(
            chunk_id="c1", doc_id="d1", text="x", score=1.0
        )
        assert r.score == 1.0
        r.score = 0.0
        assert r.score == 0.0
