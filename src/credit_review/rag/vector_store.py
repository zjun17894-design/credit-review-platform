"""ChromaDB 向量存储封装 — 贷款政策文档的向量检索"""
import os
import uuid
from pathlib import Path

import chromadb
from chromadb.api.types import EmbeddingFunction
from chromadb.utils import embedding_functions


class _SimpleEmbeddingFunction(EmbeddingFunction):
    """当所有 embedding 模型都不可用时的简单降级方案"""

    def __init__(self):
        pass

    def __call__(self, texts):
        # 统一返回 384 维零向量（与 bge-small-zh-v1.5 维度一致）
        return [[0.0] * 384 for _ in texts]


_SIMPLE_EF = _SimpleEmbeddingFunction()


def _create_embedding_function():
    """创建 embedding 函数，优先使用 sentence-transformers，失败时降级

    Returns:
        EmbeddingFunction 实例（永远不会抛出异常）
    """
    # 1. 优先尝试 SentenceTransformer（中文优化模型 bge-small-zh-v1.5）
    #    设置离线环境变量，避免 huggingface hub 网络超时（模型已本地缓存时仍会尝试联网）
    try:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        ef = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="BAAI/bge-small-zh-v1.5"
        )
        # SentenceTransformer 构造时不会下载模型，
        # 我们相信它可用（如果不可用，后续 add/query 会降级处理）
        return ef
    except Exception:
        pass

    # 2. 尝试 ChromaDB 的默认 ONNX embedding（all-MiniLM-L6-v2）
    #    先检查模型是否已缓存，避免触发网络下载
    try:
        from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import (
            ONNXMiniLM_L6_V2,
        )

        ef = ONNXMiniLM_L6_V2()
        # 检查 ONNX 模型文件是否已下载完整
        model_path = os.path.join(ef.DOWNLOAD_PATH, ef.ARCHIVE_FILENAME)
        if os.path.isfile(model_path) and os.path.getsize(model_path) > 10_000_000:
            return ef
        # 模型不存在或不完整，不触发下载，直接降级到简单 embedding
    except Exception:
        pass

    # 3. 最终降级：零向量 embedding（无网络依赖，始终可用）
    return _SIMPLE_EF


class VectorStore:
    """贷款政策文档的向量检索 — ChromaDB 封装"""

    def __init__(self, persist_directory=None, collection_name="loan_policies"):
        """初始化 VectorStore

        Args:
            persist_directory: 持久化目录，默认为项目根/data/policy_vectors/
            collection_name: ChromaDB collection 名称
        """
        if persist_directory is None:
            # 从 __file__ 向上找到项目根 (src/credit_review/rag/vector_store.py -> src -> 项目根)
            root = Path(__file__).resolve().parent.parent.parent.parent
            persist_directory = str(root / "data" / "policy_vectors")
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self._client = None
        self._collection = None
        self._embedding_function = None

    def initialize(self, policy_docs=None):
        """初始化 ChromaDB 客户端和 collection

        如果 collection 为空且有 policy_docs 则写入

        Args:
            policy_docs: 可选的政策文档列表，每项为 {"content": str, "metadata": dict}
        """
        # 创建持久化目录
        os.makedirs(self.persist_directory, exist_ok=True)

        # 初始化 embedding 函数（不触发模型下载）
        self._embedding_function = _create_embedding_function()

        # 创建客户端
        self._client = chromadb.PersistentClient(path=self.persist_directory)

        # 获取或创建 collection（使用 cosine 距离）
        try:
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                embedding_function=self._embedding_function,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception:
            # 如果 get_or_create 失败（如 metadata 冲突），先删除再创建
            try:
                self._client.delete_collection(self.collection_name)
            except Exception:
                pass
            self._collection = self._client.create_collection(
                name=self.collection_name,
                embedding_function=self._embedding_function,
                metadata={"hnsw:space": "cosine"},
            )

        # 如果 collection 为空且有 policy_docs，则写入
        if policy_docs:
            count = self._collection.count()
            if count == 0:
                try:
                    self._add_policy_docs(policy_docs)
                except Exception:
                    # embedding 模型调用失败（如下载中断），降级到简单 embedding 后重试
                    self._embedding_function = _SIMPLE_EF
                    self._recreate_collection()
                    self._add_policy_docs(policy_docs)

        return self

    def _recreate_collection(self):
        """删除并重建 collection（使用当前 embedding 函数）"""
        try:
            self._client.delete_collection(self.collection_name)
        except Exception:
            pass
        self._collection = self._client.create_collection(
            name=self.collection_name,
            embedding_function=self._embedding_function,
            metadata={"hnsw:space": "cosine"},
        )

    def _add_policy_docs(self, policy_docs):
        """批量添加政策文档到 collection"""
        ids = []
        documents = []
        metadatas = []
        for i, doc in enumerate(policy_docs):
            ids.append(f"policy_{i:04d}")
            documents.append(doc["content"])
            metadatas.append(doc.get("metadata", {}))

        self._collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )

    def search(self, query, k=3) -> list[str]:
        """检索相关政策条款

        降级策略：检索失败或相似度不足时返回默认政策文本

        Args:
            query: 查询文本
            k: 返回结果数量

        Returns:
            政策文本列表
        """
        # 如果 _collection 为 None，返回默认政策
        if self._collection is None:
            return [p["content"] for p in self.get_default_policies()[:k]]

        try:
            results = self._collection.query(
                query_texts=[query],
                n_results=k,
            )

            documents = results["documents"][0] if results.get("documents") else []
            distances = results["distances"][0] if results.get("distances") else []

            # 降级判定：以下情况返回默认政策
            # 1) 所有距离 >= 0.7（语义相似度不足）
            # 2) 所有距离 == 0.0（degenerate embedding，如零向量降级）
            if documents and distances:
                if all(d >= 0.7 for d in distances) or all(d < 1e-6 for d in distances):
                    return [p["content"] for p in self.get_default_policies()[:k]]

            return documents if documents else [p["content"] for p in self.get_default_policies()[:k]]
        except Exception:
            # 检索异常时降级到默认政策
            return [p["content"] for p in self.get_default_policies()[:k]]

    def add_policy(self, content, metadata=None):
        """添加单条政策文档

        Args:
            content: 政策文档内容
            metadata: 可选的元数据字典
        """
        if self._collection is None:
            return

        doc_id = f"policy_{uuid.uuid4().hex[:8]}"
        self._collection.add(
            ids=[doc_id],
            documents=[content],
            metadatas=[metadata or {}],
        )

    @staticmethod
    def get_default_policies() -> list[dict]:
        """返回 8 条默认政策文档（购房/购车/消费/教育，每种 2 条）

        Returns:
            list[dict]: 每项包含 content 和 metadata
        """
        return [
            {
                "content": "个人住房贷款（首套房）政策：贷款价值比(LTV)不得超过70%，"
                           "首付比例不低于30%，贷款期限最长不超过30年，"
                           "借款人年龄与贷款期限之和不超过70年。",
                "metadata": {"type": "house", "subtype": "first_house"},
            },
            {
                "content": "个人住房贷款（二套房）政策：贷款价值比(LTV)不得超过50%，"
                           "首付比例不低于50%，贷款利率在基准利率基础上上浮10%。",
                "metadata": {"type": "house", "subtype": "second_house"},
            },
            {
                "content": "个人住房贷款收入要求：借款人月收入需覆盖月供的2倍以上，"
                           "且连续工作满6个月。自雇人士需提供近12个月银行流水及纳税证明。",
                "metadata": {"type": "house", "subtype": "income_requirement"},
            },
            {
                "content": "个人汽车贷款（新车）政策：贷款价值比(LTV)不得超过80%，"
                           "首付比例不低于20%，贷款期限最长不超过5年。"
                           "新车贷款需提供购车合同及发票。",
                "metadata": {"type": "car", "subtype": "new_car"},
            },
            {
                "content": "个人汽车贷款（二手车）政策：贷款价值比(LTV)不得超过60%，"
                           "首付比例不低于20%，贷款期限最长不超过3年。"
                           "二手车贷款需提供评估报告及过户证明。",
                "metadata": {"type": "car", "subtype": "used_car"},
            },
            {
                "content": "个人消费贷款政策：单笔贷款额度不得超过借款人年收入的50%，"
                           "且最高不超过50万元。贷款期限最长不超过5年。"
                           "资金不得用于投资理财或购房。",
                "metadata": {"type": "consumer", "subtype": "consumer_loan"},
            },
            {
                "content": "个人消费贷款用途限制：贷款资金仅限用于个人消费，包括但不限于"
                           "装修、旅游、婚庆、医疗、教育等合法消费用途。"
                           "严禁将贷款资金用于购房、股票、基金等投资行为。",
                "metadata": {"type": "consumer", "subtype": "usage_limit"},
            },
            {
                "content": "教育助学贷款政策：贷款最高额度20万元，贷款期限最长10年，"
                           "利率执行同期LPR利率。借款人需提供录取通知书或在读证明，"
                           "担保方式可为信用或保证担保。",
                "metadata": {"type": "education", "subtype": "education_loan"},
            },
        ]
