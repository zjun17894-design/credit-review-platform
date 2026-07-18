"""文档管理编排层 — 供 API 调用，串联 Parser → Chunker → Indexer"""
from __future__ import annotations

import os
import uuid
from datetime import datetime

from src.credit_review.docs.parser import parse, detect_file_type
from src.credit_review.docs.chunker import chunk
from src.credit_review.docs.indexer import Indexer
from src.credit_review.models.docs import DocInfo, SearchResult


class DocManager:
    """文档管理器"""

    def __init__(self):
        self.indexer = Indexer()
        self._docs: dict[str, DocInfo] = {}  # 内存注册表（MVP 简化）

    def upload(self, filename: str, file_path: str) -> DocInfo:
        """上传文档：解析 → 分段 → 索引，返回 DocInfo"""
        # 1. 检测类型
        doc_type = detect_file_type(file_path) or "unknown"
        doc_id = str(uuid.uuid4())[:8]

        # 2. 解析 → 分段
        text = parse(file_path)
        chunks = chunk(text)
        if not chunks:
            raise ValueError("文件内容无法分段")

        # 3. 索引（为每个 chunk 附上 metadata）
        metadatas = [{
            "doc_id": doc_id,
            "chunk_index": i,
            "doc_type": doc_type,
            "filename": filename,
        } for i in range(len(chunks))]
        self.indexer.index(doc_id, chunks, metadatas)

        # 4. 注册
        info = DocInfo(
            id=doc_id, filename=filename, doc_type=doc_type,
            file_size=os.path.getsize(file_path), chunk_count=len(chunks),
            created_at=datetime.now(), updated_at=datetime.now(),
        )
        self._docs[doc_id] = info
        return info

    def update(self, doc_id: str, filename: str, file_path: str) -> DocInfo | None:
        """更新文档：删旧 → 重新上传，保持 doc_id 不变"""
        if doc_id not in self._docs:
            return None
        # 删旧的
        self.indexer.delete_by_doc_id(doc_id)
        # 用原 doc_id 重新上传
        doc_type = detect_file_type(file_path) or "unknown"
        text = parse(file_path)
        chunks = chunk(text)
        if not chunks:
            raise ValueError("文件内容无法分段")
        metadatas = [{"doc_id": doc_id, "chunk_index": i, "doc_type": doc_type, "filename": filename} for i in range(len(chunks))]
        self.indexer.index(doc_id, chunks, metadatas)
        info = DocInfo(
            id=doc_id, filename=filename, doc_type=doc_type,
            file_size=os.path.getsize(file_path), chunk_count=len(chunks),
            created_at=self._docs[doc_id].created_at, updated_at=datetime.now(),
        )
        self._docs[doc_id] = info
        return info

    def delete(self, doc_id: str) -> bool:
        """删除文档：从索引和注册表中移除"""
        if doc_id not in self._docs:
            return False
        self.indexer.delete_by_doc_id(doc_id)
        del self._docs[doc_id]
        return True

    def get(self, doc_id: str) -> DocInfo | None:
        return self._docs.get(doc_id)

    def list(self, page: int = 1, size: int = 20) -> list[DocInfo]:
        start = (page - 1) * size
        all_docs = list(self._docs.values())
        return all_docs[start:start + size]

    def search(self, query: str, k: int = 3) -> list[SearchResult]:
        """检索分段，返回 SearchResult 列表"""
        results = self.indexer.search(query, k)
        return [SearchResult(
            chunk_id=r["id"],
            doc_id=r["metadata"].get("doc_id", ""),
            text=r["text"],
            score=round(r["score"], 4),
            doc_type=r["metadata"].get("doc_type", ""),
        ) for r in results]

    def reindex(self) -> dict:
        before = self.indexer.count()
        self.indexer.reindex()
        after = self.indexer.count()
        return {"before": before, "after": after}

    def stats(self) -> dict:
        return {"total_docs": len(self._docs), "total_chunks": self.indexer.count()}


# 全局单例
doc_manager = DocManager()
