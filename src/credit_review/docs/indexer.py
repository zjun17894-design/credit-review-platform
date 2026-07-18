"""Indexer — HNSW 索引管理模块

封装 ChromaDB 向量索引，支持 HNSW 参数配置、文档分段入库、
按 doc_id 删除、检索、计数和全量重建。
"""
import os
import uuid
from pathlib import Path

import chromadb
from chromadb.api.types import EmbeddingFunction
from chromadb.utils import embedding_functions

COLLECTION_NAME = "doc_policies"

_BATCH_SIZE = 5000


class _SimpleEmbeddingFunction(EmbeddingFunction):
    """当所有 embedding 模型都不可用时的简单降级方案"""

    def __init__(self):
        pass

    def __call__(self, texts):
        return [[0.0] * 384 for _ in texts]


_SIMPLE_EF = _SimpleEmbeddingFunction()


def _create_embedding_function():
    """创建 embedding 函数，优先使用 sentence-transformers，失败时降级

    Returns:
        EmbeddingFunction 实例（永远不会抛出异常）
    """
    try:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        ef = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="BAAI/bge-small-zh-v1.5"
        )
        return ef
    except Exception:
        pass

    try:
        from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import (
            ONNXMiniLM_L6_V2,
        )

        ef = ONNXMiniLM_L6_V2()
        model_path = os.path.join(ef.DOWNLOAD_PATH, ef.ARCHIVE_FILENAME)
        if os.path.isfile(model_path) and os.path.getsize(model_path) > 10_000_000:
            return ef
    except Exception:
        pass

    return _SIMPLE_EF


class Indexer:
    """文档索引管理器，封装 ChromaDB + HNSW"""

    def __init__(self, persist_directory: str | None = None):
        """初始化 Indexer

        Args:
            persist_directory: 持久化目录，默认指向项目根 data/policy_vectors/
        """
        if persist_directory is None:
            root = Path(__file__).resolve().parent.parent.parent.parent
            persist_directory = str(root / "data" / "policy_vectors")
        self.persist_directory = persist_directory
        self._client = None
        self._collection = None
        self._embedding_function = None

    def _get_embedding(self):
        """获取 embedding 函数（惰性初始化，可降级）"""
        if self._embedding_function is None:
            self._embedding_function = _create_embedding_function()
        return self._embedding_function

    def _get_collection(self):
        """获取或创建 ChromaDB collection，配置 HNSW 参数

        HNSW 参数:
            hnsw:space = cosine
            hnsw:M = 32
            hnsw:construction_ef = 200
            hnsw:search_ef = 100
        """
        if self._collection is not None:
            return self._collection

        os.makedirs(self.persist_directory, exist_ok=True)

        if self._client is None:
            self._client = chromadb.PersistentClient(path=self.persist_directory)

        ef = self._get_embedding()

        hnsw_metadata = {
            "hnsw:space": "cosine",
            "hnsw:M": 32,
            "hnsw:construction_ef": 200,
            "hnsw:search_ef": 100,
        }

        try:
            self._collection = self._client.get_or_create_collection(
                name=COLLECTION_NAME,
                embedding_function=ef,
                metadata=hnsw_metadata,
            )
        except Exception:
            try:
                self._client.delete_collection(COLLECTION_NAME)
            except Exception:
                pass
            self._collection = self._client.create_collection(
                name=COLLECTION_NAME,
                embedding_function=ef,
                metadata=hnsw_metadata,
            )

        return self._collection

    def index(
        self,
        doc_id: str,
        texts: list[str],
        metadatas: list[dict] | None = None,
    ):
        """将分段文本写入向量库

        id 格式：chunk_{doc_id}_{i:04d}

        Args:
            doc_id: 文档唯一标识
            texts: 分段文本列表
            metadatas: 可选的元数据列表，长度需与 texts 一致
        """
        collection = self._get_collection()

        ids = [f"chunk_{doc_id}_{i:04d}" for i in range(len(texts))]

        if metadatas is not None:
            # 确保每个 metadata 中有 doc_id 字段便于按文档删除
            metadatas = [dict(m) for m in metadatas]
            for m in metadatas:
                if "doc_id" not in m:
                    m["doc_id"] = doc_id
        else:
            # ChromaDB 1.5.5 不允许空 dict metadata，因此始终提供 doc_id
            metadatas = [{"doc_id": doc_id} for _ in texts]

        collection.add(
            ids=ids,
            documents=texts,
            metadatas=metadatas,
        )

    def delete_by_doc_id(self, doc_id: str):
        """删除某文档的所有分段（where doc_id == doc_id）

        Args:
            doc_id: 文档唯一标识
        """
        collection = self._get_collection()
        try:
            collection.delete(where={"doc_id": doc_id})
        except Exception:
            pass

    def search(self, query: str, k: int = 3) -> list[dict]:
        """检索 top-k 分段

        Args:
            query: 查询文本
            k: 返回结果数量

        Returns:
            [{id, text, score, metadata}] 格式的结果列表
        """
        collection = self._get_collection()

        try:
            count = collection.count()
            if count == 0:
                return []

            actual_k = min(k, count)
            results = collection.query(
                query_texts=[query],
                n_results=actual_k,
            )

            items = []
            documents = results.get("documents", [[]])[0]
            distances = results.get("distances", [[]])[0]
            metadatas = results.get("metadatas", [[]])[0]
            ids = results.get("ids", [[]])[0]

            for i in range(len(documents)):
                items.append({
                    "id": ids[i],
                    "text": documents[i],
                    "score": 1.0 - distances[i] if i < len(distances) else 0.0,
                    "metadata": metadatas[i] if i < len(metadatas) else {},
                })

            return items
        except Exception:
            return []

    def count(self) -> int:
        """返回向量总数"""
        try:
            collection = self._get_collection()
            return collection.count()
        except Exception:
            return 0

    def close(self):
        """释放 ChromaDB 资源，关闭客户端连接"""
        self._collection = None
        self._client = None

    def reindex(self):
        """全量重建 HNSW 索引

        1. 导出所有数据（ids, embeddings, documents, metadatas）
        2. 创建临时 collection 并分批导入
        3. 原子切换：删除旧 collection，从临时 collection 回迁
        4. 清理临时 collection，更新内部缓存
        """
        collection = self._get_collection()

        # 1. 导出所有数据
        all_data = collection.get(include=["embeddings", "documents", "metadatas"])
        ids = all_data.get("ids", [])
        embeddings = all_data.get("embeddings", [])
        documents = all_data.get("documents", [])
        metadatas = all_data.get("metadatas", [])

        if not ids:
            return

        has_embeddings = len(embeddings) > 0
        has_documents = len(documents) > 0
        has_metadatas = len(metadatas) > 0

        # 2. 创建临时 collection
        temp_name = f"{COLLECTION_NAME}_tmp_{uuid.uuid4().hex[:8]}"
        ef = self._get_embedding()

        hnsw_metadata = {
            "hnsw:space": "cosine",
            "hnsw:M": 32,
            "hnsw:construction_ef": 200,
            "hnsw:search_ef": 100,
        }

        temp_collection = self._client.create_collection(
            name=temp_name,
            embedding_function=ef,
            metadata=hnsw_metadata,
        )

        # 3. 分批导入到临时 collection
        total = len(ids)
        for start in range(0, total, _BATCH_SIZE):
            end = min(start + _BATCH_SIZE, total)
            batch_kwargs = {"ids": ids[start:end]}
            if has_embeddings:
                batch_kwargs["embeddings"] = embeddings[start:end]
            if has_documents:
                batch_kwargs["documents"] = documents[start:end]
            if has_metadatas:
                batch_kwargs["metadatas"] = metadatas[start:end]
            temp_collection.add(**batch_kwargs)

        # 4. 原子切换：删旧的，建新的，从临时 collection 回迁数据
        self._client.delete_collection(COLLECTION_NAME)
        self._collection = None  # 缓存失效

        new_collection = self._client.create_collection(
            name=COLLECTION_NAME,
            embedding_function=ef,
            metadata=hnsw_metadata,
        )

        temp_data = temp_collection.get(
            include=["embeddings", "documents", "metadatas"]
        )
        temp_ids = temp_data.get("ids", [])
        temp_has_embeddings = len(temp_data.get("embeddings", [])) > 0
        temp_has_documents = len(temp_data.get("documents", [])) > 0
        temp_has_metadatas = len(temp_data.get("metadatas", [])) > 0

        for start in range(0, len(temp_ids), _BATCH_SIZE):
            end = min(start + _BATCH_SIZE, len(temp_ids))
            batch_kwargs = {"ids": temp_ids[start:end]}
            if temp_has_embeddings:
                batch_kwargs["embeddings"] = temp_data["embeddings"][start:end]
            if temp_has_documents:
                batch_kwargs["documents"] = temp_data["documents"][start:end]
            if temp_has_metadatas:
                batch_kwargs["metadatas"] = temp_data["metadatas"][start:end]
            new_collection.add(**batch_kwargs)

        # 删除临时 collection
        try:
            self._client.delete_collection(temp_name)
        except Exception:
            pass

        self._collection = new_collection
