"""测试 ChromaDB 向量存储 — VectorStore 封装"""
import os
import shutil
import tempfile

import pytest

from src.credit_review.rag.vector_store import VectorStore


@pytest.fixture
def store():
    """创建 VectorStore 实例，使用临时目录，测试后清理"""
    tmp_dir = tempfile.mkdtemp(prefix="test_policy_vectors_")
    vs = VectorStore(persist_directory=tmp_dir)
    vs.initialize(policy_docs=VectorStore.get_default_policies())
    yield vs
    # 清理 ChromaDB 资源（释放文件锁）
    try:
        vs._client.clear_system_cache()
    except Exception:
        pass
    # 重试清理临时目录
    for _ in range(3):
        try:
            if os.path.exists(tmp_dir):
                shutil.rmtree(tmp_dir)
            break
        except PermissionError:
            import time
            time.sleep(0.5)


class TestVectorStore:
    def test_search_house_policy(self, store):
        """搜索"购房贷款"，应返回含"购房"或"房贷"的结果"""
        results = store.search("购房贷款", k=3)
        # 结果不应为空
        assert len(results) > 0
        # 至少有一条结果包含"购房"或"房贷"
        found = any(
            "购房" in r or "房贷" in r or "住房" in r
            for r in results
        )
        assert found, f"未找到购房相关政策，结果: {results}"

    def test_search_car_policy(self, store):
        """搜索"购车贷款"，应返回含"车贷"或"购车"的结果"""
        results = store.search("购车贷款", k=3)
        assert len(results) > 0
        found = any(
            "车贷" in r or "购车" in r or "汽车" in r or "车辆" in r
            for r in results
        )
        assert found, f"未找到购车相关政策，结果: {results}"

    def test_search_consumer_policy(self, store):
        """搜索"消费贷款"，应返回含"消费"的结果"""
        results = store.search("消费贷款", k=3)
        assert len(results) > 0
        found = any("消费" in r for r in results)
        assert found, f"未找到消费贷款政策，结果: {results}"

    def test_search_empty_fallback(self, store):
        """搜索不相关内容，应降级返回默认政策（不为空）"""
        results = store.search("完全无关的关键词xxxxxxxx", k=3)
        assert len(results) > 0, "降级返回不应为空"

    def test_default_policies_contain_all_types(self, store):
        """验证 8 条政策覆盖购房/购车/消费/教育"""
        policies = VectorStore.get_default_policies()
        assert len(policies) == 8, f"应返回 8 条政策，实际: {len(policies)}"

        all_text = " ".join(p["content"] for p in policies)
        # 检查各类别关键词
        assert "购房" in all_text or "住房" in all_text, "缺少购房类政策"
        assert "汽车" in all_text or "车辆" in all_text or "车贷" in all_text, "缺少购车类政策"
        assert "消费" in all_text, "缺少消费类政策"
        assert "教育" in all_text or "助学" in all_text, "缺少教育类政策"
