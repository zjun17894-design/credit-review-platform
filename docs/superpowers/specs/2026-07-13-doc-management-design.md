# 文档智能入库与索引管理系统 — 规格说明

> 为 RAG 政策库提供完整的文档上传、解析、分段、向量化、HNSW 索引、文档 CRUD 管理。

---

## 1. 架构

```
API (api.py)
  ↓ HTTP
DocManager (manager.py)        ← 编排层
  ├── parser.py   文件 → 文本
  ├── chunker.py  文本 → 片段
  └── indexer.py  片段 → 向量 + HNSW 索引
```

**原则：** API 只做接收请求和返回响应，业务逻辑在 Manager 中编排，parser/chunker/indexer 各司其职。

## 2. 模块职责

### 2.1 parser.py — 文件解析

| 类型 | 方案 | 依赖 |
|------|------|------|
| PDF | PyMuPDF (fitz) — 文本+表格双层提取 | `PyMuPDF` |
| Word | python-docx — 保留标题层级 | `python-docx` |
| TXT / Markdown | 直接读取 — chardet 自动检测编码 | `chardet` |
| 图片 | Tesseract OCR — 中英文识别 | `pytesseract` + Tesseract 引擎 |

**魔数检测：** 读文件头 4-8 字节判断真实类型，不依赖后缀名。

### 2.2 chunker.py — 智能分段

三段式降级策略：

1. **优先按标题分段** — 匹配 `##`、`第X章`、`第X条`、`第X节`
2. **次优按段落分段** — 双换行符 `\n\n`
3. **兜底按长度分段** — 500 字/段

相邻 chunk 重叠 50 字窗口，防止语义断裂。

### 2.3 indexer.py — 索引管理

**集合参数（ChromaDB 创建时配置）：**

```python
metadata = {
    "hnsw:space": "cosine",
    "hnsw:M": 32,
    "hnsw:construction_ef": 200,
    "hnsw:search_ef": 100,
}
```

**数据模型（每个 chunk）：**

| ChromaDB 字段 | 说明 |
|--------------|------|
| `id` | `chunk_{doc_id}_{index}` |
| `embedding` | 384 维向量 |
| `document` | 分段文本 |
| `metadata.source_doc_id` | 所属文档 ID |
| `metadata.chunk_index` | 分段序号 |
| `metadata.doc_type` | 原文件类型 |
| `metadata.title` | 所属标题（如有） |

**重建触发条件：**
- 单次新增 > 10,000 条
- 累计删除占比 > 20%

**重建流程：** 新 collection 分批导入（5,000 条/批）→ 验证 → 原子切换。

### 2.4 manager.py — 编排

```python
class DocManager:
    def upload(self, file: UploadFile) -> DocInfo
    def update(self, doc_id: str, file: UploadFile) -> DocInfo
    def delete(self, doc_id: str)
    def get(self, doc_id: str) -> DocInfo | None
    def list(self, page: int, size: int) -> list[DocInfo]
    def search(self, query: str, k: int) -> list[SearchResult]
    def reindex(self) -> dict
```

**update 流程：**
1. `indexer.delete_by_doc_id(doc_id)` — 精准删除该文档所有 chunk（HNSW 自动维护）
2. `parser.parse(file)` → text
3. `chunker.chunk(text)` → chunks
4. `indexer.index(chunks, doc_id=doc_id)` — 新增 chunk（HNSW 自动扩展）
5. 更新文档元数据

**注意：** 更新不会触发全量重建，只有达到重建阈值时才会触发。

## 3. API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/docs/upload` | 上传文件 |
| `PUT` | `/docs/{doc_id}` | 更新文档 |
| `DELETE` | `/docs/{doc_id}` | 删除文档 |
| `GET` | `/docs` | 文档列表 |
| `GET` | `/docs/{doc_id}` | 文档详情 |
| `POST` | `/docs/search` | 检索测试 |
| `POST` | `/docs/reindex` | 重建索引 |
| `GET` | `/docs/stats` | 索引统计（总数、碎片率） |

## 4. 集成到现有系统

**废弃存量政策文档：** 系统上线后，现有 `VectorStore.get_default_policies()` 的 8 条硬编码政策不再使用。政策文档全部通过 `POST /docs/upload` 上传管理。

**PolicyAgent 检索适配：** 检索接口 `VectorStore.search()` 改为指向新的 `DocManager.search()`，实现无缝切换。

## 5. 文件结构

```
src/credit_review/docs/
├── __init__.py
├── parser.py
├── chunker.py
└── indexer.py
src/credit_review/manager.py     ← 不在 docs/ 下，直接作为顶层模块
```

## 6. 错误处理

| 场景 | 处理方式 |
|------|---------|
| 不支持的文件类型 | 返回 400 + 支持类型列表 |
| 解析失败 | 返回 error，不污染已入库数据 |
| 文件过大（> 50MB） | 拒绝，返回 413 |
| update 第 2 步解析失败 | 不执行第 3 步，旧数据保持不变 |
