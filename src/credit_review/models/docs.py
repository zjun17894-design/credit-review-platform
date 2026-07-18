"""文档管理系统的 Pydantic 数据模型"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class DocInfo(BaseModel):
    """文档注册表记录"""
    id: str
    filename: str
    doc_type: str             # pdf / docx / txt / md / image
    file_size: int            # 字节
    chunk_count: int = 0
    tags: list[str] = []
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ChunkInfo(BaseModel):
    """文档分段的向量索引记录"""
    id: str                    # chunk_{doc_id}_{index}
    doc_id: str
    text: str
    chunk_index: int
    title: str = ""
    doc_type: str = ""


class SearchResult(BaseModel):
    """检索结果"""
    chunk_id: str
    doc_id: str
    text: str
    score: float               # 余弦相似度
    doc_type: str = ""
    title: str = ""
