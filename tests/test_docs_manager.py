import os
import pytest
import tempfile
from src.credit_review.docs_manager import DocManager, DocInfo


class TestDocManager:
    @pytest.fixture
    def manager(self):
        return DocManager()

    def test_upload_txt(self, manager):
        """上传 txt 文件"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("首套房贷款LTV不超过70%。\n第X条 二套房首付不低于50%。")
            path = f.name
        info = manager.upload("test.txt", path)
        assert info.filename == "test.txt"
        assert info.chunk_count > 0
        os.unlink(path)

    def test_search(self, manager):
        """上传后能检索到内容"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("个人住房贷款：LTV不超过70%。借款人有稳定收入来源即可申请。")
            path = f.name
        manager.upload("loan.txt", path)
        results = manager.search("房贷政策")
        assert len(results) > 0
        assert results[0].score > 0
        os.unlink(path)

    def test_delete(self, manager):
        """删除后检索不到"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("测试内容")
            path = f.name
        info = manager.upload("test.txt", path)
        manager.delete(info.id)
        assert manager.get(info.id) is None
        os.unlink(path)

    def test_list_pagination(self, manager):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("doc1内容"); path1 = f.name
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("doc2内容"); path2 = f.name
        manager.upload("d1.txt", path1)
        manager.upload("d2.txt", path2)
        assert len(manager.list()) >= 2
        os.unlink(path1); os.unlink(path2)
