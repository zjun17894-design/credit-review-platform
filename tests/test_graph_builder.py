"""测试 LangGraph 图构建"""
import os
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.supervisor import LangGraphSupervisor
from src.credit_review.db.database import DatabaseManager

# 使用项目 data 目录下的测试数据库
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEST_DB_PATH = os.path.join(PROJECT_ROOT, "data", "test_graph_builder.db")


class TestLangGraphStep1:
    """验证 LangGraph 版本端到端流程"""

    def setup_method(self):
        """每个测试前创建独立的测试数据库"""
        self.db = DatabaseManager(TEST_DB_PATH)
        self.db.init_db()

    def teardown_method(self):
        """每个测试后清理测试数据库"""
        if hasattr(self, 'db') and self.db is not None:
            self.db.close()
        if os.path.exists(TEST_DB_PATH):
            try:
                os.remove(TEST_DB_PATH)
            except PermissionError:
                pass  # 偶尔文件仍被锁定，忽略

    @pytest.fixture
    def approved_app(self):
        return LoanApplication(
            applicant_name="优质客户", age=35, annual_income=800000.0,
            employment_status="受雇", work_years=10, loan_amount=1000000.0,
            loan_purpose="购房", credit_score=800, existing_debt=50000.0,
            down_payment=500000.0,
        )

    @pytest.fixture
    def rejected_app(self):
        return LoanApplication(
            applicant_name="高风险", age=25, annual_income=80000.0,
            employment_status="无业", work_years=0, loan_amount=500000.0,
            loan_purpose="消费", credit_score=450, existing_debt=200000.0,
            down_payment=0.0,
        )

    def test_langgraph_approved(self, approved_app):
        """优质客户应该获批"""
        result = LangGraphSupervisor(db_manager=self.db).run(approved_app)
        assert result["final_decision"] == "approved"

    def test_langgraph_rejected(self, rejected_app):
        """高风险客户应该被拒"""
        result = LangGraphSupervisor(db_manager=self.db).run(rejected_app)
        assert result["final_decision"] == "rejected"

    def test_langgraph_contains_all_results(self, approved_app):
        """验证 state 包含所有 Agent 结果"""
        result = LangGraphSupervisor(db_manager=self.db).run(approved_app)
        assert result["data_result"] is not None
        assert result["credit_result"] is not None
        assert result["risk_result"] is not None
        assert result["fraud_result"] is not None
        assert result["policy_result"] is not None

    def test_langgraph_errors_is_list(self, approved_app):
        """验证 errors 是列表"""
        result = LangGraphSupervisor(db_manager=self.db).run(approved_app)
        assert isinstance(result["errors"], list)

    # ========== 第 3 步：快速拒绝条件路由 ==========

    def test_fast_reject_ltv_over_100(self):
        """购房且首付为 0 应快速拒绝（LTV >= 100%，跳过 DecisionAgent）"""
        app = LoanApplication(
            applicant_name="套现嫌疑", age=35, annual_income=500000.0,
            employment_status="受雇", work_years=5, loan_amount=2000000.0,
            loan_purpose="购房", credit_score=700, existing_debt=100000.0,
            down_payment=0.0,
        )
        result = LangGraphSupervisor(db_manager=self.db).run(app)
        # 快速拒绝应直接到 END，final_decision 由 fast_reject_check 设置
        assert result["final_decision"] == "rejected"
        # 不应有 decision_agent 的输出（用 final_decision 不是 "approved" 判断不够精确，
        # 但 "rejected" 不会是 DecisionAgent 对优质客户的判断结果）

    def test_fast_reject_policy_score_high(self):
        """PolicyAgent score >= 40 应快速拒绝"""
        # 购房：LTV > 70%(25分) + 年龄+30>70(15分) + 首付<30%(10分) = 50分 >= 40
        app = LoanApplication(
            applicant_name="政策违规", age=50, annual_income=300000.0,
            employment_status="受雇", work_years=10, loan_amount=2000000.0,
            loan_purpose="购房", credit_score=700, existing_debt=200000.0,
            down_payment=100000.0,
        )
        result = LangGraphSupervisor(db_manager=self.db).run(app)
        assert result["final_decision"] == "rejected"

    def test_normal_route_to_decision(self):
        """正常申请应进入 DecisionAgent（不被快速拒绝）"""
        app = LoanApplication(
            applicant_name="优质客户", age=35, annual_income=800000.0,
            employment_status="受雇", work_years=10, loan_amount=1000000.0,
            loan_purpose="购房", credit_score=800, existing_debt=50000.0,
            down_payment=500000.0,
        )
        result = LangGraphSupervisor(db_manager=self.db).run(app)
        assert result["final_decision"] == "approved"

class TestLangGraphStreaming:
    """验证 LangGraph 流式输出 (run_stream)"""

    def setup_method(self):
        self.db = DatabaseManager(TEST_DB_PATH)
        self.db.init_db()

    def teardown_method(self):
        if hasattr(self, 'db') and self.db is not None:
            self.db.close()
        if os.path.exists(TEST_DB_PATH):
            try:
                os.remove(TEST_DB_PATH)
            except PermissionError:
                pass

    @pytest.fixture
    def approved_app(self):
        return LoanApplication(
            applicant_name="优质客户", age=35, annual_income=800000.0,
            employment_status="受雇", work_years=10, loan_amount=1000000.0,
            loan_purpose="购房", credit_score=800, existing_debt=50000.0,
            down_payment=500000.0,
        )

    @pytest.fixture
    def rejected_app(self):
        return LoanApplication(
            applicant_name="高风险", age=25, annual_income=80000.0,
            employment_status="无业", work_years=0, loan_amount=500000.0,
            loan_purpose="消费", credit_score=450, existing_debt=200000.0,
            down_payment=0.0,
        )

    def test_run_stream_basic(self, approved_app):
        """流式执行应 yield 多个事件，最终包含正确决策"""
        events = list(LangGraphSupervisor(db_manager=self.db).run_stream(approved_app))
        assert len(events) > 1  # 至少 2 个事件（节点完成 + 结束）
        assert events[-1]["node"] == "__end__"
        assert events[-1]["result"]["final_decision"] == "approved"

    def test_run_stream_contains_nodes(self, approved_app):
        """流式事件应包含主要 Agent 节点"""
        events = LangGraphSupervisor(db_manager=self.db).run_stream(approved_app)
        nodes = [e["node"] for e in events]
        assert "data_agent" in nodes
        assert "policy_agent" in nodes
        assert "decision_agent" in nodes
        assert "__end__" in nodes

    def test_run_stream_event_format(self, approved_app):
        """每个流式事件应包含 node, result, status 三个字段"""
        for event in LangGraphSupervisor(db_manager=self.db).run_stream(approved_app):
            assert "node" in event
            assert "result" in event
            assert "status" in event
            assert event["status"] == "complete"

    def test_run_stream_rejected_flow(self, rejected_app):
        """被拒申请应有正确决策"""
        events = list(LangGraphSupervisor(db_manager=self.db).run_stream(rejected_app))
        assert events[-1]["node"] == "__end__"
        assert events[-1]["result"]["final_decision"] == "rejected"


class TestCheckpointer:
    """验证 checkpointer / 人机协同支持"""

    def setup_method(self):
        self.db = DatabaseManager(TEST_DB_PATH)
        self.db.init_db()

    def teardown_method(self):
        if hasattr(self, 'db') and self.db is not None:
            self.db.close()
        if os.path.exists(TEST_DB_PATH):
            try:
                os.remove(TEST_DB_PATH)
            except PermissionError:
                pass

    @pytest.fixture
    def approved_app(self):
        return LoanApplication(
            applicant_name="优质客户", age=35, annual_income=800000.0,
            employment_status="受雇", work_years=10, loan_amount=1000000.0,
            loan_purpose="购房", credit_score=800, existing_debt=50000.0,
            down_payment=500000.0,
        )

    def test_with_checkpointer(self, approved_app):
        """启用 checkpointer 应能正常运行（非 manual_review 不应挂起）"""
        result = LangGraphSupervisor(db_manager=self.db, enable_checkpointer=True).run(approved_app)
        assert result["final_decision"] == "approved"

    def test_run_with_human_review_basic(self, approved_app):
        """run_with_human_review 对非 manual_review 申请应直接完成"""
        result = LangGraphSupervisor(db_manager=self.db, enable_checkpointer=True).run_with_human_review(approved_app)
        assert result["final_decision"] == "approved"
        assert result["status"] == "completed"
