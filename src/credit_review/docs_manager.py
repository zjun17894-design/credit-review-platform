"""文档管理编排层 — 串联 Parser → Chunker → Indexer（注册表从 ChromaDB 恢复）"""
from __future__ import annotations

import os
import uuid
from datetime import datetime

from src.credit_review.docs.parser import parse, detect_file_type
from src.credit_review.docs.chunker import chunk
from src.credit_review.docs.indexer import Indexer
from src.credit_review.models.docs import DocInfo, SearchResult


class DocManager:
    """文档管理器（注册表从 ChromaDB 恢复）"""

    def __init__(self):
        self.indexer = Indexer()
        self._rebuild_registry()

    def _rebuild_registry(self):
        """从 ChromaDB 恢复文档注册表"""
        self._docs: dict[str, DocInfo] = {}
        try:
            col = self.indexer._get_collection()
            all_data = col.get(limit=10000)
            if not all_data["ids"]:
                return
            doc_map: dict[str, dict] = {}
            for i, cid in enumerate(all_data["ids"]):
                parts = cid.split("_")
                if len(parts) >= 2:
                    doc_id = parts[1]
                    meta = (all_data["metadatas"] or [{}] * len(all_data["ids"]))[i] or {}
                    if doc_id not in doc_map:
                        doc_map[doc_id] = {
                            "doc_type": meta.get("doc_type", ""),
                            "filename": meta.get("filename", ""),
                            "chunk_count": 0,
                        }
                    doc_map[doc_id]["chunk_count"] += 1
            for doc_id, info in doc_map.items():
                self._docs[doc_id] = DocInfo(
                    id=doc_id, filename=info["filename"], doc_type=info["doc_type"],
                    file_size=0, chunk_count=info["chunk_count"],
                    created_at=datetime.now(), updated_at=datetime.now(),
                )
        except Exception:
            pass

    def upload(self, filename: str, file_path: str) -> DocInfo:
        """上传文档：解析 → 分段 → 索引，返回 DocInfo"""
        doc_type = detect_file_type(file_path) or "unknown"
        doc_id = str(uuid.uuid4())[:8]

        text = parse(file_path)
        chunks = chunk(text)
        if not chunks:
            raise ValueError("文件内容无法分段")

        metadatas = [{"doc_id": doc_id, "chunk_index": i, "doc_type": doc_type, "filename": filename} for i in range(len(chunks))]
        self.indexer.index(doc_id, chunks, metadatas)

        info = DocInfo(id=doc_id, filename=filename, doc_type=doc_type, file_size=os.path.getsize(file_path), chunk_count=len(chunks), created_at=datetime.now(), updated_at=datetime.now())
        self._docs[doc_id] = info
        return info

    def delete(self, doc_id: str) -> bool:
        """删除文档"""
        if doc_id not in self._docs:
            return False
        self.indexer.delete_by_doc_id(doc_id)
        del self._docs[doc_id]
        return True

    def list(self, page: int = 1, size: int = 20) -> list[DocInfo]:
        start = (page - 1) * size
        all_docs = list(self._docs.values())
        return all_docs[start:start + size]

    def get(self, doc_id: str) -> DocInfo | None:
        return self._docs.get(doc_id)

    def search(self, query: str, k: int = 3) -> list[SearchResult]:
        results = self.indexer.search(query, k)
        return [SearchResult(chunk_id=r["id"], doc_id=r["metadata"].get("doc_id", ""), text=r["text"], score=round(r["score"], 4), doc_type=r["metadata"].get("doc_type", "")) for r in results]

    def reindex(self) -> dict:
        before = self.indexer.count()
        self.indexer.reindex()
        after = self.indexer.count()
        return {"before": before, "after": after}

    def stats(self) -> dict:
        return {"total_docs": len(self._docs), "total_chunks": self.indexer.count()}


doc_manager = DocManager()
