# 文档智能入库与索引管理系统 实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 subagent-driven-development（推荐）或 executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 实现文档上传、解析、分段、向量化、HNSW 索引、文档 CRUD 和检索的完整系统，替换现有的 8 条硬编码政策文档。

**架构：** API 接收请求 → Manager 编排 → Parser 解析文件 → Chunker 分段文本 → Indexer 向量化+索引 → ChromaDB 存储。PolicyAgent 检索从旧的 VectorStore 切换到 DocManager。

**技术栈：** FastAPI, PyMuPDF, python-docx, pytesseract, ChromaDB, BAAI/bge-small-zh-v1.5

---

## 文件结构

```
创建：
  src/credit_review/docs/
    ├── __init__.py
    ├── parser.py         # 文件解析（PDF/Word/TXT/图片 → 文本）
    ├── chunker.py        # 智能分段
    └── indexer.py        # HNSW 索引管理 + 检索
  src/credit_review/docs_manager.py  # Manager 编排层
  src/credit_review/models/docs.py   # 文档数据模型

修改：
  src/api.py              # 新增 /docs/* 端点
  src/credit_review/agents/policy_agent.py  # VectorStore → DocManager
```

---

### 任务 1：文档数据模型

**文件：**
- 创建：`src/credit_review/models/docs.py`

**数据模型定义：**

```python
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
```

---

### 任务 2：Parser — 文件解析

**文件：**
- 创建：`src/credit_review/docs/parser.py`

**魔数检测 & 解析逻辑：**

```python
"""文件解析 — 支持 PDF/Word/TXT/图片 → 文本"""
import os
import chardet


MAGIC_PATTERNS = {
    b"%PDF": "pdf",
    b"\x50\x4B\x03\x04": "docx",  # ZIP header (docx/xlsx/pptx)
    b"\xD0\xCF\x11\xE0": "doc",   # OLE2 (old doc)
}


def detect_file_type(file_path: str) -> str | None:
    """通过魔数检测文件类型"""
    with open(file_path, "rb") as f:
        header = f.read(8)
    for magic, ftype in MAGIC_PATTERNS.items():
        if header.startswith(magic):
            return ftype
    # 如果不是已知魔数，检查扩展名
    ext = os.path.splitext(file_path)[1].lower()
    return {"txt": "txt", "md": "md", "png": "image", "jpg": "image",
            "jpeg": "image", "bmp": "image"}.get(ext)


def parse_pdf(file_path: str) -> str:
    """PyMuPDF 解析 PDF"""
    import fitz
    doc = fitz.open(file_path)
    texts = []
    for page in doc:
        texts.append(page.get_text())
    return "\n\n".join(texts)


def parse_docx(file_path: str) -> str:
    """python-docx 解析 Word"""
    from docx import Document
    doc = Document(file_path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def parse_txt(file_path: str) -> str:
    """自动检测编码后读取文本"""
    with open(file_path, "rb") as f:
        raw = f.read()
    enc = chardet.detect(raw)["encoding"] or "utf-8"
    return raw.decode(enc, errors="replace")


def parse_image(file_path: str) -> str:
    """Tesseract OCR 识别图片文字"""
    import pytesseract
    from PIL import Image
    return pytesseract.image_to_string(Image.open(file_path), lang="chi_sim+eng")


def parse(file_path: str) -> str:
    """自动检测类型并解析文件"""
    ftype = detect_file_type(file_path)
    if ftype == "pdf":
        return parse_pdf(file_path)
    elif ftype == "docx":
        return parse_docx(file_path)
    elif ftype in ("txt", "md"):
        return parse_txt(file_path)
    elif ftype == "image":
        return parse_image(file_path)
    raise ValueError(f"不支持的文件类型: {ftype} (仅支持 PDF/Word/TXT/MD/图片)")
```

---

### 任务 3：Chunker — 智能分段

**文件：**
- 创建：`src/credit_review/docs/chunker.py`

**三段式分段 + 重叠窗口：**

```python
"""智能分段 — 按标题 → 段落 → 长度三段式降级"""
import re


CHUNK_SIZE = 500       # 字
OVERLAP_SIZE = 50      # 重叠窗口


def split_by_headings(text: str) -> list[str]:
    """按标题分段：匹配 ##、第X章、第X条、第X节"""
    pattern = r'(^|\n)(#{1,3}\s+|第[一二三四五六七八九十\d]+[章节条节])'
    splits = re.split(pattern, text)
    # splits 包含交替的分隔符和内容，合并
    result = []
    i = 1 if text.startswith("#") or re.match(r'^第', text) else 0
    while i < len(splits):
        if i + 1 < len(splits):
            result.append((splits[i] + splits[i + 1]).strip())
            i += 2
        else:
            result.append(splits[i].strip())
            i += 1
    # 如果没有成功分段（长度接近原文本），返回空列表
    if len(result) <= 1:
        return []
    return [s for s in result if len(s) > 20]


def split_by_paragraphs(text: str) -> list[str]:
    """按段落分段（双换行符）"""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return [p for p in paragraphs if len(p) > 20]


def split_by_length(text: str, size: int = CHUNK_SIZE, overlap: int = OVERLAP_SIZE) -> list[str]:
    """按长度兜底分段"""
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end].strip())
        start += size - overlap
    return [c for c in chunks if len(c) > 10]


def chunk(text: str) -> list[str]:
    """智能分段：优先按标题 → 次优按段落 → 兜底按长度"""
    if not text or not text.strip():
        return []

    # 1. 按标题分段
    chunks = split_by_headings(text)
    if chunks:
        return chunks

    # 2. 按段落分段
    chunks = split_by_paragraphs(text)
    if chunks:
        return chunks

    # 3. 按长度分段
    return split_by_length(text)
```

---

### 任务 4：Indexer — HNSW 索引 + 检索

**文件：**
- 创建：`src/credit_review/docs/indexer.py`

**ChromaDB + HNSW 封装：**

```python
"""索引管理 — 向量化 + HNSW 索引 + 检索"""
import os
import uuid
from datetime import datetime
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction


COLLECTION_NAME = "doc_policies"


class Indexer:
    """文档索引管理器"""

    def __init__(self, persist_directory: str | None = None):
        if persist_directory is None:
            persist_directory = os.path.join(
                os.path.dirname(__file__), "..", "..", "data", "policy_vectors"
            )
        self.persist_directory = persist_directory
        os.makedirs(persist_directory, exist_ok=True)
        self._collection = None

    def _get_embedding(self):
        try:
            return SentenceTransformerEmbeddingFunction(
                model_name="BAAI/bge-small-zh-v1.5"
            )
        except Exception:
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
            return DefaultEmbeddingFunction()

    def _get_collection(self):
        if self._collection is not None:
            return self._collection
        client = chromadb.PersistentClient(path=self.persist_directory)
        try:
            self._collection = client.get_collection(
                name=COLLECTION_NAME,
                embedding_function=self._get_embedding(),
            )
        except ValueError:
            self._collection = client.create_collection(
                name=COLLECTION_NAME,
                embedding_function=self._get_embedding(),
                metadata={
                    "hnsw:space": "cosine",
                    "hnsw:M": 32,
                    "hnsw:construction_ef": 200,
                    "hnsw:search_ef": 100,
                },
            )
        return self._collection

    def index(self, doc_id: str, texts: list[str], metadatas: list[dict] | None = None):
        """将分段文本写入向量库"""
        col = self._get_collection()
        ids = [f"chunk_{doc_id}_{i:04d}" for i in range(len(texts))]
        col.add(ids=ids, documents=texts, metadatas=metadatas)

    def delete_by_doc_id(self, doc_id: str):
        """删除某文档的所有分段"""
        col = self._get_collection()
        col.delete(where={"doc_id": doc_id})

    def search(self, query: str, k: int = 3) -> list[dict]:
        """检索相关分段，返回 {id, text, score, metadata}"""
        col = self._get_collection()
        results = col.query(query_texts=[query], n_results=k)
        output = []
        if results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                output.append({
                    "id": doc_id,
                    "text": results["documents"][0][i] if results["documents"] else "",
                    "score": 1 - (results["distances"][0][i] if results.get("distances") else 0),
                    "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                })
        return output

    def count(self) -> int:
        """返回向量总数"""
        return self._get_collection().count()

    def reindex(self):
        """全量重建 HNSW 索引"""
        # 导出所有数据
        col = self._get_collection()
        all_data = col.get()

        # 新建临时 collection
        client = chromadb.PersistentClient(path=self.persist_directory)
        temp_name = f"{COLLECTION_NAME}_rebuild"
        try:
            client.delete_collection(temp_name)
        except ValueError:
            pass
        temp_col = client.create_collection(
            name=temp_name,
            embedding_function=self._get_embedding(),
            metadata={"hnsw:space": "cosine", "hnsw:M": 32,
                      "hnsw:construction_ef": 200, "hnsw:search_ef": 100},
        )

        # 分批导入
        batch_size = 5000
        for i in range(0, len(all_data["ids"]), batch_size):
            temp_col.add(
                ids=all_data["ids"][i:i + batch_size],
                embeddings=all_data["embeddings"][i:i + batch_size],
                documents=all_data["documents"][i:i + batch_size],
                metadatas=all_data["metadatas"][i:i + batch_size],
            )

        # 原子切换
        client.delete_collection(COLLECTION_NAME)
        temp_col.name = COLLECTION_NAME
        self._collection = temp_col
```

---

### 任务 5：DocManager — 编排层

**文件：**
- 创建：`src/credit_review/docs_manager.py`

```python
"""文档管理编排层 — 供 API 调用"""
import os
import uuid
from datetime import datetime

from src.credit_review.docs.parser import parse, detect_file_type
from src.credit_review.docs.chunker import chunk
from src.credit_review.docs.indexer import Indexer
from src.credit_review.models.docs import DocInfo, SearchResult


class DocManager:
    """文档管理器：上传/更新/删除/列表/检索/重建索引"""

    def __init__(self):
        self.indexer = Indexer()
        self._docs: dict[str, DocInfo] = {}  # 内存注册表（MVP 简化）

    def upload(self, filename: str, file_path: str) -> DocInfo:
        """上传并入库"""
        doc_type = detect_file_type(file_path) or "unknown"
        doc_id = str(uuid.uuid4())[:8]

        # 解析 → 分段
        text = parse(file_path)
        chunks = chunk(text)

        # 索引
        metadatas = [{"doc_id": doc_id, "chunk_index": i, "doc_type": doc_type}
                     for i in range(len(chunks))]
        self.indexer.index(doc_id, chunks, metadatas)

        info = DocInfo(
            id=doc_id, filename=filename, doc_type=doc_type,
            file_size=os.path.getsize(file_path), chunk_count=len(chunks),
            created_at=datetime.now(), updated_at=datetime.now(),
        )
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
        """文档列表"""
        start = (page - 1) * size
        return list(self._docs.values())[start:start + size]

    def get(self, doc_id: str) -> DocInfo | None:
        return self._docs.get(doc_id)

    def search(self, query: str, k: int = 3) -> list[SearchResult]:
        """检索分段"""
        results = self.indexer.search(query, k)
        return [SearchResult(
            chunk_id=r["id"], doc_id=r["metadata"].get("doc_id", ""),
            text=r["text"], score=round(r["score"], 4),
            doc_type=r["metadata"].get("doc_type", ""),
        ) for r in results]

    def reindex(self) -> dict:
        """重建索引"""
        before = self.indexer.count()
        self.indexer.reindex()
        after = self.indexer.count()
        return {"before": before, "after": after}

    def stats(self) -> dict:
        return {"total_docs": len(self._docs), "total_chunks": self.indexer.count()}


# 全局单例
doc_manager = DocManager()
```

---

### 任务 6：API 端点

**文件：**
- 修改：`src/api.py`

api.py 新增：

```python
from src.credit_review.docs_manager import doc_manager

class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    chunk_count: int
    message: str

@app.post("/docs/upload", response_model=UploadResponse)
async def upload_doc(file: UploadFile = File(...)):
    """上传文档并入库"""
    import tempfile
    if file.filename is None:
        raise HTTPException(400, "文件名不能为空")
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in (".pdf", ".docx", ".doc", ".txt", ".md", ".png", ".jpg", ".jpeg"):
        raise HTTPException(400, f"不支持的文件类型: {ext}")

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, doc_manager.upload, file.filename, tmp_path)
        return UploadResponse(doc_id=info.id, filename=info.filename,
                              chunk_count=info.chunk_count, message="上传成功")
    finally:
        os.unlink(tmp_path)


@app.put("/docs/{doc_id}", response_model=UploadResponse)
async def update_doc(doc_id: str, file: UploadFile = File(...)):
    """更新文档（删旧+重新上传）"""
    import tempfile
    if file.filename is None:
        raise HTTPException(400, "文件名不能为空")
    ext = os.path.splitext(file.filename)[1].lower()

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        loop = asyncio.get_event_loop()
        # 删旧的
        await loop.run_in_executor(None, doc_manager.delete, doc_id)
        # 重新上传
        info = await loop.run_in_executor(None, doc_manager.upload, file.filename, tmp_path)
        return UploadResponse(doc_id=info.id, filename=info.filename,
                              chunk_count=info.chunk_count, message="更新成功")
    finally:
        os.unlink(tmp_path)


@app.delete("/docs/{doc_id}")
async def delete_doc(doc_id: str):
    loop = asyncio.get_event_loop()
    ok = await loop.run_in_executor(None, doc_manager.delete, doc_id)
    if not ok:
        raise HTTPException(404, "文档不存在")
    return {"message": "删除成功", "doc_id": doc_id}


@app.get("/docs")
async def list_docs(page: int = 1, size: int = 20):
    return {"docs": doc_manager.list(page, size), "total": len(doc_manager.list())}


@app.get("/docs/{doc_id}")
async def get_doc(doc_id: str):
    info = doc_manager.get(doc_id)
    if not info:
        raise HTTPException(404, "文档不存在")
    return info


@app.post("/docs/search")
async def search_docs(data: dict):
    query = data.get("query", "")
    k = data.get("k", 3)
    results = doc_manager.search(query, k)
    return {"results": [r.dict() for r in results]}


@app.post("/docs/reindex")
async def reindex():
    result = doc_manager.reindex()
    return {"message": "重建完成", **result}


@app.get("/docs/stats")
async def doc_stats():
    return doc_manager.stats()
```

---

### 任务 7：PolicyAgent 切换

**文件：**
- 修改：`src/credit_review/agents/policy_agent.py`

修改 `_search_policies()` 方法：

```python
# 改前
from src.credit_review.rag.vector_store import VectorStore

def _search_policies(self, application):
    vs = VectorStore()
    vs.initialize()
    query = f"{application['loan_purpose']} 贷款 {application['loan_amount']} 元 政策"
    return vs.search(query, k=3)


# 改后
from src.credit_review.docs_manager import doc_manager

def _search_policies(self, application):
    query = f"{application['loan_purpose']} 贷款 {application['loan_amount']} 元 政策"
    results = doc_manager.search(query, k=3)
    return [r.text for r in results]
```

---

### 任务 8：依赖安装

```bash
pip install PyMuPDF python-docx pytesseract pillow chardet
# Tesseract OCR 引擎（Windows 需单独下载安装）
# 下载：https://github.com/UB-Mannheim/tesseract/wiki
# 安装时勾选中文语言包
```
