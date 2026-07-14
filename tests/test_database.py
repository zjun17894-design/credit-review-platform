"""测试数据库管理器"""
import os
import pytest
from src.credit_review.db.database import DatabaseManager

# 使用项目 data 目录下的临时数据库
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEST_DB_PATH = os.path.join(PROJECT_ROOT, "data", "test_credit_review.db")


class TestDatabaseManager:
    def setup_method(self):
        self.db = DatabaseManager(TEST_DB_PATH)
        self.db.init_db()

    def teardown_method(self):
        self.db.close()
        if os.path.exists(TEST_DB_PATH):
            os.remove(TEST_DB_PATH)

    def test_init_db_creates_tables(self):
        """验证初始化后创建了 3 张表"""
        tables = self.db.get_tables()
        assert "loan_applications" in tables
        assert "agent_results" in tables
        assert "review_decisions" in tables

    def test_save_and_get_application(self):
        """验证保存并读取贷款申请"""
        app_id = self.db.save_application(
            applicant_name="张三",
            age=32,
            annual_income=600000.0,
            employment_status="受雇",
            work_years=5,
            loan_amount=1500000.0,
            loan_purpose="购房",
            credit_score=780,
            existing_debt=200000.0,
            down_payment=500000.0,
        )
        app = self.db.get_application(app_id)
        assert app is not None
        assert app["applicant_name"] == "张三"
        assert app["loan_amount"] == 1500000.0
        assert app["credit_score"] == 780

    def test_save_agent_result(self):
        """验证保存 Agent 执行结果"""
        app_id = self.db.save_application(
            applicant_name="李四",
            age=25,
            annual_income=120000.0,
            employment_status="受雇",
            work_years=1,
            loan_amount=800000.0,
            loan_purpose="消费",
            credit_score=650,
            existing_debt=300000.0,
            down_payment=0.0,
        )
        result_id = self.db.save_agent_result(
            application_id=app_id,
            agent_name="credit_agent",
            status="success",
            risk_level="low",
            score=0.0,
            summary="征信良好",
            details="信用分数正常，无不良记录",
            findings=["credit_score_normal", "dti_normal"],
        )
        assert result_id > 0
        results = self.db.get_agent_results(app_id)
        assert len(results) == 1
        assert results[0]["agent_name"] == "credit_agent"
        assert results[0]["status"] == "success"

    def test_save_decision(self):
        """验证保存审核决策"""
        app_id = self.db.save_application(
            applicant_name="王五",
            age=45,
            annual_income=300000.0,
            employment_status="自雇",
            work_years=3,
            loan_amount=1000000.0,
            loan_purpose="购车",
            credit_score=650,
            existing_debt=500000.0,
            down_payment=200000.0,
        )
        decision_id = self.db.save_decision(
            application_id=app_id,
            decision="approved",
            confidence=0.85,
            key_factors=["收入良好", "信用记录良好"],
            report="综合评估通过，符合放款条件",
            reviewed_by="decision_agent",
        )
        assert decision_id > 0
        decision = self.db.get_decision(app_id)
        assert decision is not None
        assert decision["decision"] == "approved"
        assert decision["confidence"] == 0.85
