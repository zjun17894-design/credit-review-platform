"""Test Indexer — HNSW 索引管理模块"""
import os
import tempfile
import pytest

from src.credit_review.docs.indexer import Indexer, COLLECTION_NAME


def _make_indexer(**kwargs):
    """创建 Indexer 并返回，在临时目录中工作"""
    tmpdir = kwargs.pop("persist_directory", None)
    if tmpdir is None:
        tmpdir = tempfile.mkdtemp()
    idx = Indexer(persist_directory=tmpdir, **kwargs)
    return idx, tmpdir


class TestInit:
    """初始化测试"""

    def test_default_persist_directory(self):
        """默认持久化路径指向 data/policy_vectors/"""
        idx = Indexer()
        assert idx.persist_directory is not None
        assert idx.persist_directory.endswith("data" + os.sep + "policy_vectors")

    def test_custom_persist_directory(self):
        """自定义持久化路径"""
        with tempfile.TemporaryDirectory() as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            assert idx.persist_directory == tmpdir

    def test_lazy_initialization(self):
        """初始化时不创建 collection（惰性加载）"""
        idx = Indexer()
        assert idx._collection is None
        assert idx._client is None


class TestGetEmbedding:
    """Embedding 函数获取"""

    def test_returns_callable(self):
        """返回可调用的 embedding 函数"""
        idx = Indexer()
        ef = idx._get_embedding()
        assert callable(ef)

    def test_embedding_consistent_dimension(self):
        """输出固定维度的向量（不硬编码具体值，仅验证一致性）"""
        idx = Indexer()
        ef = idx._get_embedding()
        result = ef(["测试文本"])
        assert len(result) == 1
        dim = len(result[0])
        assert dim > 0

        # 同一模型输出维度一致
        result2 = ef(["另一个文本", "再一个"])
        assert all(len(v) == dim for v in result2)


class TestGetCollection:
    """Collection 管理"""

    def test_creates_collection_with_correct_name(self):
        """创建名为 doc_policies 的 collection"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                collection = idx._get_collection()
                assert collection.name == COLLECTION_NAME
            finally:
                idx.close()

    def test_hnsw_params_set(self):
        """HNSW 参数正确设置"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                collection = idx._get_collection()
                meta = collection.metadata
                assert meta is not None
                assert meta.get("hnsw:space") == "cosine"
                assert meta.get("hnsw:M") == 32
                assert meta.get("hnsw:construction_ef") == 200
                assert meta.get("hnsw:search_ef") == 100
            finally:
                idx.close()

    def test_reuses_existing_collection(self):
        """多次调用返回同一个 collection"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                c1 = idx._get_collection()
                c2 = idx._get_collection()
                assert c1.name == c2.name
                assert c1 is c2
            finally:
                idx.close()


class TestIndex:
    """索引文档"""

    def test_index_single_chunk(self):
        """单段文本索引"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["贷款政策内容"])
                assert idx.count() == 1
            finally:
                idx.close()

    def test_chunk_id_format(self):
        """分片 ID 格式为 chunk_{doc_id}_{i:04d}"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["文本A", "文本B", "文本C"])
                collection = idx._get_collection()
                results = collection.get()
                ids = results["ids"]
                assert "chunk_doc001_0000" in ids
                assert "chunk_doc001_0001" in ids
                assert "chunk_doc001_0002" in ids
                assert len(ids) == 3
            finally:
                idx.close()

    def test_index_with_metadata(self):
        """索引时携带元数据"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                metadatas = [{"doc_id": "doc001", "title": "第一章"}]
                idx.index(doc_id="doc001", texts=["贷款政策内容"], metadatas=metadatas)
                collection = idx._get_collection()
                results = collection.get()
                assert results["metadatas"][0]["doc_id"] == "doc001"
                assert results["metadatas"][0]["title"] == "第一章"
            finally:
                idx.close()

    def test_index_multiple_chunks(self):
        """多段文本索引"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                texts = ["文本" * 100 for _ in range(5)]
                idx.index(doc_id="doc002", texts=texts)
                assert idx.count() == 5
            finally:
                idx.close()

    def test_index_adds_to_existing(self):
        """多次索引追加到已有数据"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["第一段"])
                idx.index(doc_id="doc002", texts=["第二段"])
                assert idx.count() == 2
            finally:
                idx.close()


class TestDeleteByDocId:
    """按文档 ID 删除"""

    def test_delete_existing_doc(self):
        """删除已有文档的所有分片"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["文本A", "文本B"])
                idx.index(doc_id="doc002", texts=["文本C"])
                assert idx.count() == 3

                idx.delete_by_doc_id("doc001")
                assert idx.count() == 1
                collection = idx._get_collection()
                remaining = collection.get()
                assert "chunk_doc002_0000" in remaining["ids"]
            finally:
                idx.close()

    def test_delete_nonexistent_doc(self):
        """删除不存在的文档不报错"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["文本A"])
                idx.delete_by_doc_id("nonexistent")
                assert idx.count() == 1
            finally:
                idx.close()

    def test_delete_empty_collection(self):
        """空 collection 删除不报错"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.delete_by_doc_id("doc001")  # should not raise
                assert idx.count() == 0
            finally:
                idx.close()


class TestSearch:
    """检索"""

    def test_search_returns_results(self):
        """检索返回结果列表"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["住房贷款政策：首付30%起"])
                results = idx.search("住房贷款", k=1)
                assert len(results) > 0
                assert "住房贷款" in results[0]["text"]
            finally:
                idx.close()

    def test_search_result_structure(self):
        """检索结果包含 id/text/score/metadata"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["测试内容"], metadatas=[{"doc_id": "doc001"}])
                results = idx.search("测试", k=1)
                assert len(results) == 1
                r = results[0]
                assert "id" in r
                assert "text" in r
                assert "score" in r
                assert "metadata" in r
                assert isinstance(r["score"], float)
            finally:
                idx.close()

    def test_search_top_k(self):
        """返回 top-k 条结果"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                texts = [f"第{i}条政策内容" for i in range(10)]
                idx.index(doc_id="doc001", texts=texts)
                results = idx.search("政策", k=3)
                assert len(results) == 3
            finally:
                idx.close()

    def test_search_empty_collection(self):
        """空 collection 检索返回空列表"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                results = idx.search("anything", k=3)
                assert results == []
            finally:
                idx.close()


class TestCount:
    """计数"""

    def test_empty_collection(self):
        """空 collection 计数为 0"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                assert idx.count() == 0
            finally:
                idx.close()

    def test_after_index(self):
        """索引后计数正确"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["A", "B", "C"])
                assert idx.count() == 3
            finally:
                idx.close()

    def test_after_delete(self):
        """删除后计数更新"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["A", "B"])
                idx.index(doc_id="doc002", texts=["C"])
                idx.delete_by_doc_id("doc001")
                assert idx.count() == 1
            finally:
                idx.close()


class TestReindex:
    """全量重建"""

    def test_reindex_preserves_data(self):
        """重建后数据不丢失"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["内容A", "内容B"])
                idx.index(doc_id="doc002", texts=["内容C"])
                original_count = idx.count()

                idx.reindex()

                assert idx.count() == original_count
            finally:
                idx.close()

    def test_reindex_preserves_search(self):
        """重建后可正常检索"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["住房贷款政策"])
                idx.reindex()

                results = idx.search("住房贷款", k=1)
                assert len(results) > 0
                assert "住房贷款" in results[0]["text"]
            finally:
                idx.close()

    def test_reindex_collection_name(self):
        """重建后 collection 名称不变"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            idx = Indexer(persist_directory=tmpdir)
            try:
                idx.index(doc_id="doc001", texts=["内容"])
                idx.reindex()
                collection = idx._get_collection()
                assert collection.name == COLLECTION_NAME
            finally:
                idx.close()
